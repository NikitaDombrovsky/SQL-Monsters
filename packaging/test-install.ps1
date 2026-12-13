$ErrorActionPreference = 'Stop'
$appDir = Join-Path $env:LOCALAPPDATA 'Programs\SQL Monsters'
$exe = Join-Path $appDir 'SQL Monsters.exe'
$setup = (Resolve-Path 'out\SQL-Monsters-Setup-x64.exe').Path
$desktop = Join-Path ([Environment]::GetFolderPath('DesktopDirectory')) 'SQL Monsters.lnk'
$menu = Join-Path ([Environment]::GetFolderPath('Programs')) 'SQL Monsters.lnk'
if ($env:GITHUB_ACTIONS -ne 'true' -or (Test-Path $appDir)) { throw 'Requires a clean Windows runner' }
function Invoke-Installer($Path) {
    $job = Start-Process -FilePath $Path -ArgumentList '/VERYSILENT /SUPPRESSMSGBOXES /NORESTART' -PassThru -Wait
    if ($job.ExitCode -ne 0) { throw "Installer exit code $($job.ExitCode)" }
}
Invoke-Installer (Resolve-Path 'previous/SQL-Monsters-Setup-x64.exe').Path
$shell = New-Object -ComObject WScript.Shell
foreach ($link in @($desktop,$menu)) {
    if (!(Test-Path $link) -or $shell.CreateShortcut($link).TargetPath -ne $exe) { throw "Bad shortcut $link" }
    Write-Output "Verified $link"
}
$profiles = Join-Path $env:APPDATA 'sql-monsters\profiles'
$python = Join-Path $appDir 'resources\python\python.exe'
$worker = Join-Path $appDir 'resources\app\desktop\worker.py'
$response = '{"action":"create","profile":"InstallTest"}' | & $python -B -X utf8 $worker $profiles | ConvertFrom-Json
if ($response.mission.id -ne 'M01') { throw 'Cannot create game profile' }
$save = Join-Path $profiles 'InstallTest\state.sqlite'
$hash = (Get-FileHash $save).Hash
Invoke-Installer $setup
foreach ($link in @($desktop,$menu)) {
    if (!(Test-Path $link) -or $shell.CreateShortcut($link).TargetPath -ne $exe) { throw "Bad upgraded shortcut $link" }
}
$env:SQL_EXE = $shell.CreateShortcut($desktop).TargetPath
node packaging/journal.cjs
if ($LASTEXITCODE -ne 0) { throw 'Journal failed' }
if ((Get-FileHash $save).Hash -ne $hash) { throw 'Reinstallation changed save' }
Invoke-Installer (Join-Path $appDir 'unins000.exe')
foreach ($item in @($desktop,$menu,$exe)) { if (Test-Path $item) { throw "Still installed $item" } }
if ((Get-FileHash $save).Hash -ne $hash) { throw 'Uninstall changed save' }
Write-Output 'Installation, both shortcuts, SQLite, reinstallation and uninstall passed'
