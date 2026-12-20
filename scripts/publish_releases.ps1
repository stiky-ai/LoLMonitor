[CmdletBinding(SupportsShouldProcess = $true, ConfirmImpact = 'Medium')]
param(
    [Parameter(Mandatory = $true)]
    [ValidateNotNullOrEmpty()]
    [string[]]$Tags
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

$script:RepositoryRoot = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path

function Invoke-Git {
    param(
        [Parameter(Mandatory = $true)]
        [string[]]$Arguments
    )

    $ErrorActionPreference = 'Continue'
    $output = & git -C $script:RepositoryRoot @Arguments 2>&1
    $exitCode = $LASTEXITCODE
    if ($exitCode -ne 0) {
        $details = ($output | ForEach-Object { "$_" }) -join [Environment]::NewLine
        throw "git $($Arguments -join ' ') failed with exit code $exitCode. $details"
    }

    return $output
}

function Test-GitAncestor {
    param(
        [Parameter(Mandatory = $true)]
        [string]$Commit,
        [Parameter(Mandatory = $true)]
        [string]$BranchCommit
    )

    $ErrorActionPreference = 'Continue'
    & git -C $script:RepositoryRoot merge-base --is-ancestor $Commit $BranchCommit 2>$null
    return ($LASTEXITCODE -eq 0)
}

if (-not (Get-Command git -ErrorAction SilentlyContinue)) {
    throw 'Git was not found on PATH.'
}

$currentBranch = [string](Invoke-Git @('branch', '--show-current') | Select-Object -First 1)
if ($currentBranch -cne 'main') {
    throw "Check out main before publishing tags (current branch: '$currentBranch')."
}

$worktreeChanges = Invoke-Git @('status', '--porcelain', '--untracked-files=all')
if ($worktreeChanges) {
    throw 'The worktree is not clean. Commit or otherwise resolve the changes before publishing.'
}

$headCommit = [string](Invoke-Git @('rev-parse', 'HEAD') | Select-Object -First 1)
$remoteMainLines = Invoke-Git @('ls-remote', '--heads', 'origin', 'refs/heads/main')
if (-not $remoteMainLines) {
    throw 'Could not find origin/main. Confirm origin is reachable and the remote main branch exists.'
}

$remoteMainParts = ([string]($remoteMainLines | Select-Object -First 1)) -split '\s+'
$remoteMainCommit = $remoteMainParts[0]
if ($headCommit -cne $remoteMainCommit) {
    throw 'Local main must be pushed and exactly match origin/main before publishing.'
}

$tagPattern = '\A(?:v|LoLMastery-v|ChampSelectPull-v|LoLRandomSkin-v|TFTRandomSkin-v)\d+\.\d+\.\d+(?:-[0-9A-Za-z.-]+)?\z'
$validatedTags = New-Object 'System.Collections.Generic.List[string]'

foreach ($tag in $Tags) {
    if (-not [regex]::IsMatch($tag, $tagPattern)) {
        throw "Unsupported release tag format: '$tag'."
    }
    if ($validatedTags.Contains($tag)) {
        throw "Duplicate release tag: '$tag'."
    }

    $tagCommit = [string](Invoke-Git @('rev-parse', '--verify', "refs/tags/$tag^{commit}") | Select-Object -First 1)
    if (-not $tagCommit) {
        throw "Local tag '$tag' does not exist."
    }

    if (-not (Test-GitAncestor $tagCommit $remoteMainCommit)) {
        throw "Tag '$tag' does not point to a commit on origin/main."
    }

    $remoteTag = Invoke-Git @('ls-remote', '--tags', 'origin', "refs/tags/$tag")
    if ($remoteTag) {
        throw "Tag '$tag' already exists on origin. Do not push it again; use the workflow_dispatch recovery procedure if needed."
    }

    [void]$validatedTags.Add($tag)
}

foreach ($tag in $validatedTags) {
    if ($PSCmdlet.ShouldProcess("origin/refs/tags/$tag", 'Push this tag in its own git push')) {
        [void](Invoke-Git @('push', 'origin', "refs/tags/$tag"))

        $pushedTag = Invoke-Git @('ls-remote', '--tags', 'origin', "refs/tags/$tag")
        if (-not $pushedTag) {
            throw "Push completed, but origin does not report tag '$tag'."
        }

        Write-Output "Pushed '$tag'. Verify its Actions run and published ZIP before reporting the release as complete."
    }
}

if ($WhatIfPreference) {
    Write-Output "Validated $($validatedTags.Count) tag(s); no tags were pushed."
}
