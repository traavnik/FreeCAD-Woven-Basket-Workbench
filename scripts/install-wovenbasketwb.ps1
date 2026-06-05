<#
.SYNOPSIS
Update this cloned repository and install WovenBasketWB into FreeCAD's Mod folder.

.DESCRIPTION
Run this script from a manually cloned repository. It fetches updates from the
repository's `origin`, checks out the requested ref, re-runs itself once if the
script changed during that update, and copies only the WovenBasketWB folder into
FreeCAD's user Mod directory.

With the default Ref="latest", the newest Git tag is treated as the latest
release. If there are no tags, the remote default branch is used. Use
Ref="current" to fast-forward the currently checked-out branch instead.

.EXAMPLE
.\scripts\install-wovenbasketwb.ps1

.EXAMPLE
.\scripts\install-wovenbasketwb.ps1 -Ref current

.EXAMPLE
.\scripts\install-wovenbasketwb.ps1 -Ref main
#>

[CmdletBinding()]
param(
    [string]$Ref = "latest",
    [string]$FreeCadModDir = (Join-Path $env:APPDATA "FreeCAD\v1-1\Mod"),
    [switch]$SkipSelfRestart
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$WorkbenchName = "WovenBasketWB"

function Write-Step {
    param([string]$Message)
    Write-Host "WovenBasketWB: $Message"
}

function Invoke-Git {
    & git @args
    if ($LASTEXITCODE -ne 0) {
        throw "git $($args -join ' ') failed with exit code $LASTEXITCODE."
    }
}

function Get-RepoRoot {
    param([string]$StartDir)

    $root = (& git -C $StartDir rev-parse --show-toplevel)
    if ($LASTEXITCODE -ne 0 -or -not $root) {
        throw "This script must be run from inside a cloned Git repository."
    }
    return [System.IO.Path]::GetFullPath(($root | Select-Object -First 1))
}

function Test-HasOrigin {
    param([string]$RepoDir)

    & git -C $RepoDir remote get-url origin *> $null
    return $LASTEXITCODE -eq 0
}

function Get-RemoteDefaultBranch {
    param([string]$RepoDir)

    & git -C $RepoDir remote set-head origin -a 2>$null | Out-Null
    $head = (& git -C $RepoDir symbolic-ref --short refs/remotes/origin/HEAD 2>$null)
    if ($head) {
        return (($head | Select-Object -First 1) -replace '^origin/', '')
    }
    return "main"
}

function Test-GitRef {
    param(
        [string]$RepoDir,
        [string]$RefName
    )

    & git -C $RepoDir rev-parse --verify --quiet $RefName *> $null
    return $LASTEXITCODE -eq 0
}

function Checkout-And-PullBranch {
    param(
        [string]$RepoDir,
        [string]$BranchName
    )

    if (Test-GitRef -RepoDir $RepoDir -RefName "refs/heads/$BranchName") {
        Invoke-Git -C $RepoDir checkout $BranchName
    }
    else {
        Invoke-Git -C $RepoDir checkout -B $BranchName "origin/$BranchName"
    }
    Invoke-Git -C $RepoDir pull --ff-only origin $BranchName
}

function Resolve-InstallRef {
    param(
        [string]$RepoDir,
        [string]$RequestedRef
    )

    if ($RequestedRef -eq "latest") {
        $tag = (& git -C $RepoDir for-each-ref --sort=-creatordate --format="%(refname:short)" refs/tags | Select-Object -First 1)
        if ($LASTEXITCODE -ne 0) {
            throw "Could not inspect Git tags."
        }
        if ($tag) {
            return @{
                CheckoutRef = "refs/tags/$tag"
                Label = $tag
                PullBranch = $false
            }
        }

        $defaultRef = Get-RemoteDefaultBranch -RepoDir $RepoDir
        return @{
            CheckoutRef = $defaultRef
            Label = $defaultRef
            PullBranch = $true
        }
    }

    if ($RequestedRef -eq "current") {
        $branch = (& git -C $RepoDir branch --show-current)
        if ($LASTEXITCODE -ne 0) {
            throw "Could not determine the current Git branch."
        }
        $branch = ($branch | Select-Object -First 1)
        if (-not $branch) {
            $defaultRef = Get-RemoteDefaultBranch -RepoDir $RepoDir
            return @{
                CheckoutRef = $defaultRef
                Label = $defaultRef
                PullBranch = $true
            }
        }

        return @{
            CheckoutRef = $branch
            Label = $branch
            PullBranch = $true
        }
    }

    if (Test-GitRef -RepoDir $RepoDir -RefName "refs/remotes/origin/$RequestedRef") {
        return @{
            CheckoutRef = $RequestedRef
            Label = $RequestedRef
            PullBranch = $true
        }
    }

    return @{
        CheckoutRef = $RequestedRef
        Label = $RequestedRef
        PullBranch = $false
    }
}

function Get-FullPath {
    param([string]$Path)
    return [System.IO.Path]::GetFullPath($Path)
}

function Test-IsInsideDirectory {
    param(
        [string]$ChildPath,
        [string]$ParentPath
    )

    $child = Get-FullPath $ChildPath
    $parent = (Get-FullPath $ParentPath).TrimEnd([System.IO.Path]::DirectorySeparatorChar)
    return $child.StartsWith(
        $parent + [System.IO.Path]::DirectorySeparatorChar,
        [System.StringComparison]::OrdinalIgnoreCase
    )
}

function Remove-ExistingInstall {
    param(
        [string]$InstallDir,
        [string]$ModDir
    )

    if (-not (Test-Path -LiteralPath $InstallDir)) {
        return
    }
    if (-not (Test-IsInsideDirectory -ChildPath $InstallDir -ParentPath $ModDir)) {
        throw "Refusing to remove path outside FreeCAD Mod directory: $InstallDir"
    }

    $item = Get-Item -LiteralPath $InstallDir -Force
    if (($item.Attributes -band [System.IO.FileAttributes]::ReparsePoint) -ne 0) {
        throw "Existing install path is a reparse point. Remove it manually before running this installer: $InstallDir"
    }

    Remove-Item -LiteralPath $item.FullName -Recurse -Force
}

function Restart-SelfIfChanged {
    param(
        [string]$ScriptPath,
        [string]$OriginalHash,
        [string]$RequestedRef,
        [string]$TargetModDir
    )

    if ($SkipSelfRestart) {
        return
    }
    if (-not (Test-Path -LiteralPath $ScriptPath)) {
        return
    }

    $newHash = (Get-FileHash -LiteralPath $ScriptPath -Algorithm SHA256).Hash
    if ($newHash -eq $OriginalHash) {
        return
    }

    Write-Step "installer script changed during update; restarting updated script"
    $powerShellExe = (Get-Process -Id $PID).Path
    & $powerShellExe -NoProfile -ExecutionPolicy Bypass -File $ScriptPath `
        -Ref $RequestedRef `
        -FreeCadModDir $TargetModDir `
        -SkipSelfRestart
    exit $LASTEXITCODE
}

$gitVersion = (& git --version)
if ($LASTEXITCODE -ne 0) {
    throw "Git is required but was not found on PATH."
}
Write-Step $gitVersion

$scriptPath = [System.IO.Path]::GetFullPath($PSCommandPath)
$scriptHash = (Get-FileHash -LiteralPath $scriptPath -Algorithm SHA256).Hash
$scriptDir = Split-Path -Parent $scriptPath
$repoRoot = Get-RepoRoot -StartDir $scriptDir

if (-not (Test-HasOrigin -RepoDir $repoRoot)) {
    throw "This repository has no 'origin' remote. Add one before running the installer."
}

Write-Step "updating repository at $repoRoot"
Invoke-Git -C $repoRoot fetch --tags --prune origin

$resolved = Resolve-InstallRef -RepoDir $repoRoot -RequestedRef $Ref
Write-Step "using $($resolved["Label"])"

if ($resolved["PullBranch"]) {
    Checkout-And-PullBranch -RepoDir $repoRoot -BranchName $resolved["CheckoutRef"]
}
else {
    Invoke-Git -C $repoRoot checkout --force $resolved["CheckoutRef"]
}

Restart-SelfIfChanged `
    -ScriptPath $scriptPath `
    -OriginalHash $scriptHash `
    -RequestedRef $Ref `
    -TargetModDir $FreeCadModDir

$sourceDir = Join-Path $repoRoot $WorkbenchName
if (-not (Test-Path -LiteralPath $sourceDir)) {
    throw "Repository does not contain a $WorkbenchName folder at the selected ref."
}

New-Item -ItemType Directory -Force -Path $FreeCadModDir | Out-Null
$installDir = Join-Path $FreeCadModDir $WorkbenchName

Write-Step "installing only $WorkbenchName into $installDir"
Remove-ExistingInstall -InstallDir $installDir -ModDir $FreeCadModDir
Copy-Item -LiteralPath $sourceDir -Destination $installDir -Recurse

Write-Step "done. Restart FreeCAD to load the installed workbench."
