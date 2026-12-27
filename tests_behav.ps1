# Windows entry point for the behavioral suite, the counterpart of tests_behav.sh.
# `prepare` in one terminal, `run` in another (see tests/behavioral/README.md).

$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$Python = Join-Path $ProjectRoot "venv\Scripts\python.exe"
$Behavioral = Join-Path $ProjectRoot "tests\behavioral"
$Command = $args[0]
$Rest = @($args | Select-Object -Skip 1)

function Show-Usage {
    Write-Host "Usage:"
    Write-Host "  tests_behav.ps1 prepare [--seed|--empty] [--dir P] [--display D] [--theme T]"
    Write-Host "                                   seed a throwaway config and launch KD with"
    Write-Host "                                   the test API on (blocks)"
    Write-Host "  tests_behav.ps1 run [ARGS...]    run the scenarios; ARGS pass straight to"
    Write-Host "                                   run.py (names, --list, ...)"
}

function Invoke-WithEnvironment([hashtable]$Variables, [scriptblock]$Action) {
    $before = @{}
    foreach ($name in $Variables.Keys) {
        $before[$name] = [Environment]::GetEnvironmentVariable($name)
        [Environment]::SetEnvironmentVariable($name, $Variables[$name])
    }
    try { & $Action }
    finally {
        foreach ($name in $before.Keys) { [Environment]::SetEnvironmentVariable($name, $before[$name]) }
    }
}

switch ($Command) {
    "prepare" {
        $configDir = & $Python (Join-Path $Behavioral "prepare_config.py") $Rest
        if ($LASTEXITCODE -ne 0) { exit 1 }
        Invoke-WithEnvironment @{ KD_CONFIG_DIR = "$configDir"; KD_TEST_API = "1" } {
            & (Join-Path $ProjectRoot "kasual.ps1")
        }
    }
    "run" {
        Invoke-WithEnvironment @{ PYTHONUTF8 = "1"; PYGAME_HIDE_SUPPORT_PROMPT = "1" } {
            & $Python (Join-Path $Behavioral "run.py") $Rest
        }
    }
    default {
        Show-Usage
        exit 2
    }
}
exit $LASTEXITCODE
