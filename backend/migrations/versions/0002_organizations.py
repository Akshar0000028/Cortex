"""Organization grouping; project membership remains the authorization boundary."""
from alembic import op
from app.database import Organization, OrganizationMember, OrganizationProject

revision = '0002'
down_revision = '0001'
branch_labels = None
depends_on = None


def upgrade():
    for model in (Organization, OrganizationMember, OrganizationProject):
        model.__table__.create(op.get_bind(), checkfirst=True)


def downgrade():
    for model in (OrganizationProject, OrganizationMember, Organization):
        model.__table__.drop(op.get_bind())
