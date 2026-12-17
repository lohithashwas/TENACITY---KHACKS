const UUID = /^[a-f0-9]{8}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{12}$/i;
export function executionView(x) {
  return {id:x.id, agentId:x.agent_id, to:x.telephony_data?.to_number || x.user_number || '', from:x.telephony_data?.from_number || x.agent_number || '',
    at:x.created_at, status:x.status, duration:x.conversation_duration ?? null, transcript:x.transcript || '', summary:x.summary || '',
    extractedData:x.extracted_data || null, reason:x.termination_reason || '', error:x.error_message || ''};
}
export function createBolnaService({fetcher=fetch,key=process.env.BOLNA_API_KEY||'',agentId=process.env.BOLNA_AGENT_ID||'',from=process.env.BOLNA_FROM_NUMBER||''}={}) {
  let credentials={key,agentId,from}, agent=null, cache=null, cachedAt=0, inFlight=null, busy=false, lastAttempt=0;
  async function request(path, options={}, auth=credentials.key) {
    const response=await fetcher('https://api.bolna.ai'+path,{...options,headers:{Authorization:'Bearer '+auth,'Content-Type':'application/json'},signal:AbortSignal.timeout(20000)});
    const text=await response.text();let data;try{data=JSON.parse(text);}catch{data={};}
    if(!response.ok){let message=data.detail||data.error||data.message||'Request rejected';if(typeof message!=='string')message=JSON.stringify(message);message=message.replaceAll(auth,'[hidden]');throw Error(`Bolna HTTP ${response.status}: ${message.slice(0,900)}`);}
    return data;
  }
  function requireConfig(){if(!credentials.key||!UUID.test(credentials.agentId))throw Error('Connect your Bolna API key and Kavya agent ID first.');}
  async function verify() {
    requireConfig();const result=await request('/v2/agent/'+credentials.agentId);
    agent={id:result.id||credentials.agentId,name:result.agent_name||'Kavya',provider:result.tasks?.[0]?.tools_config?.output?.provider||'Agent default',summaryEnabled:!!result.call_summary_enabled};
    return agent;
  }
  return {
    async configure(value){
      if(!value.key || !UUID.test(value.agentId||''))throw Error('Enter a valid Bolna API key and agent ID.');
      const result=await request('/v2/agent/'+value.agentId,{},value.key);
      credentials={key:String(value.key).trim(),agentId:value.agentId,from:value.from||''};
      agent={id:result.id||value.agentId,name:result.agent_name||'Kavya',provider:result.tasks?.[0]?.tools_config?.output?.provider||'Agent default',summaryEnabled:!!result.call_summary_enabled};
      cache=null;cachedAt=0;return agent;
    },
    verify,
    status(){return {configured:!!(credentials.key&&UUID.test(credentials.agentId)),verified:!!agent,agent,from:credentials.from,busy,cooldown:Math.max(0,Math.ceil((lastAttempt+30000-Date.now())/1000))};},
    async history(){
      requireConfig();if(cache&&Date.now()-cachedAt<10000)return cache;
      if(inFlight)return inFlight;
      const end=new Date(),start=new Date(end.getTime()-6*86400000);
      const query=new URLSearchParams({from:start.toISOString(),to:end.toISOString(),page_size:'10',page_number:'1'});
      inFlight=request(`/v2/agent/${credentials.agentId}/executions?${query}`).then(result=>{
        cache=(Array.isArray(result)?result:result.data||[]).map(executionView);cachedAt=Date.now();return cache;
      }).finally(()=>{inFlight=null;});return inFlight;
    },
    async detail(id){requireConfig();if(!UUID.test(id))throw Error('Invalid call ID.');const result=await request('/executions/'+id);if(result.agent_id!==credentials.agentId)throw Error('This call belongs to another agent.');return executionView(result);},
    async call(to,userData){
      requireConfig();if(!agent)await verify();
      if(busy||Date.now()-lastAttempt<30000)throw Error('Please wait 30 seconds between test calls.');
      busy=true;lastAttempt=Date.now();
      try {
        const payload={agent_id:credentials.agentId,recipient_phone_number:to};
        if(userData)payload.user_data=userData;
        if(credentials.from)payload.from_phone_number=credentials.from;
        const result=await request('/call',{method:'POST',body:JSON.stringify(payload)});
        cachedAt=0;return {id:result.execution_id||result.id||'',status:result.status||'queued',message:result.message||'Call accepted by Bolna.'};
      }catch(error){if(error.name==='TimeoutError'||error.name==='TypeError')throw Error('Call status unknown. Check Bolna Call History before trying again; do not retry automatically.');throw error;}finally{busy=false;}
    },
    async enableSummary(){requireConfig();await request('/v2/agent/'+credentials.agentId,{method:'PATCH',body:JSON.stringify({agent_config:{call_summary_enabled:true}})});return verify();}
  };
}
