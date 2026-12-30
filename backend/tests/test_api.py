# Requires all backend requirements; runs against an isolated database.
import os,tempfile
os.environ.setdefault('DATABASE_URL','sqlite:///'+tempfile.mktemp(suffix='.db'))
from fastapi.testclient import TestClient
from eth_account import Account
from eth_account.messages import encode_defunct
from app.main import app

def test_login_replay_admin_and_quote():
    with TestClient(app) as c:
        a=Account.create(); ch=c.post('/auth/challenge',json={'wallet':a.address}).json()
        body={'nonce':ch['nonce'],'signature':'0x'+a.sign_message(encode_defunct(text=ch['message'])).signature.hex().removeprefix('0x')}
        r=c.post('/auth/verify',json=body); assert r.status_code==200
        assert c.post('/auth/verify',json=body).status_code==401
        assert c.get('/admin/settings',headers={'Authorization':'Bearer '+r.json()['token']}).status_code==403
        top=c.post('/wall/quote',json={'x':0,'y':0,'w':100,'h':10}).json()['amount']
        bottom=c.post('/wall/quote',json={'x':0,'y':990,'w':100,'h':10}).json()['amount']
        assert top>bottom

# Full HTTP integration (requires eth-account and all installed dependencies).
def test_deferred_mail_http_authorization():
    import base64
    def sign(a,text):return '0x'+a.sign_message(encode_defunct(text=text)).signature.hex().removeprefix('0x')
    def login(c,a):
        ch=c.post('/auth/challenge',json={'wallet':a.address}).json()
        r=c.post('/auth/verify',json={'nonce':ch['nonce'],'signature':sign(a,ch['message'])});assert r.status_code==200
        return {'Authorization':'Bearer '+r.json()['token']}
    def register(c,a,h):
        pub=base64.b64encode(b'k'*32).decode();w=a.address.lower()
        r=c.post('/keys',headers=h,json={'public_key':pub,'signature':sign(a,f'theboringcanary encryption key v1\n{w}\n{pub}')});assert r.status_code==200
    with TestClient(app) as c:
        a,b,d=Account.create(),Account.create(),Account.create();ha=login(c,a);register(c,a,ha);hd=login(c,d)
        box=base64.b64encode(b'x'*100).decode()
        r=c.post('/messages/pending',headers=ha,json={'recipient':b.address,'sender_box':box});assert r.status_code==200
        mid=r.json()['id'];assert c.get('/messages/pending').status_code==401
        hb=login(c,b);notice=c.get('/messages/pending',headers=hb).json();assert notice[0]['id']==mid and 'sender_box' not in notice[0]
        assert c.get('/messages/pending?sent=true',headers=hd).json()==[]
        assert c.post(f'/messages/pending/{mid}/release',headers=hb,json={'recipient_box':box}).status_code==404
        assert c.patch('/admin/mail/pending-policy',headers=ha,json={'enabled':True,'retention_days':180,'max_outgoing':100,'max_incoming':50,'per_pair_daily':3}).status_code==403
        register(c,b,hb);r=c.post(f'/messages/pending/{mid}/release',headers=ha,json={'recipient_box':box});assert r.status_code==200
        assert c.get('/messages',headers=hb).json()[0]['id']==r.json()['id']
        assert c.get('/messages',headers=hd).json()==[]
        assert c.get('/messages',headers=hb).headers['cache-control']=='no-store'

def test_media_http_authorization_and_cache(tmp_path,monkeypatch):
    import io,base64,uuid
    from PIL import Image
    from app.db import Session
    from app.config import settings
    from app.models import Artwork,StudioPlacement,User,Order
    from app.storage.objects import LocalStore
    from app.storage.processing import ImageProcessor
    from app.storage.service import MediaService
    owner,other,operator=Account.create(),Account.create(),Account.create()
    monkeypatch.setattr(settings,'admin_wallet',operator.address.lower())
    store=LocalStore(tmp_path/'media');monkeypatch.setattr('app.storage.service.configured_store',lambda:store)
    def login(c,a):
        ch=c.post('/auth/challenge',json={'wallet':a.address}).json()
        sig='0x'+a.sign_message(encode_defunct(text=ch['message'])).signature.hex().removeprefix('0x')
        r=c.post('/auth/verify',json={'nonce':ch['nonce'],'signature':sig});assert r.status_code==200
        return {'Authorization':'Bearer '+r.json()['token']}
    aid=uuid.uuid4().hex;buf=io.BytesIO();Image.new('RGB',(16,16),'yellow').save(buf,'PNG')
    with TestClient(app) as c:
        h1,h2,ha=login(c,owner),login(c,other),login(c,operator)
        with Session() as s:
            s.add(Order(id=aid,owner=owner.address.lower(),x=0,y=0,w=10,h=10,amount=4990000,expires=0,status='paid'))
            a=Artwork(id=aid,owner=owner.address.lower(),order_id=aid,title='test',caption='',image='',approved=False);s.add(a)
            MediaService(s,store).persist(a,ImageProcessor.encode(base64.b64encode(buf.getvalue()).decode()))
            s.add(StudioPlacement(artwork_id=aid,order_id=aid,x=0,y=0,w=10,h=10,status='review',created=1));s.commit()
        assert c.get(f'/art/{aid}/image').status_code==404
        assert c.get(f'/studio/art/{aid}/image',headers=h2).status_code==404
        private=c.get(f'/studio/art/{aid}/image',headers=h1);assert private.status_code==200 and private.headers['cache-control']=='no-store'
        assert c.get(f'/admin/review/{aid}/image',headers=h2).status_code==403
        assert c.get(f'/admin/review/{aid}/image',headers=ha).status_code==200
        assert all('image' not in a for a in c.get('/admin/review',headers=ha).json())
        assert c.get('/admin/storage',headers=h2).status_code==403
        assert c.get('/admin/storage',headers=ha).status_code==200
        with Session() as s:
            s.get(Artwork,aid).approved=True;s.get(StudioPlacement,aid).status='published';s.commit()
        public=c.get(f'/art/{aid}/image?variant=thumb');assert public.status_code==200 and public.headers['content-type']=='image/webp' and public.headers['cache-control']=='no-store'
        assert c.post(f'/art/{aid}/report',json={'category':'spam'}).status_code==401
        report=c.post(f'/art/{aid}/report',headers=h2,json={'category':'spam'});assert report.status_code==200
        rid=report.json()['id'];assert c.get('/admin/reports',headers=h2).status_code==403
        assert c.post(f'/admin/reports/{rid}/resolve',headers=h2,json={'decision':'remove','reason':'test removal'}).status_code==403
        assert c.post(f'/admin/reports/{rid}/resolve',headers=ha,json={'decision':'remove','reason':'test removal'}).status_code==200
        assert c.get(f'/art/{aid}').status_code==404
        assert c.get(f'/art/{aid}/image').status_code==404
        assert c.get(f'/public/art/{aid}/card').status_code==404


def test_logout_revokes_token():
    with TestClient(app) as c:
        a=Account.create(); ch=c.post('/auth/challenge',json={'wallet':a.address}).json()
        sig='0x'+a.sign_message(encode_defunct(text=ch['message'])).signature.hex().removeprefix('0x')
        r=c.post('/auth/verify',json={'nonce':ch['nonce'],'signature':sig}); assert r.status_code==200
        h={'Authorization':'Bearer '+r.json()['token']}
        assert c.get('/me',headers=h).status_code==200
        assert c.post('/auth/logout',headers=h).status_code==204
        assert c.get('/me',headers=h).status_code==401

def test_operations_http_owner_and_pause(monkeypatch):
    from app.config import settings
    from app.db import Session
    from app.models import OperationsPolicy
    owner,other=Account.create(),Account.create()
    monkeypatch.setattr(settings,'admin_wallet',owner.address.lower())
    def login(c,a):
        ch=c.post('/auth/challenge',json={'wallet':a.address}).json()
        sig='0x'+a.sign_message(encode_defunct(text=ch['message'])).signature.hex().removeprefix('0x')
        r=c.post('/auth/verify',json={'nonce':ch['nonce'],'signature':sig});assert r.status_code==200
        return {'Authorization':'Bearer '+r.json()['token']}
    with TestClient(app) as c:
        ha=login(c,owner);hb=login(c,other)
        assert c.get('/admin/operations').status_code==401
        assert c.get('/admin/operations',headers=hb).status_code==403
        p=c.get('/admin/operations',headers=ha).json()['policy']
        changed={**p,'maintenance':True}
        try:
            assert c.patch('/admin/operations',headers=hb,json=changed).status_code==403
            assert c.patch('/admin/operations',headers=ha,json=changed).status_code==200
            assert c.patch('/admin/operations',headers=ha,json=changed).status_code==409
            assert c.post('/messages/pending',headers=hb,json={'recipient':owner.address,'sender_box':'x'}).status_code==503
            assert c.get('/messages',headers=hb).status_code==200
            assert c.get('/admin/operations/events',headers=ha).status_code==200
        finally:
            latest=c.get('/admin/operations',headers=ha).json()['policy'];c.patch('/admin/operations',headers=ha,json={**latest,'maintenance':False})

def test_finance_http_admin_and_no_cache(monkeypatch):
    from app.config import settings
    owner,other=Account.create(),Account.create()
    monkeypatch.setattr(settings,'admin_wallet',owner.address.lower())
    def login(c,a):
        ch=c.post('/auth/challenge',json={'wallet':a.address}).json()
        sig='0x'+a.sign_message(encode_defunct(text=ch['message'])).signature.hex().removeprefix('0x')
        r=c.post('/auth/verify',json={'nonce':ch['nonce'],'signature':sig});assert r.status_code==200
        return {'Authorization':'Bearer '+r.json()['token']}
    with TestClient(app) as c:
        ha,ho=login(c,owner),login(c,other)
        for path in ('/admin/finance','/admin/finance/receipts.csv'):
            assert c.get(path).status_code==401
            assert c.get(path,headers=ho).status_code==403
            r=c.get(path,headers=ha);assert r.status_code==200 and r.headers['cache-control']=='no-store'
        r=c.get('/admin/finance/receipts.csv',headers=ha);assert r.headers['content-type'].startswith('text/csv') and 'attachment' in r.headers['content-disposition']
        assert c.get('/admin/finance?start=2025-01-01&end=2026-03-01',headers=ha).status_code==422

def test_activity_http_private_scope():
    from app.db import Session
    from app.models import User
    def login(c,a):
        ch=c.post('/auth/challenge',json={'wallet':a.address}).json()
        sig='0x'+a.sign_message(encode_defunct(text=ch['message'])).signature.hex().removeprefix('0x')
        r=c.post('/auth/verify',json={'nonce':ch['nonce'],'signature':sig});assert r.status_code==200
        return {'Authorization':'Bearer '+r.json()['token']}
    with TestClient(app) as c:
        a,b=Account.create(),Account.create();ha,hb=login(c,a),login(c,b)
        with Session() as s:
            s.get(User,a.address.lower()).credits=19;s.commit()
        assert c.get('/me/activity').status_code==401
        r=c.get('/me/activity',headers=ha);assert r.status_code==200 and r.json()['credits']==19 and r.headers['cache-control']=='no-store'
        assert c.get('/me/activity',headers=hb,params={'wallet':a.address}).json()['credits']==0


def test_logout_all_is_wallet_scoped():
    def auth(c,a):
        ch=c.post('/auth/challenge',json={'wallet':a.address}).json()
        sig='0x'+a.sign_message(encode_defunct(text=ch['message'])).signature.hex().removeprefix('0x')
        r=c.post('/auth/verify',json={'nonce':ch['nonce'],'signature':sig});assert r.status_code==200
        return {'Authorization':'Bearer '+r.json()['token']}
    with TestClient(app) as c:
        a,b=Account.create(),Account.create();a1,a2,b1=auth(c,a),auth(c,a),auth(c,b)
        pending=c.post('/auth/challenge',json={'wallet':a.address}).json()
        r=c.post('/auth/logout-all',headers=a1);assert r.status_code==200 and r.json()['revoked_sessions']==2
        for h in (a1,a2):assert c.get('/me',headers=h).status_code==401
        assert c.get('/me',headers=b1).status_code==200
        sig='0x'+a.sign_message(encode_defunct(text=pending['message'])).signature.hex().removeprefix('0x')
        assert c.post('/auth/verify',json={'nonce':pending['nonce'],'signature':sig}).status_code==401
