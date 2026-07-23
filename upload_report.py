# -*- coding: utf-8 -*-
"""
upload_report.py
產出週報後，自動上傳至 ECOCO 工作日誌系統並儲存為草稿
POST https://report-a.ecocogroup.com/api/reports
"""

import os
import sys
import json
import datetime
import re

# ─────────────────────────────────────────
# CONFIG
# ─────────────────────────────────────────
CONFIG = {
    "api_url": "https://report-a.ecocogroup.com/api/reports",
    "api_token": "ecoco_d75554a5267a4695ec32797c4c724890b6a8562beba5feab",
    "author_id": "5dc6bb45-40b0-49e5-941f-a9de6459a4a7",
    "author_name": "王茗芬",
    "author_role": "employee",
    "department": "行銷部",
    "reports_dir": r"D:\info\0507_weekly-report-skill\reports",
    # 從瀏覽器 DevTools → Network → reports → Request Headers → Cookie 複製貼上
    "session_cookie": "",
}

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

def extract_completed_work(md_content):
    """擷取本週完成工作表格作為 highlights（系統必填欄位）"""
    m = re.search(r"## 本週完成工作\n(.*?)(?=\n---|\n## |\Z)", md_content, re.DOTALL)
    if m:
        return m.group(1).strip()
    # 如果找不到，回傳整份 MD 前500字
    return md_content[:500].strip()

def extract_next_plan(md_content):
    """從 MD 擷取下週工作計畫區塊作為 nextPlan 欄位"""
    m = re.search(r"## 下週工作計畫.*?\n(.*?)(?=\n---|\n## |\Z)", md_content, re.DOTALL)
    if m:
        return m.group(1).strip()
    return ""

def extract_highlights(md_content):
    """從 MD 擷取本週三大成果"""
    m = re.search(r"### 本週三大成果\n(.*?)(?=\n---|\n##|\Z)", md_content, re.DOTALL)
    if m:
        return m.group(1).strip()
    return ""

def upload_report(week_id, md_content):
    try:
        import urllib.request
        import urllib.error
    except ImportError:
        print("[ERROR] urllib not available")
        sys.exit(1)

    next_plan  = extract_next_plan(md_content)
    highlights = extract_highlights(md_content)
    completed  = extract_completed_work(md_content)

    # 若三大成果為空，用完成工作內容代替
    if not highlights:
        highlights = completed

    payload = {
        "authorId": CONFIG["author_id"],
        "authorName": CONFIG["author_name"],
        "authorRole": CONFIG["author_role"],
        "department": CONFIG["department"],
        "period": week_id,
        "reportType": "weekly",
        "templateMode": "free",       # 自由填寫格式
        "isMDraft": True,             # 儲存為草稿
        "visibility": "private",
        "highlights": md_content,     # 完整週報 MD 內容放在 highlights
        "notes": "",
        "nextPlan": "",
        "summary": "",
        "aiContribution": "",
        "issues": "",
        "attachmentIds": [],
        "mentionUserIds": [],
        "mentionDeptIds": [],
        "recipientsTo": [],
        "recipientsCc": [],
    }

    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")

    req = urllib.request.Request(
        CONFIG["api_url"],
        data=body,
        method="POST",
        headers={
            "Content-Type": "application/json",
            "Accept": "application/json, text/plain, */*",
            "Accept-Language": "zh-TW,zh;q=0.9,en-US;q=0.8,en;q=0.7",
            "Accept-Encoding": "gzip, deflate, br",
            "Authorization": f"Bearer {CONFIG['api_token']}",
            "X-Caller-Id": CONFIG["author_id"],
            "Origin": "https://report-a.ecocogroup.com",
            "Referer": f"https://report-a.ecocogroup.com/write?type=weekly&period={week_id}",
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/150.0.0.0 Safari/537.36",
            "Sec-Ch-Ua": '"Not;A=Brand";v="8", "Chromium";v="150"',
            "Sec-Ch-Ua-Mobile": "?0",
            "Sec-Ch-Ua-Platform": '"Windows"',
            "Sec-Fetch-Dest": "empty",
            "Sec-Fetch-Mode": "cors",
            "Sec-Fetch-Site": "same-origin",
            "Cookie": CONFIG.get("session_cookie", ""),
        }
    )

    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            status = resp.status
            resp_body = resp.read().decode("utf-8")
            resp_data = json.loads(resp_body)
            report_id = resp_data.get("id", "")
            print(f"[OK] 上傳成功！狀態碼: {status}")
            print(f"[OK] 週報ID: {report_id}")
            print(f"[OK] 草稿連結: https://report-a.ecocogroup.com/write?type=weekly&period={week_id}")
            return True
    except urllib.error.HTTPError as e:
        err_body = e.read().decode("utf-8")
        print(f"[ERROR] HTTP {e.code}: {err_body}")
        return False
    except Exception as e:
        print(f"[ERROR] 上傳失敗: {e}")
        return False

# ─────────────────────────────────────────
# Main
# ─────────────────────────────────────────
def main():
    # 支援指定週數：python upload_report.py 2026-W27
    if len(sys.argv) > 1:
        week_id = sys.argv[1]
    else:
        week_id = get_current_week_id()

    print(f"\n=== ECOCO 週報上傳 ===")
    print(f"週次: {week_id}")

    report_path = find_report_file(week_id)
    if not report_path:
        print(f"[ERROR] 找不到週報檔案: weekly_{week_id}.md")
        print(f"       路徑: {CONFIG['reports_dir']}")
        sys.exit(1)

    print(f"[OK] 讀取週報: {report_path}")
    md_content = read_md(report_path)
    print(f"[OK] 週報字數: {len(md_content)} 字")

    print(f"[...] 上傳至 {CONFIG['api_url']} ...")

    success = upload_report(week_id, md_content)

    if success:
        print(f"\n完成！請至以下網址確認草稿：")
        print(f"https://report-a.ecocogroup.com/write?type=weekly&period={week_id}")
    else:
        print(f"\n[FAIL] 上傳失敗，請檢查 API Token 或網路連線")
        sys.exit(1)

if __name__ == "__main__":
    main()

