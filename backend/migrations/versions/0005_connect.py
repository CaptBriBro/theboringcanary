"""Optional partner registration and manual review."""
from alembic import op
import sqlalchemy as sa
revision='0005_connect'
down_revision='0004_commerce'
branch_labels=None
depends_on=None

def upgrade():
    op.create_table('partner_integrations',sa.Column('id',sa.String(32),primary_key=True),sa.Column('owner',sa.String(42),nullable=False),sa.Column('domain',sa.String(253),nullable=False),sa.Column('label',sa.String(60),nullable=False),sa.Column('challenge',sa.String(64),nullable=False),sa.Column('status',sa.String(16),nullable=False),sa.Column('created',sa.Integer(),nullable=False),sa.Column('updated',sa.Integer(),nullable=False),sa.Column('reviewer',sa.String(42)),sa.Column('reason',sa.String(500)))
    for key in ('owner','status'):op.create_index('ix_partner_integrations_'+key,'partner_integrations',[key])
def downgrade():raise RuntimeError('Downgrade disabled; restore coordinated backup')
