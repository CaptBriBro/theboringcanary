"""Read-only operational finance. Amounts are integer micros, serialized as strings.
No implied USD/USDC conversion, tax treatment, or invoice reconciliation.
"""
import csv
import io
from collections import defaultdict
from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal
from fastapi import HTTPException
from sqlalchemy import select, func
from ..models import (Order, PaymentIntent, PaymentEvidence, GenerationRequest,
                      GenerationJob, GrowthReferral, GrowthDaily, Policy, User)
from ..pricing import PricingEngine


def utc_day(timestamp):
    return datetime.fromtimestamp(timestamp, timezone.utc).date().isoformat()


class ReportPeriod:
    def __init__(self, start: date, end: date):
        if end < start or (end-start).days >= 366 or end == date.max:
            raise HTTPException(422, 'Select an inclusive UTC period of at most 366 days')
        self.start, self.end = start, end
        self.lower = int(datetime.combine(start, time.min, timezone.utc).timestamp())
        self.upper = int(datetime.combine(end+timedelta(days=1), time.min, timezone.utc).timestamp())

    def days(self):
        return [(self.start+timedelta(days=i)).isoformat() for i in range((self.end-self.start).days+1)]


class FinanceService:
    MAX_RECEIPTS = 20000
    def __init__(self, session): self.s = session

    @staticmethod
    def verified_query(period):
        # Require immutable terms and matching evidence; exclude legacy and inconsistent rows.
        return (select(Order, PaymentIntent, PaymentEvidence, GrowthReferral.created.label('referral_created'))
                .join(PaymentIntent, PaymentIntent.order_id==Order.id)
                .join(PaymentEvidence, PaymentEvidence.order_id==Order.id)
                .outerjoin(GrowthReferral, GrowthReferral.wallet==Order.owner)
                .where(PaymentEvidence.block_time>=period.lower, PaymentEvidence.block_time<period.upper,
                       Order.tx_hash==PaymentEvidence.tx_hash, Order.amount==PaymentIntent.amount,
                       Order.owner==PaymentIntent.owner,
                       ((Order.status=='paid') & (PaymentEvidence.outcome=='allocated')) |
                       ((Order.status=='payment_review') & PaymentEvidence.outcome.in_(['late_payment','space_unavailable'])))
                .order_by(PaymentEvidence.block_time, Order.id))

    def receipts(self, period):
        rows=self.s.execute(self.verified_query(period).limit(self.MAX_RECEIPTS+1)).all()
        if len(rows)>self.MAX_RECEIPTS: raise HTTPException(422,'Too many receipts; choose a shorter period')
        return rows

    @staticmethod
    def band(o):
        # Assign whole order by vertical midpoint; no invented historic per-pixel prices.
        midpoint2=2*o.y+o.h
        return min(4,max(0,midpoint2//400))

    def cost_by_order(self, period=None, order_ids=None):
        q=(select(GenerationRequest.order_id,func.count(),func.sum(GenerationRequest.estimate_units))
           .where(GenerationRequest.started.is_not(None)).group_by(GenerationRequest.order_id))
        if period: q=q.where(GenerationRequest.started>=period.lower,GenerationRequest.started<period.upper)
        if order_ids is not None:
            if not order_ids: return {}
            q=q.where(GenerationRequest.order_id.in_(order_ids))
        return {oid:(int(n),int(total or 0)) for oid,n,total in self.s.execute(q)}

    def report(self, period):
        rows=self.receipts(period)
        groups={}
        for o,i,e,ref in rows:
            key=(i.chain_id,i.token,i.treasury)
            if key not in groups:
                if len(groups)>=100: raise HTTPException(422,'Too many payment groups; choose a shorter period')
                groups[key]={'chain_id':key[0],'token':key[1],'treasury':key[2], 'allocated_units':0,'review_units':0,'orders':0,'review_count':0,'pixels':0,'wallets':set(),'referred_wallets':set(),'referred_units':0,'bands':[{'band':b,'units':0,'orders':0} for b in range(5)],'daily':{d:{'day':d,'allocated_units':0,'review_units':0} for d in period.days()},'not_required_finality_count':0}
            g=groups[key]; day=g['daily'][utc_day(e.block_time)]
            if not i.require_finalized: g['not_required_finality_count']+=1
            if o.status=='payment_review':
                g['review_units']+=i.amount; g['review_count']+=1;day['review_units']+=i.amount
                continue
            g['allocated_units']+=i.amount;g['orders']+=1;g['pixels']+=o.w*o.h;g['wallets'].add(o.owner);day['allocated_units']+=i.amount
            b=g['bands'][self.band(o)];b['units']+=i.amount;b['orders']+=1
            if ref is not None and ref<=e.block_time:
                g['referred_wallets'].add(o.owner);g['referred_units']+=i.amount
        result=[]
        for key,g in sorted(groups.items()):
            g['average_order_units']=str(g['allocated_units']//g['orders']) if g['orders'] else None
            g['wallets']=len(g['wallets']);g['referred_wallets']=len(g['referred_wallets'])
            for k in ('allocated_units','review_units','referred_units'):g[k]=str(g[k])
            g['daily']=list(g['daily'].values())
            for d in g['daily']:
                for k in ('allocated_units','review_units'):d[k]=str(d[k])
            for b in g['bands']: b['units']=str(b['units'])
            result.append(g)
        ai=self.ai(period)
        recent=rows[-50:][::-1]
        costs=self.cost_by_order(order_ids=[o.id for o,i,e,ref in recent])
        recent_orders=[{'id':o.id,'chain_id':i.chain_id,'token':i.token,'treasury':i.treasury,'status':o.status,'received_units':str(i.amount),'day':utc_day(e.block_time),'lifetime_started_jobs':costs.get(o.id,(0,0))[0],'lifetime_estimated_ai_usd_micros':str(costs.get(o.id,(0,0))[1])} for o,i,e,ref in recent]
        excluded=self.s.scalar(select(func.count()).select_from(Order).outerjoin(PaymentEvidence,PaymentEvidence.order_id==Order.id).outerjoin(PaymentIntent,PaymentIntent.order_id==Order.id).where(Order.status.in_(['paid','payment_review']), ((PaymentEvidence.order_id.is_(None)) | (PaymentIntent.order_id.is_(None)))))
        events=dict(self.s.execute(select(GrowthDaily.event,func.sum(GrowthDaily.count)).where(GrowthDaily.day>=period.start.isoformat(),GrowthDaily.day<=period.end.isoformat()).group_by(GrowthDaily.event)).all())
        return {'start':period.start.isoformat(),'end':period.end.isoformat(),'currency_groups':result,'recent_orders':recent_orders,'ai':ai,'wall':self.forecast(), 'legacy_missing_evidence_all_time':int(excluded or 0),'growth_events':{k:int(events.get(k,0)) for k in ('wall_view','art_view','share_click')},'credits_balance_all_time':int(self.s.scalar(select(func.coalesce(func.sum(User.credits),0))) or 0)}

    def ai(self, period):
        rows=self.s.execute(select(GenerationJob.status,func.count(),func.sum(GenerationRequest.estimate_units)).join(GenerationRequest,GenerationRequest.id==GenerationJob.id).where(GenerationRequest.started>=period.lower,GenerationRequest.started<period.upper).group_by(GenerationJob.status)).all()
        legacy=self.s.scalar(select(func.count()).select_from(GenerationJob).outerjoin(GenerationRequest,GenerationRequest.id==GenerationJob.id).where(GenerationRequest.id.is_(None),GenerationJob.created>=period.lower,GenerationJob.created<period.upper))
        queued=self.s.scalar(select(func.coalesce(func.sum(GenerationRequest.estimate_units),0)).join(GenerationJob,GenerationJob.id==GenerationRequest.id).where(GenerationJob.status=='queued'))
        return {'started':sum(n for _,n,_ in rows),'estimated_started_usd_micros':str(sum(int(v or 0) for _,_,v in rows)),'status_counts':{k:n for k,n,_ in rows},'queued_estimate_usd_micros_all_time':str(queued),'legacy_jobs_without_estimate':int(legacy or 0),'actual_cost_usd_micros':None}

    def forecast(self):
        p=self.s.get(Policy,1)
        # Use unique 10x10 cells from valid paid rectangles; never extrapolate from historical average.
        sold=set()
        for x,y,w,h in self.s.execute(select(Order.x,Order.y,Order.w,Order.h).where(Order.status=='paid')):
            if min(x,y)<0 or min(w,h)<10 or x+w>1000 or y+h>1000 or any(a%10 for a in (x,y,w,h)):
                return {'available':False,'reason':'Invalid paid rectangle'}
            cells={(a,b) for a in range(x,x+w,10) for b in range(y,y+h,10)}
            if sold.intersection(cells):return {'available':False,'reason':'Overlapping paid rectangles'}
            sold.update(cells)
        if not p:return {'available':False,'reason':'Missing pricing policy'}
        occ=PricingEngine.occupancy_percent(len(sold))
        # Price raw unsold pixels at the current occupancy multiplier. Exclude minimum order, rounding and payment suffix.
        numerator=0
        for y in range(0,1000,10):
            free=100-sum((x,y) in sold for x in range(0,1000,10))
            numerator+=free*10*p.base_units*occ*sum(999+(p.top_multiplier-1)*(999-r) for r in range(y,y+10))
        return {'available':True,'sold_pixels':len(sold)*100,'unsold_pixels':1000000-len(sold)*100,'occupancy_multiplier_percent':occ,'remaining_raw_quote_units':str((numerator+99899)//99900),'base_units':str(p.base_units),'top_multiplier':p.top_multiplier}

    def export(self,period):
        # Full receipts within bounded window. Text cells are escaped against spreadsheet formula injection.
        rows=self.receipts(period);cost=self.cost_by_order();out=io.StringIO(newline='');w=csv.writer(out)
        w.writerow(['order_id','wallet','chain_id','token','treasury','tx_hash','block_time_utc','recorded_utc','status','outcome','quoted_usdc','received_usdc','pixels','referral_before_payment','lifetime_started_jobs','lifetime_estimated_ai_usd'])
        for o,i,e,ref in rows:
            n,v=cost.get(o.id,(0,0))
            w.writerow([safe(o.id),safe(o.owner),i.chain_id,safe(i.token),safe(i.treasury),safe(e.tx_hash),iso(e.block_time),iso(e.recorded),safe(o.status),safe(e.outcome),money(i.quoted_amount),money(i.amount),o.w*o.h if o.status=='paid' else 0,ref is not None and ref<=e.block_time,n,money(v)])
        return out.getvalue()


def safe(s):
    return "'"+s if s.lstrip().startswith(('=','+','-','@')) or s.startswith(('\t','\r','\n')) else s


def iso(t): return datetime.fromtimestamp(t,timezone.utc).isoformat()
def money(units): return format(Decimal(units)/1000000,'.6f')
