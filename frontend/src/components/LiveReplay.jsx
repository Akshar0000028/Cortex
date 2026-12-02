import {useState} from 'react';
import {useQuery} from '@tanstack/react-query';
import {api} from '../lib/api';
import {Button} from './ui';

export default function LiveReplay({traceId,onReplay,action}) {
  const [adapter,setAdapter]=useState('local-research');
  const [input,setInput]=useState('');
  const [configuration,setConfiguration]=useState('{}');
  const [requestId,setRequestId]=useState(()=>crypto.randomUUID());
  const [authorized,setAuthorized]=useState(false);
  const [busy,setBusy]=useState(false);
  const [error,setError]=useState('');
  const remote=useQuery({queryKey:['replay-adapters'],queryFn:()=>api('/v1/replay-adapters')});
  const selected=remote.data?.find(item=>item.name===adapter);
  function changed(update) {update();setRequestId(crypto.randomUUID());setError('');}
  async function submit(event) {
    event.preventDefault();setBusy(true);setError('');
    await action(async()=>{
      try {
        const result=await api(`/v1/traces/${traceId}/replay`,{mode:'live',adapter,input,request_id:requestId,authorize_side_effects:authorized,configuration:JSON.parse(configuration)});
        onReplay(result.trace_id);
      } catch(problem) {setError(problem.message);throw problem;}
    },selected?'Configured agent replay completed':'Local workflow completed without external calls');
    setBusy(false);
  }
  return <form className="integration" onSubmit={submit}><h3>Run a supported workflow</h3><p className="muted">Local adapters execute deterministic in-memory code. External adapters appear only when configured by the server operator.</p><label>Adapter<select aria-label="Replay adapter" value={adapter} disabled={busy} onChange={event=>changed(()=>{setAdapter(event.target.value);setAuthorized(false);})}><option value="local-research">Local research</option><option value="local-rag">Local RAG</option><option value="local-support">Local support</option>{remote.data?.map(item=><option key={item.name} value={item.name}>{item.name}{item.side_effecting?' — external effects':''}</option>)}</select></label>{remote.error&&<p className="error">{remote.error.message}</p>}<label>Modified input<textarea required value={input} disabled={busy} onChange={event=>changed(()=>setInput(event.target.value))} placeholder="Explain distributed systems"/></label>{selected&&<><label>Adapter configuration (JSON)<textarea value={configuration} disabled={busy} onChange={event=>changed(()=>setConfiguration(event.target.value))}/></label><p className="muted">Request ID: <code>{requestId}</code>. Failed or uncertain external executions are not retried automatically.</p></>}{selected?.side_effecting&&<label style={{flexDirection:'row',alignItems:'center'}}><input type="checkbox" checked={authorized} disabled={busy} onChange={event=>setAuthorized(event.target.checked)}/>I authorize this adapter’s external side effects. Owner or admin role is required.</label>}{error&&<p className="error" role="alert">{error}</p>}<Button className="primary" disabled={busy||(selected?.side_effecting&&!authorized)}>{busy?'Executing…':selected?'Run configured agent':'Run local replay'}</Button></form>;
}
