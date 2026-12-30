from sqlalchemy import String, Integer, BigInteger, Text, Boolean, UniqueConstraint, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column
from .db import Base
class Challenge(Base):
    __tablename__='challenges'
    nonce: Mapped[str]=mapped_column(String(64),primary_key=True)
    wallet: Mapped[str]=mapped_column(String(42))
    message: Mapped[str]=mapped_column(Text)
    expires: Mapped[int]
class SessionToken(Base):
    __tablename__='sessions'
    digest: Mapped[str]=mapped_column(String(64),primary_key=True)
    wallet: Mapped[str]=mapped_column(String(42),index=True)
    expires: Mapped[int]
class User(Base):
    __tablename__='users'
    wallet: Mapped[str]=mapped_column(String(42),primary_key=True)
    daily: Mapped[int|None]
    monthly: Mapped[int|None]
    storage: Mapped[int|None]
    credits: Mapped[int]=mapped_column(default=0)
class Policy(Base):
    __tablename__='policy'
    id: Mapped[int]=mapped_column(primary_key=True)
    daily: Mapped[int]=mapped_column(default=20)
    monthly: Mapped[int]=mapped_column(default=300)
    storage: Mapped[int]=mapped_column(default=10485760)
    base_units: Mapped[int]=mapped_column(default=10000) # USDC atomic units per pixel
    top_multiplier: Mapped[int]=mapped_column(default=50)
    minimum_units: Mapped[int]=mapped_column(default=4990000)
class Contact(Base):
    __tablename__='contacts'
    __table_args__=(UniqueConstraint('owner','wallet'),)
    id: Mapped[int]=mapped_column(primary_key=True)
    owner: Mapped[str]=mapped_column(String(42),index=True)
    wallet: Mapped[str]=mapped_column(String(42))
    alias: Mapped[str]=mapped_column(String(100))
class KeyRecord(Base):
    __tablename__='keys'
    wallet: Mapped[str]=mapped_column(String(42),primary_key=True)
    public_key: Mapped[str]=mapped_column(String(200))
    signature: Mapped[str]=mapped_column(String(200))
class Message(Base):
    __tablename__='messages'
    id: Mapped[int]=mapped_column(primary_key=True)
    sender: Mapped[str]=mapped_column(String(42),index=True)
    recipient: Mapped[str]=mapped_column(String(42),index=True)
    envelope: Mapped[str]=mapped_column(Text)
    size: Mapped[int]
    created: Mapped[int]=mapped_column(index=True)
    sender_deleted: Mapped[bool]=mapped_column(default=False)
    recipient_deleted: Mapped[bool]=mapped_column(default=False)
class MessageRead(Base):
    __tablename__='message_reads'
    message_id: Mapped[int]=mapped_column(ForeignKey('messages.id',ondelete='CASCADE'),primary_key=True)
    read_at: Mapped[int]
class SendEvent(Base):
    __tablename__='send_events'
    id: Mapped[int]=mapped_column(primary_key=True)
    wallet: Mapped[str]=mapped_column(String(42),index=True)
    created: Mapped[int]=mapped_column(index=True)
class Order(Base):
    __tablename__='orders'
    id: Mapped[str]=mapped_column(String(64),primary_key=True)
    owner: Mapped[str]=mapped_column(String(42),index=True)
    x: Mapped[int]; y: Mapped[int]; w: Mapped[int]; h: Mapped[int]
    amount: Mapped[int]=mapped_column(BigInteger); expires: Mapped[int]
    status: Mapped[str]=mapped_column(String(20),default='reserved')
    tx_hash: Mapped[str|None]=mapped_column(String(66),unique=True)
    start_block: Mapped[int]=mapped_column(default=0)
class Cell(Base):
    __tablename__='cells'
    x: Mapped[int]=mapped_column(primary_key=True)
    y: Mapped[int]=mapped_column(primary_key=True)
    order_id: Mapped[str]=mapped_column(String(64),index=True)
class Artwork(Base):
    __tablename__='artworks'
    id: Mapped[str]=mapped_column(String(64),primary_key=True)
    order_id: Mapped[str]=mapped_column(String(64),index=True)
    owner: Mapped[str]=mapped_column(String(42))
    title: Mapped[str]=mapped_column(String(100))
    caption: Mapped[str]=mapped_column(String(280))
    image: Mapped[str]=mapped_column(Text)
    approved: Mapped[bool]=mapped_column(default=False)

class StudioPlacement(Base):
    __tablename__='studio_placements'
    artwork_id: Mapped[str]=mapped_column(String(64),primary_key=True)
    order_id: Mapped[str]=mapped_column(String(64),index=True)
    x: Mapped[int]; y: Mapped[int]; w: Mapped[int]; h: Mapped[int]
    status: Mapped[str]=mapped_column(String(20),default='draft')
    created: Mapped[int]

class GenerationJob(Base):
    __tablename__='generation_jobs'
    id: Mapped[str]=mapped_column(String(64),primary_key=True)
    owner: Mapped[str]=mapped_column(String(42),index=True)
    created: Mapped[int]=mapped_column(index=True)
    status: Mapped[str]=mapped_column(String(20))
    artwork_id: Mapped[str|None]=mapped_column(String(64))

class PaymentIntent(Base):
    """Immutable checkout terms. Existing orders without an intent are legacy."""
    __tablename__ = 'payment_intents'
    __table_args__ = (UniqueConstraint('owner','chain_id','token','treasury','amount', name='uq_payment_reference'),)
    order_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    owner: Mapped[str] = mapped_column(String(42))
    chain_id: Mapped[int]
    token: Mapped[str] = mapped_column(String(42))
    treasury: Mapped[str] = mapped_column(String(42))
    amount: Mapped[int] = mapped_column(BigInteger)
    quoted_amount: Mapped[int] = mapped_column(BigInteger)
    start_block: Mapped[int] = mapped_column(BigInteger)
    expires: Mapped[int]
    confirmations: Mapped[int]
    require_finalized: Mapped[bool]

class PaymentEvidence(Base):
    __tablename__ = 'payment_evidence'
    order_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    tx_hash: Mapped[str] = mapped_column(String(66), unique=True)
    block_number: Mapped[int] = mapped_column(BigInteger)
    block_hash: Mapped[str] = mapped_column(String(66))
    block_time: Mapped[int]
    recorded: Mapped[int]
    outcome: Mapped[str] = mapped_column(String(30), index=True)

class PendingMailPolicy(Base):
    __tablename__ = 'pending_mail_policy'
    id: Mapped[int] = mapped_column(primary_key=True)
    enabled: Mapped[bool] = mapped_column(default=True)
    retention_days: Mapped[int] = mapped_column(default=180)
    max_outgoing: Mapped[int] = mapped_column(default=100)
    max_incoming: Mapped[int] = mapped_column(default=50)
    per_pair_daily: Mapped[int] = mapped_column(default=3)

class PendingMail(Base):
    """Sender-encrypted copy (v2), or experimental v3 envelope; pending notices omit ciphertext."""
    __tablename__ = 'pending_mail'
    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    sender: Mapped[str] = mapped_column(String(42), index=True)
    recipient: Mapped[str] = mapped_column(String(42), index=True)
    sender_box: Mapped[str] = mapped_column(Text)
    size: Mapped[int]  # reserves the final two-copy envelope, not merely the pending box
    created: Mapped[int] = mapped_column(index=True)
    expires: Mapped[int] = mapped_column(index=True)

class PendingAttempt(Base):
    __tablename__ = 'pending_attempts'
    id: Mapped[int] = mapped_column(primary_key=True)
    sender: Mapped[str] = mapped_column(String(42), index=True)
    recipient: Mapped[str] = mapped_column(String(42), index=True)
    created: Mapped[int] = mapped_column(index=True)

class PendingDelivery(Base):
    """Durable idempotency record, no ciphertext or plaintext."""
    __tablename__ = 'pending_deliveries'
    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    sender: Mapped[str] = mapped_column(String(42), index=True)
    message_id: Mapped[int]  # historical ID; the message may subsequently be deleted
    created: Mapped[int] = mapped_column(index=True)

class MailBlock(Base):
    __tablename__ = 'mail_blocks'
    owner: Mapped[str] = mapped_column(String(42), primary_key=True)
    blocked: Mapped[str] = mapped_column(String(42), primary_key=True)

class ArtworkAsset(Base):
    """Immutable external objects; legacy Artwork.image is cleared only after storage succeeds."""
    __tablename__ = 'artwork_assets'
    artwork_id: Mapped[str] = mapped_column(String(64), ForeignKey('artworks.id', ondelete='CASCADE'), primary_key=True)
    owner: Mapped[str] = mapped_column(String(42), index=True)
    object_id: Mapped[str] = mapped_column(String(32), unique=True)
    full_bytes: Mapped[int]
    thumb_bytes: Mapped[int]
    width: Mapped[int]
    height: Mapped[int]
    created: Mapped[int]

class ImageStoragePolicy(Base):
    __tablename__ = 'image_storage_policy'
    id: Mapped[int] = mapped_column(primary_key=True)
    wallet_bytes: Mapped[int] = mapped_column(BigInteger, default=100*1024*1024)
    total_bytes: Mapped[int] = mapped_column(BigInteger, default=10*1024**3)

class ImageStorageOverride(Base):
    __tablename__ = 'image_storage_overrides'
    wallet: Mapped[str] = mapped_column(String(42), primary_key=True)
    limit_bytes: Mapped[int] = mapped_column(BigInteger)

class GrowthReferral(Base):
    """Explicit, once-per-wallet attribution; not a financial reward."""
    __tablename__ = 'growth_referrals'
    wallet: Mapped[str] = mapped_column(String(42), primary_key=True)
    referrer: Mapped[str] = mapped_column(String(42), index=True)
    artwork_id: Mapped[str] = mapped_column(String(64))
    created: Mapped[int]

class GrowthDaily(Base):
    __tablename__ = 'growth_daily'
    day: Mapped[str] = mapped_column(String(10), primary_key=True)
    event: Mapped[str] = mapped_column(String(24), primary_key=True)
    count: Mapped[int] = mapped_column(BigInteger, default=0)

class WallSnapshot(Base):
    __tablename__ = 'wall_snapshots'
    day: Mapped[str] = mapped_column(String(10), primary_key=True)
    sold_pixels: Mapped[int]
    artworks: Mapped[int]
    layout: Mapped[str] = mapped_column(Text)

class OperationsPolicy(Base):
    __tablename__='operations_policy'
    id: Mapped[int]=mapped_column(primary_key=True)
    revision: Mapped[int]=mapped_column(default=0)
    maintenance: Mapped[bool]=mapped_column(default=False)
    registrations: Mapped[bool]=mapped_column(default=True)
    generation: Mapped[bool]=mapped_column(default=True)
    checkout: Mapped[bool]=mapped_column(default=True)
    messaging: Mapped[bool]=mapped_column(default=True)
    ai_budget_units: Mapped[int]=mapped_column(BigInteger,default=10_000_000) # internal USD micros, estimate
    ai_estimate_units: Mapped[int]=mapped_column(BigInteger,default=100_000)

class OperationsEvent(Base):
    __tablename__='operations_events'
    id: Mapped[int]=mapped_column(primary_key=True)
    actor: Mapped[str]=mapped_column(String(42))
    action: Mapped[str]=mapped_column(String(40))
    details: Mapped[str]=mapped_column(Text)
    created: Mapped[int]=mapped_column(index=True)

class GenerationRequest(Base):
    __tablename__='generation_requests'
    __table_args__=(UniqueConstraint('owner','request_key',name='uq_generation_request_key'),)
    id: Mapped[str]=mapped_column(String(64),ForeignKey('generation_jobs.id'),primary_key=True)
    owner: Mapped[str]=mapped_column(String(42),index=True)
    order_id: Mapped[str]=mapped_column(String(64),index=True)
    request_key: Mapped[str]=mapped_column(String(64))
    fingerprint: Mapped[str]=mapped_column(String(64))
    prompt: Mapped[str]=mapped_column(Text)
    title: Mapped[str]=mapped_column(String(100))
    caption: Mapped[str]=mapped_column(String(280))
    x: Mapped[int]; y: Mapped[int]; w: Mapped[int]; h: Mapped[int]
    estimate_units: Mapped[int]=mapped_column(BigInteger)
    model: Mapped[str]=mapped_column(String(100))
    created: Mapped[int]=mapped_column(index=True)
    started: Mapped[int|None]
    finished: Mapped[int|None]
    refunded: Mapped[bool]=mapped_column(default=False)
    error_code: Mapped[str|None]=mapped_column(String(40))

class PaymentWatch(Base):
    __tablename__='payment_watches'
    order_id: Mapped[str]=mapped_column(String(64),primary_key=True)
    owner: Mapped[str]=mapped_column(String(42))
    tx_hash: Mapped[str]=mapped_column(String(66))
    status: Mapped[str]=mapped_column(String(24),index=True)
    attempts: Mapped[int]=mapped_column(default=0)
    next_attempt: Mapped[int]=mapped_column(index=True)
    created: Mapped[int]
    updated: Mapped[int]

class WorkerPulse(Base):
    __tablename__='worker_pulses'
    name: Mapped[str]=mapped_column(String(40),primary_key=True)
    updated: Mapped[int]
    status: Mapped[str]=mapped_column(String(20))

class ArtworkReport(Base):
    __tablename__='artwork_reports'
    __table_args__=(UniqueConstraint('artwork_id','reporter',name='uq_artwork_report_wallet'),)
    id: Mapped[str]=mapped_column(String(64),primary_key=True)
    artwork_id: Mapped[str]=mapped_column(String(64),index=True)
    reporter: Mapped[str]=mapped_column(String(42),index=True)
    category: Mapped[str]=mapped_column(String(24))
    details: Mapped[str]=mapped_column(Text)
    created: Mapped[int]=mapped_column(index=True)
    status: Mapped[str]=mapped_column(String(20),index=True)
    resolved: Mapped[int|None]
    resolution: Mapped[str|None]=mapped_column(Text)

class ReconciliationNote(Base):
    __tablename__='reconciliation_notes'
    id: Mapped[str]=mapped_column(String(64),primary_key=True)
    order_id: Mapped[str]=mapped_column(String(64),index=True)
    actor: Mapped[str]=mapped_column(String(42))
    note: Mapped[str]=mapped_column(Text)
    created: Mapped[int]

class CreditPurchase(Base):
    __tablename__='credit_purchases'
    __table_args__=(UniqueConstraint('owner','request_key',name='uq_credit_request'),)
    id: Mapped[str]=mapped_column(String(64),primary_key=True)
    owner: Mapped[str]=mapped_column(String(42),index=True)
    request_key: Mapped[str]=mapped_column(String(64))
    package: Mapped[str]=mapped_column(String(24))
    credits: Mapped[int]
    created: Mapped[int]=mapped_column(index=True)
    status: Mapped[str]=mapped_column(String(20))

class VerifiedRefund(Base):
    __tablename__='verified_refunds'
    payment_id: Mapped[str]=mapped_column(String(64),primary_key=True)
    tx_hash: Mapped[str]=mapped_column(String(66),unique=True)
    block_number: Mapped[int]=mapped_column(BigInteger)
    block_hash: Mapped[str]=mapped_column(String(66))
    block_time: Mapped[int]=mapped_column(index=True)
    recorded: Mapped[int]
    actor: Mapped[str]=mapped_column(String(42))

class PartnerIntegration(Base):
    __tablename__='partner_integrations'
    id: Mapped[str]=mapped_column(String(32),primary_key=True)
    owner: Mapped[str]=mapped_column(String(42),index=True)
    domain: Mapped[str]=mapped_column(String(253))
    label: Mapped[str]=mapped_column(String(60))
    challenge: Mapped[str]=mapped_column(String(64))
    status: Mapped[str]=mapped_column(String(16),index=True)
    created: Mapped[int]
    updated: Mapped[int]
    reviewer: Mapped[str|None]=mapped_column(String(42))
    reason: Mapped[str|None]=mapped_column(String(500))

class BusinessWorkspace(Base):
    __tablename__='business_workspaces'
    id: Mapped[str]=mapped_column(String(32),primary_key=True)
    owner: Mapped[str]=mapped_column(String(42),unique=True)
    name: Mapped[str]=mapped_column(String(80))
    created: Mapped[int]

class BusinessMember(Base):
    __tablename__='business_members'
    workspace_id: Mapped[str]=mapped_column(String(32),ForeignKey('business_workspaces.id'),primary_key=True)
    wallet: Mapped[str]=mapped_column(String(42),primary_key=True,index=True)
    role: Mapped[str]=mapped_column(String(12))
    status: Mapped[str]=mapped_column(String(12))
    updated: Mapped[int]

class BusinessTicket(Base):
    __tablename__='business_tickets'
    __table_args__=(UniqueConstraint('workspace_id','peer',name='uq_business_ticket_peer'),)
    id: Mapped[str]=mapped_column(String(32),primary_key=True)
    workspace_id: Mapped[str]=mapped_column(String(32),ForeignKey('business_workspaces.id'),index=True)
    peer: Mapped[str]=mapped_column(String(42))
    assignee: Mapped[str|None]=mapped_column(String(42))
    status: Mapped[str]=mapped_column(String(12))
    created: Mapped[int]
    updated: Mapped[int]

class SaaSPlan(Base):
    __tablename__='saas_plans'
    id: Mapped[str]=mapped_column(String(24),primary_key=True)
    monthly: Mapped[int]=mapped_column(BigInteger)
    annual: Mapped[int]=mapped_column(BigInteger)
    sites: Mapped[int]
    seats: Mapped[int]
    enabled: Mapped[bool]

class SaaSPurchase(Base):
    __tablename__='saas_purchases'
    __table_args__=(UniqueConstraint('owner','request_key',name='uq_saas_request'),)
    id: Mapped[str]=mapped_column(String(64),primary_key=True)
    owner: Mapped[str]=mapped_column(String(42),index=True)
    request_key: Mapped[str]=mapped_column(String(64))
    plan: Mapped[str]=mapped_column(String(24))
    days: Mapped[int]
    sites: Mapped[int]
    seats: Mapped[int]
    created: Mapped[int]
    status: Mapped[str]=mapped_column(String(20))
    starts: Mapped[int|None]=mapped_column(BigInteger)
    ends: Mapped[int|None]=mapped_column(BigInteger)

class BusinessMailEpoch(Base):
    __tablename__='business_mail_epochs'
    workspace_id: Mapped[str]=mapped_column(ForeignKey('business_workspaces.id'),primary_key=True)
    version: Mapped[int]=mapped_column(primary_key=True)
    roster: Mapped[str]=mapped_column(Text)
    signature: Mapped[str]=mapped_column(String(132))
    active: Mapped[bool]

class BusinessMailMessage(Base):
    __tablename__='business_mail_messages'
    id: Mapped[str]=mapped_column(String(32),primary_key=True)
    workspace_id: Mapped[str]=mapped_column(ForeignKey('business_workspaces.id'),index=True)
    version: Mapped[int]
    peer: Mapped[str]=mapped_column(String(42),index=True)
    sender: Mapped[str]=mapped_column(String(42))
    envelope: Mapped[str]=mapped_column(Text)
    size: Mapped[int]
    created: Mapped[int]

class BusinessMailAccess(Base):
    __tablename__='business_mail_access'
    message_id: Mapped[str]=mapped_column(ForeignKey('business_mail_messages.id',ondelete='CASCADE'),primary_key=True)
    wallet: Mapped[str]=mapped_column(String(42),primary_key=True,index=True)
