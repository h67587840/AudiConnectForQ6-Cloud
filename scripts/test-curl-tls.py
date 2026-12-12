"""Offline smoke test of the curl options on a TLS 1.3-only loopback server.
This does not execute the C# transport. Requires Python, OpenSSL and curl.
"""
import gzip
import http.server
import os
import pathlib
import re
import ssl
import subprocess
import tempfile
import threading

source = pathlib.Path(__file__).resolve().parents[1] / 'AudiConnect.Web/Services/AudiTransport.cs'
# Extract the actual curl options from the C# source (the option block is ASCII).
options = re.search(r'new StringBuilder\("([^"\n]*(?:\\"[^"\n]*)*)"\);', source.read_text(encoding='utf-8'))
if not options:
    raise AssertionError('curl configuration not found')
base = bytes(options.group(1), 'ascii').decode('unicode_escape')
vehicle = re.search(r'config.Append\("([^\n]*?)"\);', source.read_text(encoding='utf-8'))
assert vehicle, 'vehicle options not found'
vehicle_options = bytes(vehicle.group(1), 'ascii').decode('unicode_escape')
seen = []
class Handler(http.server.BaseHTTPRequestHandler):
    protocol_version = 'HTTP/1.1'
    def log_message(self, *_): pass
    def do_GET(self):
        seen.append((self.command, self.headers.get('Authorization'), self.connection.version()))
        payload = gzip.compress(b'{"ok":true}')
        self.send_response(207)
        self.send_header('Content-Encoding', 'gzip')
        self.send_header('X-RateLimit-Remaining', '5')
        self.send_header('Content-Length', str(len(payload)))
        self.end_headers(); self.wfile.write(payload)
    def do_POST(self):
        form = self.rfile.read(int(self.headers.get('Content-Length', '0')))
        seen.append((self.command, form, self.connection.version()))
        self.send_response(401); self.send_header('Content-Length', '2'); self.end_headers(); self.wfile.write(b'{}')

with tempfile.TemporaryDirectory() as folder:
    cert, key = (str(pathlib.Path(folder) / p) for p in ('cert.pem','key.pem'))
    subprocess.run(['openssl','req','-x509','-newkey','rsa:2048','-nodes','-days','1','-subj','/CN=localhost','-addext','subjectAltName=DNS:localhost','-keyout',key,'-out',cert], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    server = http.server.ThreadingHTTPServer(('127.0.0.1',0), Handler)
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER); context.minimum_version=ssl.TLSVersion.TLSv1_3; context.load_cert_chain(cert,key)
    server.socket=context.wrap_socket(server.socket,server_side=True)
    thread=threading.Thread(target=server.serve_forever,daemon=True); thread.start()
    url=f'https://localhost:{server.server_port}/test'
    def invoke(extra, trust=True, vehicle_request=False):
        cfg=base+(vehicle_options if vehicle_request else "")+f'url = "{url}"\n'+extra+ (f'cacert = "{cert}"\n' if trust else '')
        env=dict(os.environ,NO_PROXY='localhost,127.0.0.1',no_proxy='localhost,127.0.0.1')
        return subprocess.run(['curl','-q','--config','-'],input=cfg.encode(),capture_output=True,timeout=25,env=env)
    try:
        result=invoke('request = "GET"\nheader = "Authorization: Bearer synthetic-token"\n', vehicle_request=True)
        assert result.returncode==0, result.stderr
        headers,body=result.stdout.split(b'\r\n\r\n',1)
        assert b'207' in headers and b'X-RateLimit-Remaining: 5' in headers and body==b'{"ok":true}'
        assert seen[-1]==('GET','Bearer synthetic-token','TLSv1.3')
        print('PASS: TLS 1.3, GET bearer header, HTTP 207, quota and gzip decoding')
        result=invoke('request = "POST"\nheader = "Content-Type: application/x-www-form-urlencoded; charset=utf-8"\ndata-raw = "grant_type=refresh_token&refresh_token=synthetic%2Btoken"\n')
        assert result.returncode==0 and b'401' in result.stdout and result.stdout.endswith(b'{}')
        assert seen[-1]==('POST',b'grant_type=refresh_token&refresh_token=synthetic%2Btoken','TLSv1.3')
        print('PASS: OAuth form preserved, HTTP 401 preserved')
        before=len(seen); result=invoke('request = "GET"\n',False)
        assert result.returncode==60 and len(seen)==before
        print('PASS: untrusted certificate rejected; no request sent')
    finally:
        server.shutdown(); server.server_close(); thread.join()
