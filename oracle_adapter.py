"""Optional historical Oracle HTTP protocol adapter, not Oracle engine code.
Protocol reference: ActualMasterOogway/oracle.luau 1.0.5 (2025-01-13).
Original implementation; the GPL wrapper is not embedded/imported.
Live authentication, API compatibility and reconstruction quality unverified.
"""
import base64,json,os,urllib.request,urllib.error
ENDPOINT='https://oracle.mshq.dev/decompile'
LIMIT=2*1024*1024
BOOLEANS={'removeDotZero','removeFunctionEntryNote','swapConstantPosition','inlineWhileConditions','showFunctionLineDefined','removeUselessNumericForStep','removeUselessReturnInFunction','sugarRecursiveLocalFunctions','sugarLocalFunctions','sugarGlobalFunctions','sugarGenericFor','showFunctionDebugName'}

def configured():return bool(os.environ.get('ORACLE_API_KEY','').strip())
def validate_options(options):
    if not isinstance(options,dict):raise ValueError('oracleOptions must be an object')
    for key,value in options.items():
        if key=='renamingType':
            if value not in ('NONE','UNIQUE','UNIQUE_VALUE_BASED'):raise ValueError('Unsupported Oracle renamingType')
        elif key not in BOOLEANS or type(value) is not bool:raise ValueError('Unknown Oracle option or invalid type')
    return options.copy()
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):return None

def decompile(data,options=None):
    options=validate_options(options or {})
    key=os.environ.get('ORACLE_API_KEY','').strip()
    if not key:raise ValueError('Oracle is not configured. Set ORACLE_API_KEY privately on the backend. Do not put keys in client scripts or GitHub.')
    body=json.dumps({'script':base64.b64encode(data).decode(),'decompilerOptions':options}).encode()
    request=urllib.request.Request(ENDPOINT,data=body,headers={'Content-Type':'application/json','Authorization':'Bearer '+key},method='POST')
    try:
        with urllib.request.build_opener(NoRedirect).open(request,timeout=20) as response:
            raw=response.read(LIMIT+1)
            if response.status!=200:raise ValueError('Oracle returned HTTP '+str(response.status))
    except urllib.error.HTTPError as e:
        # Never include provider body/headers: they may contain credentials or source.
        descriptions={400:'request/options rejected',401:'authentication required',402:'key invalid, expired or payment required',403:'access denied',429:'rate limited',500:'engine failure',502:'upstream failure',524:'upstream timeout'}
        raise ValueError('Oracle HTTP %s: %s. No source recovered; no retry or fallback was attempted.'%(e.code,descriptions.get(e.code,'request failed'))) from None
    except (urllib.error.URLError,TimeoutError):raise ValueError('Oracle transport failed or timed out; no retry or fallback was attempted') from None
    if len(raw)>LIMIT:raise ValueError('Oracle response exceeds 2 MiB')
    text=raw.decode('utf-8','strict')
    if not text.strip() or text.lstrip().startswith(('<!DOCTYPE','<html','{"error"')):raise ValueError('Oracle returned no usable source')
    return {'ok':True,'output':text,'selectedEngine':'oracle-http','semanticValidated':False,'syntaxValidated':False,'oracleLiveVerified':False,'warnings':['Optional historical Oracle API protocol. A successful HTTP response is not proof of semantic correctness; Lua/LuaJIT via this API are not verified.']}
