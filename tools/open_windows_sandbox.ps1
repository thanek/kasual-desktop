$ErrorActionPreference = 'Stop'

$Build = Join-Path (Split-Path $PSScriptRoot) 'build'
$Installers = Join-Path $Build 'dist'
$Configuration = Join-Path $Build 'kasual-sandbox.wsb'

if (-not (Get-Command WindowsSandbox.exe -ErrorAction SilentlyContinue)) {
    throw 'Windows Sandbox is off. Turn it on as administrator: Enable-WindowsOptionalFeature -Online -FeatureName Containers-DisposableClientVM'
}
if (-not (Test-Path (Join-Path $Installers '*-setup.exe'))) {
    throw 'No installer in build\dist. Build one first: .\tools\build_windows_installer.ps1'
}

$sharedFolder = [Security.SecurityElement]::Escape($Installers)
@"
<Configuration>
  <VGpu>Enable</VGpu>
  <MemoryInMB>8192</MemoryInMB>
  <MappedFolders>
    <MappedFolder>
      <HostFolder>$sharedFolder</HostFolder>
      <SandboxFolder>C:\Users\WDAGUtilityAccount\Desktop\installers</SandboxFolder>
      <ReadOnly>true</ReadOnly>
    </MappedFolder>
  </MappedFolders>
</Configuration>
"@ | Set-Content $Configuration -Encoding UTF8

Start-Process $Configuration
