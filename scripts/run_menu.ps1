# run_menu.ps1 - choose what to run from a list instead of typing the command.
# Start it with Run-Menu.bat in the project folder.
# Every command is printed before it runs, so the same line can be typed by hand.

Set-Location (Split-Path $PSScriptRoot -Parent)
$python = '.venv\Scripts\python.exe'
$stages = 'discovery', 'cleaning', 'transformation', 'integration', 'validation', 'publishing'

if (-not (Test-Path $python)) {
    Write-Host "Not found: $python" -ForegroundColor Red
    Write-Host 'Create the project environment in this folder with:'
    Write-Host '  python -m venv .venv'
    Write-Host '  .venv\Scripts\python.exe -m pip install -r requirements.txt'
    Read-Host 'Press Enter to close' | Out-Null
    exit 1
}

function Read-Answer($prompt) { "$(Read-Host $prompt)".Trim() }

function Invoke-Step([string]$command) {
    # Print the command, run exactly that text, then say whether it worked.
    Write-Host "`nRunning: $command`n" -ForegroundColor Cyan
    $global:LASTEXITCODE = 0
    $timer = [Diagnostics.Stopwatch]::StartNew()
    try {
        $ErrorActionPreference = 'Stop'
        & ([scriptblock]::Create($command)) | Out-Host
        $code = $LASTEXITCODE
    } catch {
        Write-Host $_ -ForegroundColor Red
        $code = 1
    }
    $seconds = $timer.Elapsed.TotalSeconds.ToString('0.0', [Globalization.CultureInfo]::InvariantCulture)
    if ($code -eq 0) {
        Write-Host "`nDone: $command (exit code 0, took $seconds s)" -ForegroundColor Green
    } else {
        Write-Host "`nFailed: $command (exit code $code, took $seconds s)" -ForegroundColor Red
    }
}

function Select-Item($items, $prompt) {
    # Show a numbered list. Returns the chosen item, or nothing for any other answer.
    for ($i = 0; $i -lt $items.Count; $i++) { Write-Host ('  {0,2}  {1}' -f ($i + 1), $items[$i]) }
    $answer = Read-Answer $prompt
    if ($answer -match '^\d{1,3}$' -and [int]$answer -ge 1 -and [int]$answer -le $items.Count) {
        return $items[[int]$answer - 1]
    }
    Write-Host 'Not a number from the list. Nothing was run.' -ForegroundColor Yellow
}

function Test-RawHash {
    $manifest = @(Import-Csv 'data\raw\MANIFEST.csv')
    $file = Select-Item @($manifest.file) 'File number'
    if (-not $file) { return }
    $expected = ($manifest | Where-Object { $_.file -eq $file }).sha256
    $path = 'data\raw\' + $file.Replace('/', '\')
    $command = "Get-FileHash $path"
    Write-Host "`nRunning: $command`n" -ForegroundColor Cyan
    $now = (Get-FileHash $path -ErrorAction SilentlyContinue).Hash
    Write-Host "  File now : $("$now".ToLower())"
    Write-Host "  MANIFEST : $expected"
    if ($now -eq $expected) {       # -eq ignores upper and lower case
        Write-Host "`nDone: $command -> MATCH" -ForegroundColor Green
    } else {
        Write-Host "`nFailed: $command -> MISMATCH" -ForegroundColor Red
    }
}

function Restore-Outputs {
    $command = 'git restore data/interim data/rejected data/final reports'
    Write-Host "`nThis will run: $command"
    Write-Host 'It returns these folders to the last commit and discards every uncommitted change in them.' -ForegroundColor Yellow
    Write-Host 'data/raw, src and config.yaml are not touched.'
    if ((Read-Answer 'Type YES to confirm') -ceq 'YES') { Invoke-Step $command }
    else { Write-Host 'Cancelled. Nothing was changed.' }
}

$shapes = "import pandas as pd, pathlib; [print(f.name, pd.read_csv(f).shape) for f in sorted(pathlib.Path('data/final').glob('*.csv'))]"

while ($true) {
    Write-Host @'

 ==============================================================
  ARAB WORLD CITIES - what do you want to run?
 ==============================================================
  MAIN
   1  Run the full pipeline (offline, overwrites the outputs)
   2  Run one stage
   3  Check one raw file against its hash in MANIFEST.csv
   4  Check all raw files (discovery stage)
   5  Download a 10-record sample (needs internet)
  TESTS
   6  Run all tests
   7  Run one test file
  LOOK
   8  Last 20 lines of the log
   9  Rows and columns of the final files
  10  Open config.yaml in Notepad
  11  Open the GUI (saved results)
  12  What changed since the last commit
  REPAIR
  13  Return the outputs to the last commit (asks first)

   0  Exit
'@
    $choice = Read-Answer 'Number'
    switch ($choice) {
        '0'  { exit 0 }
        '1'  { Invoke-Step "$python src\pipeline.py" }
        '2'  { $stage = Select-Item $stages 'Stage number'
               if ($stage) { Invoke-Step "$python src\pipeline.py --stage $stage" } }
        '3'  { Test-RawHash }
        '4'  { Invoke-Step "$python src\pipeline.py --stage discovery" }
        '5'  { if (Test-Path 'data\sample') { Write-Host 'data\sample already exists: files in it are not downloaded again.' -ForegroundColor Yellow }
               Invoke-Step "$python src\pipeline.py --sample 10" }
        '6'  { Invoke-Step "$python -m pytest -q" }
        '7'  { $test = Select-Item @((Get-ChildItem 'tests\test_*.py').Name) 'Test file number'
               if ($test) { Invoke-Step "$python -m pytest -q tests\$test" } }
        '8'  { Invoke-Step 'Get-Content logs\pipeline.log -Tail 20 -Encoding UTF8' }
        '9'  { Invoke-Step "$python -c `"$shapes`"" }
        '10' { Invoke-Step 'notepad config.yaml' }
        '11' { Invoke-Step '.\Start-GUI.bat' }
        '12' { Invoke-Step 'git status --short' }
        '13' { Restore-Outputs }
        default { Write-Host 'Please type a number from the list.' -ForegroundColor Yellow }
    }
    Read-Host "`nPress Enter to return to the menu" | Out-Null
}
