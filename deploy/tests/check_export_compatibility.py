"""Compare original and integrated export behavior in a private native test copy."""
import argparse
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

from check_classroom_job_recovery import ROOT, isolated_environment

# Apply the same preprocessor as the continuous build without touching
# dependencies, rewriting the native tests or changing their assertions.
CONFIG = r"""import native from '../../vitest.config';
import {resolve} from 'node:path';
import addSources from './camus/continuous/export-sources-loader.cjs';
export default {
  ...native,
  resolve:{alias:{...native.resolve.alias,'@camus':resolve(__dirname,'camus')}},
  plugins:[{name:'camus-exports',enforce:'pre',transform(code,id) {
    if (/\/lib\/export\/use-export-(?:script|pptx|html|classroom)\.ts$/.test(id))
      return {code:addSources.call({resourcePath:id},code),map:null};
  }}]
};
"""


def compare(app):
    app = app.resolve(strict=True)
    tests = (app / "tests").resolve(strict=True)
    base = (ROOT / ".phase0-artifacts").resolve(strict=True)
    if not app.is_relative_to(base) or not tests.is_relative_to(app):
        raise ValueError("Use a private Classroom test copy")
    native = ROOT / "upstream/openmaic"
    for folder in ("lib/export", "tests/export"):
        for file in (native / folder).rglob("*.ts"):
            target = app / file.relative_to(native)
            if file.read_text(encoding="utf-8") != target.read_text(encoding="utf-8"):
                raise ValueError(f"Refresh Classroom test copy for {file.name}")
    for package in ("mathml2omml", "pptxgenjs"):
        if not (app / "packages" / package / "dist").is_dir():
            raise ValueError(f"Build the existing {package} workspace in the private copy first")

    with tempfile.TemporaryDirectory(dir=tests, prefix="camus-exports-") as tmp:
        work = Path(tmp)
        env = isolated_environment(work, "postgres://localhost:1/camus_offline")
        env.pop("PG_CONTRACT_URL", None)
        for name in ("continuous/export-sources-loader.cjs", "continuous/export-sources.mjs", "lib/gateway.mjs"):
            destination = work / "camus" / name
            destination.parent.mkdir(exist_ok=True, parents=True)
            shutil.copyfile(ROOT / "apps/shell" / name, destination)
        config = work / "vitest.config.ts"
        config.write_text(CONFIG, encoding="utf-8")
        for options in ([], ["--config", config.relative_to(app).as_posix()]):
            print("Integrated" if options else "Native", flush=True)
            subprocess.run([shutil.which("node"), "node_modules/vitest/vitest.mjs", "run",
                            *options, "--maxWorkers=2", "tests/export"],
                           env=env, cwd=app, timeout=160, check=True)


def notes():
    # Keep the same test contents. The two suites with identical filenames
    # need distinct module names when copied outside the upstream test tree.
    with tempfile.TemporaryDirectory(dir=ROOT / ".phase0-artifacts") as tmp:
        work = Path(tmp)
        env = isolated_environment(work, "postgres://localhost:1/camus_offline")
        env.pop("PG_CONTRACT_URL", None)
        native = ROOT / "upstream/deeptutor"
        env.update(PYTHONDONTWRITEBYTECODE="1", PYTHONUTF8="1", PYTHONPATH=str(native),
                   DEEPTUTOR_HOME=tmp, DEEPTUTOR_DATA_DIR=tmp)
        for name in ("api/test_anki_export.py", "notes/test_anki_export.py",
                     "co_writer/test_docx_inline_emphasis.py", "co_writer/test_docx_inline_nul.py"):
            shutil.copyfile(native / "tests" / name, work / ("test_" + name.replace("/", "_")))
        subprocess.run([sys.executable, "-B", "-m", "pytest", "-q", "--disable-warnings",
                        "--noconftest", "-p", "no:cacheprovider", "."],
                       env=env, cwd=work, timeout=100, check=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("app", type=Path)
    compare(parser.parse_args().app)
    notes()
