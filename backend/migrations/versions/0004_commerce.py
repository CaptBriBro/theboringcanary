"""Standalone AI credit purchases and evidence of full review-payment refunds."""
from alembic import op
import sqlalchemy as sa
revision='0004_commerce'
down_revision='0003_moderation'
branch_labels=None
depends_on=None

def upgrade():
    op.create_table('credit_purchases',sa.Column('id',sa.String(64),primary_key=True),sa.Column('owner',sa.String(42),nullable=False),sa.Column('request_key',sa.String(64),nullable=False),sa.Column('package',sa.String(24),nullable=False),sa.Column('credits',sa.Integer(),nullable=False),sa.Column('created',sa.Integer(),nullable=False),sa.Column('status',sa.String(20),nullable=False),sa.UniqueConstraint('owner','request_key',name='uq_credit_request'))
    for key in ('owner','created'):op.create_index('ix_credit_purchases_'+key,'credit_purchases',[key])
    op.create_table('verified_refunds',sa.Column('payment_id',sa.String(64),primary_key=True),sa.Column('tx_hash',sa.String(66),nullable=False,unique=True),sa.Column('block_number',sa.BigInteger(),nullable=False),sa.Column('block_hash',sa.String(66),nullable=False),sa.Column('block_time',sa.Integer(),nullable=False),sa.Column('recorded',sa.Integer(),nullable=False),sa.Column('actor',sa.String(42),nullable=False))
    op.create_index('ix_verified_refunds_block_time','verified_refunds',['block_time'])

def downgrade():raise RuntimeError('Downgrade disabled; restore coordinated backup')
