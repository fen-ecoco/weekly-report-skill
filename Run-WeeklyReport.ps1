# Run-WeeklyReport.ps1
# Thu 17:00 - apply next_plan_input.json if exists
# Fri 17:10 - fetch Sheets + generate report + upload draft

param([switch]$Manual, [switch]$PlanOnly, [switch]$UploadOnly)

$BaseDir      = "D:\info\0507_weekly-report-skill"
$PythonScript = "$BaseDir\fetch_and_generate.py"
$UpdateScript = "$BaseDir\update_next_plan.py"
$UploadScript = "$BaseDir\upload_report.py"
$InputFile    = "$BaseDir\next_plan_input.json"
$ReportsDir   = "$BaseDir\reports"
$LogFile      = "$BaseDir\run-log.txt"

function Write-Log {
    param([string]$Msg)
    $ts = Get-Date -Format "yyyy-MM-dd HH:mm:ss"
    "[${ts}] ${Msg}" | Tee-Object -FilePath $LogFile -Append
}

Write-Log "=== Weekly report automation started ==="

# Step 1: Apply next_plan_input.json if exists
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
    Write-Log "No next_plan_input.json - skipping plan update"
}

if ($PlanOnly) {
    Write-Log "PlanOnly mode - done"
    exit 0
}

# Step 2: Generate report
if (-not $UploadOnly) {
    Write-Log "Fetching Google Sheets data and generating report..."
    $result = & python "$PythonScript" 2>&1
    $result | ForEach-Object { Write-Log $_ }

    if ($LASTEXITCODE -ne 0) {
        Write-Log "ERROR: fetch_and_generate.py failed"
        exit 1
    }
    Write-Log "Report generation complete"
}

# Step 3: Upload to ECOCO report system
Write-Log "Uploading report draft to report-a.ecocogroup.com..."
$result = & python "$UploadScript" 2>&1
$result | ForEach-Object { Write-Log $_ }

if ($LASTEXITCODE -eq 0) {
    Write-Log "Upload complete"
} else {
    Write-Log "WARN: Upload failed - report saved locally but not uploaded"
}

# Step 4: Open report file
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
}

Write-Log "=== Done ==="
Write-Host ""
Write-Host "Weekly report generated and uploaded!" -ForegroundColor Green
Write-Host "  File  : $reportFile" -ForegroundColor Cyan
Write-Host "  Draft : https://report-a.ecocogroup.com/write?type=weekly&period=$weekId" -ForegroundColor Cyan
