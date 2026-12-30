"""Owner-signed roster, fresh content key per message, recipient-specific key wraps.
The server validates access and envelope shape, never decrypts.
"""
import base64, hashlib, json, re, time
from fastapi import HTTPException
from sqlalchemy import select, update, delete, func
from ..models import (BusinessWorkspace, BusinessMember, BusinessMailEpoch as Epoch,
    BusinessMailMessage as Message, BusinessMailAccess as Access, KeyRecord, MailBlock, SendEvent)
from ..business.service import BusinessService
from ..mail_service import MailService, mail_address
from ..config import settings
from ..locking import lock_writes


def canonical(obj):
    # All signed fields are ASCII and contain only strings, integer versions and maps.
    return json.dumps(obj,sort_keys=True,separators=(',',':'),ensure_ascii=True)


def statement(kind,obj):
    return 'theboringcanary business mail '+kind+' v1\n'+hashlib.sha256(canonical(obj).encode('ascii')).hexdigest()


def signature_ok(wallet,text,sig):
    from ..security import verify
    return verify(wallet,text,sig)


def raw(value,lo,hi):
    try:
        if not isinstance(value,str) or len(value)>4*((hi+2)//3):raise ValueError()
        v=base64.b64decode(value,validate=True)
        if not lo<=len(v)<=hi or base64.b64encode(v).decode()!=value:raise ValueError()
        return v
    except (ValueError,TypeError):raise HTTPException(422,'Invalid encrypted field')


def membership_changed(s,workspace,wallet=None):
    # Runs inside BusinessService's shared write lock and transaction.
    s.execute(update(Epoch).where(Epoch.workspace_id==workspace,Epoch.active==True).values(active=False))
    if wallet:
        s.execute(delete(Access).where(Access.wallet==wallet,Access.message_id.in_(select(Message.id).where(Message.workspace_id==workspace))))


class SecureBusinessService:
    MAX_BYTES=10*1024*1024
    MAX_GLOBAL_BYTES=1024*1024*1024
    MAX_MESSAGES=5000
    def __init__(self,s,verify=signature_ok,clock=time.time):self.s=s;self.verify=verify;self.clock=clock
    def enabled(self):
        if not settings.business_mail_experimental or settings.environment!='development':raise HTTPException(404,'Experimental business mail disabled')
    def work(self,id):return BusinessService(self.s).workspace(id)
    def members(self,w):
        return sorted([w.owner]+list(self.s.scalars(select(BusinessMember.wallet).where(BusinessMember.workspace_id==w.id,BusinessMember.status=='active'))))
    def key(self,wallet):
        k=self.s.get(KeyRecord,wallet,populate_existing=True)
        if not k:raise HTTPException(409,'All participants must activate their encryption keys')
        if not any(raw(k.public_key,32,32)):raise HTTPException(409,'Invalid participant key')
        if not self.verify(wallet,f'theboringcanary encryption key v1\n{wallet}\n{k.public_key}',k.signature):raise HTTPException(409,'Participant key signature invalid')
        return k.public_key
    def latest(self,id):
        return self.s.scalar(select(Epoch).where(Epoch.workspace_id==id).order_by(Epoch.version.desc()).limit(1).execution_options(populate_existing=True))
    def draft(self,actor,id):
        self.enabled();w,_=BusinessService(self.s).access(actor,id,('owner',));last=self.latest(id)
        if last and last.version>=1000:raise HTTPException(429,'Roster history limit reached; review workspace lifecycle')
        return {'workspace':id,'owner':w.owner,'version':last.version+1 if last else 1,'keys':{a:self.key(a) for a in self.members(w)}}
    def publish(self,actor,id,roster,sig):
        self.enabled();lock_writes(self.s);expected=self.draft(actor,id)
        if roster!=expected:raise HTTPException(409,'Roster changed; review and sign the new roster')
        if not self.verify(actor,statement('roster',roster),sig):raise HTTPException(422,'Invalid owner signature')
        membership_changed(self.s,id)
        self.s.add(Epoch(workspace_id=id,version=roster['version'],roster=canonical(roster),signature=sig,active=True));self.s.commit()
        return {'ok':True,'version':roster['version']}
    def current(self,w):
        e=self.latest(w.id)
        if not e or not e.active:raise HTTPException(409,'Owner must publish the current team roster')
        r=json.loads(e.roster)
        if sorted(r['keys'])!=self.members(w) or not self.verify(w.owner,statement('roster',r),e.signature):raise HTTPException(409,'Roster no longer current')
        return e,r
    def directory(self,actor,id):
        self.enabled();w=self.work(id);e,r=self.current(w)
        return {'name':w.name,'roster':r,'signature':e.signature,'team':actor in r['keys']}
    def send(self,actor,id,body):
        self.enabled();lock_writes(self.s);w=self.work(id);mail=MailService(self.s,self.clock);mail.require_messaging()
        # Strictly canonical metadata, and exact recipient set: active team + one external peer.
        if set(body)!= {'id','workspace','version','peer','sender','ciphertext','wraps','key_hash','signature'}:raise HTTPException(422,'Invalid business envelope')
        msgid=body['id'];peer=mail_address(body['peer'])
        if not isinstance(msgid,str) or not re.fullmatch('[0-9a-f]{32}',msgid) or body['workspace']!=id or body['sender']!=actor or body['peer']!=peer:raise HTTPException(422,'Invalid message context')
        old=self.s.get(Message,msgid)
        if old:
            if old.sender==actor and old.workspace_id==id and old.envelope==canonical(body):return {'id':msgid,'status':'delivered'}
            raise HTTPException(409,'Message identifier already used')
        e,r=self.current(w)
        if type(body['version']) is not int or body['version']!=e.version:raise HTTPException(409,'Roster changed; encrypt again')
        team=set(r['keys'])
        if peer in team or (actor not in team and actor!=peer):raise HTTPException(403,'Invalid conversation participant')
        # Former/invited team members cannot use the external thread as an alternate role.
        if self.s.get(BusinessMember,(id,peer)):raise HTTPException(403,'Team wallet cannot be a customer of this workspace')
        if self.s.get(MailBlock,(w.owner,peer)) or self.s.get(MailBlock,(peer,w.owner)) or self.s.get(MailBlock,(peer,actor)):raise HTTPException(409,'Conversation unavailable')
        self.key(peer);self.key(actor)
        wraps=body['wraps']
        if not isinstance(wraps,dict) or set(wraps)!=team|{peer}:raise HTTPException(422,'Incorrect recipient keys')
        for value in wraps.values():raw(value,72,72)
        raw(body['ciphertext'],29,4500) # AES-GCM IV + ciphertext + tag
        if not isinstance(body['key_hash'],str) or not re.fullmatch('[0-9a-f]{64}',body['key_hash']):raise HTTPException(422,'Invalid key commitment')
        sig=body['signature']; unsigned={k:v for k,v in body.items() if k!='signature'}
        if not self.verify(actor,statement('message',unsigned),sig):raise HTTPException(422,'Invalid message signature')
        # Bound unsolicited external contacts with the existing send quota, plus separate workspace/global storage limits.
        mail.check_send_quota(actor)
        blob=canonical(body);size=len(blob)
        total=lambda *conds:self.s.scalar(select(func.coalesce(func.sum(Message.size),0)).where(*conds))
        if total(Message.workspace_id==id)+size>self.MAX_BYTES or total()+size>self.MAX_GLOBAL_BYTES or mail.count(Message,Message.workspace_id==id)>=self.MAX_MESSAGES:raise HTTPException(409,'Business mailbox storage full')
        now=int(self.clock());self.s.add(Message(id=msgid,workspace_id=id,version=e.version,peer=peer,sender=actor,envelope=blob,size=size,created=now));self.s.flush()
        self.s.add_all([Access(message_id=msgid,wallet=a) for a in wraps]);self.s.add(SendEvent(wallet=actor,created=now));self.s.commit()
        return {'id':msgid,'status':'delivered'}
    def query(self,actor,id):
        self.enabled();w=self.work(id)
        team=actor in self.members(w)
        if not team and self.s.get(BusinessMember,(id,actor)):raise HTTPException(404,'Workspace unavailable')
        q=select(Message).join(Access,Access.message_id==Message.id).where(Message.workspace_id==id,Access.wallet==actor)
        if not team:q=q.where(Message.peer==actor)
        return q
    def messages(self,actor,id,peer=None,offset=0,limit=20):
        q=self.query(actor,id)
        if not 0<=offset<=self.MAX_MESSAGES or not 1<=limit<=30:raise HTTPException(422,'Invalid pagination')
        if peer:q=q.where(Message.peer==mail_address(peer))
        rows=list(self.s.scalars(q.order_by(Message.created.desc(),Message.id.desc()).offset(offset).limit(limit+1)))
        return {'items':[{'envelope':json.loads(m.envelope),'created':m.created} for m in rows[:limit]],'next_offset':offset+limit if len(rows)>limit else None}
    def purge(self,actor,id,msgid):
        self.enabled();lock_writes(self.s);BusinessService(self.s).access(actor,id,('owner',))
        m=self.s.get(Message,msgid)
        if not m or m.workspace_id!=id:raise HTTPException(404,'Message unavailable')
        # Keep a bounded tombstone to prevent replay of a deleted signed envelope.
        self.s.execute(delete(Access).where(Access.message_id==msgid));m.envelope='';m.size=0;self.s.commit();return {'ok':True}
