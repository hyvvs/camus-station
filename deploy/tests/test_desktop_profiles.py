"""Prove the offline desktop exporter cannot accidentally adopt an untested recipe."""
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"desktop"))
import export_private_bundle as bundle


def write(path, data):
    raw = json.dumps(data).encode()
    path.write_bytes(raw)
    return hashlib.sha256(raw).hexdigest()


class DesktopProfileTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        mock = patch.object(bundle, "SCRATCH", self.root)
        mock.start()
        self.addCleanup(mock.stop)
        self.base = dict(scope="private-local-personal-only", publicRedistributionCleared=False,
                         packagedProxySha256="proxy")
        write(self.root/"desktop-runtime-candidate.private.json", self.base)
        self.images = {str(i): "sha256:"+str(i)*64 for i in range(9)}
        self.images["tutor-core-api"] = "sha256:"+"9"*64
        self.windows = self.prepare("windows")
        self.mac = self.prepare("macos")

    def prepare(self, platform, extra=None, upgrade=True, images=None):
        target = self.root/("desktop-runtime-recipe-"+platform)
        target.mkdir(exist_ok=True)
        proof = self.root/("camus-runtime-smoke-"+platform)
        proof.mkdir(exist_ok=True)
        images = images or self.images
        digest = write(target/"compose.runtime.json", {"services": {k: {"image":v} for k,v in images.items()}})
        common = dict(self.base, images=images, runtimeHostname=bundle.HOSTS[platform], composeSha256=digest)
        record = dict(common, platform=platform, hostSourceBindMounts=0)
        if extra:
            record["optionalProviders"] = extra
        identity = write(target/"manifest.private.json", record)
        report = dict(common, runtimeProfilePlatform=platform, recipeSha256=identity, recipe=target.name,
                      ok=True, cleanupVerified=True, freshComposeBootstrapVerified=True, upgradeVerified=upgrade)
        write(proof/"report.private.json", report)
        write(self.root/f"desktop-fresh-runtime-{platform}-check.private.json", {"folder":str(proof)})
        return proof

    def test_pins_instead_of_latest(self):
        folder = self.root/"desktop-runtime-recipe-newer"
        folder.mkdir()
        (folder/"manifest.private.json").write_text("unverified")
        self.assertEqual(bundle.checked_pair(), bundle.checked_pair(self.windows, self.mac))
        with self.assertRaises(ValueError):
            bundle.checked_pair(self.windows)

    def test_unmatched_and_changed_inputs(self):
        for pair in [(self.mac,self.windows),(self.windows,self.windows)]:
            with self.assertRaises(ValueError):
                bundle.checked_pair(*pair)
        self.prepare("macos", images={**self.images, "1":"sha256:"+"a"*64})
        with self.assertRaises(ValueError):
            bundle.checked_pair()
        for filename in ["manifest.private.json","compose.runtime.json"]:
            self.prepare("macos")
            f=self.root/"desktop-runtime-recipe-macos"/filename
            f.write_bytes(f.read_bytes()+b" ")
            with self.assertRaises(ValueError):
                bundle.checked_pair()

    def test_optional_requires_explicit_matching_upgrade_checks(self):
        extra={"profiles":["matrix"]}
        for platform in bundle.HOSTS:
            self.prepare(platform, extra)
        with patch("build_provider_runtime.verified_receipt",return_value=extra) as verify:
            with self.assertRaises(ValueError):
                bundle.checked_pair()
            bundle.checked_pair(self.windows,self.mac)
            self.assertEqual(verify.call_count,2)
            verify.return_value={"profiles":["light"]}
            with self.assertRaises(ValueError):
                bundle.checked_pair(self.windows,self.mac)
            verify.return_value=extra
            self.prepare("macos",extra,False)
            with self.assertRaises(ValueError):
                bundle.checked_pair(self.windows,self.mac)

    def test_saved_bundle_uses_its_own_bytes(self):
        recipes={}
        for platform,host in bundle.HOSTS.items():
            dest=self.root/f"runtime-{platform}.compose.json"
            dest.write_bytes((self.root/("desktop-runtime-recipe-"+platform)/"compose.runtime.json").read_bytes())
            recipes[platform]=dict(runtimeHostname=host,file=dest.name,sha256=hashlib.sha256(dest.read_bytes()).hexdigest())
        saved=dict(self.base,images=self.images,recipes=recipes)
        write(self.root/"manifest.private.json",saved)
        self.prepare("macos",images={**self.images,"1":"sha256:"+"b"*64})
        self.assertEqual(saved,bundle.read_bundle(self.root))
        dest.write_text("{}")
        with self.assertRaises(ValueError):
            bundle.read_bundle(self.root)


if __name__=="__main__":
    unittest.main()
