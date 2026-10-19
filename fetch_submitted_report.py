# -*- coding: utf-8 -*-
"""
fetch_submitted_report.py
從 ecowork 把已送出（或草稿）的週報內容撈回本機。只做讀取（GET），不會修改 ecowork 上的任何資料。

用法：
  python fetch_submitted_report.py 1394
      -> 存到 reports\\_from_ecowork\\，不覆蓋任何現有檔案
  python fetch_submitted_report.py 1394 --restore
      -> 另外還原到 reports\\weekly_<期別>.md，並同步覆蓋雲端備份資料夾裡的同名檔案
         （被覆蓋的本機舊檔會先另存一份到 reports\\_from_ecowork\\，不會憑空消失）

報告 ID 可從上傳時 409 的訊息取得，例如：{"error":"此期別已有送出的報表","reportId":1394}
需要 config.local.json 裡的 API Token（與 upload_report.py 共用），Token 需有 reports:read。
"""

import os
import re
import sys
import json
import shutil
import datetime
import urllib.request
import urllib.error

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import upload_report as u  # 共用 CONFIG、Token 讀取與請求標頭


def fetch_report(report_id, token, cookie):
    req = urllib.request.Request(
        f"{u.CONFIG['api_base']}/{report_id}",
        method="GET",
        headers=u.build_headers(token, cookie),
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        err_body = e.read().decode("utf-8", errors="replace")
        if e.code == 401:
            print("[ERROR] HTTP 401：Token 無效或已過期，請更新 config.local.json 裡的 api_token")
        elif e.code == 403:
            print(f"[ERROR] HTTP 403：沒有權限讀取這份報告（Token 需有 reports:read，且須為作者本人）: {err_body}")
        elif e.code == 404:
            print(f"[ERROR] HTTP 404：找不到報告 ID {report_id}: {err_body}")
        else:
            print(f"[ERROR] 讀取失敗 HTTP {e.code}: {err_body}")
        return None
    except Exception as e:
        print(f"[ERROR] 讀取失敗: {e}")
        return None


def extract_markdown(report):
    """取出週報 Markdown：優先用 content['報表內容']，找不到就把 content 裡所有文字欄位串起來"""
    content = report.get("content") or {}
    key = u.CONFIG["content_field_key"]
    if isinstance(content, dict):
        if isinstance(content.get(key), str):
            return content[key]
        parts = [v for v in content.values() if isinstance(v, str) and v.strip()]
        return "\n\n".join(parts)
    return str(content)


def write_text(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


def main():
    args = sys.argv[1:]
    restore = "--restore" in args
    ids = [a for a in args if not a.startswith("--")]
    if len(ids) != 1 or not ids[0].isdigit():
        print("用法: python fetch_submitted_report.py <報告ID> [--restore]")
        print("例如: python fetch_submitted_report.py 1394")
        sys.exit(1)
    report_id = ids[0]

    print(f"\n=== 從 ecowork 撈回週報（報告 ID {report_id}）===")
    token, cookie = u.load_local_config()
    report = fetch_report(report_id, token, cookie)
    if not report:
        sys.exit(1)

    period = str(report.get("period", ""))
    if not re.fullmatch(r"[0-9A-Za-z_-]{1,20}", period):
        print(f"[ERROR] 回傳的期別格式異常，為安全起見不寫檔: {period!r}")
        sys.exit(1)

    md = extract_markdown(report)
    print(f"[OK] 期別: {period}　狀態: {report.get('status')}　送出時間: {report.get('submitted_at')}")
    print(f"[OK] 內容字數: {len(md)} 字")
    if not md.strip():
        print("[ERROR] 這份報告在 ecowork 上沒有內容，沒有東西可以撈回")
        sys.exit(1)

    out_dir = os.path.join(u.CONFIG["reports_dir"], "_from_ecowork")
    md_path = os.path.join(out_dir, f"weekly_{period}_id{report_id}.md")
    json_path = os.path.join(out_dir, f"weekly_{period}_id{report_id}.json")
    write_text(md_path, md)
    write_text(json_path, json.dumps(report, ensure_ascii=False, indent=2))
    print(f"[OK] 已存: {md_path}")
    print(f"[OK] 完整回傳（含最有價值的事等欄位）已存: {json_path}")

    if not restore:
        print(f"\n如需還原成正式的 weekly_{period}.md 並同步備份，請加上 --restore")
        return

    # --restore：還原到 reports\weekly_<期別>.md，並覆蓋雲端備份
    target = os.path.join(u.CONFIG["reports_dir"], f"weekly_{period}.md")
    if os.path.exists(target):
        stamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        keep = os.path.join(out_dir, f"weekly_{period}.local_before_restore_{stamp}.md")
        shutil.copy2(target, keep)
        print(f"[OK] 原本的本機檔先另存: {keep}")
    write_text(target, md)
    print(f"[OK] 已還原本機檔: {target}")

    try:
        backup_target = os.path.join(u.CONFIG["backup_dir"], f"weekly_{period}.md")
        os.makedirs(u.CONFIG["backup_dir"], exist_ok=True)
        shutil.copy2(target, backup_target)
        print(f"[OK] 已同步覆蓋雲端備份: {backup_target}")
    except Exception as e:
        print(f"[WARN] 雲端備份資料夾寫入失敗（本機已還原）: {e}")


if __name__ == "__main__":
    main()
