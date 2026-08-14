# -*- coding: utf-8 -*-
"""
update_next_plan.py
讀取 next_plan_input.json，寫入 manual_additions.json 對應週數
由介面產出的 next_plan_input.json 觸發執行
"""
import json
import sys
import os
import datetime

BASE = r"D:\info\0507_weekly-report-skill"
MANUAL_PATH = os.path.join(BASE, "manual_additions.json")
INPUT_PATH  = os.path.join(BASE, "next_plan_input.json")

def get_iso_week(date):
    return date.isocalendar()[1]

def get_week_id():
    today = datetime.date.today()
    week = get_iso_week(today)
    return f"{today.year}-W{week:02d}"

def main():
    # Read input file
    if not os.path.exists(INPUT_PATH):
        print("[ERROR] next_plan_input.json not found: " + INPUT_PATH)
        sys.exit(1)

    with open(INPUT_PATH, "r", encoding="utf-8") as f:
        raw_text = f.read()
    try:
        inp = json.loads(raw_text)
    except json.JSONDecodeError as e:
        print(f"[ERROR] next_plan_input.json 格式錯誤，無法解析")
        print(f"[ERROR] 錯誤位置：第 {e.lineno} 行，第 {e.colno} 欄")
        print(f"[ERROR] 錯誤原因：{e.msg}")
        lines = raw_text.splitlines()
        start = max(0, e.lineno - 2)
        end = min(len(lines), e.lineno + 1)
        print(f"[ERROR] 附近內容（第 {start+1}~{end} 行）：")
        for i in range(start, end):
            marker = ">>" if (i + 1) == e.lineno else "  "
            print(f"[ERROR] {marker} {i+1}: {lines[i]}")
        print(f"[ERROR] 常見原因：字串結尾多打或少打引號、忘記加逗號、括號沒對齊")
        sys.exit(1)

    week_id   = inp.get("week_id", get_week_id())
    next_plan = inp.get("next_plan", [])
    help_data = inp.get("help", [])

    # Read manual_additions.json
    if os.path.exists(MANUAL_PATH):
        with open(MANUAL_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)
    else:
        data = {}

    # Merge into week entry
    if week_id not in data:
        data[week_id] = {
            "ai_work": [], "biz_work": [], "other_work": [],
            "ai_effect": [], "next_plan": [], "help": []
        }

    data[week_id]["next_plan"] = next_plan
    data[week_id]["help"]      = help_data

    # Write back
    with open(MANUAL_PATH, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

    # Validate
    with open(MANUAL_PATH, "r", encoding="utf-8") as f:
        json.load(f)

    print("OK: " + week_id + " next_plan updated (" + str(len(next_plan)) + " items)")
    print("File: " + MANUAL_PATH)

if __name__ == "__main__":
    main()
