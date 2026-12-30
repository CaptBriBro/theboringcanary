"""Experimental two-authority sealed-share protocol. No message content is handled here."""
import base64
import hashlib
import re
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding, rsa


def canonical_b64(value, minimum, maximum):
    if not isinstance(value, str) or len(value) > 4*((maximum+2)//3):
        raise ValueError('Invalid base64 length')
    raw = base64.b64decode(value, validate=True)
    if not minimum <= len(raw) <= maximum or base64.b64encode(raw).decode() != value:
        raise ValueError('Invalid base64')
    return raw


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def context(message_id, sender, recipient):
    if not re.fullmatch(r'[0-9a-f]{32}', message_id):
        raise ValueError('Invalid message ID')
    for address in (sender, recipient):
        if not re.fullmatch(r'0x[0-9a-f]{40}', address) or int(address,16)==0:
            raise ValueError('Invalid address')
    if sender == recipient:
        raise ValueError('Invalid recipient')
    return f'canary-offline-v1\n{message_id}\n{sender}\n{recipient}'


def label(message_id, sender, recipient, kid):
    if not re.fullmatch(r'[0-9a-f]{64}',kid):
        raise ValueError('Invalid key ID')
    return (context(message_id,sender,recipient)+'\n'+kid).encode()


def statement(message_id, sender, recipient, kid, capsule, reply_key, expires):
    return ('theboringcanary experimental offline mail share release v1\n'
            +label(message_id,sender,recipient,kid).decode()
            +f'\nCapsule SHA256: {sha(capsule)}\nReply key SHA256: {sha(reply_key)}\nExpires: {expires}')


def oaep(context_bytes):
    return padding.OAEP(mgf=padding.MGF1(hashes.SHA256()),algorithm=hashes.SHA256(),label=context_bytes)


def public_der(key):
    return key.public_bytes(serialization.Encoding.DER,serialization.PublicFormat.SubjectPublicKeyInfo)


class ReleaseAuthority:
    def __init__(self, private_key, verify, clock):
        if not isinstance(private_key,rsa.RSAPrivateKey) or private_key.key_size!=3072 or private_key.public_key().public_numbers().e!=65537:
            raise ValueError('Authority requires RSA-3072 with exponent 65537')
        self.key=private_key
        self.kid=sha(public_der(private_key.public_key()))
        self.verify=verify
        self.clock=clock

    def release(self, *, id, sender, recipient, kid, box, reply_key, expires, signature):
        # A replay can only obtain a ciphertext for the same ephemeral reply key.
        if kid!=self.kid or type(expires) is not int or not self.clock() < expires <= self.clock()+120:
            raise ValueError('Invalid or expired request')
        capsule=canonical_b64(box,384,384)
        reply_der=canonical_b64(reply_key,250,650)
        reply=serialization.load_der_public_key(reply_der)
        if not isinstance(reply,rsa.RSAPublicKey) or reply.key_size!=3072 or reply.public_numbers().e!=65537 or public_der(reply)!=reply_der:
            raise ValueError('Invalid reply key')
        if not isinstance(signature,str) or not re.fullmatch(r'0x[0-9a-fA-F]{130}',signature):
            raise ValueError('Invalid wallet signature')
        text=statement(id,sender,recipient,kid,capsule,reply_der,expires)
        if not self.verify(recipient,text,signature):
            raise ValueError('Unauthorized release')
        aad=label(id,sender,recipient,kid)
        share=self.key.decrypt(capsule,oaep(aad))
        if len(share)!=32:
            raise ValueError('Invalid share')
        return base64.b64encode(reply.encrypt(share,oaep(aad+b'\nreply'))).decode()


def sender_statement(sender,recipient,envelope):
    off=envelope['offline']
    ctx=context(off['id'],sender,recipient)
    shares=sorted(off['shares'],key=lambda x:x['kid'])
    manifest='\n'.join([ctx,envelope['sender'],off['iv'],off['ciphertext'],*[v for s in shares for v in (s['kid'],s['box'])]])
    return 'theboringcanary experimental offline mail send v1\n'+ctx+'\nEnvelope SHA256: '+sha(manifest.encode())
