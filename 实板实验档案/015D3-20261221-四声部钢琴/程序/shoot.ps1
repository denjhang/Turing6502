# 015D3, FT232H location 26 only. Run with -Play [-GuardCodex] [-PureWrite] or -Stop.
[CmdletBinding(DefaultParameterSetName='Status')]
param(
 [Parameter(Mandatory,ParameterSetName='Play')][switch]$Play,
 [Parameter(ParameterSetName='Play')][switch]$GuardCodex,
 [switch]$PureWrite,
 [Parameter(Mandatory,ParameterSetName='Stop')][switch]$Stop
)
$ErrorActionPreference='Stop'
$root=Split-Path -Parent $PSScriptRoot
$flag=Join-Path $root 'stop.flag'
if ($Stop) {
    Set-Content -LiteralPath $flag -Value 'stop' -Encoding Ascii
    return
}
if ($PureWrite) {
    $tag='video'
    $script='程序/video.py'
    $ready='commands/frame'
} else {
    $tag='dual'
    $script='程序/stable.py'
    $ready='BWV846 015D stream'
}
if (-not $Play) {
    Get-Content -LiteralPath (Join-Path $root "$tag.out"),(Join-Path $root "$tag.err")
    return
}
$python=(Get-Command python.exe).Source
if (Get-CimInstance Win32_Process -Filter "Name='python.exe'" | Where-Object { $_.CommandLine -match '(video|tx_loop|stable|loop)\.py.*--wired-26' }) {
    throw 'A player for device 26 is already running.'
}
if ($GuardCodex) {
    $parents=@(Get-CimInstance Win32_Process -Filter "Name='Codex.exe'" | Where-Object { $_.CommandLine -match '(?i)\\Codex\.exe"?\s*$' })
    if ($parents.Count -ne 1) {throw 'Could not uniquely identify the Codex parent.'}
    if (Test-Path -LiteralPath "$root/unguard.flag"){throw 'unguard.flag set'}
}
if (Test-Path -LiteralPath $flag) {
    Move-Item -LiteralPath $flag -Destination "$root/stop-$([DateTime]::Now.Ticks).flag"
}
$player=Start-Process -FilePath $python -WorkingDirectory $root -ArgumentList @('-X','utf8','-u','-B',$script,'--wired-26') -WindowStyle Hidden -PassThru -RedirectStandardOutput "$root/$tag.out" -RedirectStandardError "$root/$tag.err"
try {
    $player.PriorityClass='AboveNormal'
    $until=[DateTime]::Now.AddSeconds(60)
    while (-not (Select-String -LiteralPath "$root/$tag.out" -Pattern $ready -Quiet)) {
        if ($player.HasExited -or [DateTime]::Now -gt $until) {throw 'Player startup failed, check stderr'}
        Start-Sleep -Milliseconds 100
    }
    if ($GuardCodex) {
        Start-Sleep -Milliseconds 200
        $guardArgs=@('-X','utf8','-u','-B','程序/guard.py',$player.Id,$parents[0].ProcessId)
        if (-not $PureWrite) { $guardArgs+='--dual' }
        $watcher=Start-Process -FilePath $python -WorkingDirectory $root -ArgumentList $guardArgs -WindowStyle Hidden -PassThru -RedirectStandardOutput "$root/${tag}guard.out" -RedirectStandardError "$root/${tag}guard.err"
        if ($watcher.WaitForExit(1500)) {throw 'Guard failed, check guard stderr'}
    }
    Get-Content -LiteralPath "$root/$tag.out"
} catch {
    Set-Content -LiteralPath $flag -Value 'stop' -Encoding Ascii
    throw
}
