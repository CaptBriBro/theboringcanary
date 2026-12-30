"""Single-operator schema bootstrap and validation. Run before starting workers."""
from pathlib import Path
from alembic import command
from alembic.config import Config
from alembic.migration import MigrationContext
from alembic.autogenerate import compare_metadata
from alembic.script import ScriptDirectory
from sqlalchemy import inspect, MetaData
from .db import engine, Base, Session
from .models import Policy, ImageStoragePolicy, PendingMailPolicy, OperationsPolicy

BASELINE = '0001_baseline'
def migration_config():
    return Config(str(Path(__file__).resolve().parents[1] / 'alembic.ini'))

def schema_current(connection):
    return set(MigrationContext.configure(connection).get_current_heads()) == set(ScriptDirectory.from_config(migration_config()).get_heads())

def migrate(bind=engine):
    with bind.begin() as conn:
        cfg=migration_config(); cfg.attributes['connection']=conn
        tables=set(inspect(conn).get_table_names())
        heads=MigrationContext.configure(conn).get_current_heads()
        if not heads and tables-{'alembic_version'}:
            # Never stamp an unknown or partially migrated schema silently.
            differences=compare_metadata(MigrationContext.configure(conn,opts={'compare_type':True}),Base.metadata)
            if not differences:
                command.stamp(cfg,'head')
            else:
                # Adopt only an exact historical schema, never an unknown partial one.
                operations={'operations_policy','operations_events','generation_requests','payment_watches','worker_pulses'}
                moderation={'artwork_reports','reconciliation_notes'}
                secure={'business_mail_epochs','business_mail_messages','business_mail_access'}
                saas={'saas_plans','saas_purchases'}|secure
                business={'business_workspaces','business_members','business_tickets'}|saas
                reads={'message_reads'}|business
                connect={'partner_integrations'}|reads
                commerce={'credit_purchases','verified_refunds'}|connect
                for revision,excluded in [('0008_saas',secure),('0007_business',saas),('0006_message_reads',business),('0005_connect',reads),('0004_commerce',connect),('0003_moderation',commerce),('0002_operations',moderation|commerce),(BASELINE,operations|moderation|commerce)]:
                    baseline=MetaData()
                    for table in Base.metadata.sorted_tables:
                        if table.name not in excluded: table.to_metadata(baseline)
                    if not compare_metadata(MigrationContext.configure(conn,opts={'compare_type':True}),baseline):
                        command.stamp(cfg,revision); break
                else: raise RuntimeError('Existing schema differs from known revisions; backup and review migration manually')
        command.upgrade(cfg,'head')
        if not schema_current(conn): raise RuntimeError('Schema revision mismatch')

def seed(factory=Session):
    with factory() as s:
        for model in (Policy,ImageStoragePolicy,PendingMailPolicy,OperationsPolicy):
            if not s.get(model,1): s.add(model(id=1))
        s.commit()

if __name__=='__main__':
    migrate(); seed(); print('Schema ready')
