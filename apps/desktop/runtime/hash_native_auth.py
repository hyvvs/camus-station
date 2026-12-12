import bcrypt,json,sys
print(json.dumps({'version':1,'enabled':True,'username':'workspace-owner','password_hash':bcrypt.hashpw(sys.stdin.buffer.read(),bcrypt.gensalt()).decode(),'token_expire_hours':24,'cookie_secure':False,'private_login_hosts':[]}))
