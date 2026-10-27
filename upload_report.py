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

    # ── 「本週最有價值的事」(valueItems) 設定 ──
    "value_max_items": 3,              # ecowork 規定寫 1 到 3 件
    "value_category": "other",         # 指標類別代碼（已確認：other＝其他）
    # 數據來源代碼（皆已確認）：self＝自行統計、system＝系統數據、feedback＝他人回饋
    # （system 已於 2026/10/19 以 W43 草稿實測，ecowork 頁面正確顯示「系統數據」）
    "value_source": "system",
    "value_method_text": "依 Google Sheets 每週統計看板與工作紀錄彙整",
    # 「佐證」欄位（ecowork 的 evidence）：每週三項都帶同一句，要改只改這裡
    "value_evidence_text": "以 Meta AI 回覆紀錄與 Claude AI 分析數值為主，經 Google Sheets 每週統計看板核對",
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

# ─────────────────────────────────────────
# 「本週最有價值的事」：從三大成果自動擷取數字
# ─────────────────────────────────────────
_UNITS = r"%|％|件|筆|則|次|項|人|封|通|張|個|位|天|小時|分鐘|元|點|倍|份|支|套|場|間"
_METRIC_RE = re.compile(rf"(\d[\d,]*(?:\.\d+)?)\s*({_UNITS})")
_TIME_RE = re.compile(r"\d{1,2}:\d{2}(?:\s*[-~–—]\s*\d{1,2}:\d{2})?")
_DATE_RE = re.compile(r"\d{4}[/-]\d{1,2}[/-]\d{1,2}|\d{1,2}/\d{1,2}")

def extract_top_achievements(md_content):
    """擷取「### 本週三大成果」底下的編號項目，回傳純文字清單"""
    m = re.search(r"### 本週三大成果\s*\n(.*?)(?=\n###|\n---|\n## |\Z)", md_content, re.DOTALL)
    if not m:
        return []
    items = []
    for line in m.group(1).splitlines():
        mm = re.match(r"^\s*\d+[\.、]\s*(.+?)\s*$", line)
        if mm:
            items.append(mm.group(1))
    return items

def find_metric(text):
    """回傳 (數值, 單位)；先排除時間（15:00-16:14）與日期，避免誤抓。
    ecowork 規定數值必須大於 0（否則 PATCH 回 400「第 N 筆的數值必須大於 0」），
    所以 0、0.0% 這類數字會略過，改找句中下一個大於 0 的數字。找不到回傳 None"""
    cleaned = _TIME_RE.sub(" ", text)
    cleaned = _DATE_RE.sub(" ", cleaned)
    for m in _METRIC_RE.finditer(cleaned):
        num = float(m.group(1).replace(",", ""))
        if num <= 0:
            continue
        if num == int(num):
            num = int(num)
        unit = "%" if m.group(2) in ("%", "％") else m.group(2)
        return num, unit
    return None

def build_value_items(md_content):
    """從三大成果組出 valueItems。沒有任何可量化的項目時，回傳 ([], True) 走「本週無可量化成果」"""
    items = []
    for text in extract_top_achievements(md_content):
        if len(items) >= CONFIG["value_max_items"]:
            break
        metric = find_metric(text)
        if not metric:
            continue
        value, unit = metric
        title = re.split(r"[，,：:；;]", text, maxsplit=1)[0].strip()[:40]
        items.append({
            "title": title,
            "impact": text,
            "category": CONFIG["value_category"],
            "value": value,
            "unit": unit,
            "method": CONFIG["value_method_text"],
            "source": CONFIG["value_source"],
            "evidence": CONFIG["value_evidence_text"],
        })
    return items, (len(items) == 0)

def save_value_preview(week_id, items, skipped):
    """把這次擷取的結果存一份到備份資料夾，方便事後核對"""
    try:
        os.makedirs(CONFIG["backup_dir"], exist_ok=True)
        path = os.path.join(CONFIG["backup_dir"], f"weekly_{week_id}_valueItems.json")
        with open(path, "w", encoding="utf-8") as f:
            json.dump({"valueItems": items, "valueSkipped": skipped}, f, ensure_ascii=False, indent=2)
        print(f"[OK] 本週最有價值的事擷取結果已存: {path}")
    except Exception as e:
        print(f"[WARN] 擷取結果存檔失敗（不影響上傳）: {e}")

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

def write_content(report_id, md_content, value_items, value_skipped, token, cookie):
    import urllib.request
    import urllib.error

    payload = {
        "content": {
            CONFIG["content_field_key"]: md_content
        },
        "aiContribution": CONFIG["ai_contribution_text"],
        "valueItems": value_items,        # 本週最有價值的事（1~3 件）
        "valueSkipped": value_skipped,    # True＝勾選「本週無可量化成果」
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
        if e.code == 400:
            print(f"[ERROR] 若錯誤與 valueItems 有關，請檢查 CONFIG 的 value_category / value_source 代碼，或 ecowork 是否又調整了欄位")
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

def upload_report(week_id, md_content, value_items, value_skipped, token, cookie):
    report_id = create_draft(week_id, token, cookie)
    if not report_id:
        return False, report_id
    success = write_content(report_id, md_content, value_items, value_skipped, token, cookie)
    if not success:
        return False, report_id

    if CONFIG["auto_submit"]:
        if not submit_report(report_id, token, cookie):
            # 草稿內容已成功寫入，但停在草稿狀態：回傳 "draft_only_failed"，讓 main 以非 0 結束，
            # 排程腳本才會顯示黃色警告，不會誤報「已上傳」
            return "submit_failed", report_id
    else:
        print(f"[OK] 已依設定只存草稿，未自動送出審核")

    return True, report_id

# ─────────────────────────────────────────
# Main
# ─────────────────────────────────────────
def parse_args(argv):
    """
    用法：
      python upload_report.py                      # 正常執行（當週）
      python upload_report.py 2026-W43             # 指定週次
    測試用開關（不影響已送審的報告）：
      --dry-run          只擷取並印出將送出的內容，不呼叫任何 ecowork API、不備份
      --draft-only       本次只存草稿，不自動送出審核（覆蓋 auto_submit 設定）
      --file <路徑>      改用指定的 md 檔（週次仍由第一個參數決定），測試用，不備份
    """
    opts = {"week_id": None, "dry_run": False, "draft_only": False, "file": None}
    args = list(argv)
    i = 0
    while i < len(args):
        a = args[i]
        if a == "--dry-run":
            opts["dry_run"] = True
        elif a == "--draft-only":
            opts["draft_only"] = True
        elif a == "--file" and i + 1 < len(args):
            opts["file"] = args[i + 1]
            i += 1
        elif not a.startswith("--") and opts["week_id"] is None:
            opts["week_id"] = a
        else:
            print(f"[WARN] 忽略無法辨識的參數: {a}")
        i += 1
    return opts

def main():
    opts = parse_args(sys.argv[1:])
    week_id = opts["week_id"] or get_current_week_id()
    test_mode = opts["dry_run"] or bool(opts["file"])

    if opts["draft_only"]:
        CONFIG["auto_submit"] = False

    print(f"\n=== ECOCO 週報上傳（ecowork）===")
    print(f"週次: {week_id}")
    if opts["dry_run"]:
        print(f"[TEST] --dry-run：不會呼叫 ecowork API")
    if opts["draft_only"]:
        print(f"[TEST] --draft-only：只存草稿，不自動送出審核")

    if not opts["dry_run"]:
        token, cookie = load_local_config()
        check_token_expiry(token)
    else:
        token, cookie = "", ""

    if opts["file"]:
        report_path = opts["file"]
        if not os.path.exists(report_path):
            print(f"[ERROR] 找不到指定的檔案: {report_path}")
            sys.exit(1)
        print(f"[TEST] 改用指定檔案（內容會寫入 {week_id} 的草稿）: {report_path}")
    else:
        report_path = find_report_file(week_id)
        if not report_path:
            print(f"[ERROR] 找不到週報檔案: weekly_{week_id}.md")
            print(f"       路徑: {CONFIG['reports_dir']}")
            sys.exit(1)

    print(f"[OK] 讀取週報: {report_path}")
    md_content = read_md(report_path)
    print(f"[OK] 週報字數: {len(md_content)} 字")

    # 無論上傳是否成功，先同步備份一份到雲端硬碟同步資料夾（測試模式不備份，避免汙染備份資料夾）
    if not test_mode:
        backup_report(report_path)

    # 從三大成果擷取「本週最有價值的事」
    value_items, value_skipped = build_value_items(md_content)
    if value_skipped:
        print(f"[OK] 三大成果中沒有可量化的數字，將勾選「本週無可量化成果」")
    else:
        print(f"[OK] 擷取到 {len(value_items)} 件可量化成果：")
        for i, it in enumerate(value_items, 1):
            print(f"     {i}. {it['title']}（{it['value']} {it['unit']}）")
    if not test_mode:
        save_value_preview(week_id, value_items, value_skipped)

    if opts["dry_run"]:
        print(f"\n[TEST] 將送出的 valueItems / valueSkipped 如下（PATCH /api/reports/:id）：")
        print(json.dumps({"valueItems": value_items, "valueSkipped": value_skipped},
                         ensure_ascii=False, indent=2))
        print(f"\n[TEST] dry-run 結束，未呼叫任何 API。")
        return

    print(f"[...] 上傳至 {CONFIG['api_base']} ...")

    success, report_id = upload_report(week_id, md_content, value_items, value_skipped, token, cookie)

    if success == "submit_failed":
        print(f"\n[WARN] 內容已寫入草稿（報告 ID {report_id}），但「送出審核」失敗，目前仍是草稿。")
        print(f"       請依上方錯誤訊息處理，或到以下網址手動送出：https://space.ecocogroup.com/#reports")
        sys.exit(2)
    elif success:
        if CONFIG["auto_submit"]:
            print(f"\n完成！已送出審核，請至以下網址確認狀態：")
        else:
            print(f"\n完成！草稿已建立，請至以下網址人工確認並送出審核：")
        print(f"https://space.ecocogroup.com/#reports")
    else:
        print(f"\n[FAIL] 上傳失敗，請檢查 API Token 或網路連線")
        sys.exit(1)

if __name__ == "__main__":
    main()
