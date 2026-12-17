import {test} from 'node:test';
import assert from 'node:assert/strict';
import {createBolnaService,executionView} from './bolna.mjs';
const id='00000000-0000-4000-8000-000000000001';
const reply=data=>({ok:true,status:200,text:async()=>JSON.stringify(data)});
test('calls use the agent and optional caller, keep API key server-side, and prevent repeat calls',async()=>{
  const requests=[];
  const service=createBolnaService({key:'test-secret',agentId:id,fetcher:async(url,options)=>{requests.push({url,options});return reply(url.endsWith('/call')?{execution_id:'call-1'}:{id,agent_name:'Kavya',tasks:[{tools_config:{output:{provider:'vobiz'}}}]});}});
  await service.verify();const call=await service.call('+919876543210',{patient_id:'demo-001',customer_name:'அருண்'});assert.equal(call.id,'call-1');
  assert.deepEqual(JSON.parse(requests.at(-1).options.body),{agent_id:id,recipient_phone_number:'+919876543210',user_data:{patient_id:'demo-001',customer_name:'அருண்'}});
  assert.equal(requests.at(-1).options.headers.Authorization,'Bearer test-secret');
  assert.ok(!JSON.stringify(service.status()).includes('test-secret'));
  await assert.rejects(service.call('+919876543210'),/30 seconds/);assert.equal(requests.filter(r=>r.url.endsWith('/call')).length,1);
});
test('history uses a bounded time range and cache; transcript fields survive normalization',async()=>{
  let count=0;const service=createBolnaService({key:'test',agentId:id,fetcher:async url=>{count++;const q=new URL(url).searchParams;assert.ok(q.has('from')&&q.has('to'));return reply({data:[{id:'a',agent_id:id,transcript:'user: வணக்கம்',summary:'Test',telephony_data:{to_number:'+919876543210'}}]});}});
  const result=await service.history();await service.history();assert.equal(count,1);assert.equal(result[0].transcript,'user: வணக்கம்');assert.equal(result[0].to,'+919876543210');
});
test('a failed configuration does not overwrite working credentials; timeout does not auto-retry',async()=>{
  let attempts=0;const service=createBolnaService({key:'old-key',agentId:id,fetcher:async url=>{if(url.endsWith('/call')){attempts++;throw new TypeError('network');}return reply({id,agent_name:'Kavya'});}});
  await service.verify();await assert.rejects(service.configure({key:'new-key',agentId:'bad'}),/valid/);
  await assert.rejects(service.call('+919876543210'),/status unknown/);assert.equal(attempts,1);assert.equal(service.status().verified,true);
});
test('execution logs omit arbitrary private provider fields',()=>{const result=executionView({id:'a',secret:'never expose',transcript:'Hello'});assert.ok(!JSON.stringify(result).includes('never expose'));});
