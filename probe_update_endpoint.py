# -*- coding: utf-8 -*-
"""
probe_update_endpoint.py
針對「建立草稿成功、但寫入內容 404」的狀況，
自動嘗試幾種常見的 API 路由 / 方法組合，找出正確的更新端點。

用法：python probe_update_endpoint.py <report_id>
例如：python probe_update_endpoint.py 871
"""
import sys
import os
import json
import urllib.request
import urllib.error

BASE = r"D:\info\0507_weekly-report-skill"
CONFIG_PATH = os.path.join(BASE, "config.local.json")

def load_token():
    with open(CONFIG_PATH, "r", encoding="utf-8") as f:
        cfg = json.load(f)
    return cfg.get("api_token", "").strip(), cfg.get("session_cookie", "").strip()

def try_call(method, url, token, cookie, payload):
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    headers = {
        "Content-Type": "application/json",
        "Accept": "application/json, text/plain, */*",
        "Authorization": f"Bearer {token}",
    }
    if cookie:
        headers["Cookie"] = cookie
    req = urllib.request.Request(url, data=body, method=method, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            resp_body = resp.read().decode("utf-8")
            print(f"[✓ 成功] {method} {url}")
            print(f"         狀態碼: {resp.status}")
            print(f"         回應: {resp_body[:300]}")
            return True
    except urllib.error.HTTPError as e:
        err_body = e.read().decode("utf-8")
        print(f"[✗ 失敗] {method} {url}  →  HTTP {e.code}  {err_body[:150]}")
        return False
    except Exception as e:
        print(f"[✗ 錯誤] {method} {url}  →  {e}")
        return False

def main():
    if len(sys.argv) < 2:
        print("用法: python probe_update_endpoint.py <report_id>")
        sys.exit(1)
    report_id = sys.argv[1]
    token, cookie = load_token()

    payload = {
        "content": {"報表內容": "【探測測試，可忽略此內容】"},
        "aiContribution": "本週報告由 AI 自動化系統產出",
    }

    candidates = [
        ("PUT",   f"https://space.ecocogroup.com/api/reports/{report_id}"),
        ("PATCH", f"https://space.ecocogroup.com/api/reports/{report_id}"),
        ("POST",  f"https://space.ecocogroup.com/api/reports/{report_id}"),
        ("PUT",   f"https://space.ecocogroup.com/api/v1/reports/{report_id}"),
        ("PATCH", f"https://space.ecocogroup.com/api/v1/reports/{report_id}"),
        ("PUT",   f"https://space.ecocogroup.com/api/external/reports/{report_id}"),
        ("PATCH", f"https://space.ecocogroup.com/api/external/reports/{report_id}"),
        ("PUT",   f"https://space.ecocogroup.com/api/reports/{report_id}/content"),
        ("PATCH", f"https://space.ecocogroup.com/api/reports/{report_id}/content"),
        ("PUT",   f"https://space.ecocogroup.com/api/openapi/reports/{report_id}"),
    ]

    print(f"=== 開始測試報告 ID {report_id} 的更新端點 ===\n")
    found = False
    for method, url in candidates:
        ok = try_call(method, url, token, cookie, payload)
        print()
        if ok:
            found = True
            print(f"👉 找到可用端點！請把這組告訴 Claude：{method} {url}\n")

    if not found:
        print("沒有一組成功。麻煩把上面完整的輸出（含每一行的錯誤訊息）複製貼給 Claude，")
        print("或是去 ecowork 找找看有沒有 API 文件頁面。")

if __name__ == "__main__":
    main()
