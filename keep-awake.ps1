# Keep Awake: stops Windows from sleeping, turning off the screen, or locking from idle
# while this window is open. Close the window (or press Ctrl+C) and normal settings return.
#
# Run in PowerShell:
#   irm https://hardwaremack-prog.github.io/3D-Prints/keep-awake.ps1 | iex
#
# Nothing is changed permanently: it uses the same Windows request a video player uses
# to keep the screen on, and it ends as soon as this window closes.

Add-Type -Namespace KeepAwake -Name Power -MemberDefinition @'
[DllImport("kernel32.dll", SetLastError = true)]
public static extern uint SetThreadExecutionState(uint esFlags);
'@

$ES_CONTINUOUS        = [uint32]'0x80000000'
$ES_SYSTEM_REQUIRED   = [uint32]'0x00000001'
$ES_DISPLAY_REQUIRED  = [uint32]'0x00000002'
$flags = $ES_CONTINUOUS -bor $ES_SYSTEM_REQUIRED -bor $ES_DISPLAY_REQUIRED

$host.UI.RawUI.WindowTitle = 'Keep Awake (close this window to stop)'
Write-Host "`n  Keep Awake is ON" -ForegroundColor Green
Write-Host "  This PC won't sleep, turn off its screen or lock from being idle."
Write-Host "  Close this window or press Ctrl+C to turn it off.`n" -ForegroundColor Yellow

$start = Get-Date
try {
    while ($true) {
        [void][KeepAwake.Power]::SetThreadExecutionState($flags)   # refresh every minute
        $up = (Get-Date) - $start
        Write-Host ("`r  Awake for {0:%d}d {0:hh}h {0:mm}m   " -f $up) -NoNewline
        Start-Sleep -Seconds 60
    }
}
finally {
    [void][KeepAwake.Power]::SetThreadExecutionState($ES_CONTINUOUS)   # hand control back to Windows
    Write-Host "`n  Keep Awake is OFF. Normal sleep settings are back.`n" -ForegroundColor Cyan
}
