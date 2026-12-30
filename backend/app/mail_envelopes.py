"""Versioned ciphertext validation. Never attempts to decrypt user data."""
import base64
import binascii
import json
from fastapi import HTTPException

MAX_ENVELOPE = 12000
# 24-byte NaCl nonce, 16-byte MAC, bounded encrypted text + JSON metadata.
MAX_BOX_BYTES = 4400

class EnvelopeCodec:
    @staticmethod
    def box(value):
        if not isinstance(value, str) or len(value) > 4*((MAX_BOX_BYTES+2)//3):
            raise HTTPException(422, 'Invalid encrypted box')
        try:
            raw = base64.b64decode(value, validate=True)
            if not 40 <= len(raw) <= MAX_BOX_BYTES or base64.b64encode(raw).decode() != value:
                raise ValueError()
        except (ValueError, binascii.Error):
            raise HTTPException(422, 'Invalid encrypted box')
        return value

    @classmethod
    def compose(cls, sender, recipient):
        cls.box(sender); cls.box(recipient)
        if len(base64.b64decode(sender)) != len(base64.b64decode(recipient)):
            raise HTTPException(422, 'Ciphertext sizes must match')
        result = json.dumps({'v': 2, 'sender': sender, 'recipient': recipient}, separators=(',', ':'))
        if len(result) > MAX_ENVELOPE:
            raise HTTPException(413, 'Envelope too large')
        return result

    @classmethod
    def normalize(cls, envelope):
        if not isinstance(envelope, str) or len(envelope) > MAX_ENVELOPE:
            raise HTTPException(413, 'Envelope too large')
        try:
            obj = json.loads(envelope)
        except (ValueError, TypeError, RecursionError):
            raise HTTPException(422, 'Invalid encrypted envelope')
        if not isinstance(obj, dict):
            raise HTTPException(422, 'Invalid encrypted envelope')
        if set(obj) == {'v','sender','recipient'} and type(obj['v']) is int and obj['v'] == 2:
            return cls.compose(obj['sender'], obj['recipient'])
        # Read/write compatibility for older clients. New clients emit v2 only.
        if set(obj) == {'sender','recipient'}:
            cls.box(obj['sender']); cls.box(obj['recipient'])
            if len(base64.b64decode(obj['sender'])) != len(base64.b64decode(obj['recipient'])):
                raise HTTPException(422, 'Ciphertext sizes must match')
            return json.dumps(obj, separators=(',', ':'))
        raise HTTPException(422, 'Unsupported encrypted envelope')

    @classmethod
    def reserved_size(cls, sender):
        return len(cls.compose(sender, sender))

    @classmethod
    def offline(cls, envelope, key_ids=None):
        """Strict experimental v3 envelope. Separate from standard send normalization."""
        from .offline_mail.protocol import canonical_b64
        import re
        try:
            if not isinstance(envelope,str) or len(envelope)>14000: raise ValueError()
            obj=json.loads(envelope)
            if set(obj)!={'v','sender','offline','signature'} or type(obj['v']) is not int or obj['v']!=3: raise ValueError()
            cls.box(obj['sender'])
            if not re.fullmatch(r'0x[0-9a-fA-F]{130}',obj['signature']): raise ValueError()
            off=obj['offline']
            if set(off)!={'id','iv','ciphertext','shares'} or not re.fullmatch(r'[0-9a-f]{32}',off['id']): raise ValueError()
            canonical_b64(off['iv'],12,12)
            ct=canonical_b64(off['ciphertext'],17,4376)
            if len(ct)+24!=len(base64.b64decode(obj['sender'])): raise ValueError()
            if not isinstance(off['shares'],list) or len(off['shares'])!=2: raise ValueError()
            ids=[]
            for share in off['shares']:
                if set(share)!={'kid','box'} or not re.fullmatch(r'[0-9a-f]{64}',share['kid']): raise ValueError()
                canonical_b64(share['box'],384,384);ids.append(share['kid'])
            if len(set(ids))!=2 or (key_ids is not None and set(ids)!=set(key_ids)): raise ValueError()
            result=json.dumps(obj,separators=(',',':'),sort_keys=True)
            if len(result)>14000: raise ValueError()
            return result
        except (ValueError,TypeError,KeyError,AttributeError,RecursionError):
            raise HTTPException(422,'Invalid experimental offline envelope')
