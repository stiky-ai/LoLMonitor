---
name: release-process
description: Safely prepare, publish, and verify LoLMonitor Windows product releases through Git tags and GitHub Actions.
---

# LoLMonitor release process

Use this skill whenever a request involves creating, publishing, or verifying a LoLMonitor release.

## Products and tags

The products have independent versions and tags:

- `vX.Y.Z`: LoLMonitor
- `LoLMastery-vX.Y.Z`: LoLMastery
- `ChampSelectPull-vX.Y.Z`: ChampSelectPull
- `LoLRandomSkin-vX.Y.Z`: LoLRandomSkin
- `TFTRandomSkin-vX.Y.Z`: TFTRandomSkin

Check existing local and remote tags and releases before suggesting versions. Keep version selection explicit; never silently choose or increment versions when the user's intent is unclear. Never move, delete, or force-push an existing tag.

## Before publishing

1. Read the release workflow and current release instructions. Confirm the selected tags map to the intended products.
2. Verify the commit to release is on the remote `main` branch. Run the relevant offline tests and build/syntax checks first.
3. Ensure the worktree is clean and that the release commit has been pushed before creating/publishing tags. Do not include unrelated user changes.
4. Create only the explicitly selected tags at the intended commit. Do not commit generated output, local preferences, logs, credentials, or build artifacts.

## Publish tags safely

Run `scripts/publish_releases.ps1` with the explicit tag names. It validates all tags before publishing and pushes each tag in a separate `git push`.

Do not combine more than three new tags in one push: GitHub does not create `push` events for tag pushes when more than three tags are pushed at once. This can leave tags on GitHub without starting the release workflow.

The script deliberately refuses dirty worktrees, a `main` commit that is not the current remote `main`, malformed or missing local tags, and tags that already exist remotely. It does not create tags or select versions. Use `-WhatIf` to validate and preview without pushing.

## Verify publication

For every requested tag:

1. Check that the **Windows releases** GitHub Actions run started for that exact tag.
2. Wait for the build-and-release job to complete successfully.
3. Confirm a published GitHub Release exists for the tag and contains the expected product ZIP (`<Product>-windows-x64.zip`).
4. Report the tag, run result, and release URL. Do not say a release is complete merely because its tag was pushed.

If a tag already exists remotely but has no corresponding successful run/release, do not push it again or replace it. Use **Actions → Windows releases → Run workflow** and dispatch the workflow once for that exact `release_tag`, provided an authenticated, authorized GitHub session is available. If not, stop and clearly report that the release remains unpublished; never ask the user to paste a token or password.

When a run fails, inspect its logs and report the failure. Do not create a replacement tag just to retry a build.
