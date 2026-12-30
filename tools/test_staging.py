import json,stat
import pytest
from staging import init,config_checks,read_env,smoke,TOKEN
WALLET='0x'+'1'*40
@pytest.fixture
def config(tmp_path):
    p=tmp_path/'stage';init(p,WALLET);return p

def change(p,key,value):
    path=p/'backend.env';lines=path.read_text().splitlines();path.write_text('\n'.join(f'{key}={value}' if l.startswith(key+'=') else l for l in lines)+'\n')

def test_init(config):
    assert all(config_checks(config).values())
    data=read_env(config/'backend.env');assert data['PAYMENTS_ENABLED']==data['CREDIT_SHOP_ENABLED']==data['OFFLINE_MAIL_EXPERIMENTAL']=='false';assert not data['OPENAI_API_KEY']
    assert stat.S_IMODE((config/'backend.env').stat().st_mode)&0o077==0
    before=(config/'backend.env').read_bytes()
    with pytest.raises(FileExistsError):init(config,WALLET)
    assert (config/'backend.env').read_bytes()==before

@pytest.mark.parametrize('bad',['0x'+'0'*40,'not-an-address','0x'+'a'*64])
def test_bad_wallet(tmp_path,bad):
    with pytest.raises(ValueError):init(tmp_path/'stage',bad)
    assert not (tmp_path/'stage').exists()

@pytest.mark.parametrize('key,value,check',[('EVM_CHAIN_ID','8453','safe_flags'),('PAYMENT_LIVE_APPROVED','true','safe_flags'),('OFFLINE_MAIL_EXPERIMENTAL','true','safe_flags'),('BUSINESS_MAIL_EXPERIMENTAL','true','safe_flags'),('DATABASE_URL','postgresql+psycopg://prod','database_isolated'),('PAYMENTS_ENABLED','true','testnet_only'),('CREDIT_SHOP_ENABLED','true','testnet_only'),('USDC_ADDRESS','0x'+'2'*40,'testnet_only'),('OPENAI_API_KEY','secret','ai_configuration')])
def test_unsafe_config(config,key,value,check):
    change(config,key,value);assert config_checks(config)[check] is False

def test_testnet_config(config):
    for k,v in {'PAYMENTS_ENABLED':'true','CREDIT_SHOP_ENABLED':'true','RPC_URL':'https://example.test/rpc','TREASURY_ADDRESS':'0x'+'2'*40}.items():change(config,k,v)
    assert all(config_checks(config).values())

def test_env_no_expansion_or_duplicates(config):
    p=config/'backend.env';p.write_text(p.read_text()+'PAYMENTS_ENABLED=true\n');assert config_checks(config)=={'config_readable':False}
    p.write_text('RPC_URL=${SECRET}\n');assert config_checks(config)=={'config_readable':False}

def responses(path):
    values={'/en':(200,{'x-robots-tag':'noindex','x-content-type-options':'nosniff'},b'theboringcanary STAGING / TEST WALLETS ONLY'),'/it':(200,{},b'theboringcanary'),'/api/health':(200,{},b'{"status":"ok"}'),'/api/ready':(200,{},b'{"status":"ready"}'),'/api/wall':(200,{},b'[]'),'/api/me':(401,{'cache-control':'no-store'},b''),'/api/admin/operations':(401,{},b''),'/robots.txt':(200,{},b'Disallow: /'),'/sitemap.xml':(404,{},b''),'/api/openapi.json':(404,{},b'')}
    values.update({'/services':(200,{'x-robots-tag':'noindex'},b'SERVICE DIRECTORY'),'/messenger':(200,{'x-frame-options':'DENY','cache-control':'no-store','cross-origin-opener-policy':'same-origin'},b''),'/embed/panel':(200,{'content-security-policy':"default-src 'none'; sandbox allow-popups allow-popups-to-escape-sandbox",'cache-control':'no-store'},b'Open secure messenger https://localhost:8443/messenger'),'/sdk/v3/canary-embedded.js':(200,{'content-type':'application/javascript'},b'data-canary-embedded')})
    return values[path]

def test_smoke_checks():assert all(smoke(responses).values())

def test_smoke_refuses_redirect_and_access_bypass():
    def request(path):
        if path=='/api/me':return (200,{},b'{}')
        if path=='/en':return (302,{},b'')
        return responses(path)
    r=smoke(request);assert not r['anonymous_me_denied'] and not r['https_landing'] and r['readiness']

@pytest.mark.parametrize('path,check', [('/messenger','private_messenger_headers'),('/embed/panel','public_embed_headers'),('/sdk/v3/canary-embedded.js','embedded_sdk')])
def test_smoke_rejects_missing_integration_headers(path,check):
    def request(p):
        if p==path:
            status,headers,body=responses(p)
            return status,{},body
        return responses(p)
    assert smoke(request)[check] is False
