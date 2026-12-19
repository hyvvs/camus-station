"""Actual hidden WebView/OS executable test; no Docker, account or model access."""
from pathlib import Path
import argparse,base64,json,secrets,socket,subprocess,sys,threading
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
ROOT=Path(__file__).resolve().parents[3]
IMAGE=base64.b64decode('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII=')
class Fixture(BaseHTTPRequestHandler):
 def log_message(self,*args):pass
 def respond(self,body,mime='text/html',headers=None):
  self.send_response(200);self.send_header('Content-Type',mime);self.send_header('Content-Length',str(len(body)))
  for k,v in (headers or {}).items():self.send_header(k,v)
  self.end_headers();self.wfile.write(body)
 def do_GET(self):
  if self.path=='/gateway/health':return self.respond(b'{"status":"ok","identityMode":"explicit-single-local-owner"}','application/json')
  if self.path=='/image.png':return self.respond(IMAGE,'image/png')
  if self.path=='/download':return self.respond(b'CAMUS_NATIVE_DOWNLOAD','text/plain',{'Content-Disposition':'attachment; filename="desktop-download.txt"'})
  if self.path=='/opaque.html':return self.respond(b'<script>try { parent.document.body.dataset.escape="bad"; parent.postMessage("ESCAPED","*"); } catch { parent.postMessage("CAMUS_SANDBOX_DENIED","*"); }</script>',headers={'Content-Security-Policy':'sandbox allow-scripts'})
  self.respond(b'<!doctype html><title>Camus Station platform fixture</title><main data-native-platform-fixture><h1>Native platform diagnostics</h1><input type="file"></main>')
 def do_POST(self):
  size=int(self.headers.get('Content-Length','0'));assert size<=1024*1024
  self.respond(json.dumps({'originalBytes':self.rfile.read(size)==IMAGE}).encode(),'application/json')
def main():
 p=argparse.ArgumentParser();p.add_argument('binary',type=Path);args=p.parse_args();binary=args.binary.resolve();assert binary.is_file()
 out=ROOT/'.phase0-artifacts'/('camus-desktop-smoke-'+secrets.token_hex(5));out.mkdir(parents=True)
 try:
  runtime_host='localhost' if sys.platform=='darwin' else 'shell.localhost'
  resolved=socket.getaddrinfo(runtime_host,18105,type=socket.SOCK_STREAM)
  print(json.dumps({'runtimeHostname':runtime_host,'systemResolvesRuntimeHostname':any(row[4][0] in ('127.0.0.1','::1') for row in resolved)}),flush=True)
 except socket.gaierror:
  print(json.dumps({'runtimeHostname':runtime_host,'systemResolvesRuntimeHostname':False}),flush=True)
 server=ThreadingHTTPServer(('127.0.0.1',18105),Fixture);threading.Thread(target=server.serve_forever,daemon=True).start()
 try:
  try:
   result=subprocess.run([str(binary),'--isolated-diagnostic','--startup-failure-once','--platform-smoke','--diagnostic-dir',str(out)],capture_output=True,timeout=90)
  except subprocess.TimeoutExpired as error:
   log=(error.stdout or b'')+b'\n'+(error.stderr or b'')
   (out/'process.private.log').write_bytes(log)
   for line in log.decode('utf-8',errors='replace').splitlines():
    if line.startswith('CAMUS_DIAGNOSTIC '):print(line,flush=True)
   raise RuntimeError('The actual native platform test stalled; no compatibility acceptance.') from None
  (out/'process.private.log').write_bytes(result.stdout+b'\n'+result.stderr)
  report=json.loads((out/'report.json').read_text(encoding='utf-8'));assert result.returncode==0 and report['ok'],report;assert len(report['checks'])>=7
  print(json.dumps({'platform':sys.platform,'nativeWebViewChecks':len(report['checks']),'passed':True,'evidence':str(out.relative_to(ROOT))}))
 finally:server.shutdown();server.server_close()
if __name__=='__main__':main()
