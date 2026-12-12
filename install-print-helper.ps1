# A1 mini Print Helper installer
# Run in PowerShell:
#   irm https://hardwaremack-prog.github.io/3D-Prints/install-print-helper.ps1 | iex
#
# What it does:
#   1. Installs Python 3.12 with winget if Python isn't already installed
#   2. Downloads the Print Helper into %USERPROFILE%\PrintHelper
#   3. Installs the one Python package it needs (paho-mqtt)
#   4. Adds a "Print Helper" shortcut to the Desktop (and to Startup, if you say yes)
#   5. Starts the helper and shows the address to open on your iPhone

$ErrorActionPreference = 'Stop'
$Site    = 'https://hardwaremack-prog.github.io/3D-Prints'
$Dest    = Join-Path $env:USERPROFILE 'PrintHelper'
$ZipUrl  = "$Site/Print-Helper.zip"

function Say($msg, $color = 'Cyan') { Write-Host $msg -ForegroundColor $color }

function Refresh-Path {
    $machine = [Environment]::GetEnvironmentVariable('Path', 'Machine')
    $user    = [Environment]::GetEnvironmentVariable('Path', 'User')
    $env:Path = "$machine;$user"
}

function Find-Python {
    # Returns the full path of a real Python 3.9+ (the Microsoft Store "python" shortcut isn't one), or $null.
    foreach ($cmd in @('py', 'python')) {
        $exe = Get-Command $cmd -ErrorAction SilentlyContinue
        if (-not $exe -or $exe.Source -like '*\WindowsApps\*') { continue }   # skip the Microsoft Store stub
        try {
            if ($cmd -eq 'py') { $out = & $exe.Source -3 -c "import sys; print(sys.version_info[1], sys.executable)" 2>&1 | Out-String }
            else               { $out = & $exe.Source    -c "import sys; print(sys.version_info[1], sys.executable)" 2>&1 | Out-String }
            if ($out -match '^\s*(\d+)\s+(.+?)\s*$' -and [int]$Matches[1] -ge 9 -and (Test-Path $Matches[2])) { return $Matches[2] }
        } catch { }
    }
    return $null
}

Say "`n=== A1 mini Print Helper setup ===`n" 'Green'

# 1. Python
$py = Find-Python
if (-not $py) {
    Say 'Python not found. Installing Python 3.12 (this takes a minute)...'
    if (-not (Get-Command winget -ErrorAction SilentlyContinue)) {
        Say 'winget is missing. Install Python from https://www.python.org/downloads/ then run this again.' 'Red'
        return
    }
    winget install -e --id Python.Python.3.12 --scope user --silent --accept-source-agreements --accept-package-agreements | Out-Host
    Refresh-Path
    $py = Find-Python
    if (-not $py) {
        Say 'Python installed, but this window can''t see it yet. Close PowerShell, open a new one and run the same command again.' 'Yellow'
        return
    }
}
$pyExe = $py
Say ("Python: " + (& $pyExe --version 2>&1))

# 2. Download helper
Say "Downloading Print Helper to $Dest ..."
New-Item -ItemType Directory -Force -Path $Dest | Out-Null
$zip = Join-Path $env:TEMP 'Print-Helper.zip'
Invoke-WebRequest -Uri $ZipUrl -OutFile $zip -UseBasicParsing
$keep = Join-Path $Dest 'settings.json'
$saved = if (Test-Path $keep) { Get-Content $keep -Raw } else { $null }   # keep your printer settings on reinstall
Expand-Archive -Path $zip -DestinationPath $Dest -Force
if ($saved) { Set-Content -Path $keep -Value $saved -NoNewline }
Remove-Item $zip -Force

# 3. Python package
Say 'Installing paho-mqtt ...'
& $pyExe -m pip install --quiet --disable-pip-version-check --user paho-mqtt | Out-Host

# 4. Shortcuts
$script = Join-Path $Dest 'print_helper.py'
# the app window: pythonw.exe has no black console window behind it
$pyw = Join-Path (Split-Path $pyExe) 'pythonw.exe'
$appExe = if (Test-Path $pyw) { $pyw } else { $pyExe }
$shell = New-Object -ComObject WScript.Shell
function Make-Shortcut($path) {
    $s = $shell.CreateShortcut($path)
    $s.TargetPath = $appExe
    $s.Arguments = "`"$script`""
    $s.WorkingDirectory = $Dest
    $s.Description = 'A1 mini Print Helper'
    $s.IconLocation = "$env:SystemRoot\System32\imageres.dll,51"
    $s.Save()
}
$desktop = [Environment]::GetFolderPath('Desktop')
Make-Shortcut (Join-Path $desktop 'Print Helper.lnk')
Say 'Added "Print Helper" to your Desktop.'

$answer = Read-Host 'Start the Print Helper automatically when you sign in to Windows? (Y/N)'
if ($answer -match '^[Yy]') {
    Make-Shortcut (Join-Path ([Environment]::GetFolderPath('Startup')) 'Print Helper.lnk')
    Say 'It will start automatically when you sign in.'
}

# 5. Start it
$ip = (Get-NetIPAddress -AddressFamily IPv4 -ErrorAction SilentlyContinue |
       Where-Object { $_.IPAddress -notmatch '^(127\.|169\.254\.)' -and $_.PrefixOrigin -ne 'WellKnown' } |
       Sort-Object -Property InterfaceMetric | Select-Object -First 1).IPAddress
Get-CimInstance Win32_Process -Filter "Name like 'python%'" -ErrorAction SilentlyContinue |
    Where-Object { $_.CommandLine -like '*print_helper.py*' } |
    ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }   # stop an older copy
Start-Sleep -Seconds 1
Start-Process -FilePath $appExe -ArgumentList "`"$script`"" -WorkingDirectory $Dest

Say "`n=== Done ===" 'Green'
Say "The Print Helper window is open. Leave it open (you can minimize it). Next time, update it with its Update button."
Say "If Windows asks whether to allow Python on networks, choose Allow (Private networks)." 'Yellow'
Say "`nOn your iPhone (same Wi-Fi), open:   http://$($ip):8800" 'Green'
Say "Then tap Settings, enter the printer's IP address and access code (printer screen: Settings > WLAN), and tap Test connection."
Say "Put the same address in 'Print Helper address' on your 3D Prints page: $Site/`n"
