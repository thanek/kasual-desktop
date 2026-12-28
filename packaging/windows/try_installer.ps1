param([Parameter(Mandatory)][string]$Setup)

$ErrorActionPreference = 'Stop'

$Registration = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\{8E0F6C52-5B0B-4C39-9E43-6D1B7A1C2F58}_is1'
$App = Join-Path ([IO.Path]::GetTempPath()) 'Kasual Desktop trial'
$Silently = '/VERYSILENT', '/SUPPRESSMSGBOXES', '/NORESTART'
$Modules = 'win32gui', 'win32com.client', 'comtypes', 'pycaw.pycaw', 'psutil', 'pygame', 'qtawesome',
    'screen_brightness_control', 'winrt.windows.ui.notifications.management', 'PyQt6.QtMultimedia',
    'PyQt6.QtNetwork', 'PyQt6.QtOpenGL', 'PyQt6.QtWebEngineWidgets', 'PyQt6.QtWidgets'

function Invoke-Silently([string]$Program, [string[]]$Arguments = @()) {
    $process = Start-Process $Program -ArgumentList ($Silently + $Arguments) -Wait -PassThru
    if ($process.ExitCode -ne 0) { throw "$Program failed with exit code $($process.ExitCode)" }
}

function Assert-Equal($Expected, $Actual, [string]$What) {
    if ($Expected -ne $Actual) { throw "${What}: expected '$Expected', got '$Actual'" }
    Write-Host "ok: $What"
}

if (Test-Path $Registration) { throw 'Kasual Desktop is already installed here; uninstall it first' }

$version = [regex]::Match((Split-Path $Setup -Leaf), '^kasual-desktop-(.+)-setup\.exe$').Groups[1].Value

Invoke-Silently (Resolve-Path $Setup).Path "/DIR=`"$App`""
try {
    Assert-Equal "Kasual Desktop $version" (& "$App\kasual-desktop.cmd" --version) 'the installed version'
    & "$App\python\python.exe" -W ignore -c "import $($Modules -join ', ')" | Out-Null
    Assert-Equal 0 $LASTEXITCODE 'every dependency loads'
} finally {
    Invoke-Silently "$App\unins000.exe"
}

$deadline = (Get-Date).AddSeconds(60)
while ((Test-Path $App) -and (Get-Date) -lt $deadline) { Start-Sleep -Milliseconds 500 }
Assert-Equal $false (Test-Path $App) 'uninstalling leaves no folder behind'
Assert-Equal $false (Test-Path $Registration) 'uninstalling leaves no registration behind'
