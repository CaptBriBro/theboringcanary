"""Retry explicitly submitted hashes; never initiate transfers or scan unknown funds."""
import time
from sqlalchemy import select
from fastapi import HTTPException
from ..models import Order,PaymentIntent,PaymentWatch,CreditPurchase,SaaSPurchase
from ..locking import lock_writes
from ..config import settings

class PaymentMonitor:
    def __init__(self,s,clock=time.time,checkout_factory=None):
        self.s=s;self.clock=clock;self.checkout_factory=checkout_factory
    def now(self):return int(self.clock())
    @staticmethod
    def view(w):return {'order_id':w.order_id,'tx_hash':w.tx_hash,'status':w.status,'attempts':w.attempts,'updated':w.updated}
    def register(self,id,wallet,tx_hash):
        lock_writes(self.s);o=self.s.get(Order,id,populate_existing=True) or self.s.get(CreditPurchase,id,populate_existing=True) or self.s.get(SaaSPurchase,id,populate_existing=True)
        if not o or o.owner!=wallet:raise HTTPException(404,'Order not found')
        if o.status not in ('reserved','expired') or not self.s.get(PaymentIntent,id):raise HTTPException(409,'Order is not awaiting payment')
        w=self.s.get(PaymentWatch,id,populate_existing=True);now=self.now()
        if w:
            if w.tx_hash!=tx_hash:raise HTTPException(409,'Hash already registered; contact support or use manual confirmation')
        else:
            w=PaymentWatch(order_id=id,owner=wallet,tx_hash=tx_hash,status='pending',next_attempt=now,created=now,updated=now);self.s.add(w)
        self.s.commit();return self.view(w)
    def list(self,wallet=None):
        q=select(PaymentWatch)
        if wallet is not None:q=q.where(PaymentWatch.owner==wallet)
        return [self.view(w) for w in self.s.scalars(q.order_by(PaymentWatch.updated.desc()).limit(100))]
    def step(self):
        if not settings.payments_enabled:return False
        from ..checkout import CheckoutService
        lock_writes(self.s);now=self.now()
        w=self.s.scalar(select(PaymentWatch).where(PaymentWatch.status=='pending',PaymentWatch.next_attempt<=now).order_by(PaymentWatch.next_attempt).limit(1))
        if not w:self.s.commit();return False
        id,owner,tx=w.order_id,w.owner,w.tx_hash;w.attempts+=1;w.updated=now;w.next_attempt=now+120
        # A crashed watcher can be retried after the lease. Settlement is idempotent.
        self.s.commit()
        try:
            from ..commerce.service import CreditShop
            from ..saas.service import SaaSService
            service=self.checkout_factory or (SaaSService if self.s.get(SaaSPurchase,id) else CreditShop if self.s.get(CreditPurchase,id) else CheckoutService)
            result=service(self.s).confirm(id,owner,tx)
            status='paid' if result['status']=='paid' else 'payment_review'
        except Exception:
            self.s.rollback();status=None
        lock_writes(self.s);w=self.s.get(PaymentWatch,id,populate_existing=True);o=self.s.get(Order,id,populate_existing=True) or self.s.get(CreditPurchase,id,populate_existing=True) or self.s.get(SaaSPurchase,id,populate_existing=True)
        if o and o.status in ('paid','payment_review'):
            from ..models import PaymentEvidence
            e=self.s.get(PaymentEvidence,id,populate_existing=True)
            status=o.status if (o.tx_hash==tx if isinstance(o,Order) else e is not None and e.tx_hash==tx) else 'manual_review'
        if status:w.status=status
        elif w.attempts>=120 or now-w.created>=86400:w.status='manual_review'
        w.updated=self.now();self.s.commit();return True
