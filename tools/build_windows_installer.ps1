param(
    [string]$Version,
    [switch]$Try
)

$ErrorActionPreference = 'Stop'

$Packaging = Join-Path $PSScriptRoot '..\packaging\windows'

$setup = & (Join-Path $Packaging 'build.ps1') -Version $Version | Select-Object -Last 1
if ($Try) { & (Join-Path $Packaging 'try_installer.ps1') $setup.FullName }

Write-Host "==> $($setup.FullName) ($([math]::Round($setup.Length / 1MB)) MB)" -ForegroundColor Green
