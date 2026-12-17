import http from 'node:http';
import {readFile} from 'node:fs/promises';
import {resolve} from 'node:path';
import {pathToFileURL} from 'node:url';
import {createBolnaService} from './bolna.mjs';
import {createFollowupStore} from './followups.mjs';
// SERVICES
export function normalizePhone(value){let phone=String(value||'').replace(/[\s()-]/g,'');if(/^[6-9]\d{9}$/.test(phone))phone='+91'+phone;if(!/^\+[1-9]\d{7,14}$/.test(phone))throw Error('Enter a valid phone number with country code.');return phone;}
export function createApp({port=Number(process.env.PORT||4185)}={}){
 const assets={'/':['index.html','text/html; charset=utf-8'],'/app.js':['app.js','text/javascript; charset=utf-8'],'/styles.css':['styles.css','text/css; charset=utf-8']};
 const send=(res,status,data)=>{res.writeHead(status,{'Content-Type':'application/json','Cache-Control':'no-store','X-Content-Type-Options':'nosniff'});res.end(JSON.stringify(data));};
 async function body(req){let text='';for await(const chunk of req){text+=chunk;if(Buffer.byteLength(text)>16000)throw Error('Request too large.');}return JSON.parse(text||'{}');}
 const bolna=createBolnaService();
 const followups=createFollowupStore({bolna});
 // INITIALIZE
 return http.createServer(async(req,res)=>{try{
  const hosts=[`localhost:${port}`,`127.0.0.1:${port}`];
  const local=['127.0.0.1','::1','::ffff:127.0.0.1'].includes(req.socket.remoteAddress);
  if(!local||!hosts.includes(req.headers.host))return send(res,403,{error:'Local access only.'});
  if(req.method==='POST'&&(req.headers['x-local-app']!=='vobiz-test'||(req.headers.origin&&!hosts.some(h=>req.headers.origin===`http://${h}`))))return send(res,403,{error:'Only the local website can submit requests.'});
  const url=new URL(req.url,`http://localhost:${port}`);
  if(req.method==='GET'&&url.pathname==='/healthz')return send(res,200,{status:'ok'});
  if(url.pathname==='/api/bolna/status'&&req.method==='GET')return send(res,200,bolna.status());
  if(url.pathname==='/api/bolna/verify'&&req.method==='POST')return send(res,200,{agent:await bolna.verify()});
  if(url.pathname==='/api/bolna/settings'&&req.method==='POST'){const value=await body(req);if(value.from)value.from=normalizePhone(value.from);return send(res,200,{ok:true,agent:await bolna.configure(value)});}
  if(url.pathname==='/api/bolna/summary'&&req.method==='POST')return send(res,200,{agent:await bolna.enableSummary()});
  if(url.pathname==='/api/bolna/calls'&&req.method==='GET')return send(res,200,{calls:await bolna.history()});
  if(url.pathname.startsWith('/api/bolna/calls/')&&req.method==='GET')return send(res,200,{call:await bolna.detail(url.pathname.split('/').pop())});
  if(url.pathname==='/api/patients'&&req.method==='GET')return send(res,200,await followups.patients());
  if(url.pathname==='/api/followups'&&req.method==='GET'){if(bolna.status().configured)await followups.sync();return send(res,200,{followups:await followups.list()});}
  if(url.pathname==='/api/followups/call'&&req.method==='POST'){const value=await body(req);return send(res,200,{followup:await followups.start(value.patient_id,value.medicine_id||'all')});}
  if(url.pathname==='/api/followups/reconcile'&&req.method==='POST'){const value=await body(req);return send(res,200,{followup:await followups.reconcile(value.id,value.execution_id)});}
  // ROUTES
  if(req.method==='GET'&&assets[url.pathname]){const [name,type]=assets[url.pathname];const content=await readFile(new URL('../WEBSITE/'+name,import.meta.url));res.writeHead(200,{'Content-Type':type,'Cache-Control':'no-store','X-Content-Type-Options':'nosniff','Content-Security-Policy':"default-src 'self'; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'; form-action 'self'; base-uri 'none'"});return res.end(content);}
  return send(res,404,{error:'Not found'});
 }catch(error){send(res,400,{error:error instanceof SyntaxError?'Invalid JSON request.':error.message});}});
}
if(process.argv[1]&&import.meta.url===pathToFileURL(resolve(process.argv[1])).href){const port=Number(process.env.PORT||4185);const server=createApp({port});server.listen(port,'127.0.0.1',()=>console.log(`Medikit website: http://localhost:${port}`));for(const signal of ['SIGINT','SIGTERM'])process.on(signal,()=>server.close(()=>process.exit()));}
