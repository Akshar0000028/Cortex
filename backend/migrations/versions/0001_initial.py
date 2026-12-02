"""Initial Cortex schema.

Revision ID: 0001
"""
from alembic import op
from app.database import Base

revision = '0001'
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    original = {'users', 'auth_sessions', 'projects', 'memberships', 'api_keys', 'traces', 'spans', 'records'}
    Base.metadata.create_all(op.get_bind(), tables=[table for table in Base.metadata.sorted_tables if table.name in original])


def downgrade():
    original = {'users', 'auth_sessions', 'projects', 'memberships', 'api_keys', 'traces', 'spans', 'records'}
    Base.metadata.drop_all(op.get_bind(), tables=[table for table in Base.metadata.sorted_tables if table.name in original])
