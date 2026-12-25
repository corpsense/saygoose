# Only disposable GitHub-hosted Windows VMs may run this suite.
param([ValidateSet("clean","upgrade","upgrade300","upgrade302","upgrade303","upgrade304","upgrade304edge","upgrade304win32")][string]$Scenario)
$ErrorActionPreference = 'Stop'
if ($env:GITHUB_ACTIONS -ne 'true' -or $env:RUNNER_ENVIRONMENT -ne 'github-hosted' -or
    $env:GITHUB_REPOSITORY -ne 'corpsense/saygoose' -or !$Scenario -or $env:FLOW_HOME) {
    throw 'Disposable Windows runner required'
}
$base = "$env:LOCALAPPDATA\Programs\FlowVoice"
$data = "$env:LOCALAPPDATA\FlowVoice"
$menu = [Environment]::GetFolderPath('Programs')
$registry = "HKCU:\Software\Microsoft\Windows\CurrentVersion"
$uninstall = "$registry\Uninstall\FlowVoice"
$run = "$registry\Run"
$launcher = "$base\Flow.exe"
$python = "$base\.tools\py\python.exe"
foreach ($path in @($base,$data,"$menu\Flow.lnk","$menu\SayGoose.lnk",$uninstall)) {
    if (Test-Path -LiteralPath $path) { throw "Non-empty VM at $path" }
}
if ((Get-ItemProperty -LiteralPath $run -ErrorAction SilentlyContinue).FlowVoice) { throw 'Existing Run entry' }
$env:PYTHONUTF8='1'
$env:PYTHONDONTWRITEBYTECODE='1'
function Invoke-VerifiedProcess($file,$argument) {
    $out = Join-Path $env:RUNNER_TEMP 'setup.log'
    $err = Join-Path $env:RUNNER_TEMP 'errors.log'
    $child = Start-Process -FilePath $file -ArgumentList $argument -WindowStyle Hidden -Wait -PassThru -RedirectStandardOutput $out -RedirectStandardError $err
    Get-Content $out -Tail 4
    if ($child.ExitCode -ne 0) { Get-Content $err -Tail 10; throw "$file failed with $($child.ExitCode)" }
    Write-Output "PASS $file $argument"
}
function Test-ProfilePhase($phase) {
    & $python -B "$PSScriptRoot\windows_release.py" $phase $Scenario
    if ($LASTEXITCODE) {throw "Profile failed at $phase"}
}
function Test-MenuEntry($name) {
    if ((Get-ItemPropertyValue $uninstall DisplayName) -ne $name) {throw "Wrong display name"}
    $link = (New-Object -ComObject WScript.Shell).CreateShortcut("$menu\$name.lnk")
    if ($link.TargetPath -ne $launcher) {throw "Wrong shortcut target $($link.TargetPath)"}
    Write-Output "PASS $name shortcut and installed app"
}
# Exercise independent input surfaces on separate disposable desktops.
$surface = switch ($Scenario) {
    "upgrade304"      { "chrome" }
    "upgrade304edge"  { "edge" }
    "upgrade304win32" { "win32" }
}
if ($surface) { $Scenario = "upgrade304" }
function Test-DesktopInput($phase) {
    & $python -B -u "$PSScriptRoot\insertion_desktop.py" $phase $surface
    if ($LASTEXITCODE) {throw "Desktop input checks failed for $phase on $surface"}
}
$setup = "$PWD\download\SayGooseSetup.exe"
$compat = "$PWD\download\FlowSetup.exe"
if ((Get-FileHash $setup).Hash -ne (Get-FileHash $compat).Hash) {throw 'Aliases differ'}
Invoke-VerifiedProcess $setup '--silent'
Invoke-VerifiedProcess $launcher '--verify'
Test-DesktopInput candidate
