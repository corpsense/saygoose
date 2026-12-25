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
    "upgrade304"      { "electron" }
    "upgrade304edge"  { "edge" }
    "upgrade304win32" { "win32" }
}
if ($surface) { $Scenario = "upgrade304" }
function Test-DesktopInput($phase) {
    & $python -B -u "$PSScriptRoot\insertion_desktop.py" $phase $surface
    if ($LASTEXITCODE) {throw "Desktop input checks failed for $phase on $surface"}
}
$zip = Join-Path $env:RUNNER_TEMP 'electron.zip'
$target = Join-Path $env:RUNNER_TEMP 'electron'
curl.exe --retry 3 -fsSL "https://github.com/electron/electron/releases/download/v45.8.2/electron-v45.8.2-win32-x64.zip" -o $zip
if ($LASTEXITCODE -or (Get-FileHash $zip).Hash -ne '995589212d0daceb6e37e828dcc565765c343aba9bf2b7acbc4f912c8b1be3b3') {throw 'Wrong Electron archive'}
Expand-Archive -LiteralPath $zip -DestinationPath $target
$setup = "$PWD\download\SayGooseSetup.exe"
$compat = "$PWD\download\FlowSetup.exe"
if ((Get-FileHash $setup).Hash -ne (Get-FileHash $compat).Hash) {throw 'Aliases differ'}
if ($Scenario -in @('upgrade','upgrade300','upgrade302','upgrade303','upgrade304')) {
    if ($Scenario -eq 'upgrade304') {
        $old = "$env:RUNNER_TEMP\SayGoose304.exe"
        curl.exe --retry 3 -fsSL "https://github.com/corpsense/saygoose/releases/download/v3.0.4/SayGooseSetup.exe" -o $old
        if ($LASTEXITCODE -or (Get-FileHash $old).Hash -ne '1DBAD80E1846862CB11D83D31FDBCF1527D9E4E23925EDC0E1D0BBC313487C9D') {throw 'Wrong baseline'}
        Invoke-VerifiedProcess $old '--silent'
        Test-MenuEntry SayGoose
    } elseif ($Scenario -eq 'upgrade303') {
        $old = "$env:RUNNER_TEMP\SayGoose303.exe"
        curl.exe --retry 3 -fsSL "https://github.com/corpsense/saygoose/releases/download/v3.0.3/SayGooseSetup.exe" -o $old
        if ($LASTEXITCODE -or (Get-FileHash $old).Hash -ne '579839347E99A985D958FE32FC5C395EB583AD9CE1D5316F94328EF62A79C8AB') {throw 'Wrong baseline'}
        Invoke-VerifiedProcess $old '--silent'
        Test-MenuEntry SayGoose
    } elseif ($Scenario -eq 'upgrade302') {
        $old = "$env:RUNNER_TEMP\SayGoose302.exe"
        curl.exe --retry 3 -fsSL "https://github.com/corpsense/saygoose/releases/download/v3.0.2/SayGooseSetup.exe" -o $old
        if ($LASTEXITCODE -or (Get-FileHash $old).Hash -ne '8F41F663CC6ACAE6C1320C1E487D733E88503E8CDB0C504A615CFD9EC8D16426') {throw 'Wrong baseline'}
        Invoke-VerifiedProcess $old '--silent'
        Test-MenuEntry SayGoose
    } elseif ($Scenario -eq 'upgrade300') {
    $old = "$env:RUNNER_TEMP\SayGoose300.exe"
    curl.exe --retry 3 -fsSL "https://github.com/corpsense/saygoose/releases/download/v3.0.0/SayGooseSetup.exe" -o $old
    if ($LASTEXITCODE -or (Get-FileHash $old).Hash -ne 'C9679E3352D73F79941A0F9DE5EFD7171DA92EB8291B43607D67226163157D4F') {throw 'Wrong baseline'}
    Invoke-VerifiedProcess $old '--silent'
    Test-MenuEntry SayGoose
    } else {
    $old = "$env:RUNNER_TEMP\Flow210.exe"
    curl.exe --retry 3 -fsSL "https://github.com/corpsense/saygoose/releases/download/v2.10.0/FlowSetup.exe" -o $old
    if ($LASTEXITCODE -or (Get-FileHash $old).Hash -ne '59ED0DE30E3617D3542CCC65CBF465C63B8F03CAC11900D538BE7F69534F3B5A') {throw 'Wrong baseline'}
    Invoke-VerifiedProcess $old '--silent'
    Test-MenuEntry Flow
    }
    Invoke-VerifiedProcess $launcher '--verify'
    if ($surface) { Test-DesktopInput baseline }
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
if ($surface) { Test-DesktopInput candidate }
