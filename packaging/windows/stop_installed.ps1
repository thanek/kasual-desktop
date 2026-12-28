param([Parameter(Mandatory)][string]$App)

$python = Join-Path $App 'python'
$entry = Join-Path $App 'src\windows_main.py'

function Get-Installed {
    Get-CimInstance Win32_Process |
        Where-Object { $_.ExecutablePath -and $_.ExecutablePath.StartsWith("$python\", 'OrdinalIgnoreCase') }
}

function Get-Desktop {
    Get-Installed | Where-Object { $_.CommandLine -and $_.CommandLine.ToLower().Contains($entry.ToLower()) }
}

function Wait-Until([scriptblock]$Condition, [int]$Seconds) {
    $deadline = (Get-Date).AddSeconds($Seconds)
    while (-not (& $Condition)) {
        if ((Get-Date) -gt $deadline) { return $false }
        Start-Sleep -Milliseconds 200
    }
    $true
}

if (Get-Desktop) {
    & "$python\python.exe" $entry quit 2>$null
    if ($LASTEXITCODE -eq 0) { Wait-Until { -not (Get-Desktop) } 15 | Out-Null }
}
Get-Installed | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
if (Wait-Until { -not (Get-Installed) } 10) { exit 0 }
exit 1
