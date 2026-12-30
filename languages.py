"""Original Lunatic dialect registry and separate licensed-engine adapters.
No VM translation, no source execution and no Oracle engine code.
"""
from pathlib import Path
import os,signal,shutil,struct,subprocess,sys,tempfile,time
ROOT=Path(__file__).resolve().parent
ENG=ROOT/'engine/languages'
LIMIT=2*1024*1024
DIALECTS={'lua40':'Lua 4.0','lua50':'Lua 5.0','lua51':'Lua 5.1','lua52':'Lua 5.2','lua53':'Lua 5.3','lua54':'Lua 5.4','luajit20':'LuaJIT 2.0','luajit21':'LuaJIT 2.1','luau':'Luau'}
VERSIONS={0x40:'lua40',0x50:'lua50',0x51:'lua51',0x52:'lua52',0x53:'lua53',0x54:'lua54'}

def detect(data,requested='auto'):
    if requested not in ('auto',*DIALECTS):raise ValueError('Unknown dialect')
    if not isinstance(data,bytes) or not data or len(data)>LIMIT:raise ValueError('Supply bytecode between 1 byte and 2 MiB')
    if data.startswith(b'\x1bLua'):
        if len(data)<5:raise ValueError('Truncated Lua header')
        found=VERSIONS.get(data[4])
        if not found:raise ValueError('Unsupported standard Lua version 0x%02x'%data[4])
    elif data.startswith(b'\x1bLJ'):
        if len(data)<4:raise ValueError('Truncated LuaJIT header')
        found={1:'luajit20',2:'luajit21'}.get(data[3])
        if not found:raise ValueError('Unsupported LuaJIT bytecode revision')
    elif data[0]==100:raise ValueError('Experimental Luau class bytecode v100 is disabled; no engine was invoked')
    elif data[0] in range(3,15):
        # Luau has no magic signature. This is a version-byte candidate only;
        # the real parser must validate its contents. Never a catch-all route.
        found='luau'
    else:raise ValueError('Unrecognized bytecode; expected a supported Lua, LuaJIT or Luau header, not source/model/compressed data')
    if requested!='auto' and requested!=found:raise ValueError('Dialect mismatch: requested %s, header indicates %s'%(requested,found))
    return found

def status():
    out=[]
    for dialect,label in DIALECTS.items():
        if dialect=='luau':
            ready=(ROOT/'engine/luna.so').exists() and (ROOT/'runtime/python/bin/python3').exists()
            engine='lunaux / optional luacid'
        elif dialect=='lua40':ready=False;engine='lua4dec (disabled after behavioral failures)'
        elif dialect.startswith('luajit'):ready=(ENG/'ljd/main.py').exists() and (ENG/('luajit20' if dialect=='luajit20' else 'luajit')).exists();engine='LJD'
        else:ready=(ENG/'unluac.jar').exists() and bool(shutil.which('java')) and (ENG/dialect.replace('lua','luac',1)).exists();engine='unluac'
        out.append({'dialect':dialect,'label':label,'ready':bool(ready),'engine':engine,'quality':'experimental; per-input validation, not a semantic guarantee','outputDialect':dialect,'extension':'.luau' if dialect=='luau' else '.lua','limitations':('Recognized but disabled: behavioral regressions in candidate engine. No source recovery offered' if dialect=='lua40' else 'Debug metadata required; stripped input is rejected after behavioral regressions. Other engine limitations remain')})
    return out

def execute(command,folder,memory=768,timeout=25):
    """Bound child CPU/address space/file output and kill its group on timeout.
    No untrusted source or bytecode is executed by this function's callers.
    """
    with tempfile.TemporaryFile() as stdout,tempfile.TemporaryFile() as stderr:
        process=subprocess.Popen([sys.executable,str(ROOT/'engine_exec.py'),str(memory),*map(str,command)],cwd=folder,stdin=subprocess.DEVNULL,stdout=stdout,stderr=stderr,start_new_session=True)
        try:process.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            os.killpg(process.pid,signal.SIGKILL);process.wait()
            raise ValueError('Language engine exceeded its wall-time limit')
        stdout.seek(0);stderr.seek(0)
        output=stdout.read(LIMIT+1);err=stderr.read(16000).decode('utf-8','replace').replace(str(folder),'<temporary>')
        if len(output)>LIMIT:raise ValueError('Language engine output exceeds 2 MiB')
        if process.returncode:raise ValueError('Language engine failed (exit %s): %s'%(process.returncode,err[:2000]))
        return output.decode('utf-8','strict'),err

def preflight_lua40(data):
    """Bounds-check legacy engine's fixed layout before invoking its C++ reader.
    This rejects unknown layouts; it is not full instruction semantics validation.
    """
    if len(data)<21 or data[:13]!=b'\x1bLua\x40\x01\x04\x08\x04\x20\x06\x09\x08':
        raise ValueError('Lua 4.0 layout unsupported: need little-endian int32/size_t64/instruction32/double64')
    if abs(struct.unpack_from('<d',data,13)[0]-3.14159265358979323846e8)>0.0000001:raise ValueError('Lua 4.0 numeric test mismatch')
    position=21;nodes=0
    def take(n):
        nonlocal position
        if n<0 or n>len(data)-position:raise ValueError('Truncated or invalid Lua 4.0 chunk')
        start=position;position+=n;return data[start:position]
    def integer():return struct.unpack('<i',take(4))[0]
    def count():
        n=integer()
        if n<0 or n>len(data):raise ValueError('Invalid Lua 4.0 count')
        return n
    def string():
        length=struct.unpack('<Q',take(8))[0]
        # read_string in this upstream engine cannot handle zero length.
        if length<1:raise ValueError('Lua 4.0 engine does not support absent string metadata')
        if take(length)[-1]!=0:raise ValueError('Unterminated Lua 4.0 string')
    def function(depth):
        nonlocal nodes
        nodes+=1
        if depth>64 or nodes>10000:raise ValueError('Lua 4.0 nesting/prototype limit exceeded')
        string();integer();params=integer();vararg=take(1)[0];stack=integer()
        if not 0<=params<=250 or vararg not in (0,1) or not 0<=stack<=250:raise ValueError('Invalid Lua 4.0 function header')
        for _ in range(count()):string();integer();integer()
        take(count()*4)
        for _ in range(count()):string()
        take(count()*8)
        for _ in range(count()):function(depth+1)
        take(count()*4)
    function(0)
    if position!=len(data):raise ValueError('Trailing bytes in Lua 4.0 chunk')

def validate_source(text,dialect,folder):
    source=Path(folder)/'validation.lua';source.write_text(text)
    if dialect.startswith('luajit'):
        # Run only this trusted parser helper, NEVER the supplied program.
        helper=Path(folder)/'validate.lua'
        helper.write_text('local f,e=loadfile(arg[1]); if not f then io.stderr:write(e); os.exit(1) end\n')
        command=[ENG/('luajit20' if dialect=='luajit20' else 'luajit'),helper,source]
    else:command=[ENG/dialect.replace('lua','luac',1),'-p',source]
    try:execute(command,folder,timeout=8);return True,None
    except Exception as e:return False,str(e)

def decompile(data,dialect):
    started=time.perf_counter()
    if dialect=='lua40':raise ValueError('Lua 4.0 recognized but disabled after behavioral regressions in the candidate engine')
    info=next((s for s in status() if s['dialect']==dialect),None)
    if not info or not info['ready']:raise ValueError('Compatible engine/compiler is not installed for '+dialect)
    if dialect=='luau':raise ValueError('Luau must use its existing adapter')
    if dialect.startswith('luajit'):
        # Dump flags are ULEB128; the stripped bit is in the first flag byte.
        if len(data)<5:raise ValueError('Truncated LuaJIT flags')
        if data[4] & 2:raise ValueError('Stripped LuaJIT bytecode disabled after behavioral regressions; debug metadata required')
    result={'ok':False,'dialect':dialect,'outputDialect':dialect,'extension':'.lua','selectedEngine':info['engine'],'syntaxValidated':False,'semanticValidated':False,'warnings':['Experimental adapter. Names/comments and original source layout may not be recoverable. Syntax acceptance is not proof of equivalent behavior.']}
    with tempfile.TemporaryDirectory(prefix='lunatic-language-') as tmp:
        folder=Path(tmp);inputfile=folder/'input.luac';inputfile.write_bytes(data)
        if dialect=='lua40':command=[ENG/'lua4dec',inputfile];memory=768
        elif dialect.startswith('luajit'):
            output=folder/'output.lua'
            command=[sys.executable,ENG/'ljd/main.py','--unsafe','false','-f',inputfile,'-o',output];memory=768
        else:
            command=['java','-Xmx192m','-Xss512k','-XX:+UseSerialGC','-XX:CompressedClassSpaceSize=64m','-XX:ReservedCodeCacheSize=64m','-cp',ENG/'unluac.jar','LunaticUnluac',inputfile];memory=1536
        text,stderr=execute(command,folder,memory)
        if dialect.startswith('luajit'):
            if not output.exists() or output.stat().st_size>LIMIT:raise ValueError('LuaJIT engine produced no bounded source file')
            text=output.read_text()
            # LJD can catch internal errors and still write a source fragment.
            # Never advertise such a fragment as successfully reconstructed.
            if any(marker in text for marker in ('-- DECOMPILER ERROR','-- ERROR:','-- WARNING:')) or 'Traceback (most recent call last)' in stderr:
                raise ValueError('LuaJIT engine reported an incomplete reconstruction')
        if not text.strip():raise ValueError('Engine returned empty source')
        valid,detail=validate_source(text,dialect,folder)
        result['syntaxValidated']=valid
        if not valid:return dict(result,error='Recovered source rejected by the matching dialect compiler',validationError=detail)
        result.update(ok=True,output=text,elapsed=round((time.perf_counter()-started)*1000))
        return result
