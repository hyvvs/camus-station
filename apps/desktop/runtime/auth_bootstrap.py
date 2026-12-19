
import json,os,sys
from pathlib import Path
p=Path('/app/data/user/settings/auth.json');auth=json.load(sys.stdin)
p.parent.mkdir(parents=True,exist_ok=True)
if p.exists():
    assert json.loads(p.read_text())==auth, 'Existing native authentication differs; refusing replacement'
else:
    with os.fdopen(os.open(p,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600),'w') as f:json.dump(auth,f)
