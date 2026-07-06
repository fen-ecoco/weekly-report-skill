# Setup-TaskScheduler-v3.ps1
# Run as Administrator once
# Creates two scheduled tasks:
#   1. Thu 17:00 - apply next_plan_input.json if exists (plan update)
#   2. Fri 17:10 - fetch Sheets + generate report + open

$ScriptPath = "D:\info\0507_weekly-report-skill\Run-WeeklyReport.ps1"

if (-not (Test-Path $ScriptPath)) {
    Write-Host "ERROR: Not found: $ScriptPath" -ForegroundColor Red
    exit 1
}

# Remove old tasks
foreach ($name in @("ECOCO_WeeklyReport_v2", "ECOCO_PlanUpdate_Thu", "ECOCO_Report_Fri")) {
    if (Get-ScheduledTask -TaskName $name -ErrorAction SilentlyContinue) {
        Unregister-ScheduledTask -TaskName $name -Confirm:$false
        Write-Host "Removed old task: $name" -ForegroundColor Yellow
    }
}

# Task 1: Thursday 17:00 - apply plan update
$TriggerThu  = New-ScheduledTaskTrigger -Weekly -DaysOfWeek Thursday -At "17:00"
$ActionThu   = New-ScheduledTaskAction -Execute "powershell.exe" `
    -Argument "-ExecutionPolicy Bypass -File `"$ScriptPath`" -PlanOnly"
$SettingsThu = New-ScheduledTaskSettingsSet -ExecutionTimeLimit (New-TimeSpan -Minutes 5) -StartWhenAvailable

Register-ScheduledTask -TaskName "ECOCO_PlanUpdate_Thu" `
    -Description "ECOCO Thu 17:00 - apply next plan JSON" `
    -Trigger $TriggerThu -Action $ActionThu -Settings $SettingsThu `
    -RunLevel Highest -Force | Out-Null

# Task 2: Friday 17:10 - generate report
$TriggerFri  = New-ScheduledTaskTrigger -Weekly -DaysOfWeek Friday -At "17:10"
$ActionFri   = New-ScheduledTaskAction -Execute "powershell.exe" `
    -Argument "-ExecutionPolicy Bypass -File `"$ScriptPath`""
$SettingsFri = New-ScheduledTaskSettingsSet -ExecutionTimeLimit (New-TimeSpan -Minutes 10) -StartWhenAvailable

Register-ScheduledTask -TaskName "ECOCO_Report_Fri" `
    -Description "ECOCO Fri 17:10 - generate weekly report" `
    -Trigger $TriggerFri -Action $ActionFri -Settings $SettingsFri `
    -RunLevel Highest -Force | Out-Null

Write-Host ""
Write-Host "Scheduled tasks registered!" -ForegroundColor Green
Write-Host "  Thu 17:00 : ECOCO_PlanUpdate_Thu (apply next plan JSON)" -ForegroundColor Cyan
Write-Host "  Fri 17:10 : ECOCO_Report_Fri (fetch Sheets + generate report)" -ForegroundColor Cyan
