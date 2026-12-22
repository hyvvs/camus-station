"""Checks on isolated evidence only. No Docker or owner installation."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "desktop"))
from export_private_bundle import check_packaged
from check_native_setup import image_evidence
from tempfile import TemporaryDirectory


class DesktopSkillsProfiles(unittest.TestCase):
    def setUp(self):
        self.report = dict(packagedSkills=True, privateSiteHashes={}, upgradeVerified=True)
        self.provider = dict(profiles=["graph", "light", "matrix"], matrixEncryption={"parent": "tested"})

    def test_only_completed_imports_count_in_native_rehearsals(self):
        with TemporaryDirectory() as tmp:
            folder = Path(tmp)
            self.assertTrue(image_evidence(folder)['allImagesAlreadyPresent'])
            load = b'CAMUS_SETUP_DIAGNOSTIC Installing the verified service images.\n'
            path = folder / 'native-4.private.log'
            path.write_bytes(load)
            with self.assertRaises(RuntimeError):
                image_evidence(folder)
            path.write_bytes(load + b'CAMUS_SETUP_DIAGNOSTIC Copying and verifying your workspace')
            self.assertEqual(image_evidence(folder)['archiveImportStages'], ['upgrade'])
            (folder/'native-1.private.log').write_bytes(load + b'CAMUS_SETUP_DIAGNOSTIC Preparing your private workspace')
            self.assertEqual(image_evidence(folder), dict(allImagesAlreadyPresent=False,
                             archiveImportVerified=True, archiveImportStages=['setup','upgrade']))

    def test_explicit_export_only_and_no_dev_mounts(self):
        recipe = dict(optionalProviders=self.provider)
        check_packaged(self.report, recipe, True)
        check_packaged({}, recipe, False)
        for report, skills in [
            (self.report, False), ({}, True), (dict(self.report, packagedSkills=1), True),
            (dict(self.report, privateSiteHashes={"shell": "local"}), True),
        ]:
            with self.assertRaises(ValueError):
                check_packaged(report, recipe, skills)

    def test_optional_upgrades_require_every_provider_and_rollback_evidence(self):
        for profile in [
            dict(self.provider, profiles=["graph", "matrix"]),
            dict(self.provider, matrixEncryption=None),
            dict(profiles=self.provider["profiles"]),
        ]:
            with self.assertRaises(ValueError):
                check_packaged(self.report, {"optionalProviders": profile}, True)
        with self.assertRaises(ValueError):
            check_packaged(dict(self.report, upgradeVerified=False, methodColdRestore=True),
                           {"optionalProviders": self.provider}, True)

    def test_plain_package_still_requires_full_restore(self):
        with self.assertRaises(ValueError):
            check_packaged(self.report, {}, True)
        check_packaged(dict(self.report, methodColdRestore=True), {}, True)
