#!/usr/bin/env python3
"""Refresh both architecture pins from the latest public stable OpenL release."""

import argparse
import hashlib
import json
import os
import re
import subprocess
import tempfile
from pathlib import Path
from urllib.request import Request, urlopen

UPSTREAM = "smallwest888/homebrew-openl"
API = f"https://api.github.com/repos/{UPSTREAM}/releases/latest"
DOWNLOAD = f"https://github.com/{UPSTREAM}/releases/download"
CASK = Path(__file__).resolve().parents[1] / "Casks" / "openl.rb"
ARCHES = ("arm64", "x86_64")
VERSION = r"(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)"
SHA = r"[a-f0-9]{64}"
MAX_SIZE = 512 * 1024 * 1024
TEAM = "Y9K6D79HZ8"


def version_key(version):
    return tuple(map(int, version.split(".")))


def release_assets(release):
    tag = release.get("tag_name", "")
    if not re.fullmatch("v" + VERSION, tag) or (
        release.get("draft") is not False or release.get("prerelease") is not False
    ):
        raise ValueError("Expected a published stable vX.Y.Z release")
    version = tag[1:]
    assets = {}
    for arch in ARCHES:
        filename = f"OpenL-{version}-{arch}.dmg"
        found = [asset for asset in release["assets"] if asset["name"] == filename]
        if len(found) != 1:
            raise ValueError(f"Expected exactly one asset named {filename}")
        asset = found[0]
        url = f"{DOWNLOAD}/{tag}/{filename}"
        digest, size = asset.get("digest") or "", asset.get("size")
        if (
            asset.get("state") != "uploaded"
            or asset.get("browser_download_url") != url
            or not re.fullmatch("sha256:" + SHA, digest)
            or type(size) is not int
            or not 0 < size <= MAX_SIZE
        ):
            raise ValueError(f"Missing or invalid release metadata for {filename}")
        assets[arch] = (url, digest.removeprefix("sha256:"), size)
    return version, assets


def require_match(pattern, text):
    matches = list(re.finditer(pattern, text, re.MULTILINE))
    if len(matches) != 1:
        raise ValueError(f"Expected exactly one Cask stanza matching {pattern}")
    return matches[0]


def bump(cask, version, assets):
    version_match = require_match(r'^  version "(' + VERSION + r')"$', cask)
    arm_match = require_match(r'^  sha256 arm:\s*"(' + SHA + r')",$', cask)
    intel_match = require_match(r'^ +intel:\s*"(' + SHA + r')"$', cask)
    installed = version_match[1]
    wanted = [assets[arch][1] for arch in ARCHES]
    if version_key(version) < version_key(installed):
        raise ValueError(f"Refusing to downgrade the Cask from {installed} to {version}")
    if version == installed:
        if [arm_match[1], intel_match[1]] != wanted:
            raise ValueError("Published DMG checksums changed for the same version; cut a new release")
        return cask
    # Replace only the version and the two hashes; leave the Cask DSL intact.
    for match, value in reversed([(version_match, version), (arm_match, wanted[0]), (intel_match, wanted[1])]):
        lo, hi = match.span(1)
        cask = cask[:lo] + value + cask[hi:]
    return cask


def download_checked(url, digest, size, path):
    sha = hashlib.sha256()
    received = 0
    with urlopen(url, timeout=60) as response, path.open("wb") as target:
        while chunk := response.read(1024 * 1024):
            received += len(chunk)
            if received > size:
                raise ValueError(f"Downloaded more bytes than declared: {path.name}")
            sha.update(chunk)
            target.write(chunk)
    if received != size or sha.hexdigest() != digest:
        raise ValueError(f"Release size or SHA-256 mismatch: {path.name}")


def validate_distribution(path):
    subprocess.run(["codesign", "--verify", "--verbose=2", str(path)], check=True)
    signature = subprocess.run(
        ["codesign", "--display", "--verbose=4", str(path)],
        check=True, capture_output=True, text=True,
    )
    if f"TeamIdentifier={TEAM}" not in signature.stderr.splitlines():
        raise ValueError(f"{path.name} is not signed by the OpenL Apple Developer team")
    subprocess.run(["xcrun", "stapler", "validate", str(path)], check=True)
    subprocess.run(
        ["spctl", "--assess", "--type", "open", "--context", "context:primary-signature", "-v", str(path)],
        check=True,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify-current", action="store_true", help="recheck existing pins and DMGs")
    args = parser.parse_args()
    request = Request(API, headers={"Accept": "application/vnd.github+json"})
    if token := os.environ.get("OPENL_RELEASE_METADATA_TOKEN"):
        # Authenticate only the API call, not the public artifact downloads.
        request.add_unredirected_header("Authorization", f"Bearer {token}")
    with urlopen(request, timeout=30) as response:
        version, assets = release_assets(json.load(response))
    original = CASK.read_text(encoding="utf-8")
    updated = bump(original, version, assets)
    if updated == original and not args.verify_current:
        print(f"OpenL {version} is already pinned to both published DMGs.")
        return
    with tempfile.TemporaryDirectory(prefix="openl-cask-sync-") as workdir:
        for arch, (url, digest, size) in assets.items():
            path = Path(workdir) / f"OpenL-{version}-{arch}.dmg"
            download_checked(url, digest, size, path)
            validate_distribution(path)
    if updated != original:
        CASK.write_text(updated, encoding="utf-8")
    print(f"Verified both published OpenL {version} DMGs.")


if __name__ == "__main__":
    main()
