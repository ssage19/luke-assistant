# Builds the LUKE phone app: unit tests, then the debug APK, copied to android\LUKE-debug.apk.
#   .\build.ps1            tests + APK
#   .\build.ps1 -NoTests   APK only
#   .\build.ps1 -Release   tests + the signed release APK (LUKE-release.apk); needs the release key (README, "Release builds")
# Uses Android Studio's bundled JDK 21 (or a JDK in .\tools\jdk*) for this build only; the system Java is not changed.
param([switch]$NoTests, [switch]$Release)
$ErrorActionPreference = 'Stop'
$root = $PSScriptRoot

$jdk = $null
foreach ($c in @("$env:ProgramFiles\Android\Android Studio\jbr") + @(Get-ChildItem "$root\tools" -Directory -Filter 'jdk*' -ErrorAction SilentlyContinue | ForEach-Object FullName)) {
    if ($c -and (Test-Path "$c\bin\java.exe")) { $jdk = $c; break }
}
if (-not $jdk) { throw "No JDK 17+ found. Install Android Studio, or unzip a Temurin JDK 21 into $root\tools\jdk-21." }
$env:JAVA_HOME = $jdk
$env:ANDROID_HOME = "$env:LOCALAPPDATA\Android\Sdk"
Write-Host "JDK: $jdk"

if (Test-Path "$root\app\google-services.json") { Write-Host "Push: google-services.json found, Firebase on." }
else { Write-Host "Push: no app\google-services.json, building with push off." }

$tasks = @('assembleDebug')
if ($Release) { $tasks = @('assembleRelease') }
if (-not $NoTests) { $tasks = @('testDebugUnitTest') + $tasks }
Push-Location $root
try {
    # -Dorg.gradle.java.home overrides gradle.properties when the JDK found here is a different one.
    & "$root\gradlew.bat" "-Dorg.gradle.java.home=$($jdk.Replace('\', '/'))" --console=plain @tasks
    if ($LASTEXITCODE -ne 0) { throw "Gradle failed ($LASTEXITCODE)" }
} finally { Pop-Location }

if ($Release) {
    $signed = "$root\app\build\outputs\apk\release\app-release.apk"
    if (-not (Test-Path $signed)) { throw "No signed release APK: the release key was not found (android\README.md, 'Release builds')." }
    Copy-Item $signed "$root\LUKE-release.apk" -Force
    Write-Host "APK: $root\LUKE-release.apk"
} else {
    Copy-Item "$root\app\build\outputs\apk\debug\app-debug.apk" "$root\LUKE-debug.apk" -Force
    Write-Host "APK: $root\LUKE-debug.apk"
}
