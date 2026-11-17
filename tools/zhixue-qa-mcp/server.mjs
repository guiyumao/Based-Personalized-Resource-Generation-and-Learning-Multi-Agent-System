import {McpServer} from '@modelcontextprotocol/sdk/server/mcp.js';
import {StdioServerTransport} from '@modelcontextprotocol/sdk/server/stdio.js';
import {z} from 'zod';
import fs from 'node:fs';
import path from 'node:path';
import {fileURLToPath} from 'node:url';
import {spawn} from 'node:child_process';
import crypto from 'node:crypto';
export const ROOT=path.resolve(path.dirname(fileURLToPath(import.meta.url)),'../..');
const BASE=path.join(ROOT,'artifacts/zhixue-qa');
fs.mkdirSync(BASE,{recursive:true});
const active=new Set();
export function batchPath(id){if(!/^qa-[a-z0-9-]{1,60}$/.test(id))throw Error('INVALID_BATCH_ID');
 const p=path.join(BASE,id);for(let q=p;q.startsWith(BASE);q=path.dirname(q)){if(fs.existsSync(q)&&fs.lstatSync(q).isSymbolicLink())throw Error('SYMLINK_REJECTED');if(q===BASE)break;}return p;}
const read=p=>JSON.parse(fs.readFileSync(p,'utf8'));
const save=(p,v)=>{fs.writeFileSync(p+'.tmp',JSON.stringify(v,null,2));fs.renameSync(p+'.tmp',p);};
function batch(id){const p=batchPath(id);const m=read(path.join(p,'batch.json'));if(m.batch_id!==id||m.environment!=='isolated-test')throw Error('INVALID_BATCH_MARKER');return {p,m};}
function python(args,log){return new Promise((resolve,reject)=>{const out=fs.openSync(log,'a');const child=spawn(process.env.ZHIXUE_QA_PYTHON||'python',args,{cwd:ROOT,windowsHide:true,stdio:['ignore',out,out]});child.on('error',e=>{fs.closeSync(out);reject(e);});child.on('exit',code=>{fs.closeSync(out);resolve(code);});});}
async function operation(id,op){const {p}=batch(id);if(active.has(id))throw Error('BATCH_BUSY');try{fs.mkdirSync(path.join(p,'.lock'));}catch{throw Error('BATCH_BUSY');}active.add(id);
 try{const code=await python(['tools/zhixue-qa-mcp/bridge.py',op,p],path.join(p,'operations.log'));if(code!==0)throw Error('OPERATION_FAILED: see local operations.log');return read(path.join(p,op+'.json'));}finally{active.delete(id);fs.rmdirSync(path.join(p,'.lock'));}}
export function inventory(){const entries=[];for(const f of ['web-app/src/config/navigation.ts','web-app/src/config/adminNavigation.ts']){
 if(!fs.existsSync(path.join(ROOT,f)))continue;const s=fs.readFileSync(path.join(ROOT,f),'utf8');
 for(const m of s.matchAll(/label:\s*'([^']+)'[^\n]*?route:\s*'([^']+)'/g))entries.push({feature:m[1],route:m[2],source:f,status:'UNVERIFIED'});}
 const specs=['docs/functionality.md','docs/openapi.yaml','docs/testing/current-issues-summary-20261019.md'];return {features:entries,sources:specs,framework:'Vue3 + Pinia / FastAPI + SQLAlchemy',note:'Static discovery is not behavioral verification'};}
const server=new McpServer({name:'zhixue-qa',version:'0.1.0'});
const id=z.string().regex(/^qa-[a-z0-9-]{1,60}$/);
const output={ok:z.boolean(),batch_id:z.string().nullable(),data:z.record(z.string(),z.unknown()),error:z.string().nullable()};
function register(name,description,input,fn){server.registerTool(name,{description,inputSchema:input,outputSchema:output},async args=>{
 try{const data=await fn(args);const result={ok:true,batch_id:args.batch_id||null,data,error:null};return {structuredContent:result,content:[{type:'text',text:JSON.stringify(result)}]};}
 catch(e){const result={ok:false,batch_id:args.batch_id||null,data:{},error:String(e.message).slice(0,400)};return {isError:true,structuredContent:result,content:[{type:'text',text:JSON.stringify(result)}]};}});}
register('inspect_system','Discover actual navigation and source references. No success claims.',{},async()=>inventory());
register('check_test_environment','Inspect fixed local test dependencies or one marked batch.',{batch_id:id.optional()},async a=>{
 const checks={chrome:fs.existsSync('C:/Program Files/Google/Chrome/Application/chrome.exe'),playwright:fs.existsSync(path.join(ROOT,'tests/e2e/node_modules/@playwright/test/cli.js')),productionWrites:false,paidAI:false};
 if(a.batch_id){const {m}=batch(a.batch_id);return {...checks,state:m.state,environment:m.environment};}return checks;});
register('create_test_users','Allocate isolated batch and create 2 admins, 3 teachers, 10 students through real user API. Idempotent for completed batch.',{batch_id:id},async a=>{
 const p=batchPath(a.batch_id);if(!fs.existsSync(p)){fs.mkdirSync(p);save(path.join(p,'batch.json'),{batch_id:a.batch_id,environment:'isolated-test',state:'CREATED',created_at:new Date().toISOString(),attempts:[]});}
 batch(a.batch_id);if(fs.existsSync(path.join(p,'users.json')))return read(path.join(p,'users.json'));return operation(a.batch_id,'users');});
register('seed_test_data','Deterministically create real API classroom/course/task relationships and isolated learning fixtures.',{batch_id:id},a=>operation(a.batch_id,'seed'));
register('generate_test_cases','Generate traceable cases from actual navigation; unimplemented coverage stays UNVERIFIED.',{batch_id:id.optional()},async()=>{
 const data=inventory();data.cases=data.features.map((f,i)=>({id:'NAV-'+(i+1),module:f.route.split('/')[1],priority:'P1',source:f.source,scenario:'Login as role, visit '+f.route+', assert persisted business data and authorization',status:'UNVERIFIED'}));
 data.executable=['core.spec.mjs','qa-control.spec.mjs'];return data;});
register('run_test_suite','Run headed Chrome tests asynchronously. Query results until complete; no arbitrary commands.',{batch_id:id,module:z.enum(['all','users','classroom','learning','knowledge','control']).default('all'),priority:z.enum(['all','P0','P1']).default('all'),role:z.enum(['all','student','teacher','admin']).default('all'),controlled_failure:z.boolean().default(false),ui_mode:z.boolean().default(false)},async a=>{
 const {p,m}=batch(a.batch_id);if(active.has(a.batch_id)||fs.existsSync(path.join(p,'.lock')))throw Error('BATCH_BUSY');
 if(!fs.existsSync(path.join(p,'seed.json')))throw Error('SEED_REQUIRED');
 fs.mkdirSync(path.join(p,'.lock'));const attempt='attempt-'+(m.attempts.length+1);const dir=path.join(p,attempt);fs.mkdirSync(dir);save(path.join(dir,'request.json'),a);
 m.attempts.push(attempt);m.state='RUNNING';save(path.join(p,'batch.json'),m);active.add(a.batch_id);
 void python(['tools/zhixue-qa-mcp/bridge.py','run',p,dir],path.join(dir,'launcher.log')).then(code=>{
 const current=read(path.join(p,'batch.json'));current.state=code===0?'PASSED':'FAILED';save(path.join(p,'batch.json'),current);
 }).catch(e=>{m.state='FAILED';save(path.join(p,'batch.json'),m);fs.writeFileSync(path.join(dir,'error.txt'),e.message);}).finally(()=>{active.delete(a.batch_id);fs.rmdirSync(path.join(p,'.lock'));});
 return {state:'RUNNING',attempt,poll_tool:'get_test_results'};});
register('verify_business_data','Query isolated SQLite role counts, foreign-key integrity and classroom membership relationships.',{batch_id:id},a=>operation(a.batch_id,'verify'));
register('get_test_results','Read durable results including failures and skipped counts; no credentials returned.',{batch_id:id},async a=>{
 const {p,m}=batch(a.batch_id);let state=m.state;if(state==='RUNNING'&&!active.has(a.batch_id))state='INTERRUPTED';
 return {state,attempts:m.attempts.map(n=>{const f=path.join(p,n,'summary.json');return {attempt:n,...(fs.existsSync(f)?read(f):{state:'RUNNING_OR_INTERRUPTED'})};})};});
register('collect_failure_evidence','List local evidence files without exposing log contents or secrets.',{batch_id:id},async a=>{
 const {p}=batch(a.batch_id),files=[];function walk(dir){for(const e of fs.readdirSync(dir,{withFileTypes:true})){if(e.isSymbolicLink())continue;const f=path.join(dir,e.name);if(e.isDirectory())walk(f);else if(/\.(png|zip|log|html|json)$/.test(e.name)&&!/(secrets|users|request|seed)/.test(e.name))files.push(path.relative(p,f));}}walk(p);return {files,warning:'Local traces may contain test credentials; do not publish raw artifacts'};});
register('cleanup_test_data','Irreversible deletion ONLY of a marked isolated batch. Requires confirm=true and exact confirm_batch_id; never infer confirmation.',{batch_id:id,confirm:z.literal(true),confirm_batch_id:id},async a=>{
 if(a.batch_id!==a.confirm_batch_id)throw Error('CONFIRMATION_MISMATCH');const {p}=batch(a.batch_id);if(active.has(a.batch_id)||fs.existsSync(path.join(p,'.lock')))throw Error('BATCH_BUSY');
 fs.rmSync(p,{recursive:true});return {deleted:true,batch_id:a.batch_id};});
if(process.argv[1]===fileURLToPath(import.meta.url))await server.connect(new StdioServerTransport());

