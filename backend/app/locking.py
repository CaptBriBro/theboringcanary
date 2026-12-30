from sqlalchemy import select, text
from .models import Policy

def lock_writes(session):
    if session.get_bind().dialect.name == 'sqlite':
        # Also works when authentication has already opened a read transaction.
        session.execute(text('UPDATE policy SET id=id WHERE id=1'))
    else:
        session.execute(select(Policy.id).where(Policy.id==1).with_for_update()).scalar_one()
