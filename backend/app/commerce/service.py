"""Separate commercial products, shared immutable incoming payment registry.
All writes use the same lock as the wall checkout. No custody or transfers.
"""
import re,time,uuid
from sqlalchemy import select,func,update
from sqlalchemy.exc import IntegrityError
from fastapi import HTTPException
from ..models import CreditPurchase,SaaSPurchase,VerifiedRefund,PaymentIntent,PaymentEvidence,Order,User,PaymentWatch
from ..locking import lock_writes
from ..checkout import CheckoutService
from ..payments import PaymentVerifier,Terms,valid_address
from ..config import settings
from ..operations.policy import OperationsService,audit

# Illustrative launch prices in micro-USDC. Existing intents never change.
PACKAGES={'starter':(10,4_990_000),'creator':(30,12_990_000),'studio':(100,39_990_000)}

def check_hash(value):
    if not re.fullmatch(r'0x[0-9a-fA-F]{64}',value or ''):raise HTTPException(422,'Invalid transaction hash')
    return value.lower()

def unused_hash(s,value):
    if (s.scalar(select(PaymentEvidence.order_id).where(PaymentEvidence.tx_hash==value)) is not None or
        s.scalar(select(Order.id).where(Order.tx_hash==value)) is not None or
        s.scalar(select(VerifiedRefund.payment_id).where(VerifiedRefund.tx_hash==value)) is not None):
        raise HTTPException(409,'Transaction already recorded')

class CreditShop:
    def __init__(self,s,verifier_factory=PaymentVerifier,clock=time.time):
        self.s=s;self.verifier_factory=verifier_factory;self.clock=clock
    def catalog(self):
        p=OperationsService(self.s).policy()
        return {'enabled':bool(settings.credit_shop_enabled and settings.payments_enabled and p.checkout and not p.maintenance),'packages':[{'id':k,'credits':v[0],'quoted_amount':v[1]} for k,v in PACKAGES.items()]}
    def view(self,c,i):
        e=self.s.get(PaymentEvidence,c.id);r=self.s.get(VerifiedRefund,c.id);w=self.s.get(PaymentWatch,c.id)
        status='expired' if c.status=='reserved' and i.expires<=int(self.clock()) else c.status
        return {'id':c.id,'owner':c.owner,'package':c.package,'credits':c.credits,'status':status,'amount':i.amount,'quoted_amount':i.quoted_amount,'chain_id':i.chain_id,'token':i.token,'treasury':i.treasury,'expires':i.expires,'confirmations':i.confirmations,'require_finalized':i.require_finalized,'tx_hash':e.tx_hash if e else None,'outcome':e.outcome if e else None,'submitted_hash':w.tx_hash if w else None,'watch_status':w.status if w else None,'refund_hash':r.tx_hash if r else None}
    def list(self,owner):
        rows=self.s.execute(select(CreditPurchase,PaymentIntent).join(PaymentIntent,PaymentIntent.order_id==CreditPurchase.id).where(CreditPurchase.owner==owner).order_by(CreditPurchase.created.desc(),CreditPurchase.id).limit(100))
        return [self.view(c,i) for c,i in rows]
    def reserve(self,owner,package,key):
        if package not in PACKAGES or not re.fullmatch(r'[A-Za-z0-9_-]{16,64}',key):raise HTTPException(422,'Invalid package or request key')
        # Retry existing requests even if the shop was paused in the meantime.
        def existing():
            c=self.s.scalar(select(CreditPurchase).where(CreditPurchase.owner==owner,CreditPurchase.request_key==key))
            if c:
                if c.package!=package:raise HTTPException(409,'Request key used for another package')
                return self.view(c,self.s.get(PaymentIntent,c.id))
        prior=existing()
        if prior:return prior
        if not self.catalog()['enabled']:raise HTTPException(503,'Credit shop disabled')
        chain,token,treasury=settings.evm_chain_id,settings.usdc_address.lower(),settings.treasury_address.lower()
        if not all(valid_address(a) for a in (owner,token,treasury)) or treasury in (owner,token) or not 1<=settings.payment_confirmations<=10000 or not 60<=settings.payment_reservation_seconds<=3600 or not 1<=settings.payment_max_active_orders<=100:raise HTTPException(503,'Invalid checkout configuration')
        self.s.rollback();start=self.verifier_factory(chain).block()
        lock_writes(self.s)
        prior=existing()
        if prior:self.s.commit();return prior
        OperationsService(self.s).require('checkout')
        if not self.s.get(User,owner):raise HTTPException(403,'Wallet not registered')
        now=int(self.clock())
        self.s.execute(update(CreditPurchase).where(CreditPurchase.status=='reserved',CreditPurchase.id.in_(select(PaymentIntent.order_id).where(PaymentIntent.expires<=now))).values(status='expired'))
        if self.s.scalar(select(func.count()).select_from(CreditPurchase).where(CreditPurchase.owner==owner,CreditPurchase.status=='reserved'))>=settings.payment_max_active_orders:raise HTTPException(429,'Too many active credit checkouts')
        # Legacy unpaid wall orders have no unique reference; block ambiguity.
        if self.s.scalar(select(Order.id).outerjoin(PaymentIntent,PaymentIntent.order_id==Order.id).where(Order.owner==owner,Order.status.in_(['reserved','expired']),PaymentIntent.order_id.is_(None)).limit(1)):raise HTTPException(409,'Legacy checkout requires reconciliation')
        credits,quoted=PACKAGES[package];amount=CheckoutService(self.s).unique_amount(owner,chain,token,treasury,quoted)
        id='credit_'+uuid.uuid4().hex;c=CreditPurchase(id=id,owner=owner,request_key=key,package=package,credits=credits,created=now,status='reserved')
        i=PaymentIntent(order_id=id,owner=owner,chain_id=chain,token=token,treasury=treasury,amount=amount,quoted_amount=quoted,start_block=start,expires=now+settings.payment_reservation_seconds,confirmations=settings.payment_confirmations,require_finalized=settings.payment_require_finalized)
        self.s.add_all([c,i]);self.s.commit();return self.view(c,i)
    def confirm(self,id,owner,tx_hash):
        tx_hash=check_hash(tx_hash);c=self.s.get(CreditPurchase,id);i=self.s.get(PaymentIntent,id)
        if not c or c.owner!=owner or not i:raise HTTPException(404,'Credit purchase not found')
        e=self.s.get(PaymentEvidence,id)
        if e and e.tx_hash==tx_hash:return {'ok':c.status=='paid','status':c.status,'outcome':e.outcome}
        if e or c.status not in ('reserved','expired'):raise HTTPException(409,'Purchase already settled')
        terms=CheckoutService.terms(i);self.s.rollback();evidence=self.verifier_factory(terms.chain_id).verify(terms,tx_hash)
        lock_writes(self.s);c=self.s.get(CreditPurchase,id,populate_existing=True);i=self.s.get(PaymentIntent,id,populate_existing=True);e=self.s.get(PaymentEvidence,id,populate_existing=True)
        if not c or c.owner!=owner or not i or CheckoutService.terms(i)!=terms:raise HTTPException(409,'Checkout changed')
        if e and e.tx_hash==tx_hash:
            result={'ok':c.status=='paid','status':c.status,'outcome':e.outcome};self.s.rollback();return result
        if e or c.status not in ('reserved','expired'):raise HTTPException(409,'Purchase already settled')
        unused_hash(self.s,evidence.tx_hash)
        if evidence.block_time>terms.expires:c.status='payment_review';outcome='late_payment'
        else:
            u=self.s.get(User,owner,populate_existing=True)
            if not u:raise HTTPException(409,'Wallet account missing')
            u.credits+=c.credits;c.status='paid';outcome='credits_allocated'
        self.s.add(PaymentEvidence(order_id=id,tx_hash=evidence.tx_hash,block_number=evidence.block_number,block_hash=evidence.block_hash,block_time=evidence.block_time,recorded=int(self.clock()),outcome=outcome))
        try:self.s.commit()
        except IntegrityError as exc:self.s.rollback();raise HTTPException(409,'Settlement conflict') from exc
        return {'ok':c.status=='paid','status':c.status,'outcome':outcome}
    def reviews(self):
        return [self.view(c,i) for c,i in self.s.execute(select(CreditPurchase,PaymentIntent).join(PaymentIntent,PaymentIntent.order_id==CreditPurchase.id).where(CreditPurchase.status=='payment_review').order_by(CreditPurchase.created.desc()).limit(200))]

class RefundRegistry:
    """Record only full, finalized, direct treasury-to-original-payer refunds.
    Allocated pixels/credits are deliberately excluded; no revocation or transfer.
    """
    def __init__(self,s,verifier_factory=PaymentVerifier,clock=time.time):self.s=s;self.verifier_factory=verifier_factory;self.clock=clock
    def eligible(self,id):
        o=self.s.get(Order,id,populate_existing=True) or self.s.get(CreditPurchase,id,populate_existing=True) or self.s.get(SaaSPurchase,id,populate_existing=True)
        i=self.s.get(PaymentIntent,id,populate_existing=True);e=self.s.get(PaymentEvidence,id,populate_existing=True)
        if not o or o.status!='payment_review' or not i or not e or e.outcome not in ('late_payment','space_unavailable','subscription_conflict') or o.owner!=i.owner:raise HTTPException(409,'Only verified unallocated review payments are eligible')
        if isinstance(o,Order) and (o.tx_hash!=e.tx_hash or o.amount!=i.amount):raise HTTPException(409,'Inconsistent original receipt')
        return Terms(i.treasury,i.chain_id,i.token,i.owner,i.amount,e.block_number,0,max(1,i.confirmations),True),e.block_time
    @staticmethod
    def view(r):return {'payment_id':r.payment_id,'tx_hash':r.tx_hash,'block_time':r.block_time,'recorded':r.recorded}
    def get(self,id):
        r=self.s.get(VerifiedRefund,id);return self.view(r) if r else None
    def record(self,id,actor,tx_hash):
        tx_hash=check_hash(tx_hash);terms,original_time=self.eligible(id);r=self.s.get(VerifiedRefund,id)
        if r:
            if r.tx_hash!=tx_hash:raise HTTPException(409,'Refund already recorded')
            return self.view(r)
        self.s.rollback();e=self.verifier_factory(terms.chain_id).verify(terms,tx_hash)
        if e.block_time<original_time:raise HTTPException(409,'Refund predates original payment')
        lock_writes(self.s)
        if self.eligible(id)!=(terms,original_time):raise HTTPException(409,'Original receipt changed')
        r=self.s.get(VerifiedRefund,id,populate_existing=True)
        if r:
            if r.tx_hash!=tx_hash:raise HTTPException(409,'Refund already recorded')
            result=self.view(r);self.s.rollback();return result
        unused_hash(self.s,e.tx_hash)
        r=VerifiedRefund(payment_id=id,tx_hash=e.tx_hash,block_number=e.block_number,block_hash=e.block_hash,block_time=e.block_time,recorded=int(self.clock()),actor=actor);self.s.add(r)
        audit(self.s,actor,'crypto_refund_verified',{'payment_id':id,'tx_hash':e.tx_hash});self.s.commit();return self.view(r)
