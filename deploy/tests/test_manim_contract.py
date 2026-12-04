"""Boundary regressions: malicious outputs and cross-workspace file access."""
import asyncio
import base64
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/"services/native-engine"))
from manim_transport import ContainedRenderError, RenderTransport, output_path
from manim_route import publish_files, snapshot_workspace
from manim_materials import material_path
import httpx


class MaterialPaths(unittest.TestCase):
    def test_hidden_learning_material_is_valid(self):
        self.assertEqual(material_path('.learning/diagram.png').as_posix(),'.learning/diagram.png')
    def test_private_stores_and_escape_paths_cannot_be_materials(self):
        for path in ['../other/key','/app/data/key','.deeptutor/settings/key','.env','.env.local','.ssh/id_rsa','nested/.aws/credentials']:
            with self.subTest(path=path),self.assertRaises(ValueError):material_path(path)


class TransportBoundary(unittest.IsolatedAsyncioTestCase):
    async def stream(self, events):
        real_client=httpx.AsyncClient
        requests=[]
        def handler(request):
            requests.append(request)
            if request.url.path=='/health':
                return httpx.Response(200,json={'ready':True,'boot':'a'*48})
            return httpx.Response(200,content=''.join(json.dumps(e)+'\n' for e in events))
        def client(**kwargs):
            self.assertFalse(kwargs['trust_env'])
            self.assertFalse(kwargs['follow_redirects'])
            return real_client(transport=httpx.MockTransport(handler),**kwargs)
        with patch('manim_transport.httpx.AsyncClient',side_effect=client):
            result=await RenderTransport('http://manim-worker:8086').run({'operation':'probe','code':'synthetic'})
        return result,requests

    async def test_untrusted_output_cannot_escape_native_directories(self):
        for path in ('../settings/key','artifacts/../../settings/key','/settings/key','source/../key','artifacts\\key','meta/.env'):
            with self.subTest(path=path),self.assertRaises(ContainedRenderError):
                await self.stream([{'type':'file','path':path,'size':1}])

    async def test_partial_output_is_not_accepted_as_success(self):
        with self.assertRaises(ContainedRenderError):
            await self.stream([{'type':'file','path':'artifacts/a.png','size':4}, {'type':'chunk','data':'YQ=='},{'type':'result','value':{}}])

    async def test_output_must_match_announced_size(self):
        with self.assertRaises(ContainedRenderError):
            await self.stream([{'type':'file','path':'artifacts/a.png','size':1}, {'type':'chunk','data':'YWI='}])

    async def test_abrupt_exit_is_not_silently_retried(self):
        with self.assertRaises(ContainedRenderError):
            await self.stream([])

    async def test_native_error_returns_for_original_repair(self):
        with self.assertRaisesRegex(ContainedRenderError,'native scene error'):
            await self.stream([{'type':'error','message':'native scene error'}])

    async def test_probe_none_and_no_auth_headers(self):
        (result,files),requests=await self.stream([{'type':'result','value':None}])
        self.assertIsNone(result)
        self.assertEqual(files,{})
        for request in requests:
            self.assertNotIn('authorization',request.headers)
            self.assertNotIn('cookie',request.headers)


@unittest.skipUnless(os.name=='posix' and os.open in os.supports_dir_fd,'Linux container filesystem boundary')
class WorkspaceBoundary(unittest.TestCase):
    def test_selected_materials_keep_hidden_learning_files_and_prior_outputs(self):
        with TemporaryDirectory() as temp:
            root=Path(temp)/'selected';root.mkdir()
            (Path(temp)/'other-workspace').mkdir()
            (Path(temp)/'other-workspace'/'private').write_text('outside',encoding='utf-8')
            (root/'.deeptutor').mkdir();(root/'.deeptutor'/'provider-key').write_text('private',encoding='utf-8')
            (root/'.env').write_text('private',encoding='utf-8')
            (root/'.learning').mkdir();(root/'.learning'/'notes.txt').write_bytes(b'learning')
            (root/'materials').mkdir();(root/'materials'/'table.csv').write_bytes(b'topic,score\nideas,1\n')
            output=root/'outputs';output.mkdir();(output/'old.py').write_text('old',encoding='utf-8')
            assets=snapshot_workspace(root)
            values={a['path']:base64.b64decode(a['data']) for a in assets}
            self.assertEqual(set(values),{'materials/table.csv','.learning/notes.txt','outputs/old.py'})
            self.assertEqual(values['materials/table.csv'],b'topic,score\nideas,1\n')
            self.assertTrue((root/'.env').exists())

    def test_material_symlinks_cannot_read_other_workspace(self):
        with TemporaryDirectory() as temp:
            root=Path(temp)/'selected';root.mkdir();secret=Path(temp)/'private';secret.mkdir();(secret/'key').write_text('private')
            (root/'linked-folder').symlink_to(secret,target_is_directory=True)
            (root/'linked-file').symlink_to(secret/'key')
            self.assertEqual(snapshot_workspace(root),[])

    def test_internal_material_links_are_copied_with_their_logical_paths(self):
        with TemporaryDirectory() as temp:
            root=Path(temp);(root/'materials').mkdir();(root/'materials'/'image.png').write_bytes(b'image')
            (root/'linked.png').symlink_to(root/'materials'/'image.png')
            (root/'linked-folder').symlink_to(root/'materials',target_is_directory=True)
            (root/'materials'/'cycle').symlink_to(root,target_is_directory=True)
            values={a['path']:base64.b64decode(a['data']) for a in snapshot_workspace(root)}
            self.assertEqual(values['linked.png'],b'image')
            self.assertEqual(values['linked-folder/image.png'],b'image')
            self.assertFalse(any('cycle/' in key for key in values))

    def test_internal_links_cannot_reveal_private_application_files(self):
        with TemporaryDirectory() as temp:
            root=Path(temp);(root/'.deeptutor').mkdir();(root/'.deeptutor'/'provider').write_text('private')
            (root/'visible.txt').symlink_to(root/'.deeptutor'/'provider')
            self.assertEqual(snapshot_workspace(root),[])

    def test_special_material_does_not_block_preparation(self):
        with TemporaryDirectory() as temp:
            os.mkfifo(Path(temp)/'pipe')
            with self.assertRaises(ContainedRenderError): snapshot_workspace(Path(temp))

    def test_output_parent_link_cannot_write_into_other_workspace(self):
        with TemporaryDirectory() as temp:
            base=Path(temp)/'output';base.mkdir();other=Path(temp)/'private';other.mkdir()
            (base/'artifacts').symlink_to(other,target_is_directory=True)
            with self.assertRaises(OSError): publish_files(base,{'artifacts/a.png':b'generated'})
            self.assertEqual(list(other.iterdir()),[])

    def test_atomic_leaf_replaces_link_without_overwriting_target(self):
        with TemporaryDirectory() as temp:
            base=Path(temp)/'output';(base/'artifacts').mkdir(parents=True)
            secret=Path(temp)/'private';secret.write_bytes(b'private')
            target=base/'artifacts/a.png';target.symlink_to(secret)
            publish_files(base,{'artifacts/a.png':b'generated'})
            self.assertEqual(secret.read_bytes(),b'private')
            self.assertFalse(target.is_symlink())
            self.assertEqual(target.read_bytes(),b'generated')


if __name__=='__main__': unittest.main()
