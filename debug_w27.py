# -*- coding: utf-8 -*-
# debug_w27.py - 檢查每日工作紀錄與KPI抓取狀況
import datetime
import re
from google.oauth2 import service_account
from googleapiclient.discovery import build

BASE = r"D:\info\0507_weekly-report-skill"
SHEET_ID = "1SelwQ6Kj79eGx8Z1AWi6qV94olls8dcxRcVP_3QwMRw"

creds = service_account.Credentials.from_service_account_file(
    BASE + r"\service_account.json",
    scopes=["https://www.googleapis.com/auth/spreadsheets.readonly"]
)
svc = build("sheets", "v4", credentials=creds).spreadsheets()

# 本週日期範圍
today = datetime.date.today()
dow = today.weekday()
mon = today - datetime.timedelta(days=dow)
fri = mon + datetime.timedelta(days=4)
iso_week = today.isocalendar()[1]

out_lines = []
out_lines.append("=== 本週資訊 ===")
out_lines.append("今天: " + str(today))
out_lines.append("本週一: " + str(mon))
out_lines.append("本週五: " + str(fri))
out_lines.append("週次: W" + str(iso_week))
out_lines.append("")

# 每日分頁 - 抓前20筆看日期格式
out_lines.append("=== 每日分頁 前20筆 (A~E欄) ===")
result = svc.values().get(
    spreadsheetId=SHEET_ID,
    range="'每日'!A1:E20"
).execute()
rows = result.get("values", [])
for i, row in enumerate(rows):
    out_lines.append(str(i) + ": " + str(row))

out_lines.append("")

# 每日分頁 - 找本週日期範圍的資料
out_lines.append("=== 每日分頁 本週資料 (A~I欄 全部) ===")
result2 = svc.values().get(
    spreadsheetId=SHEET_ID,
    range="'每日'!A1:I500"
).execute()
all_rows = result2.get("values", [])
found = 0
for i, row in enumerate(all_rows[1:], 1):
    if len(row) < 2:
        continue
    date_str = str(row[0]).strip()
    row_date = None
    try:
        parts = re.split(r"[/-]", date_str)
        if len(parts) == 3:
            y, m, d = int(parts[0]), int(parts[1]), int(parts[2])
            row_date = datetime.date(y, m, d)
    except:
        continue
    if row_date and mon <= row_date <= fri:
        out_lines.append("ROW " + str(i) + ": " + str(row))
        found += 1

if found == 0:
    out_lines.append("(本週無資料 - 可能日期格式不符或尚未填寫)")

out_lines.append("")

# KPI分頁 - 找W27那行
out_lines.append("=== KPI分頁 找第" + str(iso_week) + "週資料 ===")
result3 = svc.values().get(
    spreadsheetId=SHEET_ID,
    range="'每週統計看板'!A1:Z50"
).execute()
kpi_rows = result3.get("values", [])
for i, row in enumerate(kpi_rows):
    row_text = " ".join(str(c) for c in row)
    m_week = re.search(r"第\s*(\d+)\s*週", row_text)
    if m_week:
        wnum = int(m_week.group(1))
        marker = " <<< 本週" if wnum == iso_week else ""
        out_lines.append("ROW " + str(i) + " W" + str(wnum) + marker + ": " + str(row))

out_path = BASE + r"\w27_debug.txt"
with open(out_path, "w", encoding="utf-8") as f:
    f.write("\n".join(out_lines))

print("完成，請開啟: " + out_path)
