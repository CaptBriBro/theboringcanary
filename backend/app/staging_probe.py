"""Operator-only diagnostic, executed inside the staging backend container."""
import json,time,uuid
from .config import settings
from .db import engine,Session
from .deploy import schema_current
from .models import WorkerPulse
from .storage.objects import configured_store
from sqlalchemy import text

def assess_pulses(rows,now):
    by_name={r.name:r for r in rows}
    result={}
    for name,age in {'maintenance':900,'generation':1200,'payments':1800}.items():
        r=by_name.get(name)
        result[name]=bool(r and r.status in ('ok','working') and 0<=now-r.updated<=age)
    return result

def run():
    checks={}
    try:
        settings.validate_deployment()
        checks['staging_settings']=(settings.environment=='production' and settings.app_origin=='https://localhost:8443' and settings.evm_chain_id==84532 and not settings.payment_live_approved and not settings.offline_mail_experimental)
    except Exception: checks['staging_settings']=False
    if not checks['staging_settings']: return checks
    try:
        with engine.connect() as conn:
            conn.execute(text('SELECT 1'));checks['schema_current']=schema_current(conn)
        with Session() as s:
            checks.update({'worker_'+k:v for k,v in assess_pulses(s.query(WorkerPulse).all(),int(time.time())).items()})
    except Exception: checks['database_and_workers']=False
    # Unique, unreferenced probe key. Delete even on failure. No existing objects touched.
    key=uuid.uuid4().hex+'/thumb.webp';store=None
    try:
        store=configured_store();data=b'canary-staging-probe';store.put(key,data);checks['storage_roundtrip']=store.get(key)==data
    except Exception: checks['storage_roundtrip']=False
    finally:
        if store is not None:
            try: store.delete(key);checks['storage_cleanup']=True
            except Exception: checks['storage_cleanup']=False
    return checks

if __name__=='__main__':
    report=run();print(json.dumps(report,indent=2));raise SystemExit(0 if all(report.values()) else 1)
