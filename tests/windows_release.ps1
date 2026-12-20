# Only disposable GitHub-hosted Windows VMs may run this suite.
param([ValidateSet("clean","upgrade")][string]$Scenario)
$ErrorActionPreference = 'Stop'
if ($env:GITHUB_ACTIONS -ne 'true' -or $env:RUNNER_ENVIRONMENT -ne 'github-hosted' -or
    $env:GITHUB_REPOSITORY -ne 'corpsense/whisper_local' -or !$Scenario -or $env:FLOW_HOME) {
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
    & $python -B "$PSScriptRoot\windows_release.py" $phase
    if ($LASTEXITCODE) {throw "Profile failed at $phase"}
}
function Test-MenuEntry($name) {
    if ((Get-ItemPropertyValue $uninstall DisplayName) -ne $name) {throw "Wrong display name"}
    $link = (New-Object -ComObject WScript.Shell).CreateShortcut("$menu\$name.lnk")
    if ($link.TargetPath -ne $launcher) {throw "Wrong shortcut target $($link.TargetPath)"}
    Write-Output "PASS $name shortcut and installed app"
}
$setup = "$PWD\download\SayGooseSetup.exe"
$compat = "$PWD\download\FlowSetup.exe"
if ((Get-FileHash $setup).Hash -ne (Get-FileHash $compat).Hash) {throw 'Aliases differ'}
if ($Scenario -eq 'upgrade') {
    $old = "$env:RUNNER_TEMP\Flow210.exe"
    curl.exe --retry 3 -fsSL "https://github.com/corpsense/whisper_local/releases/download/v2.10.0/FlowSetup.exe" -o $old
    if ($LASTEXITCODE -or (Get-FileHash $old).Hash -ne '59ED0DE30E3617D3542CCC65CBF465C63B8F03CAC11900D538BE7F69534F3B5A') {throw 'Wrong baseline'}
    Invoke-VerifiedProcess $old '--silent'
    Test-MenuEntry Flow
    Invoke-VerifiedProcess $launcher '--verify'
    Test-ProfilePhase old
    Invoke-VerifiedProcess $launcher '--verify'
    Test-ProfilePhase rollback
    Invoke-VerifiedProcess $launcher '--verify'
    Test-ProfilePhase restored
    Invoke-VerifiedProcess $compat '--silent'
} else {
    Invoke-VerifiedProcess $setup '--silent'
}
Test-MenuEntry SayGoose
if (Test-Path -LiteralPath "$menu\Flow.lnk") {throw 'Duplicate shortcut'}
Invoke-VerifiedProcess $launcher '--verify'
if ($Scenario -eq 'upgrade') { Test-ProfilePhase over } else { Test-ProfilePhase first }
$command = Get-ItemPropertyValue $run FlowVoice
if ($Scenario -eq 'upgrade') {
    if ($command -ne ('"'+$launcher+'" --tray')) {throw 'Bad upgraded Run command'}
    Start-Process -FilePath $launcher -ArgumentList '--tray' -WindowStyle Hidden
    Start-Sleep 8
    if (!(Test-Path -LiteralPath "$data\flow.lock")) {throw 'Tray login failed'}
    Write-Output 'PASS registered autostart command'
} else {
    if ($command -ne ('"'+$base+'\.tools\py\pythonw.exe" "'+$base+'\main.py" --tray')) {throw 'Bad Run command'}
    $key = Get-ItemPropertyValue $uninstall UninstallString
    if ($key -ne ('"'+$launcher+'" --uninstall')) {throw 'Bad uninstaller command'}
    # Use the actual installed helper within a WinForms test host inside this disposable VM.
    $helper=Join-Path $env:RUNNER_TEMP 'FlowRemove-qa.exe'
    $probe=Join-Path $env:RUNNER_TEMP 'UninstallDialogProbe.exe'
    Copy-Item -LiteralPath $launcher -Destination $helper
    if ((Get-FileHash $helper).Hash -ne (Get-FileHash $launcher).Hash) {throw 'Bad helper image'}
    & "$env:WINDIR\Microsoft.NET\Framework64\v4.0.30319\csc.exe" /nologo /target:exe /platform:x64 "/out:$probe" "$PSScriptRoot\UninstallDialogProbe.cs"
    if ($LASTEXITCODE) {throw 'Probe failed to compile'}
    & $probe $helper
    if ($LASTEXITCODE) {throw "Uninstall failed with $LASTEXITCODE"}
    Start-Sleep 2
    foreach($path in @($launcher,$uninstall,"$menu\SayGoose.lnk")){
        if(Test-Path -LiteralPath $path){throw "Uninstall left $path"}
    }
    if((Get-ItemProperty -LiteralPath $run -ErrorAction SilentlyContinue).FlowVoice){throw 'Run entry not removed'}
    if(!(Test-Path -LiteralPath "$data\flow.sqlite") -or !(Test-Path -LiteralPath "$data\models\turbo\model.bin")){throw 'Data lost'}
    Write-Output 'PASS uninstall with data retention'
}
