import asyncio
import pytest
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import sessionmaker
from app.db import Base
from app.deploy import migrate, seed, schema_current
from app.models import User, Policy
from app.config import Settings
from app.hardening import MemoryLimiter, RequestGuard, SecurityHeaders, Rule

@pytest.mark.parametrize('existing',[False,True])
def test_migration(tmp_path,existing):
    engine=create_engine(f'sqlite:///{tmp_path}/test.db')
    factory=sessionmaker(engine)
    if existing:
        Base.metadata.create_all(engine)
        with factory() as s:
            s.add(User(wallet='0x'+'ab'*20));s.commit()
    migrate(engine);seed(factory);migrate(engine);seed(factory)
    with engine.connect() as c: assert schema_current(c)
    with factory() as s:
        assert s.get(Policy,1)
        if existing: assert s.get(User,'0x'+'ab'*20)

def test_unknown_schema(tmp_path):
    engine=create_engine(f'sqlite:///{tmp_path}/bad.db')
    with engine.begin() as c: c.execute(text('CREATE TABLE unknown (id int)'))
    with pytest.raises(RuntimeError): migrate(engine)
    assert inspect(engine).get_table_names()==['unknown']

def test_config():
    with pytest.raises(RuntimeError): Settings(environment='production').validate_deployment()
    opts=dict(environment='production',app_origin='https://canary.example.com',admin_wallet='0x'+'11'*20,redis_url='redis://redis:6379/0',rate_limit_secret='a'*32,database_url='postgresql+psycopg://user:pass@db/canary')
    Settings(**opts).validate_deployment()
    with pytest.raises(RuntimeError): Settings(**opts,payments_enabled=True).validate_deployment()

async def invoke(guard,parts=(b'abc',),headers=(),path='/write'):
    messages=[]; seen=[]; queue=[{'type':'http.request','body':p,'more_body':i<len(parts)-1} for i,p in enumerate(parts)]
    async def receive(): return queue.pop(0)
    async def send(msg): messages.append(msg)
    async def app(scope,receive,send):
        seen.append((await receive())['body'])
        await send({'type':'http.response.start','status':200,'headers':[]});await send({'type':'http.response.body','body':b'ok'})
    g=SecurityHeaders(RequestGuard(app,guard,'secret',max_bytes=5))
    await g({'type':'http','path':path,'method':'POST','client':('127.0.0.1',1),'headers':headers},receive,send)
    return messages[0],seen

@pytest.mark.parametrize('parts,headers,status', [((b'ab',b'cd'),(),200),((b'abc',b'def'),(),413),((b'abc',),((b'content-length',b'6'),),413),((b'a',),((b'content-length',b'-1'),),400)])
def test_body(parts,headers,status):
    msg,seen=asyncio.run(invoke(MemoryLimiter(),parts,headers));assert msg['status']==status
    assert (b'x-content-type-options',b'nosniff') in msg['headers']
    assert seen==([b''.join(parts)] if status==200 else [])

def test_limiter():
    async def run():
        limiter=MemoryLimiter(); rule=Rule('test',2)
        assert await limiter.allow('a',rule);assert await limiter.allow('a',rule);assert not await limiter.allow('a',rule);assert await limiter.allow('b',rule)
        for _ in range(20): assert (await invoke(limiter,path='/auth/challenge'))[0]['status']==200
        assert (await invoke(limiter,path='/auth/challenge'))[0]['status']==429
    asyncio.run(run())

def test_limiter_unavailable():
    class Broken:
        async def allow(self,*args):raise OSError()
    msg,seen=asyncio.run(invoke(Broken()));assert msg['status']==503 and seen==[]

def test_upgrade_operations_schema(tmp_path):
    from alembic import command
    from app.deploy import migration_config
    from alembic.autogenerate import compare_metadata
    from alembic.migration import MigrationContext
    e=create_engine(f'sqlite:///{tmp_path}/upgrade.db')
    with e.begin() as conn:
        cfg=migration_config();cfg.attributes['connection']=conn;command.upgrade(cfg,'0002_operations')
    with sessionmaker(e)() as s:
        s.add(User(wallet='0x'+'ab'*20));s.commit()
    migrate(e)
    with e.connect() as c:
        assert schema_current(c)
        assert not compare_metadata(MigrationContext.configure(c,opts={'compare_type':True}),Base.metadata)
    with sessionmaker(e)() as s: assert s.get(User,'0x'+'ab'*20)

def test_payment_launch_guard():
    options=dict(payments_enabled=True,rpc_url='https://rpc.example.test',usdc_address='0x'+'11'*20,treasury_address='0x'+'22'*20)
    Settings(**options,evm_chain_id=84532).validate_deployment()
    with pytest.raises(RuntimeError,match='PAYMENT_LIVE_APPROVED'): Settings(**options,evm_chain_id=8453).validate_deployment()
    Settings(**options,evm_chain_id=8453,payment_live_approved=True).validate_deployment()
