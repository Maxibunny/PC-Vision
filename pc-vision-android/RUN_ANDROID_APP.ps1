# Independent Android app build/install/launch, WITHOUT Android Studio Run configurations.
[CmdletBinding()]
param()
$ErrorActionPreference = 'Stop'
$root = $PSScriptRoot
& (Join-Path $root 'PREPARE_ANDROID.ps1')
if ($LASTEXITCODE -ne 0) { throw 'Android preparation failed.' }
$props = Join-Path $root 'local.properties'
if (-not (Test-Path -LiteralPath $props)) { throw 'Android SDK was not detected; open Android Studio > SDK Manager.' }
$line = Get-Content -LiteralPath $props | Where-Object { $_ -match '^sdk\.dir=' } | Select-Object -First 1
$sdk = ($line -replace '^sdk\.dir=', '').Trim()
$adb = Join-Path $sdk 'platform-tools\adb.exe'
$emulator = Join-Path $sdk 'emulator\emulator.exe'
if (-not (Test-Path -LiteralPath $adb)) { throw "Android Platform-Tools not installed: $adb" }
if (-not (Test-Path -LiteralPath $emulator)) { throw "Android Emulator not installed: $emulator" }
$studioJbr = Join-Path ${env:ProgramFiles} 'Android\Android Studio\jbr'
if (Test-Path -LiteralPath (Join-Path $studioJbr 'bin\java.exe')) { $env:JAVA_HOME = $studioJbr }

Write-Host '[STEP 1/3] Gradle build :app:assembleDebug'
& (Join-Path $root 'gradlew.bat') ':app:assembleDebug'
if ($LASTEXITCODE -ne 0) { throw "Gradle build failed: exit code $LASTEXITCODE" }
$apk = Join-Path $root 'app\build\outputs\apk\debug\app-debug.apk'
if (-not (Test-Path -LiteralPath $apk -PathType Leaf)) { throw "Missing APK: $apk" }

Write-Host '[STEP 2/3] Start/select emulator'
$booted = @(& $adb devices | Where-Object { $_ -match '^emulator-\d+\s+device\s*$' })
if ($booted.Count -eq 0) {
    $avds = @(& $emulator -list-avds | Where-Object { $_ -and $_.Trim() -and $_ -notmatch '^(INFO|WARNING)' })
    if ($avds.Count -eq 0) { throw 'No AVD. Android Studio > Tools > Device Manager > Create device.' }
    $name = ([string]$avds[0]).Trim()
    Write-Host "[INFO] Starting AVD: $name"
    Start-Process -FilePath $emulator -ArgumentList @('-avd', $name) | Out-Null
}
$ready = $false
for ($i=0; $i -lt 120; $i++) {
    $booted = @(& $adb devices | Where-Object { $_ -match '^emulator-\d+\s+device\s*$' })
    if ($booted.Count -eq 1) {
        $bootStatus = ((& $adb -e shell getprop sys.boot_completed 2>$null) | Out-String).Trim()
        if ($bootStatus -eq '1') { $ready = $true; break }
    }
    if ($booted.Count -gt 1) { throw 'Several emulators detected. Close extra AVDs and retry.' }
    Start-Sleep -Seconds 2
}
if (-not $ready) { throw 'Emulator not ready. Check device virtualization and Device Manager.' }

Write-Host '[STEP 3/3] Install and launch Android app'
& $adb -e install -r $apk
if ($LASTEXITCODE -ne 0) { throw 'ADB install failed' }
& $adb -e shell am start -n 'com.example.pc_vision/.MainActivity'
if ($LASTEXITCODE -ne 0) { throw 'ADB launch failed' }
Write-Host '[OK] PC Vision Android app was launched in the emulator.'
Write-Host '[INFO] Start Django separately using start_pc_vision_backend.bat.'
