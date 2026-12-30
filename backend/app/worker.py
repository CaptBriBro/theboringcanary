"""Run maintenance and separate payment and generation workers."""
import logging, signal, threading, time
from .db import Session, engine
from .deploy import schema_current
from .maintenance import MaintenanceService
from .storage.service import MediaService
from .growth.service import GrowthService
from .config import settings
from .operations.generation import GenerationQueue
from .operations.payment_watch import PaymentMonitor
from .models import WorkerPulse
from .locking import lock_writes
log=logging.getLogger('canary.worker')

def run_task(name,fn):
    try:
        with Session() as s: fn(s)
        log.info('%s completed',name)
        return True
    except Exception:
        # Avoid emitting credentials, message bodies, URLs or provider responses.
        log.error('%s failed; inspect service health',name)
        return False

def pulse(name,status='ok'):
    with Session() as s:
        lock_writes(s);s.merge(WorkerPulse(name=name,updated=int(time.time()),status=status));s.commit()

def loop(stop,name,fn,interval):
    while not stop.is_set():
        try:
            pulse(name,'working')
            with Session() as s: fn(s)
            pulse(name)
        except Exception:
            log.error('%s failed',name)
            try:pulse(name,'error')
            except Exception:pass
        stop.wait(interval)

def generation_step(s):
    q=GenerationQueue(s);q.expire_running();q.run_one()

def main():
    settings.validate_deployment()
    if settings.environment=='production':
        with engine.connect() as conn:
            if not schema_current(conn): raise RuntimeError('Run migrations first')
    stop=threading.Event()
    for sig in (signal.SIGTERM,signal.SIGINT): signal.signal(sig,lambda *_:stop.set())
    logging.basicConfig(level=logging.INFO,format='%(asctime)s %(levelname)s %(message)s')
    threads=[threading.Thread(target=loop,args=(stop,"generation",generation_step,3)),threading.Thread(target=loop,args=(stop,"payments",lambda s:PaymentMonitor(s).step(),10))]
    for t in threads:t.start()
    next_daily=0
    while not stop.is_set():
        healthy=run_task('mail and reservation cleanup',lambda s:MaintenanceService(s).cleanup())
        if time.monotonic()>=next_daily:
            healthy=run_task('media cleanup',lambda s:MediaService(s).cleanup(limit=100)) and healthy
            healthy=run_task('growth snapshot',lambda s:GrowthService(s).snapshot()) and healthy
            healthy=run_task('analytics cleanup',lambda s:GrowthService(s).cleanup()) and healthy
            next_daily=time.monotonic()+86400
        try:pulse("maintenance","ok" if healthy else "error")
        except Exception:log.error("Maintenance heartbeat failed")
        stop.wait(300)
    for t in threads:t.join()
if __name__=='__main__': main()
