"""Business workspaces: coordination metadata only, no access to private mail."""
from alembic import op
import sqlalchemy as sa
revision='0007_business'
down_revision='0006_message_reads'
branch_labels=None
depends_on=None

def upgrade():
    op.create_table('business_workspaces',sa.Column('id',sa.String(32),primary_key=True),sa.Column('owner',sa.String(42),nullable=False,unique=True),sa.Column('name',sa.String(80),nullable=False),sa.Column('created',sa.Integer(),nullable=False))
    op.create_table('business_members',sa.Column('workspace_id',sa.String(32),sa.ForeignKey('business_workspaces.id'),primary_key=True),sa.Column('wallet',sa.String(42),primary_key=True),sa.Column('role',sa.String(12),nullable=False),sa.Column('status',sa.String(12),nullable=False),sa.Column('updated',sa.Integer(),nullable=False))
    op.create_index('ix_business_members_wallet','business_members',['wallet'])
    op.create_table('business_tickets',sa.Column('id',sa.String(32),primary_key=True),sa.Column('workspace_id',sa.String(32),sa.ForeignKey('business_workspaces.id'),nullable=False),sa.Column('peer',sa.String(42),nullable=False),sa.Column('assignee',sa.String(42)),sa.Column('status',sa.String(12),nullable=False),sa.Column('created',sa.Integer(),nullable=False),sa.Column('updated',sa.Integer(),nullable=False),sa.UniqueConstraint('workspace_id','peer',name='uq_business_ticket_peer'))
    op.create_index('ix_business_tickets_workspace_id','business_tickets',['workspace_id'])

def downgrade():
    raise RuntimeError('Downgrade disabled; restore coordinated backup')
