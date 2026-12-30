#!/usr/bin/env python3
"""Local staging operator CLI. Never reads or changes production env files."""
import argparse,json,os,re,secrets,shutil,ssl,subprocess,sys
from pathlib import Path
from urllib.request import build_opener, HTTPSHandler, HTTPRedirectHandler, ProxyHandler, Request
from urllib.error import HTTPError
from urllib.parse import urlsplit
ROOT=Path(__file__).resolve().parents[1]
CONFIG=ROOT/'deploy/staging'
ORIGIN='https://localhost:8443'
TOKEN='0x036cbd53842c5426634e7929541ec2318f3dcf7e'
ADDRESS=re.compile(r'0x[0-9a-fA-F]{40}\Z')
HEX=re.compile(r'[0-9a-f]{64}\Z')

def address(s):return bool(ADDRESS.fullmatch(s) and int(s,16))
def write_private(path,values):
    with os.fdopen(os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600),'w') as f:
        f.write(''.join(f'{k}={v}\n' for k,v in values.items()))
def defaults(wallet,password,secret):
    return {'DATABASE_URL':f'postgresql+psycopg://canary:{password}@db:5432/canary','ADMIN_WALLET':wallet,'REDIS_URL':'redis://redis:6379/0','RATE_LIMIT_SECRET':secret,'PAYMENTS_ENABLED':'false','CREDIT_SHOP_ENABLED':'false','SAAS_CHECKOUT_ENABLED':'false','SAAS_LIMITS_ENABLED':'false','PAYMENT_LIVE_APPROVED':'false','EVM_CHAIN_ID':'84532','RPC_URL':'','USDC_ADDRESS':TOKEN,'TREASURY_ADDRESS':'','PAYMENT_CONFIRMATIONS':'12','PAYMENT_REQUIRE_FINALIZED':'true','OPENAI_API_KEY':'','IMAGE_MODEL':'','STORAGE_BACKEND':'local','GROWTH_ANALYTICS_ENABLED':'false','OFFLINE_MAIL_EXPERIMENTAL':'false','BUSINESS_MAIL_EXPERIMENTAL':'false'}
def init(directory,wallet):
    if not address(wallet):raise ValueError('Provide a nonzero public EVM administrator address')
    password=secrets.token_hex(32);secret=secrets.token_hex(32)
    directory.mkdir(mode=0o700,parents=True,exist_ok=False)
    write_private(directory/'compose.env',{'POSTGRES_PASSWORD':password})
    write_private(directory/'backend.env',defaults(wallet,password,secret))
def read_env(path):
    result={}
    for line in path.read_text().splitlines():
        if not line.strip() or line.lstrip().startswith('#'):continue
        k,sep,v=line.partition('=')
        if not sep or not re.fullmatch('[A-Z][A-Z0-9_]*',k) or k in result or any(c.isspace() or c in '$\'"#\\' for c in v):raise ValueError('Invalid or ambiguous staging env syntax')
        result[k]=v
    return result

def config_checks(directory):
    try:
        c=read_env(directory/'compose.env'); b=read_env(directory/'backend.env')
        password=c.get('POSTGRES_PASSWORD','');secret=b.get('RATE_LIMIT_SECRET','');wallet=b.get('ADMIN_WALLET','')
    except (OSError,ValueError):return {'config_readable':False}
    rpc=b.get('RPC_URL','')
    try:u=urlsplit(rpc);rpc_ok=u.scheme=='https' and bool(u.hostname) and not u.username and not u.password and not u.fragment
    except ValueError:rpc_ok=False
    pay=b.get('PAYMENTS_ENABLED');shop=b.get('CREDIT_SHOP_ENABLED');saas=b.get('SAAS_CHECKOUT_ENABLED');limits=b.get('SAAS_LIMITS_ENABLED')
    return {'config_keys':set(c)=={'POSTGRES_PASSWORD'} and set(b)==set(defaults(wallet,password,secret)),
        'credentials':bool(HEX.fullmatch(password) and HEX.fullmatch(secret) and password!=secret),
        'database_isolated':b.get('DATABASE_URL')==f'postgresql+psycopg://canary:{password}@db:5432/canary' and b.get('REDIS_URL')=='redis://redis:6379/0',
        'administrator':address(wallet),
        'safe_flags':b.get('EVM_CHAIN_ID')=='84532' and b.get('PAYMENT_LIVE_APPROVED')=='false' and b.get('OFFLINE_MAIL_EXPERIMENTAL')=='false' and b.get('BUSINESS_MAIL_EXPERIMENTAL')=='false' and b.get('STORAGE_BACKEND')=='local' and b.get('GROWTH_ANALYTICS_ENABLED')=='false',
        'testnet_only':pay in ('true','false') and shop in ('true','false') and (shop=='false' or pay=='true') and saas in ('true','false') and limits in ('true','false') and (saas=='false' or (pay=='true' and limits=='true')) and b.get('USDC_ADDRESS','').lower()==TOKEN and b.get('PAYMENT_REQUIRE_FINALIZED')=='true' and b.get('PAYMENT_CONFIRMATIONS')=='12' and (pay=='false' or (rpc_ok and address(b.get('TREASURY_ADDRESS','')) and b['TREASURY_ADDRESS'].lower()!=TOKEN)),
        'ai_configuration':bool(b.get('OPENAI_API_KEY'))==bool(b.get('IMAGE_MODEL'))}

def compose(*args,capture=True):
    # Ignore ambient Compose overrides and credentials; the explicit env file is authoritative.
    env={k:v for k,v in os.environ.items() if k in ('PATH','HOME','USERPROFILE','SYSTEMROOT','WINDIR','DOCKER_CONFIG','XDG_RUNTIME_DIR','LANG','LC_ALL','TMPDIR','TEMP','TMP')}
    return subprocess.run(['docker','--context','default','compose','--project-directory',str(ROOT),'--project-name','theboringcanary-staging','--env-file',str(CONFIG/'compose.env'),'-f',str(ROOT/'compose.staging.yml'),*args],cwd=ROOT,env=env,capture_output=capture,text=True,timeout=900)
def doctor():
    checks=config_checks(CONFIG);checks['docker_cli']=bool(shutil.which('docker'))
    if all(checks.values()):
        try:checks['compose_config']=compose('config','--quiet').returncode==0;checks['docker_engine']=compose('ps','--quiet').returncode==0
        except (OSError,subprocess.TimeoutExpired):checks['docker_engine']=False
    else:checks['compose_config']=False;checks['docker_engine']=False
    return checks

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):return None

def https_request(ca):
    context=ssl.create_default_context(cafile=str(ca))
    opener=build_opener(ProxyHandler({}),HTTPSHandler(context=context),NoRedirect())
    def request(path):
        try: r=opener.open(Request(ORIGIN+path,headers={'Accept':'*/*'}),timeout=10)
        except HTTPError as e:r=e
        with r:return r.code,{k.lower():v for k,v in r.headers.items()},r.read(2_000_001)
    return request

def smoke(request):
    result={}
    def get(label,path,check):
        try:
            status,headers,body=request(path)
            result[label]=len(body)<=2_000_000 and bool(check(status,headers,body))
        except Exception:result[label]=False
    def obj(b):return json.loads(b)
    get('https_landing','/en',lambda s,h,b:s==200 and b'theboringcanary' in b.lower() and b'STAGING / TEST WALLETS ONLY' in b and 'noindex' in h.get('x-robots-tag','') and h.get('x-content-type-options')=='nosniff')
    get('italian_landing','/it',lambda s,h,b:s==200 and b'theboringcanary' in b.lower())
    get('health','/api/health',lambda s,h,b:s==200 and obj(b)=={'status':'ok'})
    get('readiness','/api/ready',lambda s,h,b:s==200 and obj(b)=={'status':'ready'})
    get('public_wall','/api/wall',lambda s,h,b:s==200 and isinstance(obj(b),list))
    get('anonymous_me_denied','/api/me',lambda s,h,b:s==401 and h.get('cache-control')=='no-store')
    get('anonymous_admin_denied','/api/admin/operations',lambda s,h,b:s==401)
    get('robots_disallow','/robots.txt',lambda s,h,b:s==200 and b'Disallow: /' in b)
    get('sitemap_hidden','/sitemap.xml',lambda s,h,b:s==404)
    get('openapi_hidden','/api/openapi.json',lambda s,h,b:s==404)
    get('service_directory','/services',lambda s,h,b:s==200 and b'SERVICE DIRECTORY' in b and 'noindex' in h.get('x-robots-tag',''))
    get('private_messenger_headers','/messenger',lambda s,h,b:s==200 and h.get('x-frame-options','').upper()=='DENY' and 'no-store' in h.get('cache-control','') and h.get('cross-origin-opener-policy')=='same-origin')
    get('public_embed_headers','/embed/panel',lambda s,h,b:s==200 and not h.get('x-frame-options') and "default-src 'none'" in h.get('content-security-policy','') and 'sandbox allow-popups allow-popups-to-escape-sandbox' in h.get('content-security-policy','') and 'no-store' in h.get('cache-control','') and b'Open secure messenger' in b and b'https://localhost:8443/messenger' in b)
    get('embedded_sdk','/sdk/v3/canary-embedded.js',lambda s,h,b:s==200 and b'data-canary-embedded' in b and ('javascript' in h.get('content-type','') or 'ecmascript' in h.get('content-type','')))
    return result

def show(checks):
    for name,value in checks.items():print(('PASS' if value else 'BLOCKED')+' '+name)
    return 0 if all(checks.values()) else 2

def main():
    p=argparse.ArgumentParser(description=__doc__);sub=p.add_subparsers(dest='cmd',required=True)
    i=sub.add_parser('init');i.add_argument('--admin-wallet',required=True)
    for name in ('doctor','up','status','stop','ca','probe'):sub.add_parser(name)
    s=sub.add_parser('smoke');s.add_argument('--ca',type=Path,default=CONFIG/'root.crt');s.add_argument('--output',type=Path)
    a=p.parse_args()
    try:
        if a.cmd=='init':init(CONFIG,a.admin_wallet);print('Staging files created. No production config changed.');return 0
        if a.cmd=='doctor':return show(doctor())
        if a.cmd=='smoke':
            report=smoke(https_request(a.ca));rc=show(report)
            if a.output:a.output.write_text(json.dumps({'scope':'Local staging HTTPS smoke; not production approval','checks':report},indent=2)+'\n')
            return rc
        if show(doctor()):return 2
        if a.cmd=='up':r=compose('up','-d','--build',capture=False)
        elif a.cmd=='status':r=compose('ps',capture=False)
        elif a.cmd=='stop':r=compose('stop',capture=False)
        elif a.cmd=='ca':
            path=CONFIG/'root.crt'
            if path.exists():raise ValueError('CA export already exists; verify it before replacing')
            r=compose('cp','proxy:/data/caddy/pki/authorities/local/root.crt',str(path))
            if r.returncode==0:print('Public CA exported to deploy/staging/root.crt; never export the CA private key.')
        else:r=compose('exec','-T','backend','python','-m','app.staging_probe',capture=False)
        if r.returncode:print('Staging command unsuccessful; inspect local service logs privately.')
        return 0 if r.returncode==0 else 2
    except (OSError,ValueError,subprocess.TimeoutExpired,ssl.SSLError):
        print('Staging operation blocked. Check input, local configuration, Docker and CA. No secret values printed.');return 2
if __name__=='__main__':raise SystemExit(main())
