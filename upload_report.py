# -*- coding: utf-8 -*-
"""
upload_report.py
產出週報後，自動上傳至 ECOCO ecowork 彙報中心並儲存為草稿，再自動送出審核
Step 1: POST https://space.ecocogroup.com/api/reports/drafts   （建立草稿，取得 id）
Step 2: PATCH https://space.ecocogroup.com/api/reports/{id}    （寫入週報內容）
Step 3: POST https://space.ecocogroup.com/api/reports/{id}/submit （自動送出審核）
"""

import os
import sys
import json
import base64
import shutil
import datetime
import re

# ─────────────────────────────────────────
# CONFIG
# ─────────────────────────────────────────
BASE = r"D:\info\0507_weekly-report-skill"

CONFIG = {
    "api_base": "https://space.ecocogroup.com/api/reports",
    "reports_dir": os.path.join(BASE, "reports"),
    "backup_dir": r"D:\AI報告雲端備份",   # Google 雲端硬碟同步資料夾，每次產出週報同步備份一份
    # Token 不寫在這裡，改從 config.local.json 讀取（該檔案已列入 .gitignore，不會進 git）
    "config_path": os.path.join(BASE, "config.local.json"),
    "ai_contribution_text": "本週報告由 AI 自動化系統產出",
    "content_field_key": "報表內容",   # ecowork 自由撰寫模式固定用這個中文欄位名稱
    "auto_submit": True,   # True＝寫入內容後自動送出審核；False＝只存草稿，交給人工在網站上送出
}

TOKEN_WARNING_DAYS = 2  # Token 剩餘效期小於這個天數就印警告

# ─────────────────────────────────────────
# 讀取本機 Token 設定
# ─────────────────────────────────────────
def load_local_config():
    path = CONFIG["config_path"]
    if not os.path.exists(path):
        print(f"[ERROR] 找不到本機設定檔: {path}")
        print(f"[ERROR] 請複製 config.local.json.example 為 config.local.json，並貼入目前的 API Token")
        sys.exit(1)
    with open(path, "r", encoding="utf-8") as f:
        try:
            local_cfg = json.load(f)
        except json.JSONDecodeError as e:
            print(f"[ERROR] config.local.json 格式錯誤：第 {e.lineno} 行 - {e.msg}")
            sys.exit(1)
    token = local_cfg.get("api_token", "").strip()
    if not token:
        print("[ERROR] config.local.json 裡的 api_token 是空的，請貼入 Token")
        sys.exit(1)
    return token, local_cfg.get("session_cookie", "").strip()

def check_token_expiry(token):
    """解析 JWT payload（不驗證簽章，只是提醒用），過期或快過期就印警告。
    注意：ecowork 的個人 API Token（ecw_ 開頭）不是 JWT 格式，這裡會直接跳過，不會誤判。"""
    try:
        parts = token.split(".")
        if len(parts) != 3:
            return
        payload_b64 = parts[1]
        padding = "=" * (-len(payload_b64) % 4)
        payload_json = base64.urlsafe_b64decode(payload_b64 + padding)
        payload = json.loads(payload_json)
        exp = payload.get("exp")
        if not exp:
            return
        exp_dt = datetime.datetime.fromtimestamp(exp)
        remaining = exp_dt - datetime.datetime.now()
        if remaining.total_seconds() < 0:
            print(f"[ERROR] ⚠️ Token 已過期（過期時間：{exp_dt}），請至瀏覽器重新取得新的 Bearer Token")
            sys.exit(1)
        elif remaining.days < TOKEN_WARNING_DAYS:
            print(f"[WARN] ⚠️ Token 即將於 {exp_dt}（約 {remaining.days} 天後）過期，請盡快更新 config.local.json 裡的 api_token")
        else:
            print(f"[OK] Token 有效，預計 {exp_dt} 過期（約還有 {remaining.days} 天）")
    except Exception:
        pass

# ─────────────────────────────────────────
# Helpers
# ─────────────────────────────────────────
def get_current_week_id():
    today = datetime.date.today()
    week = today.isocalendar()[1]
    return f"{today.year}-W{week:02d}"

def find_report_file(week_id):
    path = os.path.join(CONFIG["reports_dir"], f"weekly_{week_id}.md")
    if os.path.exists(path):
        return path
    return None

def read_md(path):
    with open(path, "r", encoding="utf-8") as f:
        return f.read()

def backup_report(report_path):
    """把週報 MD 檔同步備份一份到 Google 雲端硬碟同步資料夾，與上傳 ecowork 是否成功無關"""
    backup_dir = CONFIG["backup_dir"]
    try:
        os.makedirs(backup_dir, exist_ok=True)
        dest_path = os.path.join(backup_dir, os.path.basename(report_path))
        shutil.copy2(report_path, dest_path)
        print(f"[OK] 已備份至: {dest_path}")
        return True
    except Exception as e:
        print(f"[WARN] 備份至雲端資料夾失敗: {e}")
        print(f"[WARN] 不影響本次上傳，但請手動確認 {backup_dir} 是否存在、是否有寫入權限")
        return False

# ─────────────────────────────────────────
# API 呼叫
# ─────────────────────────────────────────
def build_headers(token, cookie):
    headers = {
        "Content-Type": "application/json",
        "Accept": "application/json, text/plain, */*",
        "Accept-Language": "zh-TW,zh;q=0.9,en-US;q=0.8,en;q=0.7",
        "Authorization": f"Bearer {token}",
        "Origin": "https://space.ecocogroup.com",
        "Referer": "https://space.ecocogroup.com/",
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/150.0.0.0 Safari/537.36",
        "Sec-Fetch-Dest": "empty",
        "Sec-Fetch-Mode": "cors",
        "Sec-Fetch-Site": "same-origin",
    }
    if cookie:
        headers["Cookie"] = cookie
    return headers

def create_draft(week_id, token, cookie):
    import urllib.request
    import urllib.error

    payload = {
        "reportType": "weekly",
        "period": week_id,
        "templateMode": "free",
        "templateId": None,
    }
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")

    req = urllib.request.Request(
        f"{CONFIG['api_base']}/drafts",
        data=body,
        method="POST",
        headers=build_headers(token, cookie),
    )

    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            resp_data = json.loads(resp.read().decode("utf-8"))
            report_id = resp_data.get("id")
            print(f"[OK] 草稿建立成功，狀態碼: {resp.status}，報告 ID: {report_id}")
            return report_id
    except urllib.error.HTTPError as e:
        err_body = e.read().decode("utf-8")
        if e.code == 401:
            print(f"[ERROR] HTTP 401：Token 無效或已過期，請更新 config.local.json 裡的 api_token")
        elif e.code == 409:
            print(f"[ERROR] HTTP 409：本期（{week_id}）在 ecowork 上已送出審核或狀態更後面，無法建立/覆蓋草稿")
            print(f"[ERROR] 請至 https://space.ecocogroup.com/#reports 人工確認該期報告的狀態")
            print(f"[ERROR] 原始回應: {err_body}")
        else:
            print(f"[ERROR] 建立草稿失敗 HTTP {e.code}: {err_body}")
        return None
    except Exception as e:
        print(f"[ERROR] 建立草稿失敗: {e}")
        return None

def write_content(report_id, md_content, token, cookie):
    import urllib.request
    import urllib.error

    payload = {
        "content": {
            CONFIG["content_field_key"]: md_content
        },
        "aiContribution": CONFIG["ai_contribution_text"],
    }
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")

    req = urllib.request.Request(
        f"{CONFIG['api_base']}/{report_id}",
        data=body,
        method="PATCH",   # 依 API 文件：PATCH /api/reports/:id 才是正確方法（PUT 不存在）
        headers=build_headers(token, cookie),
    )

    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            print(f"[OK] 內容寫入成功，狀態碼: {resp.status}")
            return True
    except urllib.error.HTTPError as e:
        err_body = e.read().decode("utf-8")
        print(f"[ERROR] 寫入內容失敗 HTTP {e.code}: {err_body}")
        return False
    except Exception as e:
        print(f"[ERROR] 寫入內容失敗: {e}")
        return False

def submit_report(report_id, token, cookie):
    import urllib.request
    import urllib.error

    req = urllib.request.Request(
        f"{CONFIG['api_base']}/{report_id}/submit",
        data=b"{}",
        method="POST",
        headers=build_headers(token, cookie),
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            print(f"[OK] 送出審核成功，狀態碼: {resp.status}")
            return True
    except urllib.error.HTTPError as e:
        err_body = e.read().decode("utf-8")
        print(f"[ERROR] 送出審核失敗 HTTP {e.code}: {err_body}")
        print(f"[ERROR] 草稿仍保留，請至網站確認欄位是否齊全後手動送出")
        return False
    except Exception as e:
        print(f"[ERROR] 送出審核失敗: {e}")
        return False

def upload_report(week_id, md_content, token, cookie):
    report_id = create_draft(week_id, token, cookie)
    if not report_id:
        return False, report_id
    success = write_content(report_id, md_content, token, cookie)
    if not success:
        return False, report_id

    if CONFIG["auto_submit"]:
        submit_report(report_id, token, cookie)
        # 送出失敗也不視為整體失敗：草稿內容已成功寫入，只是還停在草稿狀態
    else:
        print(f"[OK] 已依設定只存草稿，未自動送出審核")

    return True, report_id

# ─────────────────────────────────────────
# Main
# ─────────────────────────────────────────
def main():
    # 支援指定週數：python upload_report.py 2026-W27
    if len(sys.argv) > 1:
        week_id = sys.argv[1]
    else:
        week_id = get_current_week_id()

    print(f"\n=== ECOCO 週報上傳（ecowork）===")
    print(f"週次: {week_id}")

    token, cookie = load_local_config()
    check_token_expiry(token)

    report_path = find_report_file(week_id)
    if not report_path:
        print(f"[ERROR] 找不到週報檔案: weekly_{week_id}.md")
        print(f"       路徑: {CONFIG['reports_dir']}")
        sys.exit(1)

    print(f"[OK] 讀取週報: {report_path}")
    md_content = read_md(report_path)
    print(f"[OK] 週報字數: {len(md_content)} 字")

    # 無論上傳是否成功，先同步備份一份到雲端硬碟同步資料夾
    backup_report(report_path)

    print(f"[...] 上傳至 {CONFIG['api_base']} ...")

    success, report_id = upload_report(week_id, md_content, token, cookie)

    if success:
        if CONFIG["auto_submit"]:
            print(f"\n完成！已嘗試自動送出審核，請至以下網址確認狀態：")
        else:
            print(f"\n完成！草稿已建立，請至以下網址人工確認並送出審核：")
        print(f"https://space.ecocogroup.com/#reports")
    else:
        print(f"\n[FAIL] 上傳失敗，請檢查 API Token 或網路連線")
        sys.exit(1)

if __name__ == "__main__":
    main()
