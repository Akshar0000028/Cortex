import {useQuery, useQueryClient} from '@tanstack/react-query';
import {api} from '../lib/api';
import {Button} from './ui';
import {useState} from 'react';

export function ActivityHistory({pid, alerts=false}) {
  const qc=useQueryClient();
  const [mutationError,setMutationError]=useState('');
  const {data=[],error}=useQuery({queryKey:['activity',pid,alerts],queryFn:()=>api(`/v1/${alerts?'alert-events':'jobs'}?project_id=${pid}`),refetchInterval:5000});
  async function update(id,action) {
    setMutationError('');
    try {await api(`/v1/alert-events/${id}/${action}`,{});await qc.invalidateQueries({queryKey:['activity']});}
    catch(problem) {setMutationError(problem.message);}
  }
  return <section className="panel integration"><h2>{alerts?'Alert history':'Background jobs'}</h2><p className="muted">{alerts?'Scheduled checks, acknowledgments and resolution.':'Persisted queue status, retry attempts and worker outcomes. Refreshes every five seconds.'}</p>{(error||mutationError)&&<p className="error">{mutationError||error.message}</p>}{!data.length&&<p className="muted">No activity yet.</p>}{data.map(item=><div className="resource-row" key={item.id}><div><b>{item.name||item.kind}</b><small>{item.status}{item.attempts!==undefined?` · ${item.attempts} attempts`:''}{item.error?` · ${item.error}`:''}</small></div>{alerts&&item.status!=='resolved'&&<div className="resource-actions">{item.status==='open'&&<Button onClick={()=>update(item.id,'acknowledge')}>Acknowledge</Button>}<Button onClick={()=>update(item.id,'resolve')}>Resolve</Button></div>}</div>)}</section>;
}
