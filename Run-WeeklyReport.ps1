# Run-WeeklyReport.ps1
# Thu 17:00 - apply next_plan_input.json if exists
# Fri 17:10 - fetch Sheets + generate report + upload to ecowork (draft -> submit)
#
# Usage:
#   Run-WeeklyReport.ps1                      # normal run (current ISO week)
#   Run-WeeklyReport.ps1 -PlanOnly            # only apply next_plan_input.json
#   Run-WeeklyReport.ps1 -UploadOnly          # skip generation, upload existing md
#   Run-WeeklyReport.ps1 -Week 2026-W43       # run for a specific ISO week (catch-up)

param([switch]$Manual, [switch]$PlanOnly, [switch]$UploadOnly, [string]$Week = "")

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

function Get-IsoWeekId {
    # ISO week id like 2026-W43 (uses the Thursday of that week, so the year is also correct near Jan 1)
    param([datetime]$d)
    $dow = [int]$d.DayOfWeek
    if ($dow -eq 0) { $dow = 7 }
    $thu = $d.Date.AddDays(4 - $dow)
    $cal = [System.Globalization.CultureInfo]::InvariantCulture.Calendar
    $wk = $cal.GetWeekOfYear($thu,
        [System.Globalization.CalendarWeekRule]::FirstFourDayWeek,
        [System.DayOfWeek]::Monday)
    return ("{0}-W{1:D2}" -f $thu.Year, $wk)
}

Write-Log "=== Weekly report automation started ==="

if ($Week -and ($Week -notmatch '^\d{4}-W\d{2}$')) {
    Write-Log "ERROR: -Week format must look like 2026-W43 (got: $Week)"
    exit 1
}

# Catch-up guard: a Monday/Tuesday run without -Week is a catch-up of the PREVIOUS week
# (the new week has no data yet). To really run the current week on Mon/Tue, pass -Week explicitly.
if ((-not $Week) -and (-not $PlanOnly)) {
    $nowDt = Get-Date
    if ($nowDt.DayOfWeek -eq [System.DayOfWeek]::Monday -or $nowDt.DayOfWeek -eq [System.DayOfWeek]::Tuesday) {
        $Week = Get-IsoWeekId $nowDt.AddDays(-7)
        Write-Log "Mon/Tue run without -Week: treated as catch-up for previous week $Week"
    }
}
if ($Week) {
    Write-Log "Target week: $Week"
}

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
    if ($Week) {
        $result = & python "$PythonScript" --week $Week 2>&1
    } else {
        $result = & python "$PythonScript" 2>&1
    }
    $result | ForEach-Object { Write-Log $_ }

    if ($LASTEXITCODE -ne 0) {
        Write-Log "ERROR: fetch_and_generate.py failed"
        exit 1
    }
    Write-Log "Report generation complete"
}

# Step 3: Upload to ecowork (create draft -> write content -> submit)
Write-Log "Uploading report to ecowork (space.ecocogroup.com)..."
if ($Week) {
    $result = & python "$UploadScript" $Week 2>&1
} else {
    $result = & python "$UploadScript" 2>&1
}
$result | ForEach-Object { Write-Log $_ }

$uploadOk = ($LASTEXITCODE -eq 0)
if ($uploadOk) {
    Write-Log "Upload complete"
} else {
    Write-Log "WARN: Upload failed - report saved locally but not uploaded"
}

# Step 4: Open report file
if ($Week) {
    $weekId = $Week
} else {
    $weekId = Get-IsoWeekId (Get-Date)
}
$reportFile = "$ReportsDir\weekly_${weekId}.md"

if (Test-Path $reportFile) {
    Start-Process $reportFile
    Write-Log "Opened: $reportFile"
}

Write-Log "=== Done ==="
Write-Host ""
if ($uploadOk) {
    Write-Host "Weekly report generated and uploaded! ($weekId)" -ForegroundColor Green
} else {
    Write-Host "Weekly report generated, but UPLOAD FAILED ($weekId) - check run-log.txt" -ForegroundColor Yellow
}
Write-Host "  File   : $reportFile" -ForegroundColor Cyan
Write-Host "  ecowork: https://space.ecocogroup.com/#reports" -ForegroundColor Cyan
