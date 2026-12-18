"""Destructive restore mistakes must fail before Docker starts a project."""
import hashlib
import io
import json
from pathlib import Path
import sys
import tarfile
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'desktop'))
import check_restored_providers as restore


class ColdBackup(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.manifest = dict(consistentShutdown=True, status='archives-verified',
                             volumes=[restore.OWNER + v for v in restore.VOLUMES], archives={})
        for name in restore.VOLUMES:
            self.archive(name)

    def archive(self, name, filename='study.txt', kind=tarfile.REGTYPE):
        path = self.root / (restore.OWNER + name + '.tar.gz')
        item = tarfile.TarInfo(filename)
        item.type = kind
        if kind == tarfile.REGTYPE:
            item.size = 4
        with tarfile.open(path, 'w:gz') as archive:
            archive.addfile(item, io.BytesIO(b'test'))
        self.manifest['archives'][path.name] = dict(
            members=1, completeReadVerified=True, bytes=path.stat().st_size,
            sha256=hashlib.sha256(path.read_bytes()).hexdigest())

    def check(self):
        (self.root / 'manifest-private.json').write_text(json.dumps(self.manifest))
        return restore.check_archives(self.root)

    def test_exact_cold_snapshot(self):
        self.assertEqual(set(self.check()), restore.VOLUMES)
        self.manifest['consistentShutdown'] = False
        with self.assertRaisesRegex(RuntimeError, 'cold backup'):
            self.check()

    def test_wrong_volume(self):
        self.manifest['volumes'][0] = 'other'
        with self.assertRaisesRegex(RuntimeError, 'volume set'):
            self.check()

    def test_changed_bytes_and_incomplete_verification(self):
        info = next(iter(self.manifest['archives'].values()))
        info['completeReadVerified'] = False
        with self.assertRaisesRegex(RuntimeError, 'checksum'):
            self.check()
        info.update(completeReadVerified=True, sha256='0'*64)
        with self.assertRaisesRegex(RuntimeError, 'checksum'):
            self.check()

    def test_external_or_linked_member(self):
        for path, kind in [('../outside', tarfile.REGTYPE), ('/outside', tarfile.REGTYPE),
                           ('link', tarfile.SYMTYPE), ('link', tarfile.LNKTYPE)]:
            with self.subTest(path=path, kind=kind):
                self.archive('gateway-state', path, kind)
                with self.assertRaisesRegex(RuntimeError, 'Unsupported archive'):
                    self.check()


class Isolation(unittest.TestCase):
    def setUp(self):
        self.names = {k:'camus-restored-123456abcdef-' + k for k in restore.VOLUMES}
        self.config = dict(
            services={k:dict(environment={}, image='sha256:' + 'a'*64, networks=['edge'],
                             ports=[dict(published=8081)]) for k in restore.SERVICES},
            networks={'edge':{}}, volumes={k:{} for k in restore.VOLUMES})

    def test_no_ports_egress_or_restart(self):
        restore.isolate(self.config, self.names)
        self.assertTrue(self.config['networks']['edge']['internal'])
        for k, v in self.config['volumes'].items():
            self.assertEqual(v, dict(external=True, name=self.names[k]))
        for s in self.config['services'].values():
            self.assertNotIn('ports', s)
            self.assertEqual(s['restart'], 'no')
            self.assertEqual(s['logging']['driver'], 'none')

    def test_reject_owner_volume(self):
        self.names['gateway-state'] = restore.OWNER + 'gateway-state'
        with self.assertRaisesRegex(RuntimeError, 'temporary restore'):
            restore.isolate(self.config, self.names)

    def test_reject_external_network(self):
        self.config['networks']['edge']['external'] = True
        with self.assertRaisesRegex(RuntimeError, 'External network'):
            restore.isolate(self.config, self.names)

    def test_refuse_new_host_access(self):
        for setting in (dict(network_mode='host'), dict(privileged=True), dict(env_file=['owner.env']),
                        dict(volumes=[dict(type='bind', source='outside')]), dict(image='latest')):
            with self.subTest(setting=setting):
                from copy import deepcopy
                config = deepcopy(self.config)
                config['services']['gateway'].update(setting)
                with self.assertRaises(RuntimeError):
                    restore.isolate(config, self.names)


if __name__ == '__main__':
    unittest.main()
