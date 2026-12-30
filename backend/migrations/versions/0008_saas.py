"""Prepaid subscription catalog and immutable purchase snapshots."""
from alembic import op
import sqlalchemy as sa
revision='0008_saas'
down_revision='0007_business'
branch_labels=None
depends_on=None

def upgrade():
    op.create_table('saas_plans',sa.Column('id',sa.String(24),primary_key=True),sa.Column('monthly',sa.BigInteger(),nullable=False),sa.Column('annual',sa.BigInteger(),nullable=False),sa.Column('sites',sa.Integer(),nullable=False),sa.Column('seats',sa.Integer(),nullable=False),sa.Column('enabled',sa.Boolean(),nullable=False))
    op.create_table('saas_purchases',sa.Column('id',sa.String(64),primary_key=True),sa.Column('owner',sa.String(42),nullable=False),sa.Column('request_key',sa.String(64),nullable=False),sa.Column('plan',sa.String(24),nullable=False),sa.Column('days',sa.Integer(),nullable=False),sa.Column('sites',sa.Integer(),nullable=False),sa.Column('seats',sa.Integer(),nullable=False),sa.Column('created',sa.Integer(),nullable=False),sa.Column('status',sa.String(20),nullable=False),sa.Column('starts',sa.BigInteger()),sa.Column('ends',sa.BigInteger()),sa.UniqueConstraint('owner','request_key',name='uq_saas_request'))
    op.create_index('ix_saas_purchases_owner','saas_purchases',['owner'])

def downgrade():
    raise RuntimeError('Downgrade disabled; restore coordinated backup')
