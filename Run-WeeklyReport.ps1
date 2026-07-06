# Run-WeeklyReport.ps1
# Thu 17:00 - check if next_plan_input.json exists and update manual_additions
# Fri 17:10 - fetch Google Sheets + generate report
# Fri 17:15 - auto open report

param([switch]$Manual, [switch]$PlanOnly)

$BaseDir      = "D:\info\0507_weekly-report-skill"
$PythonScript = "$BaseDir\fetch_and_generate.py"
$UpdateScript = "$BaseDir\update_next_plan.py"
$InputFile    = "$BaseDir\next_plan_input.json"
$ReportsDir   = "$BaseDir\reports"
$LogFile      = "$BaseDir\run-log.txt"

function Write-Log {
    param([string]$Msg)
    $ts = Get-Date -Format "yyyy-MM-dd HH:mm:ss"
    "[${ts}] ${Msg}" | Tee-Object -FilePath $LogFile -Append
}

$DayOfWeek = (Get-Date).DayOfWeek

Write-Log "=== Weekly report automation started ==="

# Step 1: If next_plan_input.json exists, update manual_additions
if (Test-Path $InputFile) {
    Write-Log "next_plan_input.json found - updating manual_additions..."
    $result = & python "$UpdateScript" 2>&1
    $result | ForEach-Object { Write-Log $_ }
    if ($LASTEXITCODE -eq 0) {
        Remove-Item $InputFile -Force
        Write-Log "next_plan_input.json applied and removed"
    } else {
        Write-Log "ERROR: update_next_plan.py failed"
    }
} else {
    Write-Log "No next_plan_input.json found - skipping plan update"
}

if ($PlanOnly) {
    Write-Log "PlanOnly mode - done"
    exit 0
}

# Step 2: Fetch Google Sheets + generate report
Write-Log "Fetching Google Sheets data and generating report..."
$result = & python "$PythonScript" 2>&1
$result | ForEach-Object { Write-Log $_ }

if ($LASTEXITCODE -ne 0) {
    Write-Log "ERROR: fetch_and_generate.py failed"
    exit 1
}

Write-Log "Report generation complete"

# Step 3: Open report
$cal = [System.Globalization.CultureInfo]::InvariantCulture.Calendar
$today = Get-Date
$week = $cal.GetWeekOfYear($today,
    [System.Globalization.CalendarWeekRule]::FirstFourDayWeek,
    [System.DayOfWeek]::Monday)
$weekId = "{0}-W{1:D2}" -f $today.Year, $week
$reportFile = "$ReportsDir\weekly_${weekId}.md"

if (Test-Path $reportFile) {
    Start-Process $reportFile
    Write-Log "Opened: $reportFile"
} else {
    Write-Log "WARN: report file not found: $reportFile"
}

Write-Log "=== Done ==="

Write-Host ""
Write-Host "Weekly report generated!" -ForegroundColor Green
Write-Host "  File: $reportFile" -ForegroundColor Cyan
Write-Host "  Next: review and fill any remaining fields." -ForegroundColor Yellow
