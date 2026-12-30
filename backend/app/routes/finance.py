from datetime import date, datetime, timedelta, timezone
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from ..db import db
from ..security import admin
from ..finance.service import FinanceService, ReportPeriod

router=APIRouter(tags=['finance'])

def period(start:date|None=None,end:date|None=None):
    end=end or datetime.now(timezone.utc).date()
    if start is None and (end-date.min).days<29: raise HTTPException(422, "Invalid report dates")
    return ReportPeriod(start or end-timedelta(days=29),end)

@router.get('/admin/finance')
def report(p=Depends(period),w=Depends(admin),s=Depends(db)):
    return FinanceService(s).report(p)

@router.get('/admin/finance/receipts.csv')
def receipts(p=Depends(period),w=Depends(admin),s=Depends(db)):
    return Response(FinanceService(s).export(p),media_type='text/csv',headers={'Content-Disposition':f'attachment; filename="canary-receipts-{p.start}-{p.end}.csv"','Cache-Control':'no-store'})
