import hashlib
import io
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import sync_release as sync


OLD = "a" * 64
NEW_ARM = "b" * 64
NEW_INTEL = "c" * 64
CASK = f'''cask "openl" do
  arch arm: "arm64", intel: "x86_64"
  version "0.1.23"
  sha256 arm:   "{OLD}",
         intel: "{OLD}"
  app "OpenL.app"
end
'''


def release(version="0.1.24"):
    assets = []
    for arch, digest in zip(sync.ARCHES, (NEW_ARM, NEW_INTEL)):
        name = f"OpenL-{version}-{arch}.dmg"
        assets.append({
            "name": name,
            "state": "uploaded",
            "size": 20,
            "digest": "sha256:" + digest,
            "browser_download_url": f"{sync.DOWNLOAD}/v{version}/{name}",
        })
    return {"tag_name": "v" + version, "draft": False, "prerelease": False, "assets": assets}


class CaskSyncTests(unittest.TestCase):
    def test_bump_both_architectures_and_keep_other_stanzas(self):
        version, assets = sync.release_assets(release())
        result = sync.bump(CASK, version, assets)
        expected = CASK.replace("0.1.23", "0.1.24").replace(OLD, NEW_ARM, 1).replace(OLD, NEW_INTEL, 1)
        self.assertEqual(result, expected)
        self.assertEqual(sync.bump(result, version, assets), result)

    def test_refuse_mutation_at_same_release_version(self):
        with self.assertRaisesRegex(ValueError, "changed for the same version"):
            sync.bump(CASK, *sync.release_assets(release("0.1.23")))

    def test_refuse_downgrade(self):
        with self.assertRaisesRegex(ValueError, "downgrade"):
            sync.bump(CASK, *sync.release_assets(release("0.1.9")))

    def test_refuse_draft_or_prerelease(self):
        for field in ("draft", "prerelease"):
            with self.subTest(field=field), self.assertRaises(ValueError):
                sync.release_assets({**release(), field: True})

    def test_refuse_missing_other_architecture(self):
        metadata = release()
        metadata["assets"].pop()
        with self.assertRaisesRegex(ValueError, "x86_64"):
            sync.release_assets(metadata)

    def test_require_asset_digest_valid_url_and_uploaded_state(self):
        for field, value in (("digest", None), ("browser_download_url", "https://example.com/file"), ("state", "new")):
            metadata = release()
            metadata["assets"][0][field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                sync.release_assets(metadata)

    def test_check_download_content_against_metadata(self):
        blob = b"example dmg bytes"
        digest = hashlib.sha256(blob).hexdigest()
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "OpenL.dmg"
            for expected, size in ((digest, len(blob)), (OLD, len(blob)), (digest, len(blob) + 1), (digest, len(blob) - 1)):
                with self.subTest(expected=expected, size=size), patch.object(sync, "urlopen", return_value=io.BytesIO(blob)):
                    if (expected, size) == (digest, len(blob)):
                        sync.download_checked("unused", expected, size, path)
                        self.assertEqual(path.read_bytes(), blob)
                    else:
                        with self.assertRaises(ValueError):
                            sync.download_checked("unused", expected, size, path)

    def test_require_the_expected_signing_team_before_staple_and_gatekeeper(self):
        path = Path("OpenL.dmg")
        for team in ("OTHERTEAM", sync.TEAM):
            with self.subTest(team=team), patch.object(sync.subprocess, "run") as run:
                run.return_value = subprocess.CompletedProcess([], 0, stderr=f"TeamIdentifier={team}\n")
                if team == sync.TEAM:
                    sync.validate_distribution(path)
                    self.assertEqual(run.call_count, 4)
                else:
                    with self.assertRaisesRegex(ValueError, "Apple Developer team"):
                        sync.validate_distribution(path)
                    self.assertEqual(run.call_count, 2)


if __name__ == "__main__":
    unittest.main()
