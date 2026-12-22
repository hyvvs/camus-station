import json,secrets,sys
from identity import hash_password
password=secrets.token_urlsafe(32)
values={k:secrets.token_hex(32) for k in ('GATEWAY_LOCAL_SUBJECT','GATEWAY_SESSION_SECRET','GATEWAY_INTERNAL_SECRET','CAMUS_CLASSROOM_SKILLS_KEY','PERSISTENCE_POSTGRES_PASSWORD')}
values['GATEWAY_LOCAL_PASSWORD_SCRYPT']=hash_password(password)
print(json.dumps({'environment':values,'nativeBootstrapPassword':password}))
