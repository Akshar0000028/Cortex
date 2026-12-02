import http from 'k6/http';
import {check} from 'k6';
export const options = {scenarios:{ingest:{executor:'constant-arrival-rate',rate:20,timeUnit:'1s',duration:'60s',preAllocatedVUs:10,maxVUs:40}},thresholds:{http_req_failed:['rate<0.01']}};
export default function(){
  const prefix=`k6-${__VU}-${__ITER}-${Date.now()}`;const stamp=new Date().toISOString();
  const spans=Array.from({length:50},(_,i)=>({id:`${prefix}-${i}`,name:'load-test',kind:'custom',started:stamp,duration_ms:1}));
  const result=http.post(`${__ENV.CORTEX_ENDPOINT||'http://localhost:8000'}/v1/ingest`,JSON.stringify({traces:[{id:prefix,agent:'load-test',environment:'benchmark',started:stamp,spans}]}),{headers:{'Content-Type':'application/json',Authorization:`Bearer ${__ENV.CORTEX_API_KEY}`}});
  check(result,{'ingestion accepted':r=>r.status===200});
}
