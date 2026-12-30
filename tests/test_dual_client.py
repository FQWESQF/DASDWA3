"""Mocked transport only: no live Luacid API call."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from test_loader import runtime
l,c=runtime('{Backend="luacid"}')
assert c.Version=='1.7.0'
assert c.decompile(chr(6)+'abc')=='REAL RESPONSE'
r=l.globals().capturedRequest
assert r.Url.startswith('https://api.luacid.dev/decompile?')
assert r.Headers['Content-Type']=='text/plain'
assert r.Body=='BmFiYw=='
assert l.globals().requests==1
assert 'source decompilation only' in c.disassemble(chr(6)+'abc')
assert l.globals().requests==1
assert '512 KiB' in c.decompile(chr(6)+'x'*(512*1024))
assert l.globals().requests==1
assert 'own preset' in c.decompile(chr(6)+'abc',l.table_from({'useConst':True}))
l,c=runtime('{Backend="lunatic",BaseURL="https://my-backend.example",Engine="hybrid",EnginePreference="luacid"}')
assert c.decompile(chr(6)+'abc')=='LOCAL SOURCE'
assert l.globals().capturedPayload.engine=='hybrid' and l.globals().capturedPayload.preference=='luacid'
print('Luacid base64/source-only/size/option guards and explicit hybrid payload mocked checks passed')
