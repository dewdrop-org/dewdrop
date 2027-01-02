# Dewdrop cross-platform installer for Windows (PowerShell 5.1 & PowerShell 7+).
#
# Usage:
#   irm https://dewdrop.sh/install.ps1 | iex
#
# Environment variable overrides (for `irm ... | iex`):
#   $env:DEW_VERSION = "v0.1.0"
#   $env:DEW_INSTALL_DIR = "$env:LOCALAPPDATA\Dewdrop"
#   $env:DEW_ARCHIVE = "C:\path\to\dewdrop-windows-x86_64.zip"
#   $env:DEW_NO_MODIFY_PATH = "1"
#   $env:DEW_NO_SKILLS = "1"
#   $env:NO_COLOR = "1"

[CmdletBinding()]
param(
    [string]$Version = $(if ($env:DEW_VERSION) { $env:DEW_VERSION } else { "latest" }),
    [string]$InstallDir = $(if ($env:DEW_INSTALL_DIR) { $env:DEW_INSTALL_DIR } else { Join-Path $env:LOCALAPPDATA "Dewdrop" }),
    [string]$Archive = $env:DEW_ARCHIVE,
    [string]$Repo = $(if ($env:DEW_REPO) { $env:DEW_REPO } else { "dewdrop-org/dewdrop" }),
    [switch]$FromSource = ($env:DEW_FROM_SOURCE -eq "1"),
    [switch]$NoModifyPath = ($env:DEW_NO_MODIFY_PATH -eq "1"),
    [switch]$NoSkills = ($env:DEW_NO_SKILLS -eq "1"),
    [switch]$SkipVerify = ($env:DEW_SKIP_VERIFY -eq "1")
)

$ErrorActionPreference = "Stop"
$ManifestName = ".dewdrop-manifest"

# Ensure TLS 1.2 on Windows PowerShell 5.1.
try {
    [Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12
} catch {
}

$UseColor = -not [bool]$env:NO_COLOR

function Write-Styled {
    param([string]$Text, [string]$Color = "Gray", [switch]$NoNewline)
    if ($UseColor) {
        Write-Host $Text -ForegroundColor $Color -NoNewline:$NoNewline
    } else {
        Write-Host $Text -NoNewline:$NoNewline
    }
}

function Write-Banner {
    Write-Host ""
    Write-Styled "    /\     " -Color Cyan -NoNewline
    Write-Styled "Dewdrop" -Color White -NoNewline
    Write-Styled " -- Self-Hosted AOT Compiler for Dew" -Color DarkGray
    Write-Styled "   /  \    " -Color Cyan -NoNewline
    Write-Styled "Direct-to-SSA * Zero GC * Native & WebAssembly" -Color DarkGray
    Write-Styled "  (    )   " -Color Blue -NoNewline
    Write-Styled "https://github.com/$Repo" -Color DarkGray
    Write-Styled "   ``--'    " -Color Blue
    Write-Host ""
}

function Write-Step([string]$Message) {
    Write-Styled "==> " -Color Cyan -NoNewline
    Write-Styled $Message -Color White
}

function Write-Info([string]$Message) {
    Write-Styled "    $Message" -Color DarkGray
}

function Write-Ok([string]$Message) {
    Write-Styled "  [ok] " -Color Green -NoNewline
    Write-Host $Message
}

function Write-Warn([string]$Message) {
    Write-Styled "  [!] " -Color Yellow -NoNewline
    Write-Host $Message
}

function Get-DewPlatform {
    $rawArch = $env:PROCESSOR_ARCHITEW6432
    if (-not $rawArch) { $rawArch = $env:PROCESSOR_ARCHITECTURE }
    switch -Regex ($rawArch) {
        "^(AMD64|x86_64|X64)$" { return "windows-x86_64" }
        "^(ARM64|aarch64)$"    { return "windows-aarch64" }
        default {
            throw "Unsupported Windows architecture: $rawArch"
        }
    }
}

function Resolve-ReleaseAsset {
    param([string]$Platform)

    $apiUrl = if ($Version -eq "latest") {
        "https://api.github.com/repos/$Repo/releases/latest"
    } else {
        "https://api.github.com/repos/$Repo/releases/tags/$Version"
    }

    $headers = @{
        "Accept"     = "application/vnd.github+json"
        "User-Agent" = "dewdrop-installer"
    }

    try {
        $release = Invoke-RestMethod -Uri $apiUrl -Headers $headers -Method Get
    } catch {
        return $null
    }

    $candidates = @("dewdrop-$Platform.zip")
    if ($Platform -eq "windows-aarch64") {
        # Windows 11 ARM64 can run the verified x86_64 compiler package transparently.
        $candidates += "dewdrop-windows-x86_64.zip"
    }

    foreach ($assetName in $candidates) {
        $match = $release.assets | Where-Object { $_.name -eq $assetName } | Select-Object -First 1
        if ($match) {
            $shaAsset = $release.assets | Where-Object { $_.name -eq "$assetName.sha256" } | Select-Object -First 1
            $sumsAsset = $release.assets | Where-Object { $_.name -eq "SHA256SUMS.txt" } | Select-Object -First 1
            return [PSCustomObject]@{
                Name         = $match.name
                Url          = $match.browser_download_url
                ChecksumUrl  = if ($shaAsset) { $shaAsset.browser_download_url } else { $null }
                SumsUrl      = if ($sumsAsset) { $sumsAsset.browser_download_url } else { $null }
            }
        }
    }
    return $null
}

function Add-UserPathEntry {
    param([string]$Directory)

    $userPath = [Environment]::GetEnvironmentVariable("Path", "User")
    $entries = @()
    if ($userPath) {
        $entries = $userPath -split ";" | Where-Object { $_ -and $_.Trim() -ne "" }
    }

    $normalized = $Directory.TrimEnd("\")
    $exists = $entries | Where-Object { $_.TrimEnd("\") -ieq $normalized }

    if ($exists) {
        Write-Ok "$Directory is already in your User PATH"
    } elseif ($NoModifyPath) {
        Write-Info "Skipped PATH modification (-NoModifyPath). Add manually: $Directory"
    } else {
        $updated = (@($Directory) + $entries) -join ";"
        [Environment]::SetEnvironmentVariable("Path", $updated, "User")
        Write-Ok "Added $Directory to your User PATH"
    }

    # Update current PowerShell session immediately.
    $sessionEntries = ($env:PATH -split ";") | Where-Object { $_ }
    if (-not ($sessionEntries | Where-Object { $_.TrimEnd("\") -ieq $normalized })) {
        $env:PATH = "$Directory;$env:PATH"
    }
}

function Get-ItemIfExists {
    param([string]$LiteralPath)
    try {
        return Get-Item -LiteralPath $LiteralPath -Force -ErrorAction Stop
    } catch [System.Management.Automation.ItemNotFoundException] {
        return $null
    } catch [System.IO.FileNotFoundException] {
        return $null
    } catch [System.IO.DirectoryNotFoundException] {
        return $null
    }
}

function Test-IsReparsePoint {
    param([System.IO.FileSystemInfo]$Item)
    return ($null -ne $Item) -and (($Item.Attributes -band [System.IO.FileAttributes]::ReparsePoint) -ne 0)
}

function ConvertTo-NormalizedInstallDir {
    param([string]$Path)
    if ([string]::IsNullOrWhiteSpace($Path)) {
        throw "Install directory must not be empty."
    }
    if (-not [System.IO.Path]::IsPathRooted($Path) -and $PWD.Provider.Name -eq "FileSystem") {
        $Path = Join-Path $PWD.ProviderPath $Path
    }
    $full = [System.IO.Path]::GetFullPath($Path)
    $root = [System.IO.Path]::GetPathRoot($full)
    $trimmed = $full.TrimEnd('\', '/')
    if ([string]::IsNullOrEmpty($trimmed) -or ($root -and ($trimmed -ieq $root.TrimEnd('\', '/')))) {
        throw "Refusing to install directly into root directory '$full'."
    }
    return $trimmed
}

function Test-DewRelPath {
    param([string]$RelPath, [string]$Source)
    if ([string]::IsNullOrEmpty($RelPath)) {
        throw "Invalid empty path in $Source."
    }
    if ($RelPath.IndexOf("`n") -ge 0 -or $RelPath.IndexOf("`r") -ge 0) {
        throw "Unsafe newline in $Source path."
    }
    if ($RelPath.StartsWith("#") -or $RelPath.StartsWith("/") -or $RelPath.StartsWith("\") -or $RelPath.EndsWith("/") -or $RelPath.EndsWith("\")) {
        throw "Unsafe relative path in ${Source}: $RelPath"
    }
    if ($RelPath.Contains(":") -or $RelPath.Contains("\") -or $RelPath.Contains("//")) {
        throw "Unsafe relative path in ${Source}: $RelPath"
    }
    foreach ($part in ($RelPath -split "/")) {
        if ($part -eq "" -or $part -eq "." -or $part -eq ".." -or $part.EndsWith(".") -or $part.EndsWith(" ")) {
            throw "Unsafe relative path in ${Source}: $RelPath"
        }
    }
    if ($RelPath -ieq $ManifestName) {
        throw "Reserved manifest path in ${Source}: $RelPath"
    }
}

function Assert-ManifestEntryValid {
    param([string]$TargetDir)
    $manifestItem = Get-ItemIfExists (Join-Path $TargetDir $ManifestName)
    if ($null -ne $manifestItem) {
        if ($manifestItem.PSIsContainer -or (Test-IsReparsePoint $manifestItem)) {
            throw "Invalid '$ManifestName' entry in '$TargetDir' (must be a regular file, not a symlink or directory)."
        }
    }
}

function Assert-InstallDestination {
    param([string]$TargetDir)
    $existing = Get-ItemIfExists $TargetDir
    if ($null -eq $existing) {
        return
    }
    if (-not (Test-Path -LiteralPath $TargetDir -PathType Container)) {
        throw "Install destination exists and is not a directory: '$TargetDir'."
    }
    try {
        $entries = @(Get-ChildItem -LiteralPath $TargetDir -Force)
    } catch {
        throw "Install destination '$TargetDir' is not an accessible directory: $($_.Exception.Message)"
    }
    Assert-ManifestEntryValid $TargetDir
    if ($entries.Count -gt 0) {
        $manifestItem = Get-ItemIfExists (Join-Path $TargetDir $ManifestName)
        $compilerItem = Get-ItemIfExists (Join-Path $TargetDir "dewdrop.exe")
        $hasManifest = ($null -ne $manifestItem) -and (-not $manifestItem.PSIsContainer) -and (-not (Test-IsReparsePoint $manifestItem))
        $hasLegacy = ($null -ne $compilerItem) -and (-not $compilerItem.PSIsContainer) -and (-not (Test-IsReparsePoint $compilerItem))
        if (-not $hasManifest -and -not $hasLegacy) {
            throw "Refusing to install into non-empty unmanaged directory '$TargetDir' (no existing Dewdrop installation found). Choose an empty or dedicated directory."
        }
    }
}

function Assert-AncestorsSafe {
    param(
        [string]$BaseDir,
        [string]$RelPath,
        [System.Collections.Generic.HashSet[string]]$ObsoleteSet,
        [bool]$AllowObsolete
    )
    $parts = $RelPath -split "/"
    if ($parts.Length -le 1) {
        return $false
    }
    $acc = ""
    for ($i = 0; $i -lt ($parts.Length - 1); $i++) {
        $acc = if ($acc) { "$acc/$($parts[$i])" } else { $parts[$i] }
        $fullAnc = Join-Path $BaseDir ($acc -replace "/", "\")
        $ancItem = Get-ItemIfExists $fullAnc
        if ($null -eq $ancItem) {
            continue
        }
        if (Test-IsReparsePoint $ancItem) {
            throw "Refusing to traverse symlinked directory '$fullAnc'."
        }
        if (-not $ancItem.PSIsContainer) {
            if ($AllowObsolete -and $null -ne $ObsoleteSet -and $ObsoleteSet.Contains($acc)) {
                return $true
            }
            throw "Refusing to overwrite non-directory '$fullAnc'."
        }
    }
    return $false
}

function Remove-EmptyAncestors {
    param([string]$BaseDir, [string]$RelPath)
    $parts = $RelPath -split "/"
    for ($i = $parts.Length - 2; $i -ge 0; $i--) {
        $acc = ($parts[0..$i]) -join "\"
        try {
            $dirPath = Join-Path $BaseDir $acc
            $dirItem = Get-ItemIfExists $dirPath
            if ($null -eq $dirItem -or -not $dirItem.PSIsContainer -or (Test-IsReparsePoint $dirItem)) {
                break
            }
            [System.IO.Directory]::Delete($dirPath, $false)
        } catch {
            break
        }
    }
}

function Test-CompilerInstallation([string]$Directory) {
    $smokeSrc = Join-Path $tempRoot "smoke.dew"
    $smokeOut = Join-Path $tempRoot "smoke.wasm"
    Set-Content -LiteralPath $smokeSrc -Value "pub fn main() -> U32 { 42 }" -Encoding Ascii

    $psi = New-Object System.Diagnostics.ProcessStartInfo
    $psi.FileName = Join-Path $Directory "dewdrop.exe"
    $psi.Arguments = "--target=wasm32-wasi `"$smokeSrc`""
    $psi.UseShellExecute = $false
    $psi.RedirectStandardOutput = $true
    $psi.RedirectStandardError = $true
    $psi.CreateNoWindow = $true

    $proc = [System.Diagnostics.Process]::Start($psi)
    try {
        $stderrTask = $proc.StandardError.ReadToEndAsync()
        $fs = [System.IO.File]::Create($smokeOut)
        try {
            $proc.StandardOutput.BaseStream.CopyTo($fs)
        } finally {
            $fs.Dispose()
        }
        $proc.WaitForExit()
        $stderr = $stderrTask.GetAwaiter().GetResult()
        if ($proc.ExitCode -ne 0 -or (Get-Item -LiteralPath $smokeOut).Length -eq 0) {
            $detail = if ($stderr) { ": $($stderr.Trim())" } else { "" }
            throw "Smoke compilation with dewdrop.exe failed (exit $($proc.ExitCode))$detail"
        }
    } finally {
        $proc.Dispose()
    }
}

function Install-AgentSkills([string]$Directory, [bool]$ShippedSkill = $false) {
    $source = Join-Path $Directory "skills/dewdrop-language"
    if ($NoSkills -or -not $ShippedSkill -or !(Test-Path -LiteralPath (Join-Path $source "SKILL.md") -PathType Leaf)) {
        return
    }
    $profileDir = if ($env:USERPROFILE) { $env:USERPROFILE } else { $HOME }
    $codexHome = if ($env:CODEX_HOME) { $env:CODEX_HOME } else { Join-Path $profileDir ".codex" }
    $claudeHome = if ($env:CLAUDE_CONFIG_DIR) { $env:CLAUDE_CONFIG_DIR } else { Join-Path $profileDir ".claude" }
    $gemini = Join-Path $profileDir ".gemini"
    $legacy = Join-Path $gemini "antigravity"
    $folders = @(
        if ((Test-Path -LiteralPath $codexHome -PathType Container) -or (Get-Command codex -ErrorAction SilentlyContinue)) {
            Join-Path $profileDir ".agents/skills"
            if (Test-Path -LiteralPath $codexHome -PathType Container) { Join-Path $codexHome "skills" }
        }
        if ((Test-Path -LiteralPath (Join-Path $gemini "config") -PathType Container) -or
            (Test-Path -LiteralPath $legacy -PathType Container) -or
            (Test-Path -LiteralPath (Join-Path $gemini "antigravity-cli") -PathType Container) -or
            (Get-Command agy,antigravity -ErrorAction SilentlyContinue)) {
            Join-Path $gemini "config/skills"
            if (Test-Path -LiteralPath $legacy -PathType Container) { Join-Path $legacy "skills" }
        }
        if ((Test-Path -LiteralPath $claudeHome -PathType Container) -or (Get-Command claude -ErrorAction SilentlyContinue)) {
            Join-Path $claudeHome "skills"
        }
    )
    foreach ($folder in $folders) {
        $destination = Join-Path $folder "dewdrop-language"
        try {
            if (Test-Path -LiteralPath $destination) {
                Write-Info "Keeping existing skill at $destination"
                continue
            }
            [IO.Directory]::CreateDirectory($folder) | Out-Null
            # Directory junctions follow upgrades without requiring Developer Mode.
            New-Item -ItemType Junction -Path $destination -Target $source | Out-Null
            Write-Ok "Linked Dew language skill at $destination"
        } catch {
            Write-Warn "Could not link $source at $destination. $_"
        }
    }
}

Write-Banner

$platform = Get-DewPlatform
Write-Step "Detected platform: $platform"

$InstallDir = ConvertTo-NormalizedInstallDir $InstallDir
Assert-InstallDestination $InstallDir

$tempRoot = Join-Path ([System.IO.Path]::GetTempPath()) ("dewdrop-install-" + [Guid]::NewGuid().ToString("N"))
New-Item -ItemType Directory -Path $tempRoot -Force | Out-Null

try {
    $archivePath = $null

    if ($Archive) {
        if (-not (Test-Path -LiteralPath $Archive -PathType Leaf)) {
            throw "Archive not found: $Archive"
        }
        $archivePath = (Resolve-Path -LiteralPath $Archive).Path
        Write-Info "Using local archive: $archivePath"
    } elseif ($FromSource) {
        foreach ($tool in @("git", "just", "python")) {
            if (-not (Get-Command $tool -ErrorAction SilentlyContinue)) {
                throw "'$tool' is required for -FromSource."
            }
        }
        $repoDir = Join-Path $tempRoot "repo"
        Write-Step "Cloning $Repo from GitHub"
        & git clone --depth 1 "https://github.com/$Repo.git" $repoDir
        if ($LASTEXITCODE -ne 0) { throw "git clone failed" }

        $targetArch = $platform -replace '^[^-]+-', ''
        Write-Step "Building self-hosted Dewdrop compiler ($platform)"
        Push-Location $repoDir
        try {
            $env:SELF_HOST_PLATFORM = $platform
            & just self-host
            if ($LASTEXITCODE -ne 0) { throw "just self-host failed" }
            & just dewlink dew dewtest dewbench dewdis
            if ($LASTEXITCODE -ne 0) { throw "building native Windows tools failed" }
            & build/dew.exe build --no-auto-stdlib "--target=$targetArch" --os=windows -o build/dewfmt.exe '@tooling/fmt/sources_portable.txt'
            if ($LASTEXITCODE -ne 0) { throw "building native Windows dewfmt failed" }
            $archivePath = Join-Path $tempRoot "dewdrop-$platform.zip"
            & python scripts/package_release.py build/dewdrop-dew.exe $archivePath --windows --native-cli build/dew.exe --allow-missing-dewpkg
            if ($LASTEXITCODE -ne 0) { throw "package_release.py failed" }
        } finally {
            Pop-Location
        }
    } else {
        Write-Step "Looking up Dewdrop release ($Version) for $platform"
        $asset = Resolve-ReleaseAsset -Platform $platform
        if (-not $asset) {
            Write-Warn "No prebuilt GitHub release asset found for $platform ($Version)."
            Write-Info "To install from a local CI package archive:"
            Write-Info "  `$env:DEW_ARCHIVE = 'C:\path\to\dewdrop-windows-x86_64.zip'"
            Write-Info "  irm https://dewdrop.sh/install.ps1 | iex"
            Write-Info "Or build from source (requires git, just, python, clang/lld):"
            Write-Info "  `$env:DEW_FROM_SOURCE = '1'; irm https://dewdrop.sh/install.ps1 | iex"
            exit 1
        }

        $archivePath = Join-Path $tempRoot $asset.Name
        Write-Info "Downloading $($asset.Url)"
        Invoke-WebRequest -Uri $asset.Url -OutFile $archivePath -UseBasicParsing

        if ($SkipVerify) {
            Write-Warn "Skipping SHA-256 verification because -SkipVerify / DEW_SKIP_VERIFY=1 was requested."
        } else {
            $expected = $null
            if ($asset.ChecksumUrl) {
                try {
                    $shaFile = Join-Path $tempRoot "$($asset.Name).sha256"
                    Invoke-WebRequest -Uri $asset.ChecksumUrl -OutFile $shaFile -UseBasicParsing
                    $shaText = [System.IO.File]::ReadAllText($shaFile, [System.Text.Encoding]::UTF8)
                    $candidate = ($shaText.Trim() -split "\s+")[0].Trim()
                    if ($candidate -match '^[0-9a-fA-F]{64}$') {
                        $expected = $candidate
                    }
                } catch {
                    $expected = $null
                }
            }
            if (-not $expected -and $asset.SumsUrl) {
                $sumsFile = Join-Path $tempRoot "SHA256SUMS.txt"
                Invoke-WebRequest -Uri $asset.SumsUrl -OutFile $sumsFile -UseBasicParsing
                $sumsText = [System.IO.File]::ReadAllText($sumsFile, [System.Text.Encoding]::UTF8)
                foreach ($line in ($sumsText -split "`r?`n")) {
                    $parts = $line.Trim() -split "\s+"
                    if ($parts.Length -ge 2 -and ($parts[1] -eq $asset.Name -or $parts[1] -eq ("*" + $asset.Name))) {
                        $candidate = $parts[0].Trim()
                        if ($candidate -match '^[0-9a-fA-F]{64}$') {
                            $expected = $candidate
                            break
                        }
                    }
                }
            }
            if (-not $expected) {
                throw "No valid SHA-256 checksum found for $($asset.Name); aborting download (pass -SkipVerify or set DEW_SKIP_VERIFY=1 to override)."
            }
            $actual = (Get-FileHash -LiteralPath $archivePath -Algorithm SHA256).Hash
            if ($actual -ine $expected) {
                throw "Checksum mismatch for $($asset.Name): expected $expected, got $actual"
            }
            Write-Ok "SHA-256 checksum verified"
        }
    }

    Write-Step "Extracting Dewdrop into $InstallDir"
    $InstallDir = ConvertTo-NormalizedInstallDir $InstallDir
    Assert-InstallDestination $InstallDir

    $parentDir = Split-Path -Parent $InstallDir
    if ($parentDir -and -not (Test-Path -LiteralPath $parentDir)) {
        [System.IO.Directory]::CreateDirectory($parentDir) | Out-Null
    }
    $transaction = "$InstallDir.install-lock"
    try {
        New-Item -ItemType Directory -Path $transaction | Out-Null
    } catch {
        throw "Cannot start upgrade; check '$transaction' for an unfinished installation."
    }

    $rawStage = Join-Path $transaction "extract"
    $stageDir = Join-Path $transaction "stage"
    $backupDir = Join-Path $transaction "backup"
    $createdInstallDir = $false
    $swapping = $false
    $committed = $false
    $archiveHasSkill = $false
    $backedUpFiles = New-Object 'System.Collections.Generic.List[string]'
    $installedFiles = New-Object 'System.Collections.Generic.List[string]'
    $createdDirs = New-Object 'System.Collections.Generic.List[string]'
    $obsoleteFiles = New-Object 'System.Collections.Generic.List[string]'
    $caseAliasFiles = New-Object 'System.Collections.Generic.List[string]'

    try {
        Assert-InstallDestination $InstallDir
        [System.IO.Directory]::CreateDirectory($backupDir) | Out-Null

        Expand-Archive -LiteralPath $archivePath -DestinationPath $rawStage
        $rawCompiler = Get-ItemIfExists (Join-Path $rawStage "dewdrop.exe")
        if ($null -ne $rawCompiler -and -not $rawCompiler.PSIsContainer -and -not (Test-IsReparsePoint $rawCompiler)) {
            Move-Item -LiteralPath $rawStage -Destination $stageDir
        } else {
            $nested = Get-ChildItem -LiteralPath $rawStage -Directory -Force | Where-Object {
                if (Test-IsReparsePoint $_) { return $false }
                $cand = Get-ItemIfExists (Join-Path $_.FullName "dewdrop.exe")
                return ($null -ne $cand) -and (-not $cand.PSIsContainer) -and (-not (Test-IsReparsePoint $cand))
            } | Select-Object -First 1
            if ($nested) {
                Move-Item -LiteralPath $nested.FullName -Destination $stageDir
                Remove-Item -LiteralPath $rawStage -Recurse -Force
            } else {
                Move-Item -LiteralPath $rawStage -Destination $stageDir
            }
        }

        $stagedCompiler = Get-ItemIfExists (Join-Path $stageDir "dewdrop.exe")
        if ($null -eq $stagedCompiler -or $stagedCompiler.PSIsContainer -or (Test-IsReparsePoint $stagedCompiler)) {
            throw "Archive is missing the 'dewdrop.exe' compiler binary."
        }

        $stagePrefix = ([System.IO.Path]::GetFullPath($stageDir)).TrimEnd('\', '/') + [System.IO.Path]::DirectorySeparatorChar
        $newFileList = New-Object 'System.Collections.Generic.List[string]'
        $newFileSet = New-Object 'System.Collections.Generic.HashSet[string]' -ArgumentList ([System.StringComparer]::OrdinalIgnoreCase)
        $newExactSet = New-Object 'System.Collections.Generic.HashSet[string]' -ArgumentList ([System.StringComparer]::Ordinal)
        foreach ($entry in @(Get-ChildItem -LiteralPath $stageDir -Recurse -Force)) {
            if (Test-IsReparsePoint $entry) {
                throw "Archive contains unsupported symlink or reparse point: $($entry.FullName)"
            }
            if ($entry.PSIsContainer) {
                continue
            }
            $fullEntry = [System.IO.Path]::GetFullPath($entry.FullName)
            if (-not $fullEntry.StartsWith($stagePrefix, [System.StringComparison]::OrdinalIgnoreCase)) {
                throw "Staged entry escapes staging directory: $fullEntry"
            }
            $rel = $fullEntry.Substring($stagePrefix.Length).Replace('\', '/')
            Test-DewRelPath $rel "archive"
            if ($newFileSet.Add($rel)) {
                $null = $newExactSet.Add($rel)
                $newFileList.Add($rel)
            }
        }
        $newFiles = @($newFileList | Sort-Object)
        if ($newFiles.Count -eq 0) {
            throw "Archive contains no installable files."
        }

        $archiveHasSkill = $newFileSet.Contains("skills/dewdrop-language/SKILL.md")
        Test-CompilerInstallation $stageDir

        $installPrefix = ([System.IO.Path]::GetFullPath($InstallDir)).TrimEnd('\', '/') + [System.IO.Path]::DirectorySeparatorChar
        $hasOldManifest = $false
        $oldFiles = New-Object 'System.Collections.Generic.List[string]'
        $oldExactSet = New-Object 'System.Collections.Generic.HashSet[string]' -ArgumentList ([System.StringComparer]::Ordinal)
        $manifestPath = Join-Path $InstallDir $ManifestName
        if (Test-Path -LiteralPath $InstallDir -PathType Container) {
            Assert-ManifestEntryValid $InstallDir
            $manifestItem = Get-ItemIfExists $manifestPath
        } else {
            $manifestItem = $null
        }
        if ($null -ne $manifestItem -and -not $manifestItem.PSIsContainer -and -not (Test-IsReparsePoint $manifestItem)) {
            $hasOldManifest = $true
            $manifestRawLines = [System.IO.File]::ReadAllLines($manifestPath, [System.Text.Encoding]::UTF8)
            if ($manifestRawLines.Length -eq 0 -or $manifestRawLines[0].TrimEnd("`r") -cne "# dewdrop-install-manifest v1") {
                $badHeader = if ($manifestRawLines.Length -gt 0) { $manifestRawLines[0].TrimEnd("`r") } else { "<empty>" }
                throw "Unsupported or corrupt existing manifest header: $badHeader"
            }
            for ($li = 1; $li -lt $manifestRawLines.Length; $li++) {
                $line = $manifestRawLines[$li].TrimEnd("`r")
                if ([string]::IsNullOrEmpty($line) -or $line.StartsWith("#")) {
                    continue
                }
                Test-DewRelPath $line "existing manifest"
                $fullManifestTarget = [System.IO.Path]::GetFullPath((Join-Path $InstallDir ($line -replace "/", "\")))
                if (-not $fullManifestTarget.StartsWith($installPrefix, [System.StringComparison]::OrdinalIgnoreCase)) {
                    throw "Existing manifest entry escapes install directory: $line"
                }
                if ($oldExactSet.Add($line)) {
                    $oldFiles.Add($line)
                }
            }
        }

        $obsoleteSet = New-Object 'System.Collections.Generic.HashSet[string]' -ArgumentList ([System.StringComparer]::OrdinalIgnoreCase)
        foreach ($rel in $oldFiles) {
            if (-not $newExactSet.Contains($rel)) {
                $null = $obsoleteSet.Add($rel)
                $obsoleteFiles.Add($rel)
            }
        }

        if (Test-Path -LiteralPath $InstallDir -PathType Container) {
            foreach ($rel in $newFiles) {
                $ancestorIsObsoleteFile = Assert-AncestorsSafe -BaseDir $InstallDir -RelPath $rel -ObsoleteSet $obsoleteSet -AllowObsolete $true
                if ($ancestorIsObsoleteFile) {
                    continue
                }
                $targetPath = Join-Path $InstallDir ($rel -replace "/", "\")
                $targetItem = Get-ItemIfExists $targetPath
                if ($null -ne $targetItem) {
                    if (Test-IsReparsePoint $targetItem) {
                        throw "Refusing to overwrite symlink '$targetPath'."
                    }
                    if ($targetItem.PSIsContainer) {
                        throw "Refusing to overwrite directory '$targetPath' with a file."
                    }
                    if ($hasOldManifest) {
                        if (-not $oldExactSet.Contains($rel)) {
                            if ($obsoleteSet.Contains($rel)) {
                                $caseAliasFiles.Add($rel)
                            } else {
                                throw "Refusing to overwrite unmanaged existing file '$targetPath'."
                            }
                        }
                    } elseif ($rel -cne "dewdrop.exe") {
                        throw "Refusing to overwrite unmanaged existing file '$targetPath' during legacy pre-manifest upgrade (no '$ManifestName' to establish ownership). Move or remove colliding files or install into a fresh directory."
                    }
                }
            }
            foreach ($rel in $obsoleteFiles) {
                $null = Assert-AncestorsSafe -BaseDir $InstallDir -RelPath $rel -ObsoleteSet $obsoleteSet -AllowObsolete $false
            }
        }

        if (-not (Test-Path -LiteralPath $InstallDir)) {
            [System.IO.Directory]::CreateDirectory($InstallDir) | Out-Null
            $createdInstallDir = $true
        }
        $swapping = $true

        if ($hasOldManifest) {
            $bakManifest = Join-Path $backupDir $ManifestName
            $backedUpFiles.Add($ManifestName)
            Move-Item -LiteralPath $manifestPath -Destination $bakManifest -Force
        }

        foreach ($rel in $obsoleteFiles) {
            $relWin = $rel -replace "/", "\"
            $srcPath = Join-Path $InstallDir $relWin
            $srcItem = Get-ItemIfExists $srcPath
            if ($null -ne $srcItem -and -not $srcItem.PSIsContainer -and -not (Test-IsReparsePoint $srcItem)) {
                $bakPath = Join-Path $backupDir $relWin
                $bakParent = Split-Path -Parent $bakPath
                if ($bakParent -and -not (Test-Path -LiteralPath $bakParent)) {
                    [System.IO.Directory]::CreateDirectory($bakParent) | Out-Null
                }
                $backedUpFiles.Add($rel)
                Move-Item -LiteralPath $srcPath -Destination $bakPath -Force
            }
        }

        foreach ($rel in $caseAliasFiles) {
            $aliasPath = Join-Path $InstallDir ($rel -replace "/", "\")
            if ($null -ne (Get-ItemIfExists $aliasPath)) {
                throw "Refusing to overwrite unmanaged hard link or existing file '$aliasPath'."
            }
        }

        foreach ($rel in $newFiles) {
            $parts = $rel -split "/"
            if ($parts.Length -gt 1) {
                $acc = ""
                for ($i = 0; $i -lt ($parts.Length - 1); $i++) {
                    $acc = if ($acc) { "$acc/$($parts[$i])" } else { $parts[$i] }
                    $dirPath = Join-Path $InstallDir ($acc -replace "/", "\")
                    if (-not (Test-Path -LiteralPath $dirPath -PathType Container)) {
                        $createdDirs.Add($acc)
                        [System.IO.Directory]::CreateDirectory($dirPath) | Out-Null
                    }
                }
            }
            $relWin = $rel -replace "/", "\"
            $dstPath = Join-Path $InstallDir $relWin
            $dstItem = Get-ItemIfExists $dstPath
            if ($null -ne $dstItem) {
                $bakPath = Join-Path $backupDir $relWin
                $bakParent = Split-Path -Parent $bakPath
                if ($bakParent -and -not (Test-Path -LiteralPath $bakParent)) {
                    [System.IO.Directory]::CreateDirectory($bakParent) | Out-Null
                }
                $backedUpFiles.Add($rel)
                Move-Item -LiteralPath $dstPath -Destination $bakPath -Force
            }
            $installedFiles.Add($rel)
            Move-Item -LiteralPath (Join-Path $stageDir $relWin) -Destination $dstPath -Force
        }

        if ($null -ne (Get-ItemIfExists $manifestPath)) {
            throw "Unexpected existing '$ManifestName' in '$InstallDir' before manifest commit."
        }
        $manifestStaged = Join-Path $transaction "manifest-staged"
        $manifestLines = @("# dewdrop-install-manifest v1") + $newFiles
        [System.IO.File]::WriteAllLines($manifestStaged, [string[]]$manifestLines, (New-Object System.Text.UTF8Encoding($false)))
        $installedFiles.Add($ManifestName)
        Move-Item -LiteralPath $manifestStaged -Destination $manifestPath -Force

        Test-CompilerInstallation $InstallDir
        $committed = $true

        foreach ($rel in $obsoleteFiles) {
            Remove-EmptyAncestors $InstallDir $rel
        }
    } finally {
        $rollbackOk = $true
        if ($swapping -and -not $committed) {
            foreach ($rel in $installedFiles) {
                $relWin = $rel -replace "/", "\"
                try {
                    $instPath = Join-Path $InstallDir $relWin
                    $instItem = Get-ItemIfExists $instPath
                    if ($null -ne $instItem -and -not $instItem.PSIsContainer) {
                        Remove-Item -LiteralPath $instPath -Force
                    }
                } catch {
                    $rollbackOk = $false
                }
            }
            for ($i = $createdDirs.Count - 1; $i -ge 0; $i--) {
                try {
                    $dirPath = Join-Path $InstallDir ($createdDirs[$i] -replace "/", "\")
                    $dirItem = Get-ItemIfExists $dirPath
                    if ($null -ne $dirItem -and $dirItem.PSIsContainer -and -not (Test-IsReparsePoint $dirItem)) {
                        [System.IO.Directory]::Delete($dirPath, $false)
                    }
                } catch {
                }
            }
            foreach ($rel in $backedUpFiles) {
                $relWin = $rel -replace "/", "\"
                try {
                    $bakPath = Join-Path $backupDir $relWin
                    $dstPath = Join-Path $InstallDir $relWin
                    if (Test-Path -LiteralPath $bakPath) {
                        $existingDst = Get-ItemIfExists $dstPath
                        if ($null -ne $existingDst) {
                            Write-Warn "Rollback cannot restore '$dstPath': destination still exists."
                            $rollbackOk = $false
                        } else {
                            $dstParent = Split-Path -Parent $dstPath
                            if ($dstParent -and -not (Test-Path -LiteralPath $dstParent)) {
                                [System.IO.Directory]::CreateDirectory($dstParent) | Out-Null
                            }
                            Move-Item -LiteralPath $bakPath -Destination $dstPath -Force
                        }
                    }
                } catch {
                    $rollbackOk = $false
                }
            }
            if ($createdInstallDir) {
                try {
                    $rootItem = Get-ItemIfExists $InstallDir
                    if ($null -ne $rootItem -and $rootItem.PSIsContainer -and -not (Test-IsReparsePoint $rootItem)) {
                        [System.IO.Directory]::Delete($InstallDir, $false)
                    }
                } catch {
                }
            }
        }
        if ($rollbackOk) {
            try {
                if (Test-Path -LiteralPath $transaction) {
                    Remove-Item -LiteralPath $transaction -Recurse -Force
                }
            } catch {
                Write-Warn "Could not remove install lock directory '$transaction': $($_.Exception.Message)"
            }
        } else {
            Write-Warn "Rollback encountered an error; backup files preserved in $transaction"
        }
    }
    Write-Ok "Installed and verified Dewdrop at $InstallDir"

    Install-AgentSkills -Directory $InstallDir -ShippedSkill $archiveHasSkill
    Add-UserPathEntry -Directory $InstallDir

    $missingTools = @()
    foreach ($t in @("clang", "wasmtime")) {
        if (-not (Get-Command $t -ErrorAction SilentlyContinue)) {
            $missingTools += $t
        }
    }
    if ($missingTools.Count -gt 0) {
        Write-Info ("Optional tools for linking/testing not yet on PATH: " + ($missingTools -join ", "))
    }

    Write-Host ""
    Write-Styled "  Dewdrop is installed!" -Color Green
    Write-Styled "  Try it now:  " -Color DarkGray -NoNewline
    Write-Host "dew --help"
    Write-Styled "  Run tests:   " -Color DarkGray -NoNewline
    Write-Host "dew test"
    Write-Host ""
} finally {
    if (Test-Path -LiteralPath $tempRoot) {
        Remove-Item -LiteralPath $tempRoot -Recurse -Force -ErrorAction SilentlyContinue
    }
}
