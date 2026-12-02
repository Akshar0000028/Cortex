from typing import Literal
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from .database import Member, Organization, OrganizationMember, OrganizationProject, User
from .schemas import Name


def routes(DB, CurrentUser, access, audit):
    # Dependencies are bound in the owning app to keep authorization centralized.
    router = APIRouter()

    @router.post('/v1/organizations')
    def create_organization(body: Name, db: DB, u: CurrentUser):
        org = Organization(name=body.name)
        db.add(org)
        db.flush()
        db.add(OrganizationMember(organization_id=org.id, user_id=u.id, role='owner'))
        db.commit()
        return {'id': org.id, 'name': org.name}

    @router.get('/v1/organizations')
    def organizations(db: DB, u: CurrentUser):
        return [{'id': o.id, 'name': o.name, 'role': m.role} for o, m in db.execute(select(Organization, OrganizationMember).join(OrganizationMember, OrganizationMember.organization_id == Organization.id).where(OrganizationMember.user_id == u.id))]

    class Assignment(BaseModel):
        organization_id: str

    @router.post('/v1/projects/{project_id}/organization')
    def assign_organization(project_id: str, body: Assignment, db: DB, u: CurrentUser):
        if access(db, u, project_id, True).role != 'owner':
            raise HTTPException(403, 'Project owner required')
        m = db.get(OrganizationMember, (body.organization_id, u.id))
        if not m or m.role not in ('owner', 'admin'):
            raise HTTPException(403, 'Organization administrator required')
        existing = db.get(OrganizationProject, project_id)
        if existing:
            raise HTTPException(409, 'Project already belongs to an organization')
        db.add(OrganizationProject(project_id=project_id, organization_id=body.organization_id))
        audit(db, project_id, 'organization.assigned', u.id)
        db.commit()
        return {'ok': True}

    class Membership(BaseModel):
        email: str
        role: Literal['admin', 'developer', 'viewer']

    @router.post('/v1/projects/{project_id}/members')
    def grant_member(project_id: str, body: Membership, db: DB, u: CurrentUser):
        if access(db, u, project_id, True).role != 'owner':
            raise HTTPException(403, 'Owner required')
        target = db.scalar(select(User).where(User.email == body.email.lower()))
        if not target:
            raise HTTPException(404, 'User must register first')
        existing = db.get(Member, (project_id, target.id))
        if existing and existing.role == 'owner':
            raise HTTPException(422, 'Cannot replace the owner role')
        if existing:
            existing.role = body.role
        else:
            db.add(Member(project_id=project_id, user_id=target.id, role=body.role))
        audit(db, project_id, 'membership.updated', u.id)
        db.commit()
        return {'email': target.email, 'role': body.role}

    @router.get('/v1/projects/{project_id}/members')
    def members(project_id: str, db: DB, u: CurrentUser):
        access(db, u, project_id)
        return [{'email': user.email, 'role': member.role} for user, member in db.execute(select(User, Member).join(Member, Member.user_id == User.id).where(Member.project_id == project_id))]

    return router
