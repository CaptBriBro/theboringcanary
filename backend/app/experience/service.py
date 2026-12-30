from time import time
from sqlalchemy import select, func
from sqlalchemy.orm import Session
from ..models import Message, PendingMail, KeyRecord, Order, CreditPurchase, PaymentWatch, GenerationJob, Artwork, StudioPlacement, User, VerifiedRefund

class ActivityService:
    """Current-state counters only. No content, counterpart addresses or read tracking."""
    def __init__(self, session: Session, clock=time):
        self.s = session
        self.clock = clock

    def count(self, model, *conditions):
        return int(self.s.scalar(select(func.count()).select_from(model).where(*conditions)) or 0)

    def summary(self, wallet: str):
        now = int(self.clock())
        # A ready deferred message needs a sender action. Offline envelopes are
        # recipient-claimed instead; never load the encrypted message body.
        ready = int(self.s.scalar(select(func.count()).select_from(PendingMail)
            .join(KeyRecord, KeyRecord.wallet == PendingMail.recipient)
            .where(PendingMail.sender == wallet, PendingMail.expires > now,
                   ~PendingMail.sender_box.startswith('{'))) or 0)
        return {
            'as_of': now,
            'inbox': self.count(Message, Message.recipient == wallet, Message.recipient_deleted == False),
            'pending_incoming': self.count(PendingMail, PendingMail.recipient == wallet, PendingMail.expires > now),
            'ready_outgoing': ready,
            'active_reservations': self.count(Order, Order.owner == wallet, Order.status == 'reserved', Order.expires > now),
            'paid_orders': self.count(Order, Order.owner == wallet, Order.status == 'paid'),
            'payment_review': self.count(Order, Order.owner == wallet, Order.status == 'payment_review', ~select(VerifiedRefund.payment_id).where(VerifiedRefund.payment_id == Order.id).exists()) + self.count(CreditPurchase, CreditPurchase.owner == wallet, CreditPurchase.status == 'payment_review', ~select(VerifiedRefund.payment_id).where(VerifiedRefund.payment_id == CreditPurchase.id).exists()),
            'payment_pending': self.count(PaymentWatch, PaymentWatch.owner == wallet, PaymentWatch.status == 'pending'),
            'ai_active': self.count(GenerationJob, GenerationJob.owner == wallet, GenerationJob.status.in_(('queued','running'))),
            'ai_uncertain': self.count(GenerationJob, GenerationJob.owner == wallet, GenerationJob.status == 'uncertain'),
            'artwork_review': int(self.s.scalar(select(func.count()).select_from(StudioPlacement).join(Artwork, Artwork.id == StudioPlacement.artwork_id).where(Artwork.owner == wallet, StudioPlacement.status == 'review')) or 0),
            'credits': int(self.s.scalar(select(User.credits).where(User.wallet == wallet)) or 0),
        }
