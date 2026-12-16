$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$archive = Join-Path $PSScriptRoot 'AppleWin-v1.30.11.0.zip'
if ((Get-FileHash -LiteralPath $archive).Hash -ne '9D1A463186650053DBB04E64E1BAAB3734E28F486B474B9B2DF8CF7FC47A63E1') { throw 'AppleWin ZIP hash mismatch' }
$dir = Join-Path $root ('tmp\applewin-' + [guid]::NewGuid().ToString('N').Substring(0,8))
Expand-Archive -LiteralPath $archive -DestinationPath $dir
$project = Join-Path $dir 'AppleWin-1.30.11.0'
Copy-Item -LiteralPath (Join-Path $root 'src\SAP6502-main\CPU_V3.cpp') -Destination (Join-Path $project 'source\CPU.cpp')
$msbuild = 'C:\Program Files (x86)\Microsoft Visual Studio\18\BuildTools\MSBuild\Current\Bin\MSBuild.exe'
& $msbuild (Join-Path $project 'AppleWinExpress2019.vcxproj') /p:Configuration=Release /p:Platform=Win32 /p:PlatformToolset=v145 /p:PreBuildEventUseInBuild=false /m:3 /v:minimal /nologo
if ($LASTEXITCODE) { throw 'Build failed' }
Get-FileHash -LiteralPath (Join-Path $project 'Release\AppleWin.exe')
