# OpenL Homebrew Tap

The OpenL Cask installs signed and notarized Mac builds, selecting the Apple Silicon or Intel DMG automatically. This Tap's Releases host the public Mac installers; the OpenL source repository remains separate.

## Install and update

```sh
brew install --cask smallwest888/openl/openl
brew update
brew upgrade --cask smallwest888/openl/openl
```

## Release checklist

1. Prepare a draft `vX.Y.Z` release in `smallwest888/homebrew-openl`. Attach both `OpenL-X.Y.Z-arm64.dmg` and `OpenL-X.Y.Z-x86_64.dmg` before publishing. Only upload final signed, notarized builds. Never replace a package at an already distributed version; publish a new version.
2. Publish the release as stable. **Sync stable OpenL release** runs on publication, on a six-hour schedule, or from the Actions tab on demand. It updates the version and both checksums in one commit after the anonymous downloads match GitHub's metadata and pass signing, stapling and Gatekeeper checks. Drafts and prereleases do not enter the stable Cask. If the release was published by an Actions `GITHUB_TOKEN`, use the schedule or launch the sync manually. No cross-repository credential is required.
3. Check the workflow result and test install or upgrade. Locally, `python3 tools/sync_release.py --verify-current` rechecks the published DMGs on macOS.

To move download hosting to `smallwest888/OpenL` later, first publish both DMGs there and verify that anonymous downloads work. With a new version, change the URL in `Casks/openl.rb` and `UPSTREAM` in `tools/sync_release.py` together, recompute both pins and verify the sync. Keep this Tap repository and Cask token unchanged so users keep the same install and upgrade commands.

Run the synchronization regression tests locally with `python3 -m unittest discover -s tools`.
