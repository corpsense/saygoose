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
    Add-Type -AssemblyName UIAutomationClient,UIAutomationTypes
    $launcherHash=(Get-FileHash -LiteralPath $launcher).Hash
    $verifiedId=$null
    Start-Process -FilePath $launcher -ArgumentList '--uninstall' -WindowStyle Hidden
    foreach($button in @('Uninstall SayGoose','OK')){
        $clicked=$false
        for($i=0;$i -lt 120 -and !$clicked;$i++){
            Start-Sleep -Milliseconds 250
            if (!$verifiedId) {
                foreach($helper in Get-Process -Name 'FlowRemove-*' -ErrorAction SilentlyContinue){
                    # Windows may expand the DOS short path for TEMP. Match the exact launcher bytes.
                    if ($helper.Path -and (Get-FileHash -LiteralPath $helper.Path).Hash -eq $launcherHash) {
                        $verifiedId=[int]$helper.Id
                        Write-Output 'PASS uninstaller image'
                        break
                    }
                }
            }
            if (!$verifiedId) {continue}
            $pidFilter=[Windows.Automation.PropertyCondition]::new([Windows.Automation.AutomationElement]::ProcessIdProperty,$verifiedId)
            $windows=[Windows.Automation.AutomationElement]::RootElement.FindAll([Windows.Automation.TreeScope]::Children,$pidFilter)
            foreach($window in $windows){
                if ($i % 20 -eq 1) {Write-Output ("Uninstaller dialog " + $window.Current.Name)}
                # The title bar and the confirmation button both read "Uninstall SayGoose".
                $byName=[Windows.Automation.PropertyCondition]::new([Windows.Automation.AutomationElement]::NameProperty,$button)
                $byType=[Windows.Automation.PropertyCondition]::new([Windows.Automation.AutomationElement]::ControlTypeProperty,[Windows.Automation.ControlType]::Button)
                $filter=[Windows.Automation.AndCondition]::new($byName,$byType)
                $el=$window.FindFirst([Windows.Automation.TreeScope]::Descendants,$filter)
                if ($el -and $el.Current.IsEnabled) {
                    $action=$null
                    if ($el.TryGetCurrentPattern([Windows.Automation.InvokePattern]::Pattern,[ref]$action)) {
                        $action.Invoke()
                    } else {throw "Button has no invoke action"}
                    Write-Output "PASS $button"
                    $clicked=$true
                    break
                }
            }
        }
        if(!$clicked){throw "Missing uninstall button $button"}
    }
    Start-Sleep 2
    foreach($path in @($launcher,$uninstall,"$menu\SayGoose.lnk")){
        if(Test-Path -LiteralPath $path){throw "Uninstall left $path"}
    }
    if((Get-ItemProperty -LiteralPath $run -ErrorAction SilentlyContinue).FlowVoice){throw 'Run entry not removed'}
    if(!(Test-Path -LiteralPath "$data\flow.sqlite") -or !(Test-Path -LiteralPath "$data\models\turbo\model.bin")){throw 'Data lost'}
    Write-Output 'PASS uninstall with data retention'
}
