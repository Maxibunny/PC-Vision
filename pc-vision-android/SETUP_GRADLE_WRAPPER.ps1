# Official Gradle wrapper: accepts Gradle 8.13 JAR or checked official 9.0.0 launcher.
# The actual build distribution stays pinned to Gradle 8.13 in gradle-wrapper.properties.
$ErrorActionPreference = 'Stop'
$root = $PSScriptRoot
$target = Join-Path $root 'gradle\wrapper\gradle-wrapper.jar'
$approved = @(
    '81a82aaea5abcc8ff68b3dfcb58b3c3c429378efd98e7433460610fecd7ae45f', # 8.13
    '76805e32c009c0cf0dd5d206bddc9fb22ea42e84db904b764f3047de095493f3'  # 9.0.0
)
$source = 'https://raw.githubusercontent.com/gradle/gradle/v8.13.0/gradle/wrapper/gradle-wrapper.jar'
$folder = Split-Path -Parent $target
New-Item -ItemType Directory -Path $folder -Force | Out-Null
if (Test-Path -LiteralPath $target -PathType Leaf) {
    $hash = (Get-FileHash -LiteralPath $target -Algorithm SHA256).Hash.ToLowerInvariant()
    if ($approved -contains $hash) {
        Write-Host '[OK] Official Gradle Wrapper JAR verified; no download needed.'
        exit 0
    }
    $backup = $target + '.unverified.' + (Get-Date -Format 'yyyyMMdd_HHmmss')
    Move-Item -LiteralPath $target -Destination $backup -ErrorAction Stop
    Write-Warning "Unverified JAR moved to: $backup"
}
$tmp = $target + '.download'
try {
    [Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12
    Invoke-WebRequest -Uri $source -UseBasicParsing -OutFile $tmp -TimeoutSec 90 -ErrorAction Stop
    $hash = (Get-FileHash -LiteralPath $tmp -Algorithm SHA256).Hash.ToLowerInvariant()
    if ($hash -ne $approved[0]) { throw "SHA-256 does not match Gradle 8.13 published checksum: $hash" }
    Move-Item -LiteralPath $tmp -Destination $target -Force
    Write-Host '[OK] Official Gradle 8.13 Wrapper downloaded and verified.'
} catch {
    Remove-Item -LiteralPath $tmp -Force -ErrorAction SilentlyContinue
    Write-Host '[ERROR] Could not restore Gradle wrapper. Use the bundled JAR from the release ZIP.' -ForegroundColor Red
    Write-Host $_
    exit 1
}
