param([string]$Version)

$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12

$Python = @{
    Uri    = 'https://github.com/astral-sh/python-build-standalone/releases/download/20261215/cpython-3.12.16%2B20261215-x86_64-pc-windows-msvc-install_only_stripped.tar.gz'
    Sha256 = '51ce1061f62891598a63d3adefd55d4e6381ac82f2d2dbc7fe352511789831da'
    File   = 'python-3.12.16-20261215.tar.gz'
}
$InnoSetup = @{
    Uri    = 'https://github.com/jrsoftware/issrc/releases/download/is-6_7_4/innosetup-6.7.4.exe'
    Sha256 = 'a549929319f9120716677c685535ca4671e4b937b5fdc87e2585f32d8eb30e8c'
    File   = 'innosetup-6.7.4.exe'
}

$Root = (Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path
$Build = Join-Path $Root 'build\windows'
$Cache = Join-Path $Build 'cache'
$Stage = Join-Path $Build 'stage'
$Output = Join-Path $Build 'output'
$Dist = Join-Path $Root 'build\dist'
$SignedExtension = 'packaging\firefox-extension\signed\kasual-pad@consoledesktop.org.xpi'

function Assert-Succeeded([string]$What) {
    if ($LASTEXITCODE -ne 0) { throw "$What failed with exit code $LASTEXITCODE" }
}

function Get-Verified($Download) {
    $target = Join-Path $Cache $Download.File
    if (-not (Test-Path $target)) {
        Write-Host "==> Downloading $($Download.File)"
        Invoke-WebRequest -UseBasicParsing -Uri $Download.Uri -OutFile $target
    }
    if ((Get-FileHash $target -Algorithm SHA256).Hash -ne $Download.Sha256) {
        Remove-Item $target
        throw "$($Download.File) has an unexpected checksum"
    }
    $target
}

function Get-ProjectVersion {
    $described = & git -C $Root describe --tags
    if ($LASTEXITCODE -eq 0) { return $described -replace '^v', '' }
    [regex]::Match((Get-Content (Join-Path $Root 'pyproject.toml') -Raw), '(?m)^version\s*=\s*"([^"]+)"').Groups[1].Value
}

function Get-NumericVersion([string]$Full) {
    $found = [regex]::Match($Full, '^(\d+)\.(\d+)\.(\d+)(?:-(\d+)-g)?')
    if (-not $found.Success) { throw "Cannot read a version number from '$Full'" }
    $commits = if ($found.Groups[4].Success) { $found.Groups[4].Value } else { '0' }
    "$($found.Groups[1].Value).$($found.Groups[2].Value).$($found.Groups[3].Value).$commits"
}

function Copy-Tree([string]$Name) {
    & robocopy (Join-Path $Root $Name) (Join-Path $Stage $Name) /E /NJH /NJS /NFL /NDL /NP `
        /XD __pycache__ tests tools /XF *.pyc *.ts .gitignore | Out-Null
    if ($LASTEXITCODE -ge 8) { throw "Copying $Name failed with exit code $LASTEXITCODE" }
}

function Install-Python {
    & "$env:SystemRoot\System32\tar.exe" -xzf (Get-Verified $Python) -C $Stage
    Assert-Succeeded 'Unpacking Python'
    & "$Stage\python\python.exe" -s -m pip install --disable-pip-version-check --no-warn-script-location `
        --no-deps --only-binary :all: -r (Join-Path $PSScriptRoot 'requirements.txt')
    Assert-Succeeded 'Installing the dependencies'
}

function Remove-Unneeded {
    $packages = "$Stage\python\Lib\site-packages"
    @("$Stage\python\Scripts", "$Stage\python\include", "$Stage\python\libs", "$Stage\python\tcl",
      "$Stage\python\Lib\ensurepip", "$Stage\python\Lib\idlelib", "$Stage\python\Lib\tkinter",
      "$Stage\python\Lib\test", "$packages\pip", "$packages\pip-*", "$packages\pygame\docs",
      "$packages\pygame\tests", "$packages\pygame\examples", "$packages\PyQt6\bindings",
      "$packages\PyQt6\Qt6\resources\*.debug.*") |
        Where-Object { Test-Path $_ } | Remove-Item -Recurse -Force
    Get-ChildItem "$Stage\python" -Recurse -Directory -Filter __pycache__ | Remove-Item -Recurse -Force
}

function Get-InnoCompiler {
    $folder = Join-Path $Build 'inno-setup-6.7.4'
    $compiler = Join-Path $folder 'ISCC.exe'
    if (-not (Test-Path $compiler)) {
        $installation = Start-Process (Get-Verified $InnoSetup) -Wait -PassThru -ArgumentList `
            '/PORTABLE=1', '/CURRENTUSER', '/VERYSILENT', '/SUPPRESSMSGBOXES', '/NORESTART', "/DIR=`"$folder`""
        if ($installation.ExitCode -ne 0) { throw "Unpacking Inno Setup failed with exit code $($installation.ExitCode)" }
    }
    $compiler
}

if (-not $Version) { $Version = Get-ProjectVersion }
$numericVersion = Get-NumericVersion $Version

Write-Host "==> Staging Kasual Desktop $Version"
if (Test-Path $Stage) { Remove-Item $Stage -Recurse -Force }
New-Item -ItemType Directory -Force $Cache, $Stage, $Output, $Dist | Out-Null
Install-Python
Remove-Unneeded
Copy-Item (Join-Path $PSScriptRoot 'sitecustomize.py') "$Stage\python\Lib\site-packages"
'src', 'lib', 'apps', 'assets', 'locale' | ForEach-Object { Copy-Tree $_ }
Copy-Item (Join-Path $Root 'pyproject.toml'), (Join-Path $Root 'LICENSE'), `
    (Join-Path $PSScriptRoot 'kasual-desktop.cmd'), (Join-Path $PSScriptRoot 'stop_installed.ps1') $Stage
New-Item -ItemType Directory -Force (Split-Path (Join-Path $Stage $SignedExtension)) | Out-Null
Copy-Item -LiteralPath (Join-Path $Root $SignedExtension) (Join-Path $Stage $SignedExtension)
[IO.File]::WriteAllText("$Stage\src\_version.txt", $Version)

Write-Host '==> Compiling the installer'
& (Get-InnoCompiler) /Qp "/DAppVersion=$Version" "/DNumericVersion=$numericVersion" "/DStage=$Stage" `
    "/O$Output" (Join-Path $PSScriptRoot 'kasual-desktop.iss')
Assert-Succeeded 'Compiling the installer'
Move-Item (Join-Path $Output "kasual-desktop-$Version-setup.exe") $Dist -Force -PassThru
