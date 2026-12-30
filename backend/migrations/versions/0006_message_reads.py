"""Private recipient read state; existing messages start unread."""
from alembic import op
import sqlalchemy as sa
revision='0006_message_reads'
down_revision='0005_connect'
branch_labels=None
depends_on=None

def upgrade():
    op.create_table('message_reads',sa.Column('message_id',sa.Integer(),sa.ForeignKey('messages.id',ondelete='CASCADE'),primary_key=True),sa.Column('read_at',sa.Integer(),nullable=False))

def downgrade():
    raise RuntimeError('Downgrade disabled; restore coordinated backup')
