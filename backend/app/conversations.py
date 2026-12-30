"""Recipient-private read state and bounded views of the existing encrypted mailbox."""
import time
from fastapi import HTTPException
from sqlalchemy import select, func, case, and_, or_
from .models import Message, MessageRead, Contact
from .mail_service import mail_address
from .locking import lock_writes

class ConversationService:
    def __init__(self, session, clock=time.time):
        self.s=session; self.clock=clock

    @staticmethod
    def received(wallet):
        return and_(Message.recipient==wallet, Message.recipient_deleted.is_(False))

    @classmethod
    def visible(cls,wallet):
        return or_(cls.received(wallet),and_(Message.sender==wallet,Message.sender_deleted.is_(False)))

    @classmethod
    def unread(cls,wallet):
        return and_(cls.received(wallet),Message.sender!=wallet,MessageRead.message_id.is_(None))

    @staticmethod
    def bounds(limit,offset=0):
        if not 1<=limit<=50 or not 0<=offset<=10000:
            raise HTTPException(422,'Invalid page bounds')

    def notifications(self,wallet):
        row=self.s.execute(select(func.count(Message.id),func.count(func.distinct(Message.sender))).select_from(Message).outerjoin(MessageRead).where(self.unread(wallet))).one()
        return {'unread_messages':row[0],'unread_conversations':row[1]}

    def conversations(self,wallet,limit=25,offset=0):
        self.bounds(limit,offset)
        peer=case((Message.sender==wallet,Message.recipient),else_=Message.sender)
        grouped=(select(peer.label('peer'),func.max(Message.id).label('latest_id'),func.max(Message.created).label('latest_created'),func.count(Message.id).label('count'),func.sum(case((self.unread(wallet),1),else_=0)).label('unread')).select_from(Message).outerjoin(MessageRead).where(self.visible(wallet)).group_by(peer).subquery())
        rows=self.s.execute(select(grouped,Contact.alias).outerjoin(Contact,and_(Contact.owner==wallet,Contact.wallet==grouped.c.peer)).order_by(grouped.c.latest_id.desc(),grouped.c.peer).offset(offset).limit(limit+1)).mappings().all()
        return {'items':[dict(r) for r in rows[:limit]],'next_offset':offset+limit if len(rows)>limit and offset+limit<=10000 else None}

    def messages(self,wallet,peer,limit=25,before=None):
        self.bounds(limit);peer=mail_address(peer)
        if peer==wallet: raise HTTPException(422,'Self messaging disabled')
        if before is not None and before<1: raise HTTPException(422,'Invalid cursor')
        pair=or_(and_(Message.sender==wallet,Message.recipient==peer),and_(Message.sender==peer,Message.recipient==wallet))
        q=select(Message,MessageRead.read_at).outerjoin(MessageRead).where(self.visible(wallet),pair)
        if before is not None:q=q.where(Message.id<before)
        rows=self.s.execute(q.order_by(Message.id.desc()).limit(limit+1)).all()
        return {'items':[{'id':m.id,'sender':m.sender,'recipient':m.recipient,'created':m.created,'size':m.size,'envelope':m.envelope,'unread':m.recipient==wallet and read_at is None} for m,read_at in rows[:limit]],'next_before':rows[limit-1][0].id if len(rows)>limit else None}

    def mark_read(self,wallet,message_id):
        lock_writes(self.s)
        message=self.s.scalar(select(Message).where(Message.id==message_id,self.received(wallet),Message.sender!=wallet))
        if message is None: raise HTTPException(404,'Message unavailable')
        if self.s.get(MessageRead,message_id) is None:
            self.s.add(MessageRead(message_id=message_id,read_at=int(self.clock())))
        self.s.commit()
        return {'ok':True}
