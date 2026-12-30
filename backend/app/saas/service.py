"""Prepaid fixed-duration access, no recurring debit or token allowance.
Entitlements are effective at settlement, never at reservation. Limits only restrict new resources.
"""
import re,time,uuid
from sqlalchemy import select,func,update
from fastapi import HTTPException
from ..models import SaaSPlan,SaaSPurchase,PaymentIntent,PaymentEvidence,PaymentWatch,VerifiedRefund,User,Order
from ..locking import lock_writes
from ..checkout import CheckoutService
from ..payments import PaymentVerifier,valid_address
from ..commerce.service import check_hash,unused_hash
from ..operations.policy import OperationsService,audit
from ..config import settings

DEFAULTS={'creator':(9_990_000,99_900_000,3,1),'business':(29_990_000,299_900_000,10,5),'pro':(79_990_000,799_900_000,30,20)}
FREE={'id':'free','sites':1,'seats':1,'ends':None}
DAY=86400

class SaaSService:
    def __init__(self,s,verifier_factory=PaymentVerifier,clock=time.time):self.s=s;self.verifier_factory=verifier_factory;self.clock=clock
    def now(self):return int(self.clock())
    def plans(self):
        out=[]
        for id,d in DEFAULTS.items():
            r=self.s.get(SaaSPlan,id,populate_existing=True);out.append(dict(id=id,monthly=r.monthly if r else d[0],annual=r.annual if r else d[1],sites=r.sites if r else d[2],seats=r.seats if r else d[3],enabled=r.enabled if r else True))
        return out
    def catalog(self):
        p=OperationsService(self.s).policy()
        return {'enabled':bool(settings.saas_checkout_enabled and settings.saas_limits_enabled and settings.payments_enabled and p.checkout and not p.maintenance),'limits_enabled':settings.saas_limits_enabled,'free':FREE,'plans':self.plans()}
    def configure(self,actor,id,monthly,annual,sites,seats,enabled):
        if id not in DEFAULTS or not all(type(v) is int for v in (monthly,annual,sites,seats)) or not (1_000_000<=monthly<=100_000_000_000 and 1_000_000<=annual<=100_000_000_000 and 1<=sites<=30 and 1<=seats<=21):raise HTTPException(422,'Invalid plan parameters')
        lock_writes(self.s);r=self.s.get(SaaSPlan,id)
        if not r:r=SaaSPlan(id=id);self.s.add(r)
        r.monthly=monthly;r.annual=annual;r.sites=sites;r.seats=seats;r.enabled=enabled
        audit(self.s,actor,'saas_plan',f'{id}: {monthly}/{annual}, {sites} sites, {seats} seats, enabled={enabled}')
        self.s.commit();return self.plans()
    def active(self,owner):
        now=self.now()
        return self.s.scalar(select(SaaSPurchase).where(SaaSPurchase.owner==owner,SaaSPurchase.status=='paid',SaaSPurchase.starts<=now,SaaSPurchase.ends>now).order_by(SaaSPurchase.starts.desc(),SaaSPurchase.id).limit(1))
    def entitlement(self,owner):
        r=self.active(owner)
        return dict(id=r.plan,sites=r.sites,seats=r.seats,ends=r.ends) if r else dict(FREE)
    def last_paid(self,owner):
        return self.s.scalar(select(SaaSPurchase).where(SaaSPurchase.owner==owner,SaaSPurchase.status=='paid').order_by(SaaSPurchase.ends.desc(),SaaSPurchase.id).limit(1))
    def view(self,r,i):
        e=self.s.get(PaymentEvidence,r.id);w=self.s.get(PaymentWatch,r.id);refund=self.s.get(VerifiedRefund,r.id)
        return dict(id=r.id,owner=r.owner,plan=r.plan,days=r.days,sites=r.sites,seats=r.seats,starts=r.starts,ends=r.ends,status='expired' if r.status=='reserved' and i.expires<=self.now() else r.status,amount=i.amount,quoted_amount=i.quoted_amount,chain_id=i.chain_id,token=i.token,treasury=i.treasury,expires=i.expires,confirmations=i.confirmations,require_finalized=i.require_finalized,tx_hash=e.tx_hash if e else None,outcome=e.outcome if e else None,submitted_hash=w.tx_hash if w else None,watch_status=w.status if w else None,refund_hash=refund.tx_hash if refund else None)
    def list(self,owner):
        rows=self.s.execute(select(SaaSPurchase,PaymentIntent).join(PaymentIntent,PaymentIntent.order_id==SaaSPurchase.id).where(SaaSPurchase.owner==owner).order_by(SaaSPurchase.created.desc(),SaaSPurchase.id).limit(100))
        return [self.view(r,i) for r,i in rows]
    def reserve(self,owner,plan,days,key):
        if plan not in DEFAULTS or days not in (30,365) or not re.fullmatch(r'[A-Za-z0-9_-]{16,64}',key):raise HTTPException(422,'Invalid plan, term or request key')
        def existing():
            r=self.s.scalar(select(SaaSPurchase).where(SaaSPurchase.owner==owner,SaaSPurchase.request_key==key))
            if r:
                if (r.plan,r.days)!=(plan,days):raise HTTPException(409,'Request key used for another plan or term')
                return self.view(r,self.s.get(PaymentIntent,r.id))
        prior=existing()
        if prior:return prior
        if not self.catalog()['enabled']:raise HTTPException(503,'Subscription checkout disabled')
        chain,token,treasury=settings.evm_chain_id,settings.usdc_address.lower(),settings.treasury_address.lower()
        if not all(valid_address(a) for a in (owner,token,treasury)) or treasury in (owner,token) or not 1<=settings.payment_confirmations<=10000 or not 60<=settings.payment_reservation_seconds<=3600 or not settings.payment_require_finalized:raise HTTPException(503,'Invalid checkout configuration')
        self.s.rollback();start=self.verifier_factory(chain).block();lock_writes(self.s)
        prior=existing()
        if prior:self.s.commit();return prior
        if not self.catalog()['enabled']:raise HTTPException(503,'Subscription checkout disabled')
        if not self.s.get(User,owner):raise HTTPException(403,'Wallet not registered')
        now=self.now();p=next(x for x in self.plans() if x['id']==plan)
        if not p['enabled']:raise HTTPException(409,'Plan unavailable')
        last=self.last_paid(owner)
        if last and last.ends>now and last.plan!=plan:raise HTTPException(409,'Change plan after the current prepaid term expires')
        if last and last.ends>now+365*DAY:raise HTTPException(409,'Prepaid horizon limit reached')
        self.s.execute(update(SaaSPurchase).where(SaaSPurchase.owner==owner,SaaSPurchase.status=='reserved',SaaSPurchase.id.in_(select(PaymentIntent.order_id).where(PaymentIntent.expires<=now))).values(status='expired'))
        if self.s.scalar(select(SaaSPurchase.id).where(SaaSPurchase.owner==owner,SaaSPurchase.status=='reserved').limit(1)):raise HTTPException(409,'An existing subscription checkout is active')
        if self.s.scalar(select(Order.id).outerjoin(PaymentIntent,PaymentIntent.order_id==Order.id).where(Order.owner==owner,Order.status.in_(['reserved','expired']),PaymentIntent.order_id.is_(None)).limit(1)):raise HTTPException(409,'Legacy checkout requires reconciliation')
        quoted=p['monthly' if days==30 else 'annual'];amount=CheckoutService(self.s).unique_amount(owner,chain,token,treasury,quoted)
        id='saas_'+uuid.uuid4().hex;r=SaaSPurchase(id=id,owner=owner,request_key=key,plan=plan,days=days,sites=p['sites'],seats=p['seats'],created=now,status='reserved')
        i=PaymentIntent(order_id=id,owner=owner,chain_id=chain,token=token,treasury=treasury,amount=amount,quoted_amount=quoted,start_block=start,expires=now+settings.payment_reservation_seconds,confirmations=settings.payment_confirmations,require_finalized=True)
        self.s.add_all([r,i]);self.s.commit();return self.view(r,i)
    def confirm(self,id,owner,tx_hash):
        h=check_hash(tx_hash);r=self.s.get(SaaSPurchase,id);i=self.s.get(PaymentIntent,id);e=self.s.get(PaymentEvidence,id)
        if not r or r.owner!=owner or not i:raise HTTPException(404,'Subscription purchase not found')
        def result(r,e):return {'ok':r.status=='paid','status':r.status,'outcome':e.outcome}
        if e and e.tx_hash==h:return result(r,e)
        if e or r.status not in ('reserved','expired'):raise HTTPException(409,'Purchase already settled')
        terms=CheckoutService.terms(i);self.s.rollback();evidence=self.verifier_factory(terms.chain_id).verify(terms,h)
        lock_writes(self.s);r=self.s.get(SaaSPurchase,id,populate_existing=True);i=self.s.get(PaymentIntent,id,populate_existing=True);e=self.s.get(PaymentEvidence,id,populate_existing=True)
        if not r or r.owner!=owner or not i or CheckoutService.terms(i)!=terms:raise HTTPException(409,'Checkout changed')
        if e and e.tx_hash==h:
            out=result(r,e);self.s.rollback();return out
        if e or r.status not in ('reserved','expired'):raise HTTPException(409,'Purchase already settled')
        unused_hash(self.s,evidence.tx_hash);now=self.now();last=self.last_paid(owner)
        if evidence.block_time>terms.expires:outcome='late_payment'
        elif last and last.ends>now and (last.plan!=r.plan or last.ends>now+365*DAY):outcome='subscription_conflict'
        else:
            outcome='subscription_allocated';r.starts=max(now,last.ends if last else now);r.ends=r.starts+r.days*DAY
        r.status='paid' if outcome=='subscription_allocated' else 'payment_review'
        e=PaymentEvidence(order_id=id,tx_hash=evidence.tx_hash,block_number=evidence.block_number,block_hash=evidence.block_hash,block_time=evidence.block_time,recorded=now,outcome=outcome);self.s.add(e);self.s.commit();return result(r,e)
    def report(self):
        rows=self.s.execute(select(SaaSPurchase,PaymentIntent,PaymentEvidence).join(PaymentIntent,PaymentIntent.order_id==SaaSPurchase.id).join(PaymentEvidence,PaymentEvidence.order_id==SaaSPurchase.id).order_by(PaymentEvidence.block_time.desc(),SaaSPurchase.id).limit(201)).all()
        # Bounded operational ledger, no misleading all-time totals.
        now=self.now();counts=dict(self.s.execute(select(SaaSPurchase.plan,func.count()).where(SaaSPurchase.status=='paid',SaaSPurchase.starts<=now,SaaSPurchase.ends>now).group_by(SaaSPurchase.plan)).all())
        return {'active_counts':counts,'truncated':len(rows)>200,'receipts':[self.view(r,i) for r,i,e in rows[:200]]}
