"""Wallet team coordination, explicitly shared peer addresses, never message bodies.
Roles are scoped to a workspace; they do not grant any access to a personal inbox.
"""
import secrets,time
from fastapi import HTTPException
from sqlalchemy import select,func,update,or_
from ..models import BusinessWorkspace as Workspace,BusinessMember as Member,BusinessTicket as Ticket,Message
from ..locking import lock_writes
from ..mail_service import mail_address
from ..conversations import ConversationService

class BusinessService:
    MAX_MEMBERS=20
    MAX_TICKETS=500
    MAX_INVITATIONS=50
    def __init__(self,s,clock=time.time):self.s=s;self.clock=clock
    def now(self):return int(self.clock())
    def lock(self):lock_writes(self.s)
    def count(self,model,*conditions):return self.s.scalar(select(func.count()).select_from(model).where(*conditions))
    def view(self,w,role,status='active'):
        return {'id':w.id,'name':w.name,'owner':w.owner,'role':role,'status':status}
    def workspace(self,id):
        w=self.s.get(Workspace,id,populate_existing=True)
        if w is None:raise HTTPException(404,'Workspace unavailable')
        return w
    def member(self,id,wallet):return self.s.get(Member,(id,wallet),populate_existing=True)
    def access(self,actor,id,roles=('owner','manager','operator')):
        w=self.workspace(id)
        if w.owner==actor:role='owner'
        else:
            m=self.member(id,actor)
            if not m or m.status!='active':raise HTTPException(404,'Workspace unavailable')
            role=m.role
        if role not in roles:raise HTTPException(403,'Insufficient workspace role')
        return w,role
    def create(self,actor,name):
        name=name.strip()
        if not 1<=len(name)<=80 or any(ord(c)<32 or ord(c)==127 for c in name):raise HTTPException(422,'Invalid workspace name')
        self.lock()
        if self.count(Workspace,Workspace.owner==actor):raise HTTPException(409,'One workspace per owner')
        w=Workspace(id=secrets.token_hex(16),owner=actor,name=name,created=self.now());self.s.add(w);self.s.commit();return self.view(w,'owner')
    def list(self,actor):
        out=[self.view(w,'owner') for w in self.s.scalars(select(Workspace).where(Workspace.owner==actor))]
        rows=self.s.execute(select(Workspace,Member).join(Member,Member.workspace_id==Workspace.id).where(Member.wallet==actor,Member.status.in_(('invited','active'))).order_by(Workspace.id)).all()
        return out+[self.view(w,m.role,m.status) for w,m in rows]
    def invite(self,actor,id,wallet,role):
        wallet=mail_address(wallet)
        if role not in ('manager','operator'):raise HTTPException(422,'Invalid role')
        self.lock();w,_=self.access(actor,id,('owner',))
        if wallet==w.owner:raise HTTPException(422,'Owner already has access')
        m=self.member(id,wallet)
        if m and m.status!='revoked':raise HTTPException(409,'Member already invited or active')
        from ..config import settings
        cap=self.MAX_MEMBERS
        if settings.saas_limits_enabled:
            from ..saas.service import SaaSService
            cap=min(cap,SaaSService(self.s).entitlement(w.owner)['seats']-1)
        if self.count(Member,Member.workspace_id==id,Member.status!='revoked')>=cap:raise HTTPException(429,'Team limit reached')
        if self.count(Member,Member.wallet==wallet,Member.status!='revoked')>=self.MAX_INVITATIONS:raise HTTPException(429,'Wallet membership limit reached')
        # Bound rows even if the owner repeatedly invites different wallets.
        if not m and self.count(Member,Member.workspace_id==id)>=100:raise HTTPException(429,'Workspace invitation history limit reached')
        if not m:m=Member(workspace_id=id,wallet=wallet);self.s.add(m)
        m.role=role;m.status='invited';m.updated=self.now();self.s.commit();return {'ok':True}
    def respond(self,actor,id,accept):
        self.lock();m=self.member(id,actor)
        if not m or m.status!='invited':raise HTTPException(404,'Invitation unavailable')
        from ..config import settings
        if accept and settings.saas_limits_enabled:
            from ..saas.service import SaaSService
            w=self.workspace(id);cap=SaaSService(self.s).entitlement(w.owner)['seats']-1
            if self.count(Member,Member.workspace_id==id,Member.status=='active')>=cap:raise HTTPException(429,'Team limit reached')
        m.status='active' if accept else 'revoked';m.updated=self.now()
        if accept:
            from ..secure_business.service import membership_changed
            membership_changed(self.s,id)
        self.s.commit();return {'ok':True}
    def revoke(self,actor,id,wallet):
        wallet=mail_address(wallet);self.lock();self.access(actor,id,('owner',));m=self.member(id,wallet)
        if not m or m.status=='revoked':raise HTTPException(404,'Member unavailable')
        m.status='revoked';m.updated=self.now()
        from ..secure_business.service import membership_changed
        membership_changed(self.s,id,wallet)
        self.s.execute(update(Ticket).where(Ticket.workspace_id==id,Ticket.assignee==wallet).values(assignee=None,updated=self.now()))
        self.s.commit();return {'ok':True}
    def leave(self,actor,id):
        self.lock();self.access(actor,id,('manager','operator'));m=self.member(id,actor);m.status='revoked';m.updated=self.now()
        from ..secure_business.service import membership_changed
        membership_changed(self.s,id,actor)
        self.s.execute(update(Ticket).where(Ticket.workspace_id==id,Ticket.assignee==actor).values(assignee=None,updated=self.now()));self.s.commit();return {'ok':True}
    def members(self,actor,id):
        w,_=self.access(actor,id,('owner','manager'))
        return [{'wallet':w.owner,'role':'owner','status':'active'}]+[{'wallet':m.wallet,'role':m.role,'status':m.status} for m in self.s.scalars(select(Member).where(Member.workspace_id==id).order_by(Member.wallet))]
    def share(self,actor,id,peer):
        peer=mail_address(peer);self.lock();w,_=self.access(actor,id,('owner',))
        if peer==actor:raise HTTPException(422,'Invalid peer')
        # Explicit owner action; require an existing visible personal conversation.
        if not self.s.scalar(select(Message.id).where(ConversationService.visible(actor),or_(Message.sender==peer,Message.recipient==peer)).limit(1)):
            raise HTTPException(404,'Conversation unavailable')
        t=self.s.scalar(select(Ticket).where(Ticket.workspace_id==id,Ticket.peer==peer))
        if t:
            self.s.commit();return self.serialize(t)
        if self.count(Ticket,Ticket.workspace_id==id)>=self.MAX_TICKETS:raise HTTPException(429,'Ticket limit reached')
        t=Ticket(id=secrets.token_hex(16),workspace_id=id,peer=peer,status='open',created=self.now(),updated=self.now());self.s.add(t);self.s.commit();return self.serialize(t)
    @staticmethod
    def serialize(t):return {k:getattr(t,k) for k in ('id','peer','assignee','status','created','updated')}
    def tickets(self,actor,id):
        _,role=self.access(actor,id);q=select(Ticket).where(Ticket.workspace_id==id)
        if role=='operator':q=q.where(Ticket.assignee==actor)
        return [self.serialize(t) for t in self.s.scalars(q.order_by(Ticket.updated.desc(),Ticket.id))]
    def ticket(self,id,tid):
        t=self.s.get(Ticket,tid,populate_existing=True)
        if not t or t.workspace_id!=id:raise HTTPException(404,'Ticket unavailable')
        return t
    def assign(self,actor,id,tid,wallet):
        self.lock();w,_=self.access(actor,id,('owner','manager'));t=self.ticket(id,tid)
        if t.status!='open':raise HTTPException(409,'Ticket is closed')
        if wallet is not None:
            wallet=mail_address(wallet);m=self.member(id,wallet)
            if wallet!=w.owner and (not m or m.status!='active'):raise HTTPException(422,'Assignee must be an active member')
        t.assignee=wallet;t.updated=self.now();self.s.commit();return self.serialize(t)
    def status(self,actor,id,tid,status):
        self.lock();_,role=self.access(actor,id);t=self.ticket(id,tid)
        if role=='operator' and t.assignee!=actor:raise HTTPException(404,'Ticket unavailable')
        if status not in ('open','closed'):raise HTTPException(422,'Invalid status')
        if role=='operator' and status!='closed':raise HTTPException(403,'Only owner or manager may reopen')
        t.status=status;t.updated=self.now();self.s.commit();return self.serialize(t)
    def remove(self,actor,id,tid):
        self.lock();self.access(actor,id,('owner',));t=self.ticket(id,tid);self.s.delete(t);self.s.commit();return {'ok':True}
