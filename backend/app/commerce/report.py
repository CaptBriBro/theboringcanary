"""Gross credit receipts and verified refund outflows, never netted across currencies."""
import csv,io
from fastapi import HTTPException
from sqlalchemy import select
from ..models import CreditPurchase,SaaSPurchase,PaymentIntent,PaymentEvidence,VerifiedRefund
from ..finance.service import safe,iso,money

class CommerceReport:
    def __init__(self,s):self.s=s
    def entries(self,period):
        incoming=(select(CreditPurchase,PaymentIntent,PaymentEvidence).join(PaymentIntent,PaymentIntent.order_id==CreditPurchase.id).join(PaymentEvidence,PaymentEvidence.order_id==CreditPurchase.id).where(PaymentEvidence.block_time>=period.lower,PaymentEvidence.block_time<period.upper,CreditPurchase.owner==PaymentIntent.owner,((CreditPurchase.status=='paid')&(PaymentEvidence.outcome=='credits_allocated'))|((CreditPurchase.status=='payment_review')&(PaymentEvidence.outcome=='late_payment'))).order_by(PaymentEvidence.block_time).limit(20001))
        outgoing=(select(VerifiedRefund,PaymentIntent,CreditPurchase.id,SaaSPurchase.id).join(PaymentIntent,PaymentIntent.order_id==VerifiedRefund.payment_id).outerjoin(CreditPurchase,CreditPurchase.id==VerifiedRefund.payment_id).outerjoin(SaaSPurchase,SaaSPurchase.id==VerifiedRefund.payment_id).where(VerifiedRefund.block_time>=period.lower,VerifiedRefund.block_time<period.upper).order_by(VerifiedRefund.block_time).limit(20001))
        receipts=self.s.execute(incoming).all();refunds=self.s.execute(outgoing).all()
        if len(receipts)>20000 or len(refunds)>20000:raise HTTPException(422,'Choose a shorter reporting period')
        rows=[{'id':c.id,'kind':'credit_purchase','status':c.status,'chain_id':i.chain_id,'token':i.token,'treasury':i.treasury,'wallet':i.owner,'amount':i.amount,'tx_hash':e.tx_hash,'block_time':e.block_time,'credits':c.credits if c.status=='paid' else 0} for c,i,e in receipts]
        subs=self.s.execute(select(SaaSPurchase,PaymentIntent,PaymentEvidence).join(PaymentIntent,PaymentIntent.order_id==SaaSPurchase.id).join(PaymentEvidence,PaymentEvidence.order_id==SaaSPurchase.id).where(PaymentEvidence.block_time>=period.lower,PaymentEvidence.block_time<period.upper,SaaSPurchase.owner==PaymentIntent.owner,((SaaSPurchase.status=='paid')&(PaymentEvidence.outcome=='subscription_allocated'))|((SaaSPurchase.status=='payment_review')&(PaymentEvidence.outcome.in_(['late_payment','subscription_conflict'])))).limit(20001)).all()
        if len(subs)>20000:raise HTTPException(422,'Choose a shorter reporting period')
        rows.extend({'id':c.id,'kind':'saas_purchase','status':c.status,'chain_id':i.chain_id,'token':i.token,'treasury':i.treasury,'wallet':i.owner,'amount':i.amount,'tx_hash':e.tx_hash,'block_time':e.block_time,'credits':0} for c,i,e in subs)
        rows.extend({'id':r.payment_id,'kind':'credit_refund' if cid else 'saas_refund' if sid else 'wall_refund','status':'verified','chain_id':i.chain_id,'token':i.token,'treasury':i.treasury,'wallet':i.owner,'amount':i.amount,'tx_hash':r.tx_hash,'block_time':r.block_time,'credits':0} for r,i,cid,sid in refunds)
        return sorted(rows,key=lambda x:(x['block_time'],x['id'],x['kind']))
    def report(self,period):
        groups={}
        for r in self.entries(period):
            k=(r['chain_id'],r['token'],r['treasury']);g=groups.setdefault(k,{'chain_id':k[0],'token':k[1],'treasury':k[2],'credit_allocated_units':0,'saas_allocated_units':0,'saas_review_units':0,'credit_review_units':0,'credit_refund_units':0,'wall_refund_units':0,'saas_refund_units':0,'credits_granted':0})
            field=(r['kind'].removesuffix('_purchase')+('_allocated_units' if r['status']=='paid' else '_review_units')) if r['kind'] in ('credit_purchase','saas_purchase') else r['kind']+'_units'
            g[field]+=r['amount'];g['credits_granted']+=r['credits']
        return [{k:str(v) if k.endswith('_units') else v for k,v in g.items()} for g in groups.values()]
    def export(self,period):
        out=io.StringIO(newline='');w=csv.writer(out);w.writerow(['payment_id','kind','status','chain_id','token','treasury','wallet','amount_usdc','tx_hash','block_time_utc','credits_granted'])
        for r in self.entries(period):w.writerow([safe(r['id']),r['kind'],r['status'],r['chain_id'],safe(r['token']),safe(r['treasury']),safe(r['wallet']),money(r['amount']),safe(r['tx_hash']),iso(r['block_time']),r['credits']])
        return out.getvalue()
