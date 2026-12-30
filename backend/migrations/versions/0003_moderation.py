"""Moderation reports and reconciliation journal; additive migration."""
from alembic import op
import sqlalchemy as sa
revision='0003_moderation'
down_revision='0002_operations'
branch_labels=None
depends_on=None

def upgrade():
    op.create_table('artwork_reports',sa.Column('id',sa.String(64),primary_key=True),sa.Column('artwork_id',sa.String(64),nullable=False),sa.Column('reporter',sa.String(42),nullable=False),sa.Column('category',sa.String(24),nullable=False),sa.Column('details',sa.Text(),nullable=False),sa.Column('created',sa.Integer(),nullable=False),sa.Column('status',sa.String(20),nullable=False),sa.Column('resolved',sa.Integer()),sa.Column('resolution',sa.Text()),sa.UniqueConstraint('artwork_id','reporter',name='uq_artwork_report_wallet'))
    for key in ('artwork_id','reporter','created','status'): op.create_index('ix_artwork_reports_'+key,'artwork_reports',[key])
    op.create_table('reconciliation_notes',sa.Column('id',sa.String(64),primary_key=True),sa.Column('order_id',sa.String(64),nullable=False),sa.Column('actor',sa.String(42),nullable=False),sa.Column('note',sa.Text(),nullable=False),sa.Column('created',sa.Integer(),nullable=False))
    op.create_index('ix_reconciliation_notes_order_id','reconciliation_notes',['order_id'])

def downgrade(): raise RuntimeError('Downgrade disabled; restore coordinated backup')
