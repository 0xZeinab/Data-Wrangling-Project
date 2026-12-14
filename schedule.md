# Schedule and retry plan

## When to run

The published dataset covers the fixed year 2025, so normal runs are offline and give the same result every time.
A new download is needed only when the period changes: once a year, on 10 January, when the archive has the full past year.

Before a new download, set the new `start_date`, `end_date` and the new dated raw file names in `config.yaml`.
The old snapshots keep their names and hashes.

## Windows Task Scheduler

Run in PowerShell from the project folder:

```powershell
$dir = (Get-Location).Path
$action = New-ScheduledTaskAction -Execute "$dir\.venv\Scripts\python.exe" -Argument "src\pipeline.py" -WorkingDirectory $dir
$trigger = New-ScheduledTaskTrigger -Weekly -DaysOfWeek Monday -At 3am
$settings = New-ScheduledTaskSettingsSet -RestartCount 3 -RestartInterval (New-TimeSpan -Minutes 30) -StartWhenAvailable
Register-ScheduledTask -TaskName "ArabWorldCities" -Action $action -Trigger $trigger -Settings $settings
```

## Linux cron

```cron
CRON_TZ=UTC
0 3 * * 1 cd /path/to/Data-Wrangling-Project && .venv/bin/python src/pipeline.py
```

The weekly run checks the raw hashes and rebuilds the dataset. Add `--download` for the yearly run; it uses the team email in `config.yaml`.

## Retry plan

| Failure | What happens |
|---|---|
| Timeout, HTTP 429 or 5xx | Up to 3 retries with growing waits (`config.yaml`, `http`) |
| One city still fails | It is logged and the other cities continue. The run stops before publishing until every city is complete |
| Run again after a failure | Only missing files are requested; files already saved are never downloaded twice |
| Raw file changed or missing | The run stops at stage 1 with the file name |
| A validation check fails | `data/final` is not changed; see `reports/validation_report.md` |

Every run ends with exit code 0 (success) or 1 (failure), so the scheduler can react. Messages are in `logs/pipeline.log` with UTC times.
