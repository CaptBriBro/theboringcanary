import base64,json,time
import pytest
from fastapi import HTTPException
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.hazmat.primitives import serialization
from app.config import Settings,settings
from app.models import User,Message,PendingMail,PendingMailPolicy
from app.mail_envelopes import EnvelopeCodec
from app.offline_mail.protocol import ReleaseAuthority,public_der,label,statement,oaep
from test_pending_mail import setup,A,B,C,assert_http,recipient

KIDS=['a'*64,'b'*64]
def b64(b):return base64.b64encode(b).decode()
def envelope():
    return json.dumps({'v':3,'signature':'0x'+'11'*65,'sender':b64(b's'*100),'offline':{'id':'c'*32,'iv':b64(b'i'*12),'ciphertext':b64(b'c'*76),'shares':[{'kid':k,'box':b64(b'x'*384)} for k in KIDS]}})
@pytest.fixture
def enabled(monkeypatch):
    monkeypatch.setattr(settings,'offline_mail_experimental',True);monkeypatch.setattr(settings,'offline_mail_key_ids',','.join(KIDS));monkeypatch.setattr(settings,'environment','development')

def test_disabled(setup):
    s,m,t=setup;assert_http(409,lambda:m.queue(A,B,envelope(),offline=True),s)

def test_staging_only():
    with pytest.raises(RuntimeError):Settings(environment='production',offline_mail_experimental=True,offline_mail_key_ids=','.join(KIDS)).validate_deployment()
    with pytest.raises(RuntimeError):Settings(offline_mail_experimental=True,offline_mail_key_ids=KIDS[0]+','+KIDS[0]).validate_deployment()
    Settings(offline_mail_experimental=True,offline_mail_key_ids=','.join(KIDS)).validate_deployment()

def test_claim_without_sender_or_recipient_key(setup,enabled):
    s,m,t=setup;r=m.queue(A,B,envelope(),offline=True);before=m.usage(A)
    assert s.get(User,B) is None
    assert m.incoming(B)[0]['offline'] and not m.outgoing(A)[0]['ready']
    assert 'sender_box' not in m.incoming(B)[0]
    assert_http(404,lambda:m.claim_offline(C,r['id']),s)
    s.add(User(wallet=B));s.commit();result=m.claim_offline(B,r['id']);row=s.get(Message,result['id'])
    assert row.recipient==B and json.loads(row.envelope)['v']==3
    assert m.usage(A)=={**before,'pending_storage':0};assert m.usage(B)['storage']==row.size
    assert m.claim_offline(B,r['id'])==result;assert m.usage(A)['daily']==1
    assert_http(404,lambda:m.claim_offline(C,r['id']),s)
    row.recipient_deleted=True;s.commit();assert_http(404,lambda:m.claim_offline(B,r['id']),s)

def test_cannot_use_ordinary_release_or_bypass_quotas(setup,enabled):
    s,m,t=setup;r=m.queue(A,B,envelope(),offline=True);recipient(s)
    assert_http(409,lambda:m.release(A,r['id'],b64(b'y'*100)),s)
    s.get(User,B).storage=1;s.commit();assert_http(409,lambda:m.claim_offline(B,r['id']),s)
    assert s.get(PendingMail,r['id']) is not None
    s.get(User,B).storage=100000;s.commit();m.block(B,A);assert_http(404,lambda:m.claim_offline(B,r['id']),s)

def test_expiry_and_shared_pair_quota(setup,enabled):
    s,m,t=setup;s.get(PendingMailPolicy,1).per_pair_daily=1;s.commit()
    r=m.queue(A,B,envelope(),offline=True);assert_http(429,lambda:m.queue(A,B,b64(b'x'*100)),s)
    t[0]=r['expires'];s.add(User(wallet=B));s.commit();assert_http(410,lambda:m.claim_offline(B,r['id']),s)

@pytest.mark.parametrize('change',[lambda x:x['offline']['shares'].pop(),lambda x:x['offline']['shares'][1].update(kid=KIDS[0]),lambda x:x['offline'].update(iv='bad'),lambda x:x.update(plaintext='hi'),lambda x:x['offline'].update(ciphertext=b64(b'c'*75)),lambda x:x['offline']['shares'][1].update(kid='d'*64)])
def test_invalid_envelope(change):
    obj=json.loads(envelope());change(obj)
    with pytest.raises(HTTPException):EnvelopeCodec.offline(json.dumps(obj),KIDS)

@pytest.fixture(scope='module')
def rsa_keys():return [rsa.generate_private_key(public_exponent=65537,key_size=3072) for _ in range(2)]

def test_authority_signature_binding_and_wrapped_reply(rsa_keys):
    node,reply=rsa_keys;now=1000;sig='0x'+'11'*65;authority=ReleaseAuthority(node,lambda w,m,s:w==B and m==expected and s==sig,lambda:now)
    aad=label('f'*32,A,B,authority.kid);share=b's'*32;capsule=node.public_key().encrypt(share,oaep(aad));der=public_der(reply.public_key());expected=statement('f'*32,A,B,authority.kid,capsule,der,1100)
    req=dict(id='f'*32,sender=A,recipient=B,kid=authority.kid,box=b64(capsule),reply_key=b64(der),expires=1100,signature=sig)
    assert reply.decrypt(base64.b64decode(authority.release(**req)),oaep(aad+b'\nreply'))==share
    for update in ({'recipient':C},{'sender':C},{'id':'e'*32},{'reply_key':b64(public_der(node.public_key()))},{'expires':999},{'signature':'0x'+'22'*65}):
        with pytest.raises(ValueError):authority.release(**{**req,**update})
    # Even an authorized signature for a different recipient cannot relabel a capsule.
    permissive=ReleaseAuthority(node,lambda *a:True,lambda:now)
    with pytest.raises(ValueError):permissive.release(**{**req,'recipient':C})

def test_real_eip191_signature_when_dependency_available(rsa_keys):
    eth=pytest.importorskip('eth_account');from eth_account.messages import encode_defunct
    from app.offline_mail.agent import verify
    node,reply=rsa_keys;wallet=eth.Account.create();wrong=eth.Account.create();address=wallet.address.lower();now=int(time.time());authority=ReleaseAuthority(node,verify,lambda:now)
    aad=label('f'*32,A,address,authority.kid);capsule=node.public_key().encrypt(b's'*32,oaep(aad));der=public_der(reply.public_key());text=statement('f'*32,A,address,authority.kid,capsule,der,now+90)
    req=dict(id='f'*32,sender=A,recipient=address,kid=authority.kid,box=b64(capsule),reply_key=b64(der),expires=now+90)
    signature='0x'+wallet.sign_message(encode_defunct(text=text)).signature.hex().removeprefix('0x');assert authority.release(**req,signature=signature)
    with pytest.raises(ValueError):authority.release(**req,signature='0x'+wrong.sign_message(encode_defunct(text=text)).signature.hex().removeprefix('0x'))
