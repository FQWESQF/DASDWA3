from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from pathlib import Path
from output import clean_source_header
import hybrid, languages, oracle_adapter
import json,subprocess,base64,time,hashlib,threading,os,hmac
ROOT=Path(__file__).resolve().parent
PYTHON=Path(os.environ.get('LUNATIC_WORKER_PYTHON',str(ROOT/'runtime/python/bin/python3')))
LIMIT=2*1024*1024
slots=threading.BoundedSemaphore(3)
OPTIONS={'transformCompoundAssignments':True,'virtualizeContinues':True,'showFunctionInfo':True,'upvalueComments':True,'forNumericSugaring':False,'genericForSugaring':False,'collapseGuardClasuses':True,'expandWhileCondition':False,'inlineEmptyFunctions':True,'emitUtf':True,'useConst':False,'stringInterpolation':True,'typeAnnotations':False,'inlineTroughBlock':False}
def run(req):
    if req.get('mode','decompile') not in ('decompile','disassemble','cfg'): raise ValueError('Unsupported operation')
    b=base64.b64decode(req.get('bytecode',''),validate=True)
    if not b or len(b)>LIMIT: raise ValueError('Supply bytecode between 1 byte and 2 MiB')
    dialect=languages.detect(b,req.get('dialect','auto'))
    opts=req.get('options',{})
    if not isinstance(opts,dict) or any(k not in OPTIONS or type(v)!=bool for k,v in opts.items()): raise ValueError('Unknown option or non-boolean value')
    if req.get('mode','decompile')=='decompile':
        req=dict(req, options={'typeAnnotations':False,'useConst':False,'emitUtf':True,**opts})
    if not slots.acquire(blocking=False): raise ValueError('Engine busy. Please retry shortly.')
    start=time.perf_counter()
    try:
        provider=req.get('engine','auto')
        if provider not in ('auto','lunaux','hybrid','oracle'): raise ValueError('Unknown engine')
        if dialect!='luau':
            if provider!='auto':raise ValueError('Select Auto / dialect adapter for standard Lua or LuaJIT; selected engine is Luau-only')
            if req.get('mode','decompile')!='decompile':raise ValueError('This dialect adapter currently supports source decompilation only')
            out=languages.decompile(b,dialect)
            if opts:out.setdefault('warnings',[]).append('Luau-specific engine options were not applied to this dialect')
        elif provider=='oracle':
            if req.get('mode','decompile')!='decompile':raise ValueError('Oracle adapter supports source decompilation only')
            out=oracle_adapter.decompile(b,req.get('oracleOptions',{}))
            with __import__('tempfile').TemporaryDirectory(prefix='lunatic-oracle-check-') as tmp:
                valid,detail=hybrid.validate(out['output'],Path(tmp),'oracle')
            out['syntaxValidated']=valid
            if not valid:out={'ok':False,'error':'Oracle output rejected by the official Luau parser','validationError':detail,'selectedEngine':'oracle-http','semanticValidated':False}
        elif (provider=='hybrid' or (provider=='auto' and hybrid.available())) and req.get('mode','decompile')=='decompile':
            out=hybrid.decompile(b,req.get('options',{}),req.get('preference','lunaux'),req.get('preset','default'))
        else:
            p=subprocess.run([str(PYTHON),str(ROOT/'worker.py')],input=json.dumps(req),capture_output=True,text=True,timeout=25,cwd=ROOT)
            try: out=json.loads(p.stdout)
            except Exception: raise ValueError('Native engine failed safely in an isolated process (exit %s)'%p.returncode)
        out.setdefault('selectedEngine','lunaux')
        out.update(dialect=dialect,outputDialect=dialect,extension='.luau' if dialect=='luau' else '.lua')
        if req.get('mode','decompile')=='decompile' and out.get('ok'):
            out['output']=clean_source_header(out['output'])
        out.update(elapsed=round((time.perf_counter()-start)*1000),size=len(b),sha256=hashlib.sha256(b).hexdigest())
        return out
    except subprocess.TimeoutExpired: raise ValueError('Engine exceeded the 25 second execution limit')
    finally: slots.release()
class Handler(BaseHTTPRequestHandler):
    def send(self,status,data,ctype='application/json'):
        body=json.dumps(data).encode() if ctype=='application/json' else data
        self.send_response(status);self.send_header('Content-Type',ctype);self.send_header('Content-Length',str(len(body)));self.send_header('X-Content-Type-Options','nosniff');self.end_headers();self.wfile.write(body)
    def do_GET(self):
        path=self.path.split('?')[0]
        if path=='/healthz': return self.send(200,{'ok':True})
        if path=='/': return self.send(200,(ROOT/'index.html').read_bytes(),'text/html; charset=utf-8')
        if path=='/api/status': return self.send(200,{'engine':'LunaUX 1.4.9','backend':'local native · Python 3.12','ready':PYTHON.exists() and (ROOT/'engine/luna.so').exists(),'options':OPTIONS,'hybridReady':hybrid.available(),'languages':languages.status(),'oracleConfigured':oracle_adapter.configured(),'oracleLiveVerified':False,'referencePresetReady':False,'authRequired':bool(os.environ.get('LUNATIC_ACCESS_TOKEN',''))})
        if path=='/api/languages': return self.send(200,languages.status())
        if path=='/api/samples': return self.send(200,[p.stem for p in sorted((ROOT/'samples').glob('*.luauc'))])
        if path.startswith('/api/sample/'):
            name=path.rsplit('/',1)[-1]
            if name not in [p.stem for p in (ROOT/'samples').glob('*.luauc')]: return self.send(404,{'error':'Sample not found'})
            return self.send(200,{'bytecode':base64.b64encode((ROOT/'samples'/f'{name}.luauc').read_bytes()).decode()})
        return self.send(404,{'error':'Not found'})
    def do_POST(self):
        if self.path!='/api/run': return self.send(404,{'error':'Not found'})
        token=os.environ.get('LUNATIC_ACCESS_TOKEN','')
        if token and not hmac.compare_digest(self.headers.get('Authorization','').encode(),('Bearer '+token).encode()):
            return self.send(401,{'ok':False,'error':'Backend access token required'})
        try:
            self.connection.settimeout(20)
            n=int(self.headers.get('Content-Length',0))
            if n<=0 or n>3*LIMIT: raise ValueError('Invalid request size')
            req=json.loads(self.rfile.read(n))
            if not isinstance(req,dict): raise ValueError('Expected JSON object')
            out=run(req);self.send(200 if out['ok'] else 422,out)
        except Exception as e: self.send(400,{'ok':False,'error':str(e)})
if __name__=='__main__':
    port=int(os.environ.get('PORT','8000'))
    print('Lunatic Decompiler listening on port '+str(port),flush=True)
    ThreadingHTTPServer(('0.0.0.0',port),Handler).serve_forever()
