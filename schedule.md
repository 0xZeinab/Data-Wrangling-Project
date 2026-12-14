# Production Pipeline Scheduling & Automation Guide

**Project 13: Arab World Cities Dataset**  
**Role:** Member 6 (Validation & Publishing)  
**Target Script:** [`pipeline.py`](file:///c:/Users/ASUS/Desktop/DW-project/pipeline.py)

---

## 1. Executive Summary & Automation Philosophy

The **Arab World Cities Data Pipeline** is designed to operate both as an on-demand batch data processing system and as an unattended, scheduled production pipeline. It ingests, cleans, merges, transforms, visualizes, and asserts the quality of geographic, demographic, and meteorological data across 22 Arab League nations.

To ensure continuous data freshness, reproducible quality guarantees, and operational resiliency, this document defines:
1. Recommended execution cadences per data source.
2. Operating system scheduling configuration (Linux `cron` and Windows Task Scheduler).
3. Logging, log rotation, and retention policies.
4. Error alerting and incident dispatch protocols.
5. Automated data drift and quality monitoring guards.

---

## 2. Recommended Scheduling Cadence

The pipeline combines static, semi-dynamic, and dynamic data sources:

| Data Layer | Source | Update Frequency | Recommended Schedule | Rationale |
| :--- | :--- | :--- | :--- | :--- |
| **Meteorological (Daily Weather)** | Open-Meteo Historical / Archive API | Daily / Weekly | **Daily at 03:00 UTC** (`0 3 * * *`) | Open-Meteo updates daily ERA5/CERRA reanalysis fields overnight. Scheduling at 03:00 UTC guarantees complete previous-day coverage. |
| **Data Quality & Validation Audit** | `src/validate.py` assertion suite | Daily / Weekly | **Daily at 03:30 UTC** (`30 3 * * *`) | Follows weather ingestion to continuously verify data integrity, boundary constraints, and referential completeness. |
| **Monthly Climate Aggregation** | `src/transform.py` & `src/figures.py` | Monthly | **1st of every month at 04:00 UTC** (`0 4 1 * *`) | Computes official monthly means, totals, and climate anomaly charts once the calendar month closes. |
| **Demographic (City Population)** | Wikipedia English snapshot | Quarterly / Bi-annually | **1st of Jan, Apr, Jul, Oct at 02:00 UTC** (`0 2 1 1,4,7,10 *`) | City municipal census figures change infrequently. Quarterly checks capture administrative boundary shifts. |
| **Geographic Master Gazette** | GeoNames `cities15000` | Annually / Semi-annually | **Jan 1st at 01:00 UTC** (`0 1 1 1 *`) | GeoNames releases daily dump files, but gazetteer IDs, coordinates, and feature codes for major Arab cities remain stable. |

---

## 3. Unix / Linux Scheduling (`cron`)

On Linux or macOS production servers, scheduling is configured via `crontab`.

### 3.1 Production Shell Wrapper (`run_pipeline.sh`)

Create a shell script at `/opt/arab_world_cities/run_pipeline.sh`:

```bash
#!/usr/bin/env bash
# ==============================================================================
# run_pipeline.sh — Production Runner for Arab World Cities Pipeline
# ==============================================================================
set -euo pipefail

# Project directory and virtual environment
PROJECT_DIR="/opt/arab_world_cities"
VENV_DIR="${PROJECT_DIR}/.venv"
LOG_DIR="${PROJECT_DIR}/logs"
CRON_LOG="${LOG_DIR}/cron_execution.log"

mkdir -p "${LOG_DIR}"
cd "${PROJECT_DIR}"

# Source virtual environment
if [[ -f "${VENV_DIR}/bin/activate" ]]; then
    source "${VENV_DIR}/bin/activate"
fi

TIMESTAMP=$(date -u +"%Y-%m-%dT%H:%M:%SZ")
echo "[${TIMESTAMP}] STARTING ARAB WORLD CITIES PIPELINE" >> "${CRON_LOG}"

# Run master pipeline offline with automated retry loop (up to 3 attempts, exponential backoff)
MAX_RETRIES=3
BACKOFF_SEC=30
ATTEMPT=1
STATUS=1

while [[ ${ATTEMPT} -le ${MAX_RETRIES} ]]; do
    echo "[$(date -u +"%Y-%m-%dT%H:%M:%SZ")] Attempt ${ATTEMPT}/${MAX_RETRIES}..." >> "${CRON_LOG}"
    if python3 pipeline.py >> "${CRON_LOG}" 2>&1; then
        STATUS=0
        break
    else
        STATUS=$?
        echo "[$(date -u +"%Y-%m-%dT%H:%M:%SZ")] Attempt ${ATTEMPT} failed (exit ${STATUS})." >> "${CRON_LOG}"
        if [[ ${ATTEMPT} -lt ${MAX_RETRIES} ]]; then
            SLEEP_FOR=$(( BACKOFF_SEC * ATTEMPT ))
            echo "[$(date -u +"%Y-%m-%dT%H:%M:%SZ")] Retrying in ${SLEEP_FOR}s..." >> "${CRON_LOG}"
            sleep "${SLEEP_FOR}"
        fi
    fi
    ATTEMPT=$(( ATTEMPT + 1 ))
done

END_TIME=$(date -u +"%Y-%m-%dT%H:%M:%SZ")
if [[ ${STATUS} -eq 0 ]]; then
    echo "[${END_TIME}] PIPELINE COMPLETED SUCCESSFULLY" >> "${CRON_LOG}"
    exit 0
else
    echo "[${END_TIME}] ERROR: PIPELINE FAILED AFTER ${MAX_RETRIES} ATTEMPTS (EXIT CODE ${STATUS})" >> "${CRON_LOG}"
    # Trigger alerting script
    python3 scripts/alert_failure.py --code "${STATUS}" --log "${CRON_LOG}" || true
    exit "${STATUS}"
fi
```

Make executable:
```bash
chmod +x /opt/arab_world_cities/run_pipeline.sh
```

### 3.2 Crontab Configuration

Run `crontab -e` and append:

```cron
# ------------------------------------------------------------------------------
# Arab World Cities Data Pipeline Automation
# Timezone: UTC (03:00 UTC daily)
# ------------------------------------------------------------------------------
SHELL=/bin/bash
PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin
MAILTO=data-engineering@example.org

# Daily end-to-end pipeline run (03:00 UTC)
0 3 * * * /opt/arab_world_cities/run_pipeline.sh >/dev/null 2>&1

# Weekly validation report check (Sundays at 04:00 UTC)
0 4 * * 0 cd /opt/arab_world_cities && /opt/arab_world_cities/.venv/bin/python pipeline.py --verify-only >> /opt/arab_world_cities/logs/cron_execution.log 2>&1
```

---

## 4. Windows Scheduling (Task Scheduler & PowerShell)

On Windows Server or workstation environments, automation is managed via Windows Task Scheduler.

### 4.1 Production PowerShell Wrapper (`run_pipeline.ps1`)

Create `run_pipeline.ps1` in the project root:

```powershell
<#
.SYNOPSIS
    Automated execution wrapper for Arab World Cities pipeline on Windows.
.DESCRIPTION
    Sets working directory, activates virtual environment, executes pipeline.py,
    logs stdout/stderr, and returns exit code.
#>
[CmdletBinding()]
param (
    [string]$ProjectRoot = "C:\Users\ASUS\Desktop\DW-project",
    [switch]$VerifyOnly = $false
)

$ErrorActionPreference = "Continue"
$Timestamp = (Get-Date).ToUniversalTime().ToString("yyyy-MM-ddTHH:mm:ssZ")
$LogFile = Join-Path $ProjectRoot "logs\task_scheduler.log"

Set-Location -Path $ProjectRoot

# Detect python executable (virtual environment or system path)
$PythonExe = Join-Path $ProjectRoot ".venv\Scripts\python.exe"
if (-not (Test-Path $PythonExe)) {
    $PythonExe = (Get-Command python.exe).Source
}

Add-Content -Path $LogFile -Value "[$Timestamp] INFO: Starting pipeline execution using $PythonExe"

$ArgsList = @("pipeline.py")
if ($VerifyOnly) {
    $ArgsList += "--verify-only"
}

$ProcessInfo = New-Object System.Diagnostics.ProcessStartInfo
$ProcessInfo.FileName = $PythonExe
$ProcessInfo.Arguments = ($ArgsList -join " ")
$ProcessInfo.RedirectStandardOutput = $true
$ProcessInfo.RedirectStandardError = $true
$ProcessInfo.UseShellExecute = $false
$ProcessInfo.CreateNoWindow = $true
$ProcessInfo.WorkingDirectory = $ProjectRoot

$Process = New-Object System.Diagnostics.Process
$Process.StartInfo = $ProcessInfo
$Process.Start() | Out-Null

$StdOut = $Process.StandardOutput.ReadToEnd()
$StdErr = $Process.StandardError.ReadToEnd()
$Process.WaitForExit()

$ExitCode = $Process.ExitCode
$EndTimestamp = (Get-Date).ToUniversalTime().ToString("yyyy-MM-ddTHH:mm:ssZ")

if ($StdOut) { Add-Content -Path $LogFile -Value $StdOut }
if ($StdErr) { Add-Content -Path $LogFile -Value "STDERR: $StdErr" }

if ($ExitCode -eq 0) {
    Add-Content -Path $LogFile -Value "[$EndTimestamp] SUCCESS: Pipeline finished cleanly (ExitCode: 0)`n"
    exit 0
} else {
    Add-Content -Path $LogFile -Value "[$EndTimestamp] ERROR: Pipeline failed with ExitCode: $ExitCode`n"
    exit $ExitCode
}
```

### 4.2 Creating the Scheduled Task (PowerShell command)

Run PowerShell as Administrator:

```powershell
$Action = New-ScheduledTaskAction `
    -Execute "PowerShell.exe" `
    -Argument "-NoProfile -ExecutionPolicy Bypass -File C:\Users\ASUS\Desktop\DW-project\run_pipeline.ps1"

$Trigger = New-ScheduledTaskTrigger -Daily -At "03:00AM"

$Settings = New-ScheduledTaskSettingsSet `
    -AllowStartIfOnBatteries `
    -DontStopIfGoingOnBatteries `
    -StartWhenAvailable `
    -RestartCount 3 `
    -RestartInterval (New-TimeSpan -Minutes 5) `
    -ExecutionTimeLimit (New-TimeSpan -Hours 2)

Register-ScheduledTask `
    -TaskName "ArabWorldCities_Pipeline_Daily" `
    -Action $Action `
    -Trigger $Trigger `
    -Settings $Settings `
    -Description "Daily automated execution of Project 13 Arab World Cities Data Pipeline."
```

---

## 5. Logging & Log Rotation Policy

All pipeline stages record UTC-timestamped operations in [`logs/pipeline.log`](file:///c:/Users/ASUS/Desktop/DW-project/logs/pipeline.log).

### 5.1 Format Standard
```text
YYYY-MM-DDTHH:MM:SS UTC LEVEL logger_name: message
```
*Example:*
```text
2026-11-25T11:59:00 UTC INFO validate: validate.py — Result: 18 / 18 checks passed
```

### 5.2 Log Rotation Configuration (`/etc/logrotate.d/arab_cities_pipeline`)
To prevent unbounded disk consumption, configure `logrotate`:

```text
/opt/arab_world_cities/logs/*.log {
    daily
    missingok
    rotate 30
    compress
    delaycompress
    notifempty
    copytruncate
    create 0640 dataeng dataeng
}
```
- **Retention**: 30 daily generations (1 month history).
- **Compression**: `gzip` starting after 1 day.
- **Copytruncate**: Allows active Python handlers to continue writing without broken file descriptors.

---

## 6. Retry Plan & Incident Notification Architecture

### 6.1 Automated Retry Policy
Failures are separated into **transient** (temporary I/O locks, API rate limits, network blips) and **deterministic** (SHA-256 manifest mismatch, failed quality checks in `src/validate.py`, missing raw snapshots):

| Layer | Mechanism | Attempts / Delay | On Exhaustion |
|---|---|---|---|
| **API Client (`src/api_weather.py`)** | `urllib3.Retry` (`config.yaml: api`) | `max_retries: 3`, `backoff_factor: 1.0` (1 s, 2 s, 4 s) on HTTP `429, 500, 502, 503, 504` | Logs city failure & continues to remaining cities |
| **Linux Cron Wrapper (`run_pipeline.sh`)** | Shell retry loop (`MAX_RETRIES=3`) | 3 attempts, linear/stepped backoff (`30 s`, `60 s`) | Logs final error, triggers `alert_failure.py`, exits non-zero |
| **Windows Task Scheduler** | Native task settings | `-RestartCount 3`, `-RestartInterval 5m` | Records error in `logs/task_scheduler.log` & alerts |
| **Validation / Integrity Failures** | `src/profiling.py`, `src/validate.py` | **No blind overwrite**; pipeline aborts before publishing to `data/final/` | Sends immediate critical alert for manual triage |

### 6.2 Alerting & Incident Notification Architecture

When all configured retries are exhausted or an assertion check fails:
1. `pipeline.py` halts immediately and returns non-zero exit status (`exit(1)`).
2. The automation wrapper intercepts the non-zero status.
3. Incident dispatch triggers automated notification via Webhook (Slack / MS Teams / Discord) and SMTP.

```mermaid
flowchart TD
    A["Scheduler Trigger (Cron / Task Scheduler)"] --> B["run_pipeline wrapper"]
    B --> C["Execute python pipeline.py"]
    C --> D{"Exit Code == 0?"}
    D -- "Yes (Success)" --> E["Log success & update Prometheus/Datadog metric"]
    D -- "No (Failure)" --> F["Capture stderr & tail of logs/pipeline.log"]
    F --> G["Dispatch Alert Webhook (Slack / Teams)"]
    F --> H["Send Priority Email via SMTP"]
    H --> I["Data Engineering On-Call Response"]
```

### 6.3 Webhook Alert Example (`scripts/alert.py`)

```python
import json
import os
import sys
import requests

WEBHOOK_URL = os.environ.get("SLACK_ALERT_WEBHOOK")

def send_alert(stage_name: str, error_message: str):
    if not WEBHOOK_URL:
        print("No webhook URL configured; skipping alert.")
        return
    payload = {
        "text": f"🚨 *CRITICAL: Arab World Cities Pipeline Failed!*",
        "attachments": [
            {
                "color": "#D32F2F",
                "fields": [
                    {"title": "Failed Stage", "value": stage_name, "short": True},
                    {"title": "Environment", "value": "Production", "short": True},
                    {"title": "Error Summary", "value": f"```{error_message[:1000]}```", "short": False},
                ]
            }
        ]
    }
    requests.post(WEBHOOK_URL, json=payload, timeout=10)
```

---

## 7. Data Drift & Quality Anomaly Monitoring

In addition to static schema checks, production schedules monitor **data drift** between runs:

1. **Row Count Stability Assertion**:
   - Master city dimension must equal exactly 46 rows.
   - Monthly climate aggregation must equal 552 rows (46 cities × 12 months).
   - Daily weather rows must equal `46 * days_in_year` (16,790 for 365-day year).
2. **Missingness Thresholding**:
   - Primary identifier columns (`geonameid`, `city_clean`, `country_code`): **0% null tolerance**.
   - Elevation missingness: **≤ 5% null tolerance** (enforced by SRTM3 DEM fallback).
   - Monthly temperature: **0% missing calendar months**.
3. **Physical Boundary Guards**:
   - Latitude: `[-90, +90]`, Longitude: `[-180, +180]`.
   - Mean Annual Temperature: `[5.0°C, 40.0°C]`.
   - Annual Precipitation: `[0.0 mm, 3,500.0 mm]`.
4. **Referential Integrity**:
   - All `geonameid` values in `weather_dates.csv` and `monthly_climate.csv` must exist in `arab_world_cities.csv`.

Any deviation from these bounds causes `src/validate.py` to reject publication and abort downstream delivery.
