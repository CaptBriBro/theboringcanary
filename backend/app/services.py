import time,uuid,base64,json
from sqlalchemy import select,delete,func,or_,and_,text
from sqlalchemy.exc import IntegrityError
from fastapi import HTTPException
from .models import *
from .config import settings
class Service:
    def __init__(self,s): self.s=s
    def lock(self):
        from .locking import lock_writes
        lock_writes(self.s)
    def policy(self): return self.s.get(Policy,1)
from .mail_service import MailService  # compatibility for existing routes
class WallService(Service):
    def quote(self,x,y,w,h):
        if min(w,h)<10 or min(x,y)<0 or any(v%10 for v in (x,y,w,h)) or x+w>1000 or y+h>1000: raise HTTPException(422,'Invalid rectangle')
        from .pricing import PricingEngine
        p=self.policy(); sold=self.s.scalar(select(func.count()).select_from(Cell).join(Order,Order.id==Cell.order_id).where(Order.status=='paid'))
        return PricingEngine(p.base_units,p.top_multiplier,p.minimum_units).quote(y,w,h,sold)
    def reserve(self,wallet,x,y,w,h):
        from .checkout import CheckoutService
        return CheckoutService(self.s).reserve(wallet,x,y,w,h,self.quote)
