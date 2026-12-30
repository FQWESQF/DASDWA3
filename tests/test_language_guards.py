"""Routing, fail-closed paths, and historical Oracle protocol mocks; no live Oracle calls."""
from pathlib import Path
import base64,io,json,os,sys,unittest.mock as mock,urllib.error,tempfile
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import languages,oracle_adapter,server
checks=0
for data,dialect in [(b'\x1bLua\x40','lua40'),(b'\x1bLua\x50','lua50'),(b'\x1bLua\x54','lua54'),(b'\x1bLJ\x01','luajit20'),(b'\x1bLJ\x02','luajit21'),(b'\x06\x03','luau')]:
 assert languages.detect(data)==dialect;checks+=1
for data in [b'',b'print("source")',b'\x1bLua',b'\x1bLua\x55',b'\x1bLJ\x03',b'\x64hello',b'PKcompressed']:
 try:languages.detect(data);raise AssertionError('accepted unknown format')
 except ValueError:checks+=1
try:languages.detect(b'\x1bLJ\x02','lua51');raise AssertionError('mismatch accepted')
except ValueError:checks+=1
for mode,engine in [('cfg','auto'),('decompile','lunaux'),('decompile','oracle')]:
 with mock.patch.object(languages,'decompile',side_effect=AssertionError('must not invoke wrong engine')):
  try:server.run({'bytecode':base64.b64encode(b'\x1bLua\x54junk').decode(),'mode':mode,'engine':engine});raise AssertionError('wrong route accepted')
  except ValueError:checks+=1
with mock.patch.dict(os.environ,{'ORACLE_API_KEY':''}):
 try:oracle_adapter.decompile(b'\x06fixture');raise AssertionError('missing key accepted')
 except ValueError as e:assert 'not configured' in str(e);checks+=1
for opt in [{'madeUpOracleFeature':True},{'sugarLocalFunctions':'yes'},{'renamingType':'MAGIC'}]:
 try:oracle_adapter.validate_options(opt);raise AssertionError('invalid option accepted')
 except ValueError:checks+=1
class Response:
 status=200
 def __enter__(self):return self
 def __exit__(self,*a):pass
 def read(self,limit):return b'local answer = 42\nreturn answer\n'
class Opener:
 def open(self,req,timeout):
  assert req.full_url=='https://oracle.mshq.dev/decompile'
  assert req.get_header('Authorization')=='Bearer test-only-not-real'
  body=json.loads(req.data)
  assert base64.b64decode(body['script'])==b'\x06fixture'
  assert body['decompilerOptions']=={'sugarLocalFunctions':True}
  assert timeout==20
  return Response()
with mock.patch.dict(os.environ,{'ORACLE_API_KEY':'test-only-not-real'}),mock.patch('urllib.request.build_opener',return_value=Opener()):
 r=oracle_adapter.decompile(b'\x06fixture',{'sugarLocalFunctions':True})
 assert r['ok'] and not r['semanticValidated'] and not r['oracleLiveVerified'];checks+=1
for code in [302,400,401,402,403,429,500,502,524]:
 class ErrorOpener:
  def open(self,*a,**kw):raise urllib.error.HTTPError(oracle_adapter.ENDPOINT,code,'error',{},io.BytesIO(b'PRIVATE SOURCE / KEY'))
 with mock.patch.dict(os.environ,{'ORACLE_API_KEY':'test-only-not-real'}),mock.patch('urllib.request.build_opener',return_value=ErrorOpener()):
  try:oracle_adapter.decompile(b'\x06fixture');raise AssertionError('HTTP failure accepted')
  except ValueError as e:assert 'PRIVATE' not in str(e) and str(code) in str(e);checks+=1
with tempfile.TemporaryDirectory() as tmp:
 try:languages.execute([sys.executable,'-c','import time; time.sleep(10)'],Path(tmp),timeout=.1);raise AssertionError('timeout not enforced')
 except ValueError as e:assert 'wall-time' in str(e);checks+=1
# Representative truncations must fail before legacy C++ reader is invoked.
p=ROOT/'tests/language-fixtures/lua40-arithmetic.luac'
if p.exists():
 data=p.read_bytes()
 for n in [1,5,13,21,30,len(data)-1]:
  try:languages.preflight_lua40(data[:n]);raise AssertionError('truncated legacy input accepted')
  except ValueError:checks+=1
print(checks,'routing/resource/protocol checks passed; Oracle HTTP is mocked, not live verified')
