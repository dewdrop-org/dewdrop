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

function Install-AgentSkills([string]$Directory) {
    $source = Join-Path $Directory "skills/dewdrop-language"
    if ($NoSkills -or !(Test-Path -LiteralPath (Join-Path $source "SKILL.md") -PathType Leaf)) {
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
    $InstallDir = [IO.Path]::GetFullPath($InstallDir).TrimEnd('\', '/')
    $parentDir = Split-Path -Parent $InstallDir
    if ($parentDir -and -not (Test-Path -LiteralPath $parentDir)) {
        New-Item -ItemType Directory -Path $parentDir -Force | Out-Null
    }
    $transaction = "$InstallDir.install-lock"
    New-Item -ItemType Directory -Path $transaction | Out-Null
    $rawStage = Join-Path $transaction "extract"
    $stageDir = Join-Path $transaction "stage"
    $backup = Join-Path $transaction "previous"
    $installedCandidate = $false
    try {
        Expand-Archive -LiteralPath $archivePath -DestinationPath $rawStage
        if (Test-Path -LiteralPath (Join-Path $rawStage "dewdrop.exe") -PathType Leaf) {
            Move-Item -LiteralPath $rawStage -Destination $stageDir
        } else {
            $nested = Get-ChildItem -LiteralPath $rawStage -Directory | Where-Object {
                Test-Path -LiteralPath (Join-Path $_.FullName "dewdrop.exe") -PathType Leaf
            } | Select-Object -First 1
            if ($nested) {
                Move-Item -LiteralPath $nested.FullName -Destination $stageDir
                Remove-Item -LiteralPath $rawStage -Recurse -Force
            } else {
                Move-Item -LiteralPath $rawStage -Destination $stageDir
            }
        }
        Test-CompilerInstallation $stageDir
        if (Test-Path -LiteralPath $InstallDir) {
            Move-Item -LiteralPath $InstallDir -Destination $backup
        }
        Move-Item -LiteralPath $stageDir -Destination $InstallDir
        $installedCandidate = $true
        Test-CompilerInstallation $InstallDir
    } catch {
        if ($installedCandidate) {
            Move-Item -LiteralPath $InstallDir -Destination $stageDir
        }
        if (Test-Path -LiteralPath $backup) {
            Move-Item -LiteralPath $backup -Destination $InstallDir
        }
        Remove-Item -LiteralPath $transaction -Recurse -Force
        throw
    }
    Remove-Item -LiteralPath $transaction -Recurse -Force
    Write-Ok "Installed and verified Dewdrop at $InstallDir"

    Install-AgentSkills $InstallDir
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
