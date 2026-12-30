"""Checkout orchestration and atomic settlement, independent from HTTP routes."""
import time, uuid
from sqlalchemy import select, delete, update, func
from sqlalchemy.exc import IntegrityError
from fastapi import HTTPException
from .models import Order, Cell, User, PaymentIntent, PaymentEvidence, PaymentWatch, VerifiedRefund
from .payments import PaymentVerifier, Terms, valid_address
from .locking import lock_writes
from .config import settings

class CheckoutService:
    def __init__(self, session, verifier_factory=PaymentVerifier, clock=time.time):
        self.s = session
        self.verifier_factory = verifier_factory
        self.clock = clock

    @staticmethod
    def cells(order):
        return [(x,y) for x in range(order.x,order.x+order.w,10) for y in range(order.y,order.y+order.h,10)]

    @staticmethod
    def terms(intent):
        return Terms(**{k:getattr(intent,k) for k in Terms.__dataclass_fields__})

    def expire(self, now):
        ids = select(Order.id).where(Order.status=='reserved',Order.expires<=now)
        self.s.execute(delete(Cell).where(Cell.order_id.in_(ids)))
        self.s.execute(update(Order).where(Order.status=='reserved',Order.expires<=now).values(status='expired'))

    def unique_amount(self, owner, chain, token, treasury, quoted):
        # Tiny reference suffix, never reused for this payer and destination.
        # Quote is rounded UP to cents; suffix adds < 0.01 USDC.
        lower = ((quoted+9999)//10000)*10000
        used=set(self.s.scalars(select(PaymentIntent.amount).where(PaymentIntent.owner==owner,PaymentIntent.chain_id==chain,PaymentIntent.token==token,PaymentIntent.treasury==treasury,PaymentIntent.amount>=lower,PaymentIntent.amount<lower+10000)))
        for amount in range(lower,lower+10000):
            if amount not in used: return amount
        raise HTTPException(409,'Payment references exhausted for this price; contact support')

    def reserve(self, owner, x,y,w,h,quote):
        if not settings.payments_enabled or not all(valid_address(a) for a in (settings.usdc_address,settings.treasury_address)):
            raise HTTPException(503,'Crypto checkout not configured')
        chain,token,treasury=settings.evm_chain_id,settings.usdc_address.lower(),settings.treasury_address.lower()
        if owner==treasury or token==treasury or not 1<=settings.payment_confirmations<=10000 or not 60<=settings.payment_reservation_seconds<=3600 or not 1<=settings.payment_max_active_orders<=100:
            raise HTTPException(503,'Invalid checkout configuration')
        start=self.verifier_factory(chain).block()
        lock_writes(self.s)
        from .operations.policy import OperationsService
        OperationsService(self.s).require('checkout')
        now=int(self.clock()); self.expire(now)
        # Legacy unpaid orders did not have unique references; do not silently
        # reinterpret their funds as payments for newly issued orders.
        legacy=self.s.scalar(select(Order.id).outerjoin(PaymentIntent,PaymentIntent.order_id==Order.id).where(Order.owner==owner,Order.status.in_(['reserved','expired']),PaymentIntent.order_id.is_(None)).limit(1))
        if legacy: raise HTTPException(409,'Legacy checkout requires reconciliation before creating a new order')
        active=self.s.scalar(select(func.count()).select_from(Order).where(Order.owner==owner,Order.status=='reserved'))
        if active>=settings.payment_max_active_orders: raise HTTPException(429,'Too many active reservations')
        quoted=quote(x,y,w,h)
        amount=self.unique_amount(owner,chain,token,treasury,quoted)
        o=Order(id=uuid.uuid4().hex,owner=owner,x=x,y=y,w=w,h=h,amount=amount,expires=now+settings.payment_reservation_seconds,start_block=start,status='reserved')
        i=PaymentIntent(order_id=o.id,owner=owner,chain_id=chain,token=token,treasury=treasury,amount=amount,quoted_amount=quoted,start_block=start,expires=o.expires,confirmations=settings.payment_confirmations,require_finalized=settings.payment_require_finalized)
        self.s.add_all([o,i]); self.s.add_all([Cell(x=a,y=b,order_id=o.id) for a,b in self.cells(o)])
        try: self.s.commit()
        except IntegrityError as exc:
            self.s.rollback(); raise HTTPException(409,'Space unavailable or checkout conflict') from exc
        return self.describe(o,i)

    @staticmethod
    def describe(o,i):
        return {'id':o.id,'owner':o.owner,'x':o.x,'y':o.y,'w':o.w,'h':o.h,'status':o.status,'amount':o.amount,'expires':o.expires,'tx_hash':o.tx_hash,'chain_id':i.chain_id if i else None,'token':i.token if i else None,'treasury':i.treasury if i else None,'quoted_amount':i.quoted_amount if i else None,'confirmations':i.confirmations if i else None,'require_finalized':i.require_finalized if i else None}

    def list(self, owner):
        return [{**self.describe(o,i),'submitted_hash':w.tx_hash if w else None,'watch_status':w.status if w else None,'refund_hash':r.tx_hash if r else None} for o,i,w,r in self.s.execute(select(Order,PaymentIntent,PaymentWatch,VerifiedRefund).outerjoin(PaymentIntent,PaymentIntent.order_id==Order.id).outerjoin(PaymentWatch,PaymentWatch.order_id==Order.id).outerjoin(VerifiedRefund,VerifiedRefund.payment_id==Order.id).where(Order.owner==owner).order_by(Order.expires.desc()))]

    def confirm(self, id, owner, tx_hash):
        tx_hash=tx_hash.lower()
        o=self.s.get(Order,id); i=self.s.get(PaymentIntent,id)
        if not o or o.owner!=owner: raise HTTPException(404,'Order not found')
        if o.tx_hash==tx_hash and o.status in ('paid','payment_review'):
            e=self.s.get(PaymentEvidence,id)
            return {'ok':o.status=='paid','status':o.status,'outcome':e.outcome if e else 'legacy_paid'}
        if o.tx_hash or o.status not in ('reserved','expired') or not i:
            raise HTTPException(409,'Order is not eligible for automatic confirmation; contact support')
        terms=self.terms(i)
        # No write locks during network I/O; immutable terms are copied first.
        self.s.rollback()
        evidence=self.verifier_factory(terms.chain_id).verify(terms,tx_hash)
        return self.settle(id,owner,terms,evidence)

    def settle(self,id,owner,terms,evidence):
        lock_writes(self.s)
        o=self.s.get(Order,id,populate_existing=True); i=self.s.get(PaymentIntent,id,populate_existing=True)
        if not o or o.owner!=owner or not i or self.terms(i)!=terms:
            raise HTTPException(409,'Checkout terms changed')
        if o.tx_hash==evidence.tx_hash and o.status in ('paid','payment_review'):
            e=self.s.get(PaymentEvidence,id)
            result={'ok':o.status=='paid','status':o.status,'outcome':e.outcome if e else 'legacy_paid'}
            self.s.rollback(); return result
        if o.tx_hash or o.status not in ('reserved','expired'):
            raise HTTPException(409,'Order already settled')
        from .commerce.service import unused_hash
        unused_hash(self.s,evidence.tx_hash)
        now=int(self.clock()); self.expire(now)
        # Refresh after bulk expiry. Expired but on-time payments may reclaim only free cells.
        self.s.refresh(o)
        cells=list(self.s.scalars(select(Cell).where(Cell.x>=o.x,Cell.x<o.x+o.w,Cell.y>=o.y,Cell.y<o.y+o.h)))
        conflict=any(c.order_id!=id for c in cells)
        if evidence.block_time>terms.expires or conflict:
            outcome='late_payment' if evidence.block_time>terms.expires else 'space_unavailable'
            self.s.execute(delete(Cell).where(Cell.order_id==id)); o.status='payment_review'
        else:
            existing={(c.x,c.y) for c in cells}
            self.s.add_all([Cell(x=x,y=y,order_id=id) for x,y in self.cells(o) if (x,y) not in existing])
            o.status='paid'; outcome='allocated'
            u=self.s.get(User,owner,populate_existing=True)
            if not u: raise HTTPException(409,'Wallet account missing')
            u.credits+=max(3,min(300,i.quoted_amount//5000000))
        o.tx_hash=evidence.tx_hash
        self.s.add(PaymentEvidence(order_id=id,tx_hash=evidence.tx_hash,block_number=evidence.block_number,block_hash=evidence.block_hash,block_time=evidence.block_time,recorded=now,outcome=outcome))
        try: self.s.commit()
        except IntegrityError as exc:
            self.s.rollback(); raise HTTPException(409,'Settlement conflict; retry verification') from exc
        return {'ok':o.status=='paid','status':o.status,'outcome':outcome}

    def reviews(self):
        return [dict(self.describe(o,i),outcome=e.outcome,block_time=e.block_time,refund_hash=r.tx_hash if r else None) for o,i,e,r in self.s.execute(select(Order,PaymentIntent,PaymentEvidence,VerifiedRefund).join(PaymentIntent,PaymentIntent.order_id==Order.id).join(PaymentEvidence,PaymentEvidence.order_id==Order.id).outerjoin(VerifiedRefund,VerifiedRefund.payment_id==Order.id).where(Order.status=='payment_review').order_by(PaymentEvidence.recorded.desc()).limit(200))]
