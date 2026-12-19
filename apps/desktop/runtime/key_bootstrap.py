
import os
from pathlib import Path
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
p=Path('/state/openmaic-issuer-private.pem')
if p.exists():
    key=serialization.load_pem_private_key(p.read_bytes(),password=None)
    assert isinstance(key,rsa.RSAPrivateKey) and key.key_size>=2048
else:
    key=rsa.generate_private_key(public_exponent=65537,key_size=2048)
    with os.fdopen(os.open(p,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600),'wb') as f:
        f.write(key.private_bytes(serialization.Encoding.PEM,serialization.PrivateFormat.PKCS8,serialization.NoEncryption()))
