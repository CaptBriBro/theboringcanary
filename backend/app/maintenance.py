import time
from sqlalchemy import delete, select, update
from .models import Cell, Order, Message, Challenge, SessionToken, SendEvent, PendingMail, PendingAttempt, PendingDelivery
from .services import Service

class MaintenanceService(Service):
    def cleanup(self, now=None):
        now = int(time.time()) if now is None else now
        self.lock()
        expired = select(Order.id).where(Order.status == 'reserved', Order.expires <= now)
        cells = self.s.execute(delete(Cell).where(Cell.order_id.in_(expired))).rowcount
        orders = self.s.execute(update(Order).where(Order.status == 'reserved', Order.expires <= now).values(status='expired')).rowcount
        result = {'released_cells': cells, 'expired_orders': orders}
        for model, condition, name in [(Challenge, Challenge.expires <= now, 'challenges'), (SessionToken, SessionToken.expires <= now, 'sessions'), (Message, Message.sender_deleted & Message.recipient_deleted, 'messages'), (SendEvent, SendEvent.created < now - 62*86400, 'send_events'), (PendingMail, PendingMail.expires <= now, 'expired_pending_mail'), (PendingAttempt, PendingAttempt.created < now - 2*86400, 'pending_attempts'), (PendingDelivery, PendingDelivery.created < now - 365*86400, 'pending_delivery_records')]:
            result[name] = self.s.execute(delete(model).where(condition)).rowcount
        self.s.commit()
        return result
