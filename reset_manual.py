import json

data = {
  "2026-W24": {
    "ai_work": [
      {"content": "Operations-Weekly-Report完成Markdown轉PPT自動化腳本建置", "progress": "100%", "value": "建立營運例會簡報自動化流程，預估每週減少簡報整理與製作時間2~3小時"},
      {"content": "ECOCO客訴分析平台第二版完成Skill、HTML、README整合，產出桌機離線安裝包", "progress": "100%", "value": "完成系統部署標準化，降低後續安裝與測試門檻"},
      {"content": "週報自動化功能完成工作紀錄讀取與腳本產出", "progress": "100%", "value": "建立週報標準化流程，預估每週減少1小時以上人工整理時間"}
    ],
    "biz_work": [],
    "other_work": [],
    "ai_effect": [
      {"tool": "Operations-Weekly-Report", "result": "自動產出營運例會PPT", "hours": "約2~3小時"},
      {"tool": "週報自動化", "result": "工作紀錄轉週報MD", "hours": "約1小時"}
    ],
    "next_plan": [
      {"cat": "AI工具", "work": "Operations-Weekly-Report首次正式測試成果驗證", "date": "2026/06/15", "progress": "90%"},
      {"cat": "AI工具", "work": "客訴分析平台執行GitHub部署與測試（待Token補足）", "date": "2026/07/02", "progress": "80%"},
      {"cat": "設定工作", "work": "FB Meta Business AI持續優化回覆內容", "date": "持續執行", "progress": "進行中"},
      {"cat": "客服營運", "work": "持續處理APP客服信與FB Meta訊息", "date": "持續執行", "progress": "進行中"}
    ],
    "help": [
      {"content": "第三間簡訊系統評估與導入", "dept": "資訊部", "raised": "2026/06/12", "due": "待確認", "status": "評估中"}
    ]
  },
  "2026-W25": {
    "ai_work": [],
    "biz_work": [],
    "other_work": [],
    "ai_effect": [
      {"tool": "Operations-Weekly-Report", "result": "自動產出營運例會PPT", "hours": "約2~3小時"},
      {"tool": "週報自動化", "result": "Google Sheet工作紀錄轉週報MD", "hours": "約1小時"},
      {"tool": "AI回覆模板優化", "result": "建立特殊情境客服公版內容", "hours": "約0.5~1小時"}
    ],
    "next_plan": [
      {"cat": "AI工具", "work": "週報自動化功能完成改版後測試與驗證", "date": "2026/06", "progress": "70%"},
      {"cat": "AI工具", "work": "CRM + ECOCO Chatbot + AI補點功能規劃第二版", "date": "2026/07", "progress": "25%"},
      {"cat": "AI工具", "work": "客訴分析平台執行GitHub部署與功能測試（待Token補足）", "date": "2026/07", "progress": "80%"},
      {"cat": "設定工作", "work": "FB Meta Business AI持續優化特殊情境回覆模板", "date": "持續執行", "progress": "進行中"},
      {"cat": "人才培育", "work": "追蹤實習生政偉LINE AI智慧客服開發進度", "date": "2026/06/22", "progress": "進行中"},
      {"cat": "學習成長", "work": "參與凡立橙AI課程", "date": "2026/06/22", "progress": "已排程"}
    ],
    "help": [
      {"content": "第三間簡訊系統評估與導入", "dept": "資訊部", "raised": "2026/06/12", "due": "待確認", "status": "評估中"},
      {"content": "LINE AI智慧客服專案進度追蹤", "dept": "實習生政偉", "raised": "2026/06/16", "due": "待確認", "status": "開發中"}
    ]
  },
  "2026-W26": {
    "ai_work": [],
    "biz_work": [],
    "other_work": [],
    "ai_effect": [],
    "next_plan": [
      {"cat": "AI工具", "work": "週報自動化完成最終測試與驗證", "date": "2026/06/26", "progress": "70%"},
      {"cat": "AI工具", "work": "CRM + ECOCO Chatbot + AI補點功能規劃第二版", "date": "2026/07", "progress": "25%"},
      {"cat": "設定工作", "work": "FB Meta Business AI持續優化特殊情境回覆模板", "date": "持續執行", "progress": "進行中"},
      {"cat": "客服營運", "work": "持續處理APP客服信與FB Meta訊息", "date": "持續執行", "progress": "進行中"}
    ],
    "help": []
  }
}

with open(r'D:\info\0507_weekly-report-skill\manual_additions.json', 'w', encoding='utf-8') as f:
    json.dump(data, f, ensure_ascii=False, indent=2)

print('manual_additions.json reset OK')