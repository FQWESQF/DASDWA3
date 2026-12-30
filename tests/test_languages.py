"""Real compiler→adapter→matching compiler→runtime comparisons.
Executes ONLY synthetic programs authored in this test, never user input.
Failures are recorded, not erased or claimed as universal support.
"""
from pathlib import Path
import base64,json,subprocess,sys,tempfile
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import languages
from server import run
FIX=ROOT/'tests/language-fixtures'
FIX.mkdir(exist_ok=True)
PROGRAMS={
 'arithmetic':'local answer = 40 + 2\nprint(answer)\n',
 'loops':'local total = 0\nfor i = 1, 5 do total = total + i end\nlocal n = 3\nwhile n > 0 do n = n - 1 end\nprint(total, n)\n',
 'branches':'local classify = function(x)\n if x < 0 then return "negative" elseif x == 0 then return "zero" else return "positive" end\nend\nprint(classify(-1), classify(0), classify(2))\n',
 'tables':'local t = {a = 2, b = 4, 6, 8}\nt.a = t.a + 5\nprint(t.a, t.b, t[1], t[2])\n',
 'captures':'local value = 7\nlocal f = function() return CAPTURE + 3 end\nprint(f())\nvalue = 11\nprint(f())\n',
 'side_effects':'calls = 0\nlocal mark = function(x) calls = calls + 1; print("call", x); return x, x + 1 end\nlocal a, b = mark(2)\nprint(a, b, calls)\n',
}
results=[]
with tempfile.TemporaryDirectory(prefix='lunatic-language-tests-') as tmp:
 folder=Path(tmp)
 helper=folder/'compile-jit.lua'
 helper.write_text('local f=assert(loadfile(arg[1]));local o=assert(io.open(arg[2],"wb"));o:write(string.dump(f,arg[3]=="strip"));o:close()')
 for dialect in ['lua40','lua50','lua51','lua52','lua53','lua54','luajit20','luajit21']:
  runtime=languages.ENG/('luajit' if dialect=='luajit21' else dialect)
  for name,source in PROGRAMS.items():
   if dialect=='lua40' and name=='tables':source='local t = {6, 8; a = 2, b = 4}\nt.a = t.a + 5\nprint(t.a, t.b, t[1], t[2])\n'
   source=source.replace('CAPTURE','%value' if dialect=='lua40' else 'value')
   file=folder/(name+'.lua');file.write_text(source)
   for stripped in (False,True):
    chunk=folder/(name+'.luac')
    record={'dialect':dialect,'fixture':name,'stripped':stripped}
    try:
     if dialect.startswith('luajit'):command=[runtime,helper,file,chunk,'strip' if stripped else 'debug']
     else:command=[languages.ENG/dialect.replace('lua','luac',1),*(['-s'] if stripped else []),'-o',chunk,file]
     languages.execute(command,folder,timeout=8)
     data=chunk.read_bytes();assert languages.detect(data)==dialect
     (FIX/(dialect+'-'+name+('-stripped' if stripped else '')+'.luac')).write_bytes(data)
     r=run({'bytecode':base64.b64encode(data).decode(),'engine':'auto','dialect':dialect})
     record.update(ok=r['ok'],syntaxValidated=r.get('syntaxValidated',False),selectedEngine=r.get('selectedEngine'))
     if not r['ok']:record['error']=r.get('error');record['validationError']=r.get('validationError')
     else:
      output=folder/'recovered.lua';output.write_text(r['output'])
      before,_=languages.execute([runtime,file],folder,timeout=5)
      after,_=languages.execute([runtime,output],folder,timeout=5)
      record['sameObservableOutput']=before==after
      if before!=after:record.update(originalOutput=before,recoveredOutput=after)
    except Exception as e:record.update(ok=False,error=str(e))
    results.append(record)
    print(dialect,name,'stripped' if stripped else 'debug',record.get('ok'),record.get('sameObservableOutput'),flush=True)
report={'method':'96 service cases after fail-closed gates (Lua 4.0 disabled; stripped Lua/LuaJIT rejected). The API never executes uploaded source/bytecode. This test alone executes authored fixtures and reconstructed source in the matching runtime and compares stdout. No universal semantic proof or Oracle equivalence claim.','results':results}
(ROOT/'tests/language-results.json').write_text(json.dumps(report,indent=2))
for d in ['lua40','lua50','lua51','lua52','lua53','lua54','luajit20','luajit21']:
 group=[r for r in results if r['dialect']==d]
 if d!='lua40':assert any(r['fixture']=='arithmetic' and not r['stripped'] and r.get('sameObservableOutput') for r in group),(d,group)
 if d=='lua40':assert all(not r['ok'] for r in group)
 if d!='lua40':
  assert all(r.get('sameObservableOutput') for r in group if not r['stripped']),(d,group)
  assert all(not r['ok'] for r in group if r['stripped']),(d,group)
 print(d,sum(r.get('sameObservableOutput',False) for r in group),'/',len(group),'runtime comparisons matched')
print('Recorded all failures in tests/language-results.json. Experimental adapters, not a guarantee.')
