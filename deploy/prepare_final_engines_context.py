"""Prepare only the explicitly approved remaining-engine source/artifact context."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
MODULES = ['parser-docling', 'parser-markitdown', 'parser-pymupdf4llm', 'renderer-manim']
APPROVAL = 'Approve this exact local engine profile'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('review_cache', type=Path)
    parser.add_argument('--personal-only', action='store_true', required=True)
    args = parser.parse_args()
    record = json.loads((ROOT/'docs/execution/native-final-engines-candidate.json').read_text(encoding='utf-8'))
    if record.get('ownerApproval', {}).get('response') != APPROVAL:
        raise RuntimeError('Exact local remaining-engine approval required')
    out = Path(subprocess.check_output([sys.executable, '-B', str(ROOT/'deploy/prepare_tutor_modules_context.py')], text=True).strip())
    inputs = json.loads((out/'source-inputs.json').read_text(encoding='utf-8'))
    inputs['modules'] = MODULES
    inputs['localPersonalUseOnly'] = True
    relative = 'deeptutor/agents/math_animator/layout_probe.py'
    original = subprocess.check_output(['git', 'show', 'v1.7.4:'+relative], cwd=ROOT).replace(b'\r\n', b'\n')
    marker = b'    config.progress_bar = "none"\n'
    fixed = original.replace(marker, marker+b'    config.get_dir("tex_dir").mkdir(parents=True, exist_ok=True)\n')
    if original.count(marker) != 1 or (out/relative).read_bytes().replace(b'\r\n', b'\n') != fixed:
        raise RuntimeError('Expected only the recorded one-line native geometry fix')
    inputs['nativePatches'] = {relative:{'baseNormalizedSha256':hashlib.sha256(original).hexdigest(), 'sourceNormalizedSha256':hashlib.sha256(fixed).hexdigest(), 'record':'patches/deeptutor/0005-manim-dry-run-tex-directory.md'}}
    inputs['artifacts'] = {}
    def copy(source, relative, digest=None):
        target = out/relative
        if not target.resolve().is_relative_to(out.resolve()) or source.is_symlink():
            raise RuntimeError('Ordinary contained input required')
        body = source.read_bytes()
        actual = hashlib.sha256(body).hexdigest()
        if digest is not None and actual != digest:
            raise RuntimeError('Reviewed input changed: '+relative)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(body)
        inputs['artifacts'][relative] = actual
    cache = args.review_cache.resolve()
    for row in record['pythonArtifacts']:
        copy(cache/'wheels'/row['wheel'], 'wheels/'+row['wheel'], row['sha256'])
    for row in record['sourceArchives']:
        if row['scope'] == 'runtime-source-build':
            copy(cache/'sources'/row['archive'], 'sources/'+row['archive'], row['sha256'])
    for row in record['systemPackages']:
        copy(cache/'system-debs'/row['file'], 'packages/'+row['file'], row['sha256'])
    for row in record['nodePackages']:
        copy(cache/'video-node-tarballs'/row['archive'], 'node-tarballs/'+row['archive'], row['sha256'])
    for row in record['modelAssets']:
        copy(cache/'model-assets'/row['target'], 'model-assets/'+row['target'], row['sha256'])
    notices = ROOT/'docs/licenses/native-final-engines'
    manifest = json.loads((notices/'manifest.json').read_text(encoding='utf-8'))
    for row in {x['file']:x for x in manifest['noticeSources']}.values():
        copy(notices/row['file'], 'notices/'+row['file'], row['sha256'])
    copy(notices/'manifest.json', 'notices/manifest.json')
    for source, target in [('Dockerfile.deeptutor-final-engines-personal', 'Dockerfile'), ('install_native_final_engines.py', 'install_native_final_engines.py')]:
        copy(ROOT/'deploy'/source, target)
    copy(ROOT/'docs/execution/native-final-engines-candidate.json', 'dependency-inputs.json')
    inputs['buildInputs'] = {}
    (out/'source-inputs.json').write_text(json.dumps(inputs, indent=2)+'\n', encoding='utf-8')
    print(out)


if __name__ == '__main__':
    main()
