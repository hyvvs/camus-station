"""Render only owned native-export fixtures with the already-approved Office profile."""
import argparse
import base64
import hashlib
import json
from pathlib import Path
import secrets
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'deploy'))
from native_rollout import API_IMAGE


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--artifacts', required=True)
    args = parser.parse_args()
    folder = Path(args.artifacts).resolve()
    assert folder.is_relative_to((ROOT / '.phase0-artifacts').resolve())
    receipt = json.loads((folder / 'native-export-formats.private.json').read_text(encoding='utf-8'))
    assert len(receipt['downloads']) == 7
    nonce = secrets.token_hex(5)
    target = folder / ('office-render-' + nonce)
    inputs = target / 'input'
    inputs.mkdir(parents=True, exist_ok=False)
    for key, suffix in [('pptx-placeholders', '.pptx'), ('pptx-slides', '.pptx'), ('script-docx', '.docx')]:
        source = folder / ('native-export-' + key + '.private' + suffix)
        row = next(r for r in receipt['downloads'] if r['key'] == key)
        assert hashlib.sha256(source.read_bytes()).hexdigest() == row['sha256']
        shutil.copyfile(source, inputs / (key + suffix))
    probe = r'''import base64,json,subprocess
from pathlib import Path
import pymupdf as fitz
out=Path('/tmp/render');out.mkdir()
rows=[]
for src in sorted(Path('/input').iterdir()):
 p=subprocess.run(['libreoffice','-env:UserInstallation=file:///tmp/lo-profile','--headless','--convert-to','pdf','--outdir',str(out),str(src)],capture_output=True,text=True,timeout=90)
 assert p.returncode==0,(src.name,p.stderr)
 pdf=out/(src.stem+'.pdf');assert pdf.is_file(),(src.name,p.stdout,p.stderr)
 doc=fitz.open(pdf);expected=3 if src.stem=='pptx-placeholders' else 1
 assert len(doc)==expected,(src.name,len(doc))
 text=' '.join(page.get_text() for page in doc)
 if src.stem=='script-docx':assert 'DeepTutor, OpenMAIC and Dito are literal names in these learner notes.' in text
 if src.stem=='pptx-placeholders':assert 'Check understanding' in text and 'Interactive practice' in text
 if src.stem=='pptx-placeholders':
  assert 'Quiz scene. Answers are not included in this deck.' in text, 'Quiz placeholder description lost rendered text'
  assert 'Interactive web page. Open it online or scan the QR code.' in text, 'Interactive placeholder description lost rendered text'
 pages=[]
 for i,page in enumerate(doc):
  pix=page.get_pixmap(matrix=fitz.Matrix(1,1),alpha=False)
  pages.append({'name':src.stem+'-'+str(i+1)+'.png','bytes':base64.b64encode(pix.tobytes('png')).decode()})
 rows.append({'source':src.name,'pageCount':len(doc),'text':text,'pdf':base64.b64encode(pdf.read_bytes()).decode(),'pages':pages})
print(json.dumps({'rendered':rows}))
'''
    name = 'camus-native-export-office-' + nonce
    label = 'camus.native-export-office=' + nonce
    def run(*cmd):
        return subprocess.check_output(cmd, cwd=ROOT, timeout=330)
    before = set(run('docker', 'ps', '-aq', '--no-trunc').decode().splitlines())
    before_volumes = set(run('docker', 'volume', 'ls', '-q').decode().splitlines())
    created = False
    try:
        run('docker', 'create', '--name', name, '--label', label, '--network', 'none',
            '--user', '1000:1000', '--read-only', '--cap-drop', 'ALL',
            '--security-opt', 'no-new-privileges:true', '--memory', '2g', '--cpus', '2',
            '--pids-limit', '128', '--tmpfs', '/tmp:rw,nosuid,nodev,size=536870912,mode=1777',
            '--mount', 'type=bind,source=' + str(inputs) + ',target=/input,readonly',
            '--entrypoint', 'python', API_IMAGE, '-c', probe)
        created = True
        run('docker', 'start', name)
        status = int(run('docker', 'wait', name).decode().strip())
        raw = run('docker', 'logs', name)
        (target / 'office-process.private.log').write_bytes(raw)
        assert status == 0, 'Isolated Office rendering failed'
        result = json.loads(raw)
        for row in result['rendered']:
            (target / (Path(row['source']).stem + '.pdf')).write_bytes(base64.b64decode(row.pop('pdf')))
            for page in row.pop('pages'):
                (target / page['name']).write_bytes(base64.b64decode(page['bytes']))
        result.update({'image': API_IMAGE, 'network': 'none', 'ownerDesktopOperated': False})
        (target / 'office-render.private.json').write_text(json.dumps(result, indent=2), encoding='utf-8')
        print(json.dumps({'folder': str(target), 'documents': len(result['rendered']), 'pages': sum(r['pageCount'] for r in result['rendered'])}))
    finally:
        if created:
            config = json.loads(run('docker', 'inspect', name))[0]['Config']
            assert config['Labels'].get('camus.native-export-office') == nonce
            run('docker', 'rm', '-f', name)
        assert set(run('docker', 'ps', '-aq', '--no-trunc').decode().splitlines()) == before
        assert set(run('docker', 'volume', 'ls', '-q').decode().splitlines()) == before_volumes


if __name__ == '__main__':
    main()
