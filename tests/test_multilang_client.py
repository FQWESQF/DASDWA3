"""Mocked client routing and no Luau formatting of foreign dialects."""
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from test_loader import runtime
raw='\x1bLua\x51fixture'
l,c=runtime()
assert 'require your updated Lunatic backend' in c.decompile(raw)
assert l.globals().requests==0
l,c=runtime('{Backend="lunatic",BaseURL="https://backend.example",Engine="auto",Dialect="lua51",FormatLayout=true}')
c.decompile(raw)
assert l.globals().capturedPayload.engine=='auto'
assert l.globals().capturedPayload.dialect=='lua51'
from lupa import LuaRuntime
lua=LuaRuntime(unpack_returned_tuples=True)
lua.execute('''
function getgenv() return _G end
function typeof(v) return type(v) end
task={wait=function() end}
LunaticConfig={Backend="lunatic",BaseURL="https://backend.example",Engine="auto",FormatLayout=true,IncludeSaveHeader=false}
local h={}
function h:JSONEncode(t) payload=t;return t.bytecode end
function h:JSONDecode(t) return {ok=true,output="local value = 1\\nreturn value",dialect="lua51",outputDialect="lua51",selectedEngine="unluac",syntaxValidated=true,warnings={"experimental"}} end
game={GetService=function() return h end}
function request(r) return {StatusCode=200,Body="mock"} end
''')
client=lua.execute((ROOT/'Lunatic.luau').read_text())
report=client.decompileDetailed(raw)
assert report.ok and report.dialect=='lua51' and report.backendSyntaxValidated
assert client.getIntegrationStatus().layoutPasses==0
assert report.source=='local value = 1\nreturn value'
assert not report.semanticValidated
print('Multi-language client payload, hosted-provider guard, metadata and dialect-safe formatting checks passed')
