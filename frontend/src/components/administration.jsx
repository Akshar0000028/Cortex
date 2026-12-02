import { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { api } from '../lib/api';
import { Button } from './ui';
export function Administration({ pid, action }) {
    const [email, setEmail] = useState('');
    const [role, setRole] = useState('viewer');
    const [orgName, setOrgName] = useState('');
    const members = useQuery({ queryKey: ['members', pid], queryFn: () => api(`/v1/projects/${pid}/members`) });
    const orgs = useQuery({ queryKey: ['organizations'], queryFn: () => api('/v1/organizations') });
    return <><section className="panel integration"><h2>Project access</h2><p>Only the owner can grant roles. Users must register before being added.</p><form className="inline-form" onSubmit={e => { e.preventDefault(); action(() => api(`/v1/projects/${pid}/members`, { email, role }), 'Project role saved'); }}><input aria-label="Member email" type="email" required value={email} onChange={e => setEmail(e.target.value)} placeholder="engineer@company.com"/><select aria-label="Member role" value={role} onChange={e => setRole(e.target.value)}><option value="viewer">Viewer</option><option value="developer">Developer</option><option value="admin">Admin</option></select><Button>Save role</Button></form>{members.data?.map(m => <div className="resource-row" key={m.email}><b>{m.email}</b><span className="tag">{m.role}</span></div>)}</section><section className="panel integration"><h2>Organizations</h2><p>Group projects under an organization. Project membership remains the access boundary.</p><form className="inline-form" onSubmit={e => { e.preventDefault(); action(() => api('/v1/organizations', { name: orgName }), 'Organization created'); }}><input aria-label="Organization name" required value={orgName} onChange={e => setOrgName(e.target.value)} placeholder="Organization name"/><Button>Create organization</Button></form>{orgs.data?.map(o => <div className="resource-row" key={o.id}><div><b>{o.name}</b><small>{o.role}</small></div><Button onClick={() => action(() => api(`/v1/projects/${pid}/organization`, { organization_id: o.id }), 'Project assigned to organization')}>Assign this project</Button></div>)}</section></>;
}
