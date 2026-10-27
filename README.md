# 📊 ECOCO 行銷客服週報自動化系統

> **宜可可循環經濟｜行銷客服營運分析助理**
> 每週自動抓取 Google Sheets 數據，整合工作紀錄，產出標準化週報 Markdown 文件。

---

## ✨ 系統功能

| 功能 | 說明 |
|---|---|
| 📥 自動抓取 KPI | 從「每週統計看板」分頁讀取已處理件數、AI回覆率、補點、追蹤 |
| 📝 自動讀取工作紀錄 | 從「每日」分頁抓取本週 AI creation、業務、客服量、其他等類別 |
| 🤖 AI 三大成果評分 | 依關鍵字與量化數據自動評分，選出本週最具商業價值的三項成果 |
| 📅 下週計畫整合 | 從 manual_additions.json 帶入下週工作計畫 |
| ⏰ 全自動排程 | 週四 17:00 寫入計畫、週五 17:10 產出週報 + 自動上傳草稿 + 自動送出審核 |
| ☁️ 自動上傳並送審 | 產出後自動上傳至 ecowork（彙報中心），建立草稿、寫入內容並自動送出審核 |
| 🔄 關機補跑機制 | 排程錯過時（電腦關機），開機後自動補執行 |

---

## 📁 檔案結構

```
D:\info\0507_weekly-report-skill\
│
├── fetch_and_generate.py      # 主腳本：抓取 Sheets + 產出週報
├── update_next_plan.py        # 讀取 next_plan_input.json 寫入 manual_additions
├── upload_report.py           # 讀取週報 MD，透過 ecowork API 建立草稿、寫入內容並送出審核
├── Run-WeeklyReport.ps1       # PowerShell 排程觸發腳本（產出 + 上傳一次跑完）
├── Setup-TaskScheduler-v3.ps1 # 排程設定腳本（首次執行一次）
├── reset_manual.py            # manual_additions.json 修復腳本
├── debug_w27.py               # Google Sheets 抓取除錯腳本
├── probe_update_endpoint.py   # （除錯用，可選）測試 ecowork 更新端點的診斷工具
├── fetch_submitted_report.py  # 從 ecowork 以報告 ID 撈回已送出的週報內容（只讀取，不改 ecowork）
│
├── manual_additions.json      # 手動補充資料（下週計畫、AI成效、須協調）
├── next_plan_input.json       # 每週四填寫後存放的下週計畫（執行後自動刪除）
├── service_account.json       # Google Cloud Service Account 金鑰（不納入版控）
├── config.local.json          # ecowork API Token 設定檔（不納入版控）
├── config.local.json.example  # 上述設定檔的範例格式
│
└── reports\                   # 週報輸出資料夾
    └── weekly_2026-WXX.md     # 每週自動產出
```

---

## ⚙️ 環境需求

- Python 3.x
- 套件：google-auth google-auth-httplib2 google-api-python-client

```powershell
pip install google-auth google-auth-httplib2 google-api-python-client
```

- Windows 工作排程器（內建）
- Google Cloud Service Account（需有 Sheets 讀取權限）
- ecowork 個人 API Token（PAT，`ecw_` 開頭；需 `reports:read` 與 `reports:write` 兩個 scope）

---

## 🚀 首次設定

**1. 安裝 Python 套件**
```powershell
pip install google-auth google-auth-httplib2 google-api-python-client
```

**2. 放置 Service Account 金鑰**
將 service_account.json 放到 D:\info\0507_weekly-report-skill\

**3. 設定 ecowork API Token**
於 ecowork 網站申請個人 API Token（PAT），需勾選 `reports:read` 與 `reports:write` 兩個 scope，取得後執行：
```powershell
$json = @{ api_token = "ecw_xxxxxxxxxxxxxxxx"; session_cookie = "" } | ConvertTo-Json
[System.IO.File]::WriteAllText("D:\info\0507_weekly-report-skill\config.local.json", $json, (New-Object System.Text.UTF8Encoding($false)))
```
> ⚠️ 貼上 Token 時不要包含任何角括號 `< >`，只貼純字串本身。

**4. 設定 Windows 排程（以系統管理員執行）**
```powershell
powershell -ExecutionPolicy Bypass -File "D:\info\0507_weekly-report-skill\Setup-TaskScheduler-v3.ps1"
```

確認排程建立成功：
```powershell
Get-ScheduledTask | Where-Object {$_.TaskName -like "ECOCO*"}
```
應顯示：ECOCO_PlanUpdate_Thu 與 ECOCO_Report_Fri 均為 Ready

**5. 啟用關機補跑機制（以系統管理員執行）**
```powershell
$s = New-ScheduledTaskSettingsSet -StartWhenAvailable -ExecutionTimeLimit (New-TimeSpan -Minutes 10)
Set-ScheduledTask -TaskName "ECOCO_PlanUpdate_Thu" -Settings $s
Set-ScheduledTask -TaskName "ECOCO_Report_Fri" -Settings $s
```

確認補跑設定成功：
```powershell
Get-ScheduledTask -TaskName "ECOCO_PlanUpdate_Thu" | Select-Object -ExpandProperty Settings | Select-Object StartWhenAvailable
Get-ScheduledTask -TaskName "ECOCO_Report_Fri" | Select-Object -ExpandProperty Settings | Select-Object StartWhenAvailable
```
兩個都顯示 True 即完成。

---

## 📋 每週操作流程

### 週四下班前（約 5 分鐘）

1. 開啟 Claude 對話，使用「下週工作計畫填寫」介面填入計畫內容
2. 點「產出下週計畫檔案」→ 切換到「next_plan_input.json 內容」頁籤
3. 複製全文，開啟記事本貼上
4. 另存為 D:\info\0507_weekly-report-skill\next_plan_input.json
   - 存檔類型選「所有檔案」
   - 確認副檔名為 .json（不是 .json.txt）

### 全自動執行時間表

| 時間 | 動作 | 電腦關機時 |
|---|---|---|
| 週四 17:00 | 排程自動寫入下週計畫至 manual_additions.json | 開機後自動補執行 |
| 週五 17:10 | 排程自動抓取 Sheets 數據 → 產出週報 → 上傳草稿 → 自動送出審核 | 開機後自動補執行 |

> `Run-WeeklyReport.ps1` 已整合「產出＋上傳＋送審」於同一次執行，執行完成後請至以下網址進行人工複核：
> `https://space.ecocogroup.com/#reports`

### 手動執行（補跑用）

```powershell
# 只寫入下週計畫（週四補跑）
powershell -ExecutionPolicy Bypass -File "D:\info\0507_weekly-report-skill\Run-WeeklyReport.ps1" -PlanOnly

# 完整執行週報產出（週五補跑）
powershell -ExecutionPolicy Bypass -File "D:\info\0507_weekly-report-skill\Run-WeeklyReport.ps1"

# 指定週別補跑（例如週一才開機、要補上週 W43；不指定時一律用「執行當天」所在的週）
powershell -ExecutionPolicy Bypass -File "D:\info\0507_weekly-report-skill\Run-WeeklyReport.ps1" -Week 2026-W43

# 週報 md 已產出，只補上傳
powershell -ExecutionPolicy Bypass -File "D:\info\0507_weekly-report-skill\Run-WeeklyReport.ps1" -UploadOnly -Week 2026-W43
```

> 不帶 `-Week` 時，週別由執行當天的日期決定，但有一個補跑保護：**週一、週二**不帶 `-Week` 執行（排程補跑或手動），會自動視為補跑「上一週」（因為新的一週還沒有資料）。補跑日若已是週三以後，請一律加 `-Week` 指定週別。若真的要在週一或週二跑「當週」，也要明確加 `-Week`。`-PlanOnly` 不受影響。

---

## 📊 資料來源

| 分頁 | 用途 | 欄位 |
|---|---|---|
| 每週統計看板 | KPI 數據 | 週別區間、總進件、AI處理件數、AI佔比、補點、追蹤 |
| 每日 | 工作紀錄 | 日期、類別、工作內容、參與部門、狀態、備註 |

Sheets ID：1SelwQ6Kj79eGx8Z1AWi6qV94olls8dcxRcVP_3QwMRw

**工作紀錄類別對應**

| Sheets 類別 | 週報顯示 |
|---|---|
| AI creation | AI工具（每筆獨立顯示） |
| 業務 | 設定工作（同類彙整） |
| 客服量 | 客服量（同類彙整） |
| 需協調與幫助 | 須協調與幫助 |
| 其他 | 其他（同類彙整） |

---

## 📝 manual_additions.json 說明

每週需填寫的手動補充欄位，建議透過 Claude 介面填寫後由腳本自動寫入，**請勿直接以記事本手動編輯**，避免 JSON 格式損壞。

```json
{
  "2026-WXX": {
    "ai_work": [],
    "biz_work": [],
    "other_work": [],
    "ai_effect": [],
    "next_plan": [
      {
        "cat": "AI工具",
        "work": "工作描述",
        "date": "2026/06/30",
        "progress": "70%"
      }
    ],
    "help": []
  }
}
```

若 JSON 格式損壞，執行修復腳本：
```powershell
python "D:\info\0507_weekly-report-skill\reset_manual.py"
```

---

## 🔐 config.local.json 說明

存放 ecowork API Token，**不納入版控**（`.gitignore` 已排除）。格式如下：

```json
{
  "api_token": "ecw_xxxxxxxxxxxxxxxx",
  "session_cookie": ""
}
```

- `api_token`：ecowork 個人 API Token（PAT），需在 ecowork 網站申請，並勾選 `reports:read`、`reports:write` 兩個 scope
- 與舊系統的 7 天效期 JWT 不同，PAT 為長效憑證，正常情況下設定一次即可持續使用，除非在 ecowork 後台手動撤銷
- `session_cookie`：目前非必要，保留欄位以防未來需要繞過額外防護時使用

---

## 🌟 「本週最有價值的事」自動填寫說明（v3.1）

ecowork 週報要求填寫「本週最有價值的事」（1～3 件，需有數字）。`upload_report.py` 會自動從週報的「### 本週三大成果」擷取：

| ecowork 欄位 | 自動帶入內容 |
|---|---|
| 事項 | 成果句子第一個標點前的文字（最多 40 字） |
| 造成的差別 | 該項成果完整句子 |
| 指標類別 | 預設「其他」（`CONFIG["value_category"]`） |
| 數值 / 單位 | 句中第一個「數字＋單位」，例如 `58.3` `%`、`98` `件` |
| 計算方式 | 固定文字「依 Google Sheets 每週統計看板與工作紀錄彙整」（`CONFIG["value_method_text"]`） |
| 數據來源 | 預設「系統數據」（`CONFIG["value_source"]`） |
| 佐證 | 固定文字「以 Meta AI 回覆紀錄與 Claude AI 分析數值為主，經 Google Sheets 每週統計看板核對」（`CONFIG["value_evidence_text"]`，三項共用，要改只改這一處） |

**擷取規則**
- 支援單位：% 件 筆 則 次 項 人 封 通 張 個 位 天 小時 分鐘 元 點 倍 份 支 套 場 間
- 會先排除時間（如 15:00-16:14）與日期（如 2026/10/16），不會誤當成數值
- 數值必須大於 0（ecowork 規定）：`0`、`0.0%`、`0件` 會略過，改找句中下一個大於 0 的數字（例如週一資料還很少、AI 回覆率為 0.0% 時）
- 沒有數字的成果會略過；三項都沒有數字時，自動勾選「本週無可量化成果」
- 執行時終端機會列出擷取到的項目，並存一份 `weekly_2026-WXX_valueItems.json` 到 `D:\AI報告雲端備份` 供事後核對

**測試用開關（該期已送審、無法覆蓋時使用）**

| 指令 | 作用 |
|---|---|
| `python upload_report.py 2026-W42 --dry-run` | 只擷取並印出將送出的 `valueItems`，不呼叫 ecowork API、不備份、不需要 Token |
| `python upload_report.py 2026-W43 --file reports\weekly_2026-W42.md --draft-only` | 用指定的 md 檔寫入「當期」草稿，且不自動送審；不備份，不會留下測試檔。正式排程執行時會覆蓋這份草稿 |

> ⚠️ 自動擷取的數字可能與實際意義不符（例如句中第一個數字不是主要成果）。建議在三大成果中把最重要、可量化的成果寫在前面；若自動送審後發現有誤，可於 ecowork 退回修改。
> 數據來源代碼（已實測確認）：`self`＝自行統計、`system`＝系統數據、`feedback`＝他人回饋。若 PATCH 回 400 且與 valueItems 有關，請檢查 `CONFIG` 的 `value_category` / `value_source`，或確認 ecowork 是否又調整了欄位。

---

## 🔧 常見問題

**Q：排程沒有自動執行？**
A：確認電腦在週四 17:00 與週五 17:10 有開機且登入。若有啟用關機補跑機制，開機後會自動補執行。

**Q：電腦關機錯過排程，如何補執行？**
A：開機後若已設定 StartWhenAvailable，會自動補跑。或手動執行：
```powershell
powershell -ExecutionPolicy Bypass -File "D:\info\0507_weekly-report-skill\Run-WeeklyReport.ps1"
```

**Q：工作紀錄沒有抓到？**
A：確認「每日」分頁本週資料已填寫，日期格式為 YYYY/M/D。抓取範圍為 A1:I2000，超過 2000 行需調整 fetch_and_generate.py 第 192 行的範圍設定。

**Q：manual_additions.json 格式損壞？**
```powershell
python "D:\info\0507_weekly-report-skill\reset_manual.py"
```

**Q：執行 upload_report.py 出現 `NameError: name 'success' is not defined`？**
A：v2.4 已修正此問題（`main()` 原本漏了呼叫 `upload_report()` 並賦值給 `success`）。若仍發生，請確認 `upload_report.py` 檔案已更新至最新版本。

**Q：KPI 顯示 ???**
A：確認「每週統計看板」分頁本週那行已填寫完整數據。

**Q：next_plan_input.json 副檔名變成 .json.json？**
A：存檔時記事本會自動加 .txt，需選「存檔類型：所有檔案」，且檔名只打 next_plan_input.json，不要多打副檔名。

**Q：執行 upload_report.py 出現 `HTTP 401：Token 無效或已過期`？**
A：最常見原因是複製 PowerShell 指令時，把範例裡的角括號 `< >` 一起貼進去了。用 `Get-Content config.local.json` 確認 `api_token` 欄位是不是被 `\u003c` `\u003e` 包住，若是，重新貼一次乾淨的 Token（不含角括號）即可。另一種可能是 Token 已在 ecowork 後台被撤銷，需重新申請。

**Q：已送審的週報，本機檔或雲端備份被重新產出覆蓋了，怎麼找回送審當時的版本？**
A：ecowork 上的內容不會被改，可以用報告 ID 撈回（ID 在上傳遇到 409 時會印出，例如 `"reportId":1394`）：
```powershell
# 只存一份到 reports\_from_ecowork\，不覆蓋任何現有檔案
python fetch_submitted_report.py 1394

# 還原成 reports\weekly_<期別>.md 並同步覆蓋雲端備份（被覆蓋的本機舊檔會先另存）
python fetch_submitted_report.py 1394 --restore
```
此工具只做讀取（GET），需要 Token 有 `reports:read` 權限。

**Q：內容有寫進去，但最後「送出審核」失敗？**
A：草稿已成功建立與寫入，不影響資料保存，只是還停在草稿狀態。最常見原因是 ecowork 新增了必填欄位但程式尚未對應（v3.1 之前即因「本週最有價值的事」未填而卡在草稿）。請至 https://space.ecocogroup.com/#reports 檢查是否有必填欄位未帶到，或手動點擊送出。若持續失敗，把終端機印出的錯誤訊息（HTTP 狀態碼與內容）記下來供除錯。

---

## 🏷️ 版本紀錄

| 版本 | 日期 | 更新內容 |
|---|---|---|
| v1.0 | 2026/05 | 初版建立，基本週報產出（英文模板） |
| v2.0 | 2026/06 | 串接 Google Sheets API，自動抓取 KPI 與工作紀錄，全面改為繁體中文輸出 |
| v2.1 | 2026/06 | 新增下週計畫 Claude 填寫介面，next_plan_input.json 自動寫入機制，新增 update_next_plan.py |
| v2.2 | 2026/07 | 工作紀錄同類彙整顯示、備註截斷優化、三大成果評分機制強化、工作紀錄抓取範圍擴大至第 1000 行 |
| v2.3 | 2026/07 | 新增排程關機補跑機制（StartWhenAvailable），電腦開機後自動補執行錯過的排程 |
| v2.4 | 2026/07 | 新增 upload_report.py 自動上傳草稿功能，並整合進 Run-WeeklyReport.ps1 主流程；修正 upload_report.py 中 main() 缺少呼叫 upload_report() 導致 NameError 的問題；確認排程任務對照：ECOCO_PlanUpdate_Thu（週四 17:00）、ECOCO_Report_Fri（週五 17:10，產出+上傳合併執行） |
| v2.5 | 2026/08 | 修正 Service Account 憑證失效問題；update_next_plan.py 加強 JSON 解析錯誤訊息，直接顯示錯誤行號與附近內容，方便快速定位問題 |
| v2.6 | 2026/08 | 修正業務類別標籤誤標為「設定工作」問題；彙整項目移除筆數截斷限制，改為完整列出不再顯示「等X項」；「須協調與幫助」改為僅讀取 next_plan_input.json 資料（不再抓 Sheets），同項目跨週比對取最早提出日期；週報「期間」與「工作日」改為依 Sheets 實際資料日期計算，不受工作內容欄位是否填寫影響 |
| v3.0 | 2026/09 | 週報上傳目標由 report-a.ecocogroup.com 遷移至 ecowork（space.ecocogroup.com）；`upload_report.py` 全面改寫為三段式流程：`POST /api/reports/drafts` 建立草稿 → `PATCH /api/reports/:id` 寫入內容 → `POST /api/reports/:id/submit` 自動送出審核；認證方式由 Cloudflare bypass headers 改為 ecowork 個人 API Token（PAT），並移除 authorId/authorName/department 等欄位（改由 Token 身分自動判斷）；新增 config.local.json 存放 Token（不納入版控）；新增 Token 到期提醒機制與 `auto_submit` 開關 |
| v3.1 | 2026/10 | 因應 ecowork 週報新增必填區塊「本週最有價值的事」（`valueItems` / `valueSkipped`），`upload_report.py` 的 PATCH 內容新增這兩個欄位：自動從週報「本週三大成果」擷取可量化數字（百分比、件數、次數等；自動排除時間與日期），每項成果組成一筆（最多 3 筆），指標類別預設「其他」、數據來源預設「系統數據」；三項成果都擷取不到數字時，自動勾選「本週無可量化成果」，避免送審被必填檢查擋下。擷取結果同步存成 `weekly_2026-WXX_valueItems.json` 至雲端備份資料夾供核對；新增測試開關 `--dry-run`、`--draft-only`、`--file`，可在該期已送審、無法覆蓋時安全測試。 |
| v3.2 | 2026/10 | `Run-WeeklyReport.ps1` 新增 `-Week` 參數（補跑指定週別）與補跑保護：週一、週二不帶 `-Week` 自動視為補跑上一週，訊息改為 ecowork，上傳失敗時不再顯示「uploaded」；`upload_report.py` 修正「本週最有價值的事」數值必須大於 0（0 值略過，全無則勾選「本週無可量化成果」）；新增 `fetch_submitted_report.py`，可用報告 ID 從 ecowork 撈回已送出的週報內容（只讀取） |
| v3.3 | 2026/10 | 因 ecowork 把「佐證」改為必填（W43 於 10/23 因「第 1 筆缺少：佐證」停在草稿），「本週最有價值的事」新增「佐證」欄位（`evidence`），位於數據來源之後；另修正「送出審核失敗」時仍顯示成功的問題：現在會以非 0 結束，排程腳本顯示黃色警告。佐證內容取自 `CONFIG["value_evidence_text"]`（預設「以 Meta AI 回覆紀錄與 Claude AI 分析數值為主，經 Google Sheets 每週統計看板核對」） |

---

*ECOCO 宜可可循環經濟｜行銷客服營運分析助理*
*Service Account: fen-52@stoked-coder-443500-f3.iam.gserviceaccount.com*
