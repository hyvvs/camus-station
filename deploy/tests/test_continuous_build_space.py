import importlib.util
import shutil
import tempfile
import unittest
from pathlib import Path

spec=importlib.util.spec_from_file_location('continuous_context',Path(__file__).resolve().parents[1]/'prepare_continuous_context.py')
context=importlib.util.module_from_spec(spec);spec.loader.exec_module(context)

class BuildHeadroom(unittest.TestCase):
    def test_refuses_real_drive_shortfall_without_creating_output(self):
        with tempfile.TemporaryDirectory() as name:
            folder=Path(name)
            with self.assertRaisesRegex(RuntimeError,'required before another build'):
                context.require_build_headroom(folder,shutil.disk_usage(folder).total+1)
            self.assertEqual(list(folder.iterdir()),[])

    def test_accepts_existing_free_space_without_writing(self):
        with tempfile.TemporaryDirectory() as name:
            folder=Path(name)
            context.require_build_headroom(folder,0)
            self.assertEqual(list(folder.iterdir()),[])

if __name__=='__main__':unittest.main()
