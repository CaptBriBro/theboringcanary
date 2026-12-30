"""Loopback-only, disposable HTTP fixture. Never copied into the runtime image.
Uses real wallet signatures, persistence, quota, moderation, storage and settlement.
Only the blockchain transport and image generator are replaced by test doubles.
"""
import base64, io, os, sys, tempfile, time, threading
from pathlib import Path

if __name__ != '__main__':
    raise RuntimeError('Test server must be executed as a standalone process')
if os.environ.get('CANARY_E2E') != '1':
    raise SystemExit('Explicit CANARY_E2E=1 required')

from eth_account import Account
from PIL import Image, ImageDraw

# Publicly known test keys. Never fund these wallets or use them outside tests.
ADMIN = Account.from_key('0x' + '03'.zfill(64)).address.lower()
TOKEN = '0x' + '22' * 20
TREASURY = '0x' + '33' * 20
TX = '0x' + 'aa' * 32
BLOCK = '0x' + 'bb' * 32

with tempfile.TemporaryDirectory(prefix='canary-e2e-') as tmp:
    os.chdir(tmp)  # Do not read a real project's .env or storage directory.
    # Clear inherited application settings, including secrets and remote backends.
    from pydantic_settings import BaseSettings
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    from app.config import Settings, settings
    clean = Settings(_env_file=None, **{k:f.default for k,f in Settings.model_fields.items()})
    for key in Settings.model_fields:
        setattr(settings,key,getattr(clean,key))
    settings.environment='development'
    settings.database_url='sqlite:///'+str(Path(tmp)/'fixture.sqlite')
    settings.storage_local_dir=str(Path(tmp)/'media')
    settings.app_origin='http://127.0.0.1:4173'
    settings.admin_wallet=ADMIN
    settings.evm_chain_id=84532
    settings.rpc_url='fixture://no-network'
    settings.usdc_address=TOKEN
    settings.treasury_address=TREASURY
    settings.payments_enabled=True
    settings.openai_api_key=''
    from app import checkout, studio
    from app.payments import ReceiptValidator, TRANSFER_TOPIC, address_topic
    from fastapi import HTTPException
    class FixtureVerifier:
        def __init__(self,chain):
            if chain!=84532: raise RuntimeError('Fixture chain only')
        def block(self): return 100
        def verify(self,terms,tx_hash):
            if tx_hash!=TX: raise HTTPException(409,'Unknown fixture transaction')
            tx={'hash':TX,'blockHash':BLOCK,'from':terms.owner,'to':terms.token,'input':'0xa9059cbb'+'0'*24+terms.treasury[2:]+format(terms.amount,'064x')}
            log={'address':terms.token,'topics':[TRANSFER_TOPIC,address_topic(terms.owner),address_topic(terms.treasury)],'data':'0x'+format(terms.amount,'064x')}
            receipt={'status':1,'blockNumber':101,'transactionHash':TX,'blockHash':BLOCK,'logs':[log]}
            return ReceiptValidator.verify(terms,TX,tx,receipt,{'number':101,'hash':BLOCK,'timestamp':int(time.time())},112,101)
    original=checkout.CheckoutService
    class FixtureCheckout(original):
        def __init__(self,session): super().__init__(session,verifier_factory=FixtureVerifier)
    checkout.CheckoutService=FixtureCheckout
    class FixtureImage:
        def generate(self,prompt):
            im=Image.new('RGB',(512,512),'#151c2d'); d=ImageDraw.Draw(im)
            d.ellipse((64,64,448,448),fill='#facc15');d.ellipse((275,140,365,230),fill='#151c2d')
            d.polygon([(360,225),(465,265),(360,290)],fill='#ee9d34');d.text((20,480),'TEST IMAGE - NO AI CALL',fill='white')
            out=io.BytesIO();im.save(out,format='PNG');return base64.b64encode(out.getvalue()).decode()
    studio.ImageService=FixtureImage
    from app.main import app
    from app.operations import generation
    from app.db import Session
    from app.models import Policy
    from sqlalchemy import inspect
    # Replace the provider factory only in the isolated test process.
    original_queue=generation.GenerationQueue.__init__
    def fixture_queue(self,s,provider_factory=FixtureImage,clock=time.time):
        original_queue(self,s,provider_factory,clock)
    generation.GenerationQueue.__init__=fixture_queue
    stop=threading.Event()
    def work():
        while not stop.wait(.2):
            try:
                with Session() as s:
                    if inspect(s.get_bind()).has_table('operations_policy') and s.get(Policy,1):generation.GenerationQueue(s).run_one()
            except Exception: pass
    threading.Thread(target=work,daemon=True).start()
    import uvicorn
    uvicorn.run(app,host='127.0.0.1',port=8001,access_log=False)
