"""Durable work leases and shared fixed-window request limits."""
from alembic import op
import sqlalchemy as sa

revision = '0003'
down_revision = '0002'
branch_labels = None
depends_on = None


def upgrade():
    bind = op.get_bind()
    if not sa.inspect(bind).has_table('jobs'):
        op.create_table('jobs',
            sa.Column('id', sa.String(), primary_key=True),
            sa.Column('project_id', sa.String(), sa.ForeignKey('projects.id'), nullable=False),
            sa.Column('kind', sa.String(), nullable=False),
            sa.Column('status', sa.String(), nullable=False),
            sa.Column('payload', sa.JSON(), nullable=False),
            sa.Column('attempts', sa.Integer(), nullable=False),
            sa.Column('available_at', sa.DateTime(timezone=True), nullable=False),
            sa.Column('locked_until', sa.DateTime(timezone=True)),
            sa.Column('lease', sa.String()),
            sa.Column('last_error', sa.String()),
            sa.Column('created', sa.DateTime(timezone=True), nullable=False))
        for column in ('project_id', 'status', 'available_at'):
            op.create_index('ix_jobs_' + column, 'jobs', [column])
    if not sa.inspect(bind).has_table('rate_buckets'):
        op.create_table('rate_buckets',
            sa.Column('id', sa.String(), primary_key=True),
            sa.Column('count', sa.Integer(), nullable=False),
            sa.Column('expires', sa.DateTime(timezone=True), nullable=False))
        op.create_index('ix_rate_buckets_expires', 'rate_buckets', ['expires'])
    if not sa.inspect(bind).has_table('worker_state'):
        op.create_table('worker_state', sa.Column('id', sa.String(), primary_key=True), sa.Column('updated', sa.DateTime(timezone=True), nullable=False))


def downgrade():
    op.drop_table('worker_state')
    op.drop_table('rate_buckets')
    op.drop_table('jobs')
