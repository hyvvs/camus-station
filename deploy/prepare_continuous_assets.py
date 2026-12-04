"""Prepare immutable native presentation assets for the isolated continuous host.

Reads only static/public paths from new, never-started throwaway containers.
No owner volumes, configuration or native running container is read or changed.
"""
from pathlib import Path
import argparse, hashlib, json, re, secrets, subprocess
from urllib.parse import urljoin

ROOT = Path(__file__).resolve().parents[1]
ARTIFACTS = ROOT / '.phase0-artifacts'


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--tutor-image',required=True)
    parser.add_argument('--classroom-image',required=True)
    args=parser.parse_args()
    run=secrets.token_hex(5);out=(ARTIFACTS/('continuous-assets-'+run)).resolve()
    if not out.is_relative_to(ARTIFACTS.resolve()) or out.exists():raise RuntimeError('Invalid generated asset directory')
    out.mkdir(parents=True)
    def docker(*values):return subprocess.check_output(['docker',*values],cwd=ROOT,text=True,timeout=90).strip()
    metadata={'kind':'Immutable native static/public build inputs; no running container or owner volume','images':{}}
    for engine,image,base in [('tutor',args.tutor_image,'/app/web'),('classroom',args.classroom_image,'/app')]:
        image_id=docker('image','inspect','--format','{{.Id}}',image)
        name='camus-assets-'+engine+'-'+run
        cid=docker('create','--name',name,'--label','camus.asset-build='+run,image,'/bin/true')
        folder=out/engine;folder.mkdir()
        try:
            if docker('inspect','--format','{{index .Config.Labels "camus.asset-build"}}',cid)!=run:raise RuntimeError('Asset container label mismatch')
            docker('cp',cid+':'+base+'/.next/static',str(folder/'static'))
            docker('cp',cid+':'+base+'/public',str(folder/'public'))
            if engine == 'classroom':
                temporary = folder/'server-reference-manifest.private.json'
                docker('cp',cid+':'+base+'/.next/server/server-reference-manifest.json',str(temporary))
                references = json.loads(temporary.read_text(encoding='utf-8'))
                actions = {key: {'filename': value.get('filename'), 'exportedName': value.get('exportedName')}
                           for key,value in references.get('node',{}).items()}
                temporary.unlink()  # Never copy the native encryption key into public assets.
                expected = [('lib/workbench/workspace-actions.ts','deleteWorkspaceSession')]
                if sorted((v['filename'],v['exportedName']) for v in actions.values()) != expected:
                    raise RuntimeError('Native Server Action inventory changed; review its adapter')
                (folder/'actions.json').write_text(json.dumps(actions,indent=2)+'\n',encoding='utf-8')
        finally:
            if docker('inspect','--format','{{index .Config.Labels "camus.asset-build"}}',cid)==run:docker('rm','-v',cid)
        css=[]
        for file in sorted((folder/'static').rglob('*.css')):
            relative=file.relative_to(folder/'static').as_posix()
            source_url='/_next/static/'+relative
            def rewrite(match):
                value=match[2]
                if value.startswith(('data:','http:','https:','//','#')):return match[0]
                absolute=urljoin(source_url,value)
                return 'url("/native-assets/'+engine+absolute+'")'
            text=re.sub(r'url\(([\"\']?)([^)\"\']+)\1\)',rewrite,file.read_text(encoding='utf-8'))
            css.append('/* '+source_url+' */\n'+text)
        if not css:raise RuntimeError('Native compiled CSS is missing')
        bundle=folder/'native.css';bundle.write_text('\n'.join(css),encoding='utf-8',newline='\n')
        metadata['images'][engine]={'image':image_id,'cssFiles':len(css),'cssSha256':hashlib.sha256(bundle.read_bytes()).hexdigest(),'staticFiles':sum(p.is_file() for p in (folder/'static').rglob('*')),'publicFiles':sum(p.is_file() for p in (folder/'public').rglob('*'))}
    (out/'manifest.json').write_text(json.dumps(metadata,indent=2)+'\n',encoding='utf-8')
    print(out.relative_to(ROOT));print(json.dumps(metadata))


if __name__=='__main__':main()
