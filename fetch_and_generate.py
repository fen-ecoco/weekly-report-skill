# -*- coding: utf-8 -*-
"""
ECOCO Weekly Report - Auto Fetch from Google Sheets
fetch_and_generate.py

Usage:
  python fetch_and_generate.py
  python fetch_and_generate.py --week 2026-W24   # specify week manually

Requirements:
  pip install google-auth google-auth-httplib2 google-api-python-client

Service Account JSON path: set in CONFIG below
"""

import os
import sys
import json
import re
# Force UTF-8 output to avoid cp950 encode errors on Windows
import argparse
import datetime
from pathlib import Path

# ─────────────────────────────────────────
# CONFIG — edit these paths
# ─────────────────────────────────────────
CONFIG = {
    # Path to your service account JSON key file
    "service_account_json": r"D:\info\0507_weekly-report-skill\service_account.json",

    # Google Sheets IDs (from URL)
    "spreadsheet_id": "1SelwQ6Kj79eGx8Z1AWi6qV94olls8dcxRcVP_3QwMRw",

    # Sheet (tab) names
    "tab_kpi":  "每週統計看板",
    "tab_work": "每日",

    # Output folder
    "output_dir": r"D:\info\0507_weekly-report-skill\reports",

    # Manual additions file (hand-written items to merge into report)
    "manual_file": r"D:\info\0507_weekly-report-skill\manual_additions.json",
}

SCOPES = ["https://www.googleapis.com/auth/spreadsheets.readonly"]

# ─────────────────────────────────────────
# Date helpers
# ─────────────────────────────────────────
def get_iso_week(date):
    return date.isocalendar()[1]

def get_week_range(date):
    dow = date.weekday()  # Mon=0
    mon = date - datetime.timedelta(days=dow)
    fri = mon + datetime.timedelta(days=4)
    return mon, fri

def parse_week_arg(week_str):
    """Parse '2026-W24' -> (2026, 24)"""
    parts = week_str.split("-W")
    return int(parts[0]), int(parts[1])

# ─────────────────────────────────────────
# Google Sheets fetch
# ─────────────────────────────────────────
def get_sheets_service():
    try:
        from google.oauth2 import service_account
        from googleapiclient.discovery import build
        creds = service_account.Credentials.from_service_account_file(
            CONFIG["service_account_json"], scopes=SCOPES
        )
        service = build("sheets", "v4", credentials=creds)
        return service.spreadsheets()
    except ImportError:
        print("[ERROR] Missing packages. Run:")
        print("  pip install google-auth google-auth-httplib2 google-api-python-client")
        sys.exit(1)
    except Exception as e:
        print("[ERROR] Auth failed: " + str(e))
        sys.exit(1)

def fetch_range(sheet, spreadsheet_id, tab, cell_range):
    # Escape single quotes in tab name by doubling them
    escaped_tab = tab.replace("'", "''")
    range_str = "'" + escaped_tab + "'!" + cell_range
    result = sheet.values().get(
        spreadsheetId=spreadsheet_id,
        range=range_str
    ).execute()
    return result.get("values", [])

# ─────────────────────────────────────────
# Parse KPI tab
# ─────────────────────────────────────────
def fetch_kpi(sheet, mon, fri):
    """
    KPI tab structure (every week range table):
    Header row contains: '週別區間', '總進件數量', 'AI處理件數...', 'AI佔比', '人工處理件數...', '人工佔比', '補點', '追蹤'
    Data rows look like: '第 22 週 (05/25 - 05/31)', '405', '61', '15.1%', '344', '84.9%'
    We match by ISO week number of `mon`.
    """
    rows = fetch_range(sheet, CONFIG["spreadsheet_id"], CONFIG["tab_kpi"], "A1:Z100")

    kpi = {"total": "???", "ai_cases": "???", "bonus": "???", "track": "???", "rate": "???"}

    target_week = get_iso_week(mon)

    # Find header row containing '週別' and 'AI'
    header_row = None
    header_idx = 0
    for i, row in enumerate(rows):
        joined = " ".join(str(c) for c in row)
        if "週別" in joined and ("AI" in joined or "處理" in joined):
            header_row = row
            header_idx = i
            print("[OK] KPI header found at row " + str(i) + ": " + str(row))
            break

    if not header_row:
        print("[WARN] KPI header row not found, returning ???")
        return kpi

    def col(keywords):
        for kw in keywords:
            for j, h in enumerate(header_row):
                if kw in str(h):
                    return j
        return None

    c_week   = col(["週別", "週次", "區間"])
    c_total  = col(["總進件", "總處理"])
    c_ai     = col(["AI處理", "AI 處理"])
    c_ai_pct = col(["AI佔比", "AI 佔比"])
    c_bonus  = col(["補點"])
    c_track  = col(["追蹤"])

    # Search data rows for matching week number, e.g. "第 22 週" or "第22週"
    import re
    week_patterns = [
        f"第{target_week}週", f"第 {target_week} 週", f"第{target_week:02d}週", f"第 {target_week:02d} 週"
    ]

    for row in rows[header_idx + 1:]:
        if c_week is None or c_week >= len(row):
            continue
        cell = str(row[c_week])
        m = re.search(r"第\s*(\d+)\s*週", cell)
        if not m:
            continue
        row_week = int(m.group(1))
        if row_week != target_week:
            continue

        def get_val(c):
            try:
                return str(row[c]).strip() if c is not None and c < len(row) else "???"
            except:
                return "???"

        kpi["total"]   = get_val(c_total)
        kpi["ai_cases"] = get_val(c_ai)
        kpi["bonus"]   = get_val(c_bonus)
        kpi["track"]   = get_val(c_track)

        if c_ai_pct is not None:
            kpi["rate"] = get_val(c_ai_pct).replace("%", "")
        else:
            try:
                t = int(kpi["total"]); a = int(kpi["ai_cases"])
                kpi["rate"] = f"{a/t*100:.1f}" if t > 0 else "0.0"
            except:
                kpi["rate"] = "???"

        print("[OK] KPI fetched for week " + str(target_week) + ": total=" + str(kpi["total"]) + " AI=" + str(kpi["ai_cases"]) + " rate=" + str(kpi["rate"]) + "%")
        return kpi

    print("[WARN] No KPI row found for week " + str(target_week))
    return kpi

# ─────────────────────────────────────────
# Parse Work Log tab
# ─────────────────────────────────────────
def fetch_work_log(sheet, mon, fri):
    """
    Actual columns: 日期, 類別, 工作內容, 參與部門, 狀態, 開始時間, 結束時間, 連結, 備註
    Actual category values found in sheet: AI creation, 需協調與幫助, 業務, 客服量, 電池機, 其他 (and possibly more)
    Returns dict keyed by category name, with an extra catch-all for unrecognized categories.
    """
    rows = fetch_range(sheet, CONFIG["spreadsheet_id"], CONFIG["tab_work"], "A1:I2000")
    print("[OK] Work log rows fetched: " + str(len(rows)))
    if rows:
        print("[DEBUG] Work log header: " + str(rows[0]))

    result = {
        "AI creation": [],
        "需協調與幫助": [],
        "業務": [],
        "客服量": [],
        "其他": [],
    }
    all_week_dates = set()

    if not rows:
        return result, all_week_dates

    data_rows = rows[1:] if rows else []

    for row in data_rows:
        if len(row) < 3:
            continue

        date_str = str(row[0]).strip()
        row_date = None
        for fmt in ["%Y/%m/%d", "%Y-%m-%d"]:
            try:
                parsed = datetime.datetime.strptime(date_str, fmt)
                row_date = parsed.date()
                break
            except:
                continue
        if not row_date:
            try:
                parts = re.split(r"[/-]", date_str)
                if len(parts) == 3:
                    y, m_, d_ = int(parts[0]), int(parts[1]), int(parts[2])
                    row_date = datetime.date(y, m_, d_)
            except:
                continue

        if not row_date:
            continue
        if not (mon.date() <= row_date <= fri.date()):
            continue
        all_week_dates.add(row_date)

        category = str(row[1]).strip() if len(row) > 1 else ""
        content  = str(row[2]).strip() if len(row) > 2 else ""
        dept     = str(row[3]).strip() if len(row) > 3 else ""
        status   = str(row[4]).strip() if len(row) > 4 else ""
        note     = str(row[8]).strip() if len(row) > 8 else ""

        if not content:
            continue

        entry = {"content": content, "note": note, "date": date_str, "dept": dept, "status": status}

        if category in result:
            result[category].append(entry)
        elif category:
            # Unknown category - put in 其他 with category prefix preserved
            entry["content"] = f"[{category}] {content}"
            result["其他"].append(entry)

    total = sum(len(v) for v in result.values())
    print("[OK] Work log fetched: " + str(total) + " entries")
    return result, all_week_dates

# ─────────────────────────────────────────
# Load manual additions (hand-filled JSON)
# ─────────────────────────────────────────
def load_manual(week_id):
    path = CONFIG["manual_file"]
    if not os.path.exists(path):
        return {}
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        return data.get(week_id, {})
    except:
        return {}

# ─────────────────────────────────────────
# Build Markdown
# ─────────────────────────────────────────
def load_all_manual():
    """讀取 manual_additions.json 全部週次資料，用於跨週比對"""
    path = CONFIG["manual_file"]
    if not os.path.exists(path):
        return {}
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except:
        return {}

def find_earliest_raised(all_manual, content):
    """在全部週次的 help 紀錄中，找出同樣 content 最早出現的 raised 日期"""
    earliest = None
    for wk, wdata in all_manual.items():
        for h in wdata.get("help", []):
            if h.get("content", "") == content:
                r = h.get("raised", "")
                if r and (earliest is None or r < earliest):
                    earliest = r
    return earliest

def status_to_progress(status):
    """Map sheet status text to progress display matching week_24 style."""
    if status in ("達成", "完成"):
        return "100%"
    if status in ("尚未開始",):
        return "0%"
    if not status:
        return "進行中"
    return status

def truncate(text, max_len=30):
    """截斷長文字，保留重點"""
    if not text:
        return ""
    # 移除換行與多餘空白
    text = re.sub(r'\s+', ' ', text.replace('\n', '，')).strip()
    if len(text) <= max_len:
        return text
    return text[:max_len] + "…"

def clean_note(text):
    """清理備註文字：移除空白換行與常見贅詞，保留完整內容（不截斷）"""
    if not text:
        return ""
    text = re.sub(r'\s+', ' ', text.replace('\n', '，')).strip()
    filler_words = ['的話', '就是說', '就是', '然後呢', '然後', '呢', '啊', '喔', '哦', '嗯', '這樣子']
    for fw in filler_words:
        text = text.replace(fw, '')
    text = re.sub(r'，+', '，', text).strip('，、 ').strip()
    return text

def merge_category_items(items, category_name, manual_items=None):
    """
    將同類別多筆項目彙整成一行重點：
    - 若只有1筆：直接顯示
    - 若2~3筆：用「；」串接重點
    - 若4筆以上：取前3筆重點 + 「等X項」
    """
    if manual_items is None:
        manual_items = []

    all_items = []
    for item in items:
        content = item.get('content', '').strip()
        note = item.get('note', '').strip()
        status = item.get('status', '')
        progress = status_to_progress(status)
        # 組合重點：內容 + 重要備註（截斷）
        note_short = clean_note(note) if note else ""
        summary = content + (f"（{note_short}）" if note_short else "")
        all_items.append({"summary": summary, "progress": progress, "status": status})

    for item in manual_items:
        all_items.append({
            "summary": item.get('content', ''),
            "progress": item.get('progress', ''),
            "status": ""
        })

    if not all_items:
        return []

    # 決定顯示進度：取最多出現的狀態，或第一筆
    statuses = [i['progress'] for i in all_items]
    main_progress = max(set(statuses), key=statuses.count)

    if len(all_items) == 1:
        return [(category_name, all_items[0]['summary'], all_items[0]['progress'])]

    # 2~3筆：串接重點摘要
    summaries = [clean_note(i['summary']) for i in all_items]
    merged = "；".join(summaries)

    return [(category_name, merged, main_progress)]

def build_work_table(work_log, manual, kpi):
    rows = []

    # AI 工具 — 每筆獨立顯示（AI 項目各自有價值，不彙整）
    ai_items = work_log.get("AI creation", [])
    ai_manual = manual.get("ai_work", [])
    for item in ai_items:
        note_short = clean_note(item.get('note', ''))
        suffix = f"（{note_short}）" if note_short else ""
        progress = status_to_progress(item.get('status', ''))
        rows.append(f"| AI工具 | {item['content']}{suffix} | {progress} | |")
    for item in ai_manual:
        rows.append(f"| AI工具 | {item.get('content','')} | {item.get('progress','')} | {item.get('value','')} |")

    # 客服營運 — KPI 數據
    ai_n = kpi['ai_cases']
    total = kpi['total']
    rate = kpi['rate']
    cs_hrs = "???"
    try:
        cs_hrs = f"{int(ai_n)/50:.1f}"
    except:
        pass
    rows.append(f"| 客服營運 | 處理APP客服信與FB Meta訊息共{total}件 | 100% | AI自動回覆{ai_n}件，占{rate}%，預估節省客服回覆工時約{cs_hrs}小時 |")

    # 客服量 — 彙整
    cs_items = work_log.get("客服量", [])
    for cat, content, progress in merge_category_items(cs_items, "客服量"):
        rows.append(f"| {cat} | {content} | {progress} | |")

    # 設定工作 — 彙整
    biz_items = work_log.get("業務", [])
    biz_manual = manual.get("biz_work", [])
    for cat, content, progress in merge_category_items(biz_items, "業務", biz_manual):
        rows.append(f"| {cat} | {content} | {progress} | |")

    # 其他 — 彙整
    other_items = work_log.get("其他", [])
    other_manual = manual.get("other_work", [])
    for cat, content, progress in merge_category_items(other_items, "其他", other_manual):
        rows.append(f"| {cat} | {content} | {progress} | |")

    return "\n".join(rows) if rows else "| （本週無記錄） | | | |"

def build_help_table(manual, week_id=None):
    """僅使用 next_plan_input.json -> manual_additions.json 的 help 資料，不抓 Sheets。
    同樣 content 跨週出現時，提出日期沿用最早一次的 raised；預計完成日一律採用當週的 due。"""
    manual_items = manual.get("help", [])
    if not manual_items:
        return "無"
    all_manual = load_all_manual()
    header = "| 項目 | 協作部門 | 提出日期 | 預計完成日 | 進度 |\n| --- | --- | --- | --- | --- |"
    rows = []
    for item in manual_items:
        content = item.get('content', '')
        dept = item.get('dept', '') or '—'
        due = item.get('due', '待確認')
        status = item.get('status', '') or '追蹤中'
        raised = find_earliest_raised(all_manual, content) or item.get('raised', '')
        rows.append(f"| {content} | {dept} | {raised} | {due} | {status} |")
    return header + "\n" + "\n".join(rows)

def build_ai_effect(kpi, manual):
    ai_n = kpi["ai_cases"]
    cs_hrs = "???"
    try:
        cs_hrs = f"{int(ai_n)/50:.1f}"
    except:
        pass

    rows = [f"| FB Meta Business AI | 自動回覆{ai_n}件客服案件 | 約{cs_hrs}小時 |"]

    extra = manual.get("ai_effect", [])
    total_extra = 0.0
    for item in extra:
        rows.append(f"| {item.get('tool','')} | {item.get('result','')} | {item.get('hours','')} |")
        try:
            import re
            m = re.search(r"[\d.]+", str(item.get("hours", "")))
            if m:
                total_extra += float(m.group())
        except:
            pass

    try:
        total_hrs = float(cs_hrs) + total_extra + 2.0  # +2 for analysis
    except:
        total_hrs = 0

    return "\n".join(rows), f"{total_hrs:.1f}"

def build_next_plan(manual):
    items = manual.get("next_plan", [])
    if not items:
        return "| 客服營運 | 持續處理APP客服信與FB Meta訊息 | 持續執行 | 進行中 |"
    rows = []
    for item in items:
        rows.append(f"| {item.get('cat','AI工具')} | {item.get('work','')} | {item.get('date','待確認')} | {item.get('progress','進行中')} |")
    return "\n".join(rows)

def select_top3(work_log, manual, kpi):
    """
    從所有工作項目中評分，挑出最具商業價值的三大成果。
    評分規則：
      AI/自動化/系統/機制/流程 → +3（系統影響力）
      完成/建置/上線/落地/正式/達成 → +2（交付里程碑）
      每出現一個數字+單位（%/小時/件/個）→ +2（量化成效）
      狀態為達成/完成/100% → +1
    """
    candidates = []

    def add_candidates(items, default_value=""):
        for item in items:
            content = item.get("content", "").strip()
            # 備註截短取重點
            note_raw = item.get("note", "") or item.get("value", "") or default_value
            note = clean_note(note_raw)
            status = item.get("status", "") or item.get("progress", "")
            if content:
                candidates.append({"content": content, "value": note, "status": status})

    add_candidates(work_log.get("AI creation", []))
    add_candidates(manual.get("ai_work", []))
    add_candidates(work_log.get("業務", []))
    add_candidates(manual.get("biz_work", []))
    add_candidates(work_log.get("其他", []))
    add_candidates(manual.get("other_work", []))

    # 客服 KPI 作為固定候選項（有量化數據，評分必高）
    ai_n = kpi.get("ai_cases", "???")
    rate = kpi.get("rate", "???")
    if ai_n != "???" and rate != "???":
        candidates.append({
            "content": f"客服案件AI自動回覆率達{rate}%",
            "value": f"協助處理{ai_n}件案件，持續降低人工客服負擔",
            "status": "100%"
        })

    impact_kws   = ["自動化", "AI", "機制", "流程", "系統", "整合", "串接", "平台"]
    delivery_kws = ["完成", "建置", "上線", "落地", "正式", "達成", "產出", "發布"]

    def score(c):
        text = c["content"] + " " + c["value"]
        s = 0
        for kw in impact_kws:
            if kw in text: s += 3
        for kw in delivery_kws:
            if kw in text: s += 2
        nums = re.findall(r"\d+\.?\d*\s*[%小時件個]", text)
        s += 2 * len(nums)
        if c["status"] in ("達成", "完成", "100%"): s += 2
        return s

    scored = sorted(candidates, key=score, reverse=True)

    seen = set()
    top3_items = []
    for c in scored:
        key = c["content"][:20]
        if key in seen:
            continue
        seen.add(key)
        top3_items.append(c)
        if len(top3_items) == 3:
            break

    if not top3_items:
        return "1. （本週尚無足夠資料自動產出）"

    lines = []
    for i, c in enumerate(top3_items, 1):
        value_text = c["value"] if c["value"] else "持續推進中"
        lines.append(f"{i}. {c['content']}，{value_text}。")
    return "\n".join(lines)
    for i, c in enumerate(top3_items, 1):
        value_text = c["value"] if c["value"] else "持續推進中"
        lines.append(f"{i}. {c['content']}，{value_text}。")
    return "\n".join(lines)

def generate_report(week_id, mon, fri, kpi, work_log, manual, all_week_dates=None):
    week_num = get_iso_week(mon)
    next_week = week_num + 1
    mon_str = mon.strftime("%m/%d")
    fri_str = fri.strftime("%m/%d")

    work_table = build_work_table(work_log, manual, kpi)
    help_table = build_help_table(manual, week_id)
    eff_rows, total_hrs = build_ai_effect(kpi, manual)
    next_table = build_next_plan(manual)

    # Calculate period & working days from ALL dates present in Sheets this week
    # (independent of whether the 工作內容 cell was filled in)
    found_dates = all_week_dates if all_week_dates else set()
    if found_dates:
        first_day = min(found_dates)
        last_day = max(found_dates)
        work_days = len({d for d in found_dates if d.weekday() < 5})
        period_str = f"{first_day.strftime('%Y/%m/%d')} ~ {last_day.strftime('%Y/%m/%d')}（本週工作日：{work_days}日）"
    else:
        period_str = f"{mon.strftime('%Y/%m/%d')} ~ {mon.strftime('%Y/%m/%d')}（本週工作日：0日）"

    # Top 3: score all completed-work items by impact keywords/numbers, pick highest
    top3 = select_top3(work_log, manual, kpi)

    md = f"""# 【週報】{week_id}｜行銷客服營運分析助理

期間：{period_str}

## 本週完成工作

| 項目 | 完成內容 | 進度 | 成效與價值 |
| --- | --- | --- | --- |
{work_table}

---

## 下週工作計畫

| 項目 | 預計工作 | 預計完成日 | 目前進度 |
| --- | --- | --- | --- |
{next_table}

---

## 本週總結

### 客服營運數據

| 指標 | 數據 |
| --- | --- |
| 已處理案件 | {kpi['total']}件 |
| AI回覆案件 | {kpi['ai_cases']}件 |
| AI回覆率 | {kpi['rate']}% |
| 追蹤案件 | {kpi['track']}件 |
| 補點案件 | {kpi['bonus']}件 |

---

### AI導入成效

| AI工具 | 本週成果 | 預估節省工時 |
| --- | --- | --- |
{eff_rows}

**本週AI工具預估節省工時：約{total_hrs}小時**

---

### 本週三大成果

{top3}

---

## 須協調與幫助

{help_table}
"""
    return md

# ─────────────────────────────────────────
# Main
# ─────────────────────────────────────────
def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--week", help="e.g. 2026-W24", default=None)
    args = parser.parse_args()

    # Determine target week
    if args.week:
        year, wnum = parse_week_arg(args.week)
        jan4 = datetime.date(year, 1, 4)
        mon = jan4 + datetime.timedelta(weeks=wnum - 1, days=-jan4.weekday())
        mon = datetime.datetime.combine(mon, datetime.time())
    else:
        today = datetime.datetime.now()
        mon, _ = get_week_range(today)

    fri = mon + datetime.timedelta(days=4)
    week_num = get_iso_week(mon)
    week_id = f"{mon.year}-W{week_num:02d}"
    mon_str = mon.strftime("%m/%d")
    fri_str = fri.strftime("%m/%d")

    print("\n=== ECOCO Weekly Report Generator ===")
    print("Week: " + week_id + "  (" + mon_str + " ~ " + fri_str + ")")

    # Fetch data
    sheet = get_sheets_service()
    kpi = fetch_kpi(sheet, mon, fri)
    work_log, all_week_dates = fetch_work_log(sheet, mon, fri)
    manual = load_manual(week_id)

    # Generate report
    md = generate_report(week_id, mon, fri, kpi, work_log, manual, all_week_dates)

    # Save
    out_dir = Path(CONFIG["output_dir"])
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"weekly_{week_id}.md"
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(md)

    print("\n[DONE] Report saved: " + str(out_path))
    print("Next: open the file, fill in any remaining ??? fields, then save.\n")

if __name__ == "__main__":
    main()