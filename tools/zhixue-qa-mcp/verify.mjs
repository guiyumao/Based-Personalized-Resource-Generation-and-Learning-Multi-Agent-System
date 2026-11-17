import {Client} from '@modelcontextprotocol/sdk/client/index.js';
import {StdioClientTransport} from '@modelcontextprotocol/sdk/client/stdio.js';
import fs from 'node:fs';
import path from 'node:path';
import {ROOT} from './server.mjs';
const results=[];
async function connect(){const c=new Client({name:'qa-acceptance',version:'1'});await c.connect(new StdioClientTransport({command:process.execPath,args:[path.join(ROOT,'tools/zhixue-qa-mcp/server.mjs')],stderr:'pipe'}));return c;}
let c=await connect();const batch_id='qa-acceptance-'+Date.now();
async function call(name,args={}){const r=await c.callTool({name,arguments:args},undefined,{timeout:180000});const v=r.structuredContent;results.push({tool:name,ok:!r.isError,data:v});fs.writeFileSync(path.join(ROOT,'docs/qa/protocol-acceptance.json'),JSON.stringify({batch_id,results},null,2));if(r.isError)throw Error(JSON.stringify(v));return v.data;}
try{
 const list=await c.listTools();if(list.tools.length!==10)throw Error('Tool count');
 fs.writeFileSync(path.join(ROOT,'docs/qa/tool-schemas.json'),JSON.stringify(list,null,2));
 await call('inspect_system');await call('check_test_environment');
 await call('create_test_users',{batch_id});await call('seed_test_data',{batch_id});await call('verify_business_data',{batch_id});
 await call('generate_test_cases',{batch_id});
 async function run(controlled_failure,module){await call('run_test_suite',{batch_id,controlled_failure,module,priority:process.env.QA_VERIFY_PRIORITY||'all'});
  for(let i=0;i<120;i++){await new Promise(r=>setTimeout(r,1000));const r=await call('get_test_results',{batch_id});if(r.state!=='RUNNING')return r;}throw Error('Suite timeout');}
 const failed=await run(true,'control');if(failed.state!=='FAILED')throw Error('Injected failure not recorded');
 await call('collect_failure_evidence',{batch_id});
 const passed=await run(false,'all');if(passed.state!=='PASSED')throw Error('Regression failed');
 await c.close();c=await connect();await call('get_test_results',{batch_id});
 const bad=await c.callTool({name:'cleanup_test_data',arguments:{batch_id,confirm:true,confirm_batch_id:'qa-wrong'}});if(!bad.isError)throw Error('Cleanup confirmation bypass');
 fs.mkdirSync(path.join(ROOT,'playwright-report'),{recursive:true});
 for(const n of ['attempt-1','attempt-2']){const from=path.join(ROOT,'artifacts/zhixue-qa',batch_id,n,'html-report');if(fs.existsSync(from))fs.cpSync(from,path.join(ROOT,'playwright-report',n),{recursive:true});}
 await call('cleanup_test_data',{batch_id,confirm:true,confirm_batch_id:batch_id});
}finally{await c.close();}

