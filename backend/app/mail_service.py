"""Mail orchestration; ciphertext only. The sender device performs deferred delivery."""
import re
import time
import uuid
from .config import settings
from datetime import datetime, timezone
from fastapi import HTTPException
from sqlalchemy import select, delete, func, or_, and_
from .models import (Policy, User, KeyRecord, Message, SendEvent, PendingMail,
                     PendingMailPolicy, PendingAttempt, PendingDelivery, MailBlock)
from .locking import lock_writes
from .mail_envelopes import EnvelopeCodec


def mail_address(value):
    if not isinstance(value, str) or not re.fullmatch(r'0x[0-9a-fA-F]{40}', value) or int(value,16)==0:
        raise HTTPException(422, 'Invalid EVM recipient address')
    return value.lower()


class MailService:
    def __init__(self, session, clock=time.time):
        self.s = session
        self.clock = clock

    def lock(self):
        lock_writes(self.s)

    def now(self):
        return int(self.clock())

    def policy(self):
        return self.s.get(Policy, 1)

    def pending_policy(self):
        row = self.s.get(PendingMailPolicy, 1)
        if row is None:
            # Startup initializes this row; fail closed if an incomplete deployment omitted it.
            raise HTTPException(503, 'Pending mail policy unavailable')
        return row

    def day_month(self):
        now = datetime.fromtimestamp(self.now(), timezone.utc)
        day = now.replace(hour=0,minute=0,second=0,microsecond=0)
        return int(day.timestamp()), int(day.replace(day=1).timestamp())

    def count(self, model, *where):
        return self.s.scalar(select(func.count()).select_from(model).where(*where))

    def usage(self, wallet):
        day, month = self.day_month()
        count = lambda t:self.count(SendEvent,SendEvent.wallet==wallet,SendEvent.created>=t)
        size = self.s.scalar(select(func.coalesce(func.sum(Message.size),0)).where(or_(and_(Message.sender==wallet,Message.sender_deleted==False),and_(Message.recipient==wallet,Message.recipient_deleted==False))))
        reserved = self.s.scalar(select(func.coalesce(func.sum(PendingMail.size),0)).where(PendingMail.sender==wallet,PendingMail.expires>self.now()))
        return {'daily':count(day),'monthly':count(month),'storage':size+reserved,'pending_storage':reserved}

    def limits(self, wallet):
        u=self.s.get(User,wallet)
        if not u:
            raise HTTPException(409,'Mailbox unavailable')
        p=self.policy()
        return {k:getattr(u,k) if getattr(u,k) is not None else getattr(p,k) for k in ('daily','monthly','storage')}

    def check_storage(self, wallet, additional):
        if self.usage(wallet)['storage']+additional > self.limits(wallet)['storage']:
            raise HTTPException(409,'Mailbox full')

    def check_send_quota(self, wallet):
        u=self.usage(wallet); p=self.limits(wallet)
        if u['daily']>=p['daily'] or u['monthly']>=p['monthly']:
            raise HTTPException(429,'Send quota reached')

    def check_pair(self, sender, recipient):
        if sender==recipient:
            raise HTTPException(422,'Self messaging disabled')
        if self.s.get(MailBlock,(recipient,sender)):
            raise HTTPException(409,'Recipient unavailable')
        if not self.s.get(KeyRecord,sender):
            raise HTTPException(409,'Activate encryption first')

    def require_messaging(self):
        from .operations.policy import OperationsService
        OperationsService(self.s).require('messaging')

    def send(self, wallet, recipient, envelope):
        self.lock(); self.require_messaging(); recipient=mail_address(recipient)
        self.check_pair(wallet,recipient)
        if not self.s.get(KeyRecord,recipient):
            raise HTTPException(409,'Recipient encryption key unavailable')
        envelope=EnvelopeCodec.normalize(envelope); size=len(envelope)
        self.check_send_quota(wallet)
        self.check_storage(wallet,size); self.check_storage(recipient,size)
        now=self.now()
        m=Message(sender=wallet,recipient=recipient,envelope=envelope,size=size,created=now)
        self.s.add_all([m,SendEvent(wallet=wallet,created=now)])
        self.s.commit(); return {'id':m.id,'status':'delivered'}

    def queue(self,wallet,recipient,sender_box,*,offline=False):
        self.lock(); self.require_messaging(); recipient=mail_address(recipient); now=self.now()
        self.check_pair(wallet,recipient)
        if self.s.get(KeyRecord,recipient):
            raise HTTPException(409,'Recipient key is now available; refresh and send directly')
        policy=self.pending_policy()
        if not policy.enabled:
            raise HTTPException(409,'Deferred delivery is disabled')
        if offline:
            if not settings.offline_mail_experimental or settings.environment!='development':
                raise HTTPException(409,'Experimental offline delivery disabled')
            sender_box=EnvelopeCodec.offline(sender_box,settings.offline_mail_key_ids.split(','))
            size=len(sender_box)
        else:
            size=EnvelopeCodec.reserved_size(sender_box)
        self.check_send_quota(wallet); self.check_storage(wallet,size)
        if self.count(PendingMail,PendingMail.sender==wallet,PendingMail.expires>now)>=policy.max_outgoing:
            raise HTTPException(429,'Outgoing pending mailbox full')
        if self.count(PendingMail,PendingMail.recipient==recipient,PendingMail.expires>now)>=policy.max_incoming:
            raise HTTPException(429,'Recipient pending mailbox full')
        day,_=self.day_month()
        if self.count(PendingAttempt,PendingAttempt.sender==wallet,PendingAttempt.recipient==recipient,PendingAttempt.created>=day)>=policy.per_pair_daily:
            raise HTTPException(429,'Pending recipient daily quota reached')
        m=PendingMail(id=uuid.uuid4().hex,sender=wallet,recipient=recipient,sender_box=sender_box,size=size,created=now,expires=now+policy.retention_days*86400)
        self.s.add_all([m,SendEvent(wallet=wallet,created=now),PendingAttempt(sender=wallet,recipient=recipient,created=now)])
        self.s.commit(); return {'id':m.id,'status':'pending','expires':m.expires}

    def outgoing(self,wallet):
        now=self.now()
        rows=self.s.scalars(select(PendingMail).where(PendingMail.sender==wallet,PendingMail.expires>now).order_by(PendingMail.created.desc())).all()
        return [dict(id=m.id,sender=m.sender,recipient=m.recipient,sender_box=m.sender_box,created=m.created,expires=m.expires,size=m.size,ready=not m.sender_box.startswith('{') and self.s.get(KeyRecord,m.recipient) is not None,**({'offline':True} if m.sender_box.startswith('{') else {})) for m in rows]

    def incoming(self,wallet):
        rows=self.s.scalars(select(PendingMail).where(PendingMail.recipient==wallet,PendingMail.expires>self.now()).order_by(PendingMail.created.desc())).all()
        return [dict(id=m.id,sender=m.sender,recipient=m.recipient,created=m.created,expires=m.expires,**({'offline':True} if m.sender_box.startswith('{') else {})) for m in rows]

    def release(self,wallet,id,recipient_box):
        self.lock(); self.require_messaging()
        existing=self.s.get(PendingDelivery,id)
        if existing:
            if existing.sender!=wallet: raise HTTPException(404,'Pending message not found')
            return {'id':existing.message_id,'status':'delivered'}
        m=self.s.get(PendingMail,id)
        if not m or m.sender!=wallet:
            raise HTTPException(404,'Pending message not found')
        if m.expires<=self.now():
            raise HTTPException(410,'Pending message expired')
        self.check_pair(wallet,m.recipient)
        if not self.s.get(KeyRecord,m.recipient):
            raise HTTPException(409,'Recipient encryption key unavailable')
        if m.sender_box.startswith('{'):
            raise HTTPException(409,'Recipient must claim this offline message')
        envelope=EnvelopeCodec.compose(m.sender_box,recipient_box); size=len(envelope)
        if size!=m.size:
            raise HTTPException(422,'Reserved envelope size mismatch')
        # Sender storage was already reserved; no new send-event, no new sender quota.
        # A subsequently lowered sender quota cannot invalidate a previously reserved delivery.
        self.check_storage(m.recipient,size)
        msg=Message(sender=wallet,recipient=m.recipient,envelope=envelope,size=size,created=m.created)
        self.s.add(msg); self.s.flush()
        self.s.add(PendingDelivery(id=id,sender=wallet,message_id=msg.id,created=self.now()))
        self.s.delete(m); self.s.commit()
        return {'id':msg.id,'status':'delivered'}

    def claim_offline(self,wallet,id):
        self.lock()
        existing=self.s.get(PendingDelivery,id)
        if existing:
            msg=self.s.get(Message,existing.message_id)
            if not msg or msg.recipient!=wallet or msg.recipient_deleted or not msg.envelope.startswith('{'):
                raise HTTPException(404,'Pending message not found')
            EnvelopeCodec.offline(msg.envelope)
            return {'id':msg.id,'status':'delivered'}
        m=self.s.get(PendingMail,id)
        if not m or m.recipient!=wallet or not m.sender_box.startswith('{'):
            raise HTTPException(404,'Pending message not found')
        if m.expires<=self.now(): raise HTTPException(410,'Pending message expired')
        if self.s.get(MailBlock,(wallet,m.sender)): raise HTTPException(409,'Sender blocked')
        envelope=EnvelopeCodec.offline(m.sender_box)
        if len(envelope)!=m.size: raise HTTPException(422,'Reserved envelope size mismatch')
        self.check_storage(wallet,m.size)
        msg=Message(sender=m.sender,recipient=wallet,envelope=envelope,size=m.size,created=m.created)
        self.s.add(msg);self.s.flush()
        self.s.add(PendingDelivery(id=id,sender=m.sender,message_id=msg.id,created=self.now()))
        self.s.delete(m);self.s.commit()
        return {'id':msg.id,'status':'delivered'}

    def cancel(self,wallet,id):
        self.lock(); m=self.s.get(PendingMail,id)
        if not m or wallet not in (m.sender,m.recipient):
            raise HTTPException(404,'Pending message not found')
        self.s.delete(m); self.s.commit(); return {'ok':True}

    def block(self,wallet,other):
        self.lock(); other=mail_address(other)
        if other==wallet: raise HTTPException(422,'Cannot block own address')
        if not self.s.get(MailBlock,(wallet,other)):
            self.s.add(MailBlock(owner=wallet,blocked=other))
        self.s.execute(delete(PendingMail).where(PendingMail.recipient==wallet,PendingMail.sender==other))
        self.s.commit(); return {'ok':True}

    def unblock(self,wallet,other):
        self.lock(); other=mail_address(other)
        self.s.execute(delete(MailBlock).where(MailBlock.owner==wallet,MailBlock.blocked==other))
        self.s.commit(); return {'ok':True}
