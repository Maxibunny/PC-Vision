$ErrorActionPreference = 'Continue'
$root = $PSScriptRoot
$android = Join-Path $root 'pc-vision-android'
$report = Join-Path $root 'PC_VISION_DIAGNOSTICS.txt'
$lines = New-Object 'System.Collections.Generic.List[string]'
$lines.Add("Project: $root")
$lines.Add("Date: $(Get-Date -Format o)")
$lines.Add("Python: $(Get-Command python -ErrorAction SilentlyContinue | Select-Object -ExpandProperty Source)")
$lines.Add("Android Gradle: $(Test-Path -LiteralPath (Join-Path $android 'settings.gradle.kts'))")
$lines.Add("Gradle version catalog: $(Test-Path -LiteralPath (Join-Path $android 'gradle\libs.versions.toml'))")
$jar = Join-Path $android 'gradle\wrapper\gradle-wrapper.jar'
$lines.Add("Gradle wrapper jar: $(Test-Path -LiteralPath $jar)")
if (Test-Path -LiteralPath $jar) { $lines.Add("Wrapper SHA256: $((Get-FileHash -LiteralPath $jar -Algorithm SHA256).Hash)") }
$lines.Add("SDK local.properties: $(Test-Path -LiteralPath (Join-Path $android 'local.properties'))")
foreach ($dir in @((Join-Path $root '.idea'),(Join-Path $android '.idea'),(Join-Path $android '.run'))) {
    if (Test-Path -LiteralPath $dir) {
        Get-ChildItem -LiteralPath $dir -File -Filter '*.xml' -Recurse -ErrorAction SilentlyContinue | ForEach-Object {
            $f = $_
            if (Select-String -LiteralPath $f.FullName -SimpleMatch 'FIIT\1 course\vision','start_pc_vision_backend' -Quiet) {
                $lines.Add("STALE RUN CONFIG: $($f.FullName)")
            }
        }
    }
}
$lines | Set-Content -LiteralPath $report -Encoding UTF8
$lines | ForEach-Object { Write-Host $_ }
Write-Host "Saved report: $report"
