# Prepare official Gradle wrapper, local SDK path, and a portable Android Studio project.
[CmdletBinding()]
param()
$ErrorActionPreference = 'Stop'
$root = $PSScriptRoot
if (-not (Test-Path -LiteralPath (Join-Path $root 'settings.gradle.kts'))) { throw 'Missing settings.gradle.kts' }
Write-Host "[INFO] Android project: $root"
$wrapperSetup = Join-Path $root 'SETUP_GRADLE_WRAPPER.ps1'
& $wrapperSetup
if ($LASTEXITCODE -ne 0) { throw 'Gradle wrapper setup failed.' }

$props = Join-Path $root 'local.properties'
$sdk = $null
if (Test-Path -LiteralPath $props) {
    $match = Get-Content -LiteralPath $props | Where-Object { $_ -match '^sdk\.dir=' } | Select-Object -First 1
    if ($match) { $sdk = ($match -replace '^sdk\.dir=', '').Replace('\:', ':').Replace('\\', '\') }
}
if (-not $sdk -or -not (Test-Path -LiteralPath $sdk -PathType Container)) {
    foreach ($candidate in @($env:ANDROID_SDK_ROOT, $env:ANDROID_HOME, (Join-Path $env:LOCALAPPDATA 'Android\Sdk'))) {
        if ($candidate -and (Test-Path -LiteralPath $candidate -PathType Container)) { $sdk = $candidate; break }
    }
}
if (-not $sdk -or -not (Test-Path -LiteralPath $sdk -PathType Container)) {
    Write-Warning 'Android SDK not found. In Android Studio: Tools > SDK Manager > install SDK Platform 36, Build Tools, Platform Tools and Emulator.'
} else {
    $normalized = $sdk.Replace('\', '/')
    # Java properties: slash notation avoids backslash escapes and is legal on Windows.
    [IO.File]::WriteAllText($props, "sdk.dir=$normalized`n", (New-Object System.Text.UTF8Encoding($false)))
    Write-Host "[OK] Android SDK: $sdk"
    if (-not (Test-Path -LiteralPath (Join-Path $sdk 'platforms\android-36\android.jar'))) {
        Write-Warning 'Android SDK Platform 36 missing. Install it in Android Studio SDK Manager.'
    }
    if (-not (Test-Path -LiteralPath (Join-Path $sdk 'emulator\emulator.exe'))) {
        Write-Warning 'Android Emulator missing. Install it in Android Studio SDK Tools.'
    }
    if (-not (Test-Path -LiteralPath (Join-Path $sdk 'platform-tools\adb.exe'))) {
        Write-Warning 'Android SDK Platform-Tools missing. Install them in Android Studio SDK Tools.'
    }
}
$studioJbr = Join-Path ${env:ProgramFiles} 'Android\Android Studio\jbr\bin\java.exe'
if (Test-Path -LiteralPath $studioJbr) { Write-Host '[OK] Android Studio bundled Java found.' }
else { Write-Warning 'Android Studio bundled Java not found at the default path. Ensure Gradle JDK is version 17 or newer.' }
Write-Host '[READY] Open pc-vision-android in Android Studio, choose Run configuration app and an emulator.'
