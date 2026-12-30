"""Rollback checks, mocked HTTP client plus real local validation."""
import sys,base64
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from test_loader import runtime
from server import run
l,c=runtime()
assert c.Version in ('1.4.2','1.4.3','1.5.0','1.5.1','1.6.0','1.7.0')
raw=chr(100)+'test'
for method in (c.decompile,c.disassemble,c.cfg):
 assert 'disabled' in method(raw)
assert l.globals().requests==0
r=c.decompileDetailed(raw)
assert not r.ok and r.errorCode=='CLASS_SUPPORT_DISABLED' and r.attempts==0
assert l.globals().requests==0
assert c.inspectBytecode(raw).bytecodeVersion==100 # Generic inspector stays usable.
assert c.inspectBytecode(raw).experimentalClasses is None
assert c.decompile(chr(14)+'test')=='REAL RESPONSE'
assert l.globals().requests==1
try:
 run({'bytecode':base64.b64encode(bytes([100,3])).decode()})
 raise AssertionError('Class input was accepted')
except ValueError as e:assert 'disabled' in str(e)
print('Rollback verified: class requests blocked, ordinary requests forwarded, local class input rejected')
