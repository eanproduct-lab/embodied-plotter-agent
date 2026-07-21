$ErrorActionPreference = "Stop"
$ProjectDir = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $ProjectDir

$Python = Join-Path $ProjectDir ".venv\Scripts\python.exe"
if (-not (Test-Path -LiteralPath $Python)) {
    python -m venv .venv
    & $Python -m pip install --upgrade pip
    & $Python -m pip install -e .
}

$env:DEMO_MODE = "true"
$env:PHYSICAL_EXECUTION_ENABLED = "false"
if (-not $env:OPENAI_MODEL) { $env:OPENAI_MODEL = "gpt-5.6-sol" }
if (-not $env:PLOTTER_DATA_DIR) { $env:PLOTTER_DATA_DIR = Join-Path $ProjectDir "data" }

if ($args.Count -gt 0 -and $args[0] -eq "--self-test") {
    & $Python -m app.demo --self-test @($args | Select-Object -Skip 1)
} else {
    & $Python -m app.main @args
}

