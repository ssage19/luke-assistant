# LUKE's one-line installer for Windows (2026-12-19). In PowerShell:
#
#   irm https://raw.githubusercontent.com/ssage19/luke-assistant/main/install.ps1 | iex
#
# It finds LUKE's newest release on GitHub, downloads its package (luke-<version>.zip), checks it against the
# SHA-256 the release publishes, unpacks it into %LOCALAPPDATA%\LUKE and runs that folder's install.bat, which asks
# before it installs Python 3.11 or Claude Code and sets everything else up inside the folder. Nothing else is
# downloaded and nothing is piped to a shell. Luke then keeps himself up to date (Settings > Updates).
#
# Choices, as environment variables before the line above (irm | iex cannot pass arguments), or as arguments when the
# file is run itself (.\install.ps1 -Dir D:\Luke -DryRun):
#   LUKE_DIR / -Dir <folder>     install there instead of %LOCALAPPDATA%\LUKE
#   LUKE_GIT=1 / -Git            clone the repository with git instead (at the release's tag), when git is installed
#   LUKE_DRY_RUN=1 / -DryRun     say what would happen (the package is still downloaded and checked, into a temporary
#                                folder that is then deleted); change nothing
#   LUKE_YES=1 / -Yes            do not ask (passed on to install.bat as --yes)
#   LUKE_VERSION / -Version x.y.z   that release instead of the newest
# Tests only: LUKE_INSTALL_API (a stand-in for https://api.github.com, on 127.0.0.1) and LUKE_INSTALL_ASSETS.

function Install-Luke {
  param([string]$Dir, [switch]$Git, [switch]$DryRun, [switch]$Yes, [string]$Version)
  $ErrorActionPreference = 'Stop'
  $ProgressPreference = 'SilentlyContinue'
  $repo = 'ssage19/luke-assistant'
  $api = 'https://api.github.com'
  $assets = 'https://github.com'
  if ($env:LUKE_INSTALL_API) {
    if ($env:LUKE_INSTALL_API -notmatch '^http://127\.0\.0\.1:\d+$') { Write-Host 'LUKE_INSTALL_API is for the tests (http://127.0.0.1:<port>) only.'; return 2 }
    $api = $env:LUKE_INSTALL_API
    $assets = if ($env:LUKE_INSTALL_ASSETS) { $env:LUKE_INSTALL_ASSETS } else { $api }
    if ($assets -notmatch '^http://127\.0\.0\.1:\d+$') { Write-Host 'LUKE_INSTALL_ASSETS is for the tests only.'; return 2 }
  }
  try { [Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12 } catch {}
  if (-not $Dir) { $Dir = Join-Path $env:LOCALAPPDATA 'LUKE' }
  $Dir = [IO.Path]::GetFullPath($Dir)
  if ($DryRun) { Write-Host '[dry run] Nothing will be installed or changed; each step says what it would do.' }
  Write-Host "LUKE: installing into $Dir"
  Write-Host ''

  # ---- 0. already there? -------------------------------------------------------------------------------------
  if (Test-Path (Join-Path $Dir 'interface\luke_server.py')) {
    Write-Host "LUKE is already in $Dir. He updates himself (Settings > Updates); running his installer again to repair."
    $bat = Join-Path $Dir 'install.bat'
    if ($DryRun) { Write-Host "[dry run] would run: $bat"; return 0 }
    $a = @(); if ($Yes) { $a += '--yes' }
    & $bat @a | Out-Host
    return $LASTEXITCODE
  }
  if ((Test-Path $Dir) -and (Get-ChildItem -LiteralPath $Dir -Force | Select-Object -First 1)) {
    Write-Host "Stopped: $Dir already holds other files. Choose an empty folder with LUKE_DIR (or -Dir)."
    return 1
  }

  # ---- 1. which release ---------------------------------------------------------------------------------------
  Write-Host "1. Finding LUKE's newest release on GitHub (github.com/$repo)"
  $url = if ($Version) { "$api/repos/$repo/releases/tags/v$Version" } else { "$api/repos/$repo/releases/latest" }
  try {
    $rel = Invoke-RestMethod -Uri $url -Headers @{ 'User-Agent' = 'luke-installer/1'; 'Accept' = 'application/vnd.github+json' } -UseBasicParsing
  } catch {
    $code = 0; try { $code = [int]$_.Exception.Response.StatusCode } catch {}
    if ($code -eq 404) {
      Write-Host "   GitHub has no public release of LUKE to download (the repository may still be private)."
      Write-Host "   If you have access, clone it instead:  git clone https://github.com/$repo.git  then run install.bat in it."
    } else {
      Write-Host "   I couldn't reach GitHub ($($_.Exception.Message)). Check the connection and run the line again."
    }
    return 1
  }
  $tag = [string]$rel.tag_name
  if ($tag -notmatch '^v(\d+\.\d+\.\d+)$') { Write-Host "   The release's tag ($tag) is not a version I understand."; return 1 }
  $ver = $Matches[1]
  Write-Host "   LUKE $ver"
  Write-Host ''

  # ---- 1b. git instead, if asked ------------------------------------------------------------------------------
  if ($Git) {
    if (-not (Get-Command git -ErrorAction SilentlyContinue)) { Write-Host '   git is not installed; using the release package instead.' }
    else {
      Write-Host "2. Cloning the repository at $tag (git)"
      if ($DryRun) { Write-Host "   [dry run] would run: git clone --branch $tag https://github.com/$repo.git `"$Dir`"" }
      else {
        & git clone --quiet --branch $tag "https://github.com/$repo.git" $Dir
        if ($LASTEXITCODE) { Write-Host '   git clone failed (above).'; return 1 }
      }
      return (Invoke-LukeSetup $Dir $DryRun $Yes)
    }
  }

  # ---- 2. download and check the package ----------------------------------------------------------------------
  $zipName = "luke-$ver.zip"
  $want = @{}
  foreach ($a in $rel.assets) { $want[[string]$a.name] = [string]$a.browser_download_url }
  $prefix = "$assets/$repo/releases/download/$tag/"
  foreach ($n in @($zipName, "$zipName.sha256")) {
    if (-not $want.ContainsKey($n)) { Write-Host "   The release has no $n, so it can't be installed this way. Clone it with git instead."; return 1 }
    $u = $want[$n]
    if (-not $u.StartsWith($prefix) -or $u.Substring($prefix.Length).Contains('/') -or $u.Contains('..')) {
      Write-Host "   Refused: $n is not one of $repo's own release files."; return 1
    }
  }
  Write-Host "2. Downloading $zipName and checking it against the SHA-256 the release publishes"
  $tmp = Join-Path ([IO.Path]::GetTempPath()) ("luke-install-" + [guid]::NewGuid().ToString('N').Substring(0, 12))
  New-Item -ItemType Directory -Path $tmp | Out-Null
  try {
    $zip = Join-Path $tmp $zipName
    Invoke-WebRequest -Uri $want[$zipName] -OutFile $zip -UseBasicParsing -Headers @{ 'User-Agent' = 'luke-installer/1' }
    $shaText = (Invoke-WebRequest -Uri $want["$zipName.sha256"] -UseBasicParsing -Headers @{ 'User-Agent' = 'luke-installer/1' }).Content
    if ($shaText -is [byte[]]) { $shaText = [Text.Encoding]::ASCII.GetString($shaText) }
    $published = ([string]$shaText).Trim().Split(@(' ', "`t"), [StringSplitOptions]::RemoveEmptyEntries)[0].ToLower()
    $got = (Get-FileHash -Algorithm SHA256 -LiteralPath $zip).Hash.ToLower()
    if ($published -notmatch '^[0-9a-f]{64}$' -or $got -ne $published) {
      Write-Host "   Refused: the download does not match its published checksum. Nothing was installed."
      return 1
    }
    Write-Host "   checksum matches ($($got.Substring(0, 16))...)"
    Write-Host ''

    # ---- 3. unpack, every entry checked to land inside the folder ---------------------------------------------
    Write-Host "3. Unpacking into $Dir"
    Add-Type -AssemblyName System.IO.Compression.FileSystem
    $parent = Split-Path -Parent $Dir
    # unpacked beside the target (same drive: the last step is one rename); in a dry run, in the temporary folder
    $stage = if ($DryRun) { Join-Path $tmp 'unpack' } else { Join-Path $parent ('.luke-unpack-' + [guid]::NewGuid().ToString('N').Substring(0, 8)) }
    $script:lukeStage = $stage
    if (-not $DryRun) { New-Item -ItemType Directory -Force -Path $parent | Out-Null }
    $stageFull = [IO.Path]::GetFullPath($stage) + [IO.Path]::DirectorySeparatorChar
    $z = [IO.Compression.ZipFile]::OpenRead($zip)
    try {
      foreach ($e in $z.Entries) {
        $target = [IO.Path]::GetFullPath((Join-Path $stage $e.FullName))
        if (-not $target.StartsWith($stageFull, [StringComparison]::OrdinalIgnoreCase) -or $e.FullName -match '(^|[\\/])\.\.([\\/]|$)' -or $e.FullName -match '^[\\/]|^[A-Za-z]:') {
          Write-Host "   Refused: the package holds an unsafe entry ($($e.FullName)). Nothing was installed."
          return 1
        }
      }
      if ($DryRun) { Write-Host "   [dry run] every entry is safe; would unpack $($z.Entries.Count) entries into $Dir"; return (Invoke-LukeSetup $Dir $true $Yes) }
      foreach ($e in $z.Entries) {
        $target = [IO.Path]::GetFullPath((Join-Path $stage $e.FullName))
        if ($e.FullName.EndsWith('/')) { New-Item -ItemType Directory -Force -Path $target | Out-Null; continue }
        New-Item -ItemType Directory -Force -Path (Split-Path -Parent $target) | Out-Null
        [IO.Compression.ZipFileExtensions]::ExtractToFile($e, $target, $true)
      }
    } finally { $z.Dispose() }
    $top = Join-Path $stage "luke-$ver"
    if (-not (Test-Path (Join-Path $top 'interface\luke_server.py'))) { Write-Host '   The package is not laid out as LUKE expects. Nothing was installed.'; return 1 }
    $files = Get-ChildItem -LiteralPath $top -Recurse -File -Force | ForEach-Object { $_.FullName.Substring($top.Length + 1).Replace('\', '/') } | Sort-Object
    if (Test-Path $Dir) { Remove-Item -LiteralPath $Dir -Force }
    Move-Item -LiteralPath $top -Destination $Dir
    $upd = Join-Path $Dir 'interface\update'
    New-Item -ItemType Directory -Force -Path $upd | Out-Null
    $rec = @{ version = $ver; files = @($files); t = [DateTimeOffset]::UtcNow.ToUnixTimeSeconds() } | ConvertTo-Json -Compress
    [IO.File]::WriteAllText((Join-Path $upd 'installed.json'), $rec, (New-Object Text.UTF8Encoding $false))
    Write-Host "   $($files.Count) files"
    Write-Host ''
  } finally {
    Remove-Item -LiteralPath $tmp -Recurse -Force -ErrorAction SilentlyContinue
    if ($script:lukeStage -and (Test-Path $script:lukeStage)) { Remove-Item -LiteralPath $script:lukeStage -Recurse -Force -ErrorAction SilentlyContinue }
  }
  return (Invoke-LukeSetup $Dir $false $Yes)
}

function Invoke-LukeSetup([string]$Dir, [bool]$DryRun, [bool]$Yes) {
  $bat = Join-Path $Dir 'install.bat'
  Write-Host "4. Setting LUKE up: $bat (Python 3.11, Claude Code, his libraries and voices, shortcuts; it asks first)"
  if ($DryRun) { Write-Host "   [dry run] would run: $bat$(if ($Yes) { ' --yes' })"; Write-Host ''; Write-Host '[dry run] done: nothing was changed.'; return 0 }
  $a = @(); if ($Yes) { $a += '--yes' }
  & $bat @a | Out-Host
  if ($LASTEXITCODE) { Write-Host "Setup stopped (above). Run $bat again once that is sorted; finished parts are skipped." }
  else { Write-Host "LUKE is installed in $Dir. To remove him later: $Dir\uninstall.bat" }
  return $LASTEXITCODE
}

# ---- arguments: environment variables (irm | iex), or this file's own arguments --------------------------------
$lukeArgs = @{}
if ($env:LUKE_DIR) { $lukeArgs.Dir = $env:LUKE_DIR }
if ($env:LUKE_GIT -eq '1') { $lukeArgs.Git = $true }
if ($env:LUKE_DRY_RUN -eq '1') { $lukeArgs.DryRun = $true }
if ($env:LUKE_YES -eq '1') { $lukeArgs.Yes = $true }
if ($env:LUKE_VERSION) { $lukeArgs.Version = $env:LUKE_VERSION }
if ($MyInvocation.MyCommand.Path) {
  for ($i = 0; $i -lt $args.Count; $i++) {
    switch -regex ([string]$args[$i]) {
      '^-(Dir|Folder)$' { $lukeArgs.Dir = $args[++$i] }
      '^-Git$' { $lukeArgs.Git = $true }
      '^-(DryRun|dry-run|-dry-run)$' { $lukeArgs.DryRun = $true }
      '^-(Yes|y|-yes)$' { $lukeArgs.Yes = $true }
      '^-Version$' { $lukeArgs.Version = $args[++$i] }
      '^-(h|help|-help|\?)$' { Write-Host 'install.ps1 [-Dir <folder>] [-Git] [-DryRun] [-Yes] [-Version x.y.z]'; return }
    }
  }
}
$lukeCode = Install-Luke @lukeArgs
if ($MyInvocation.MyCommand.Path) { exit $lukeCode }
