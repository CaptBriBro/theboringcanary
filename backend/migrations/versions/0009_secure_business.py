"""Experimental organization mail; isolated from personal mail."""
from alembic import op
import sqlalchemy as sa
revision='0009_secure_business'
down_revision='0008_saas'
branch_labels=None
depends_on=None

def upgrade():
    op.create_table('business_mail_epochs',sa.Column('workspace_id',sa.String(32),sa.ForeignKey('business_workspaces.id'),primary_key=True),sa.Column('version',sa.Integer(),primary_key=True),sa.Column('roster',sa.Text(),nullable=False),sa.Column('signature',sa.String(132),nullable=False),sa.Column('active',sa.Boolean(),nullable=False))
    op.create_table('business_mail_messages',sa.Column('id',sa.String(32),primary_key=True),sa.Column('workspace_id',sa.String(32),sa.ForeignKey('business_workspaces.id'),nullable=False),sa.Column('version',sa.Integer(),nullable=False),sa.Column('peer',sa.String(42),nullable=False),sa.Column('sender',sa.String(42),nullable=False),sa.Column('envelope',sa.Text(),nullable=False),sa.Column('size',sa.Integer(),nullable=False),sa.Column('created',sa.Integer(),nullable=False))
    op.create_index('ix_business_mail_messages_workspace_id','business_mail_messages',['workspace_id'])
    op.create_index('ix_business_mail_messages_peer','business_mail_messages',['peer'])
    op.create_table('business_mail_access',sa.Column('message_id',sa.String(32),sa.ForeignKey('business_mail_messages.id',ondelete='CASCADE'),primary_key=True),sa.Column('wallet',sa.String(42),primary_key=True))
    op.create_index('ix_business_mail_access_wallet','business_mail_access',['wallet'])

def downgrade():
    raise RuntimeError('Downgrade disabled; restore coordinated backup')
