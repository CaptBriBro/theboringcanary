import base64
import json
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select, delete
from ..db import db
from ..models import Contact, KeyRecord, Message, MailBlock
from ..security import current, address, verify
from ..mail_service import MailService
from ..schemas import ContactInput, KeyInput, SendInput, Bulk, PendingInput, ReleaseInput, Address, OfflineMailInput

router=APIRouter(tags=["mail"])
@router.get('/contacts')
def contacts(w=Depends(current),s=Depends(db)): return list(s.scalars(select(Contact).where(Contact.owner==w)))
@router.post('/contacts')
def add_contact(b:ContactInput,w=Depends(current),s=Depends(db)):
    a=address(b.wallet); c=s.scalar(select(Contact).where(Contact.owner==w,Contact.wallet==a))
    if c: c.alias=b.alias
    else: s.add(Contact(owner=w,wallet=a,alias=b.alias))
    s.commit(); return {'ok':True}
@router.delete('/contacts/{id}')
def remove_contact(id:int,w=Depends(current),s=Depends(db)):
    s.execute(delete(Contact).where(Contact.id==id,Contact.owner==w)); s.commit(); return {'ok':True}
@router.post('/keys')
def register_key(b:KeyInput,w=Depends(current),s=Depends(db)):
    try:
        raw=base64.b64decode(b.public_key,validate=True)
        if len(raw)!=32 or not any(raw) or base64.b64encode(raw).decode()!=b.public_key: raise ValueError()
    except (ValueError,TypeError): raise HTTPException(422,'Invalid key')
    if not verify(w,f'theboringcanary encryption key v1\n{w}\n{b.public_key}',b.signature): raise HTTPException(422,'Invalid signature')
    MailService(s).lock()
    existing=s.get(KeyRecord,w)
    if existing and existing.public_key!=b.public_key: raise HTTPException(409,'Key replacement disabled')
    if not existing: s.add(KeyRecord(wallet=w,**b.model_dump()))
    s.commit(); return {'ok':True}
@router.get('/keys/{wallet}')
def key(wallet:str,w=Depends(current),s=Depends(db)):
    k=s.get(KeyRecord,address(wallet))
    if not k: raise HTTPException(404,'No encryption key')
    return k
@router.post('/messages')
def send(b:SendInput,w=Depends(current),s=Depends(db)): return MailService(s).send(w,b.recipient,b.envelope)
@router.get('/messages')
def messages(sent:bool=False,w=Depends(current),s=Depends(db)):
    return list(s.scalars(select(Message).where(Message.sender==w,Message.sender_deleted==False) if sent else select(Message).where(Message.recipient==w,Message.recipient_deleted==False)).all())
@router.post('/messages/delete')
def remove_messages(b:Bulk,w=Depends(current),s=Depends(db)):
    MailService(s).lock()
    for m in s.scalars(select(Message).where(Message.id.in_(b.ids))):
        if m.sender==w: m.sender_deleted=True
        if m.recipient==w: m.recipient_deleted=True
        if m.sender_deleted and m.recipient_deleted: s.delete(m)
    s.commit(); return {'ok':True}

@router.post('/messages/pending')
def queue_pending(b:PendingInput,w=Depends(current),s=Depends(db)):
    return MailService(s).queue(w,b.recipient,b.sender_box)

@router.get('/messages/pending')
def pending(sent:bool=False,w=Depends(current),s=Depends(db)):
    service=MailService(s)
    return service.outgoing(w) if sent else service.incoming(w)

@router.post('/messages/pending/{id}/release')
def release_pending(id:str,b:ReleaseInput,w=Depends(current),s=Depends(db)):
    return MailService(s).release(w,id,b.recipient_box)

@router.delete('/messages/pending/{id}')
def cancel_pending(id:str,w=Depends(current),s=Depends(db)):
    return MailService(s).cancel(w,id)

@router.get('/mail/blocks')
def blocks(w=Depends(current),s=Depends(db)):
    return list(s.scalars(select(MailBlock.blocked).where(MailBlock.owner==w)))

@router.post('/mail/blocks')
def block(b:Address,w=Depends(current),s=Depends(db)):
    return MailService(s).block(w,b.wallet)

@router.delete('/mail/blocks/{wallet}')
def unblock(wallet:str,w=Depends(current),s=Depends(db)):
    return MailService(s).unblock(w,wallet)

@router.post('/messages/offline')
def send_offline(b:OfflineMailInput,w=Depends(current),s=Depends(db)):
    from ..mail_envelopes import EnvelopeCodec
    from ..offline_mail.protocol import sender_statement
    from ..mail_service import mail_address
    recipient=mail_address(b.recipient)
    envelope=EnvelopeCodec.offline(b.envelope)
    obj=json.loads(envelope)
    try: statement=sender_statement(w,recipient,obj)
    except ValueError: raise HTTPException(422,'Invalid offline message context')
    if not verify(w,statement,obj['signature']): raise HTTPException(422,'Invalid sender signature')
    return MailService(s).queue(w,recipient,envelope,offline=True)

@router.post('/messages/pending/{id}/claim')
def claim_offline(id:str,w=Depends(current),s=Depends(db)):
    return MailService(s).claim_offline(w,id)

# Read state belongs only to the recipient; no sender receipts or public counters.
from ..conversations import ConversationService

@router.get('/mail/conversations')
def conversations(limit:int=25,offset:int=0,w=Depends(current),s=Depends(db)):
    return ConversationService(s).conversations(w,limit,offset)

@router.get('/mail/conversations/{peer}')
def conversation(peer:str,limit:int=25,before:int|None=None,w=Depends(current),s=Depends(db)):
    return ConversationService(s).messages(w,peer,limit,before)

@router.get('/mail/notifications')
def notifications(w=Depends(current),s=Depends(db)):
    return ConversationService(s).notifications(w)

@router.post('/mail/read/{message_id}')
def mark_read(message_id:int,w=Depends(current),s=Depends(db)):
    return ConversationService(s).mark_read(w,message_id)
