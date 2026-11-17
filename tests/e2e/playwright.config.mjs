import {defineConfig} from '@playwright/test';
if(process.env.NO_COST_GUARD_ACTIVE!=='1') throw Error('Run through scripts/run_no_cost_tests.py');
export default defineConfig({testDir:'./specs',workers:1,retries:0,timeout:60000,
 outputDir:process.env.KNOWLEDGE_RUNTIME_ROOT+'/test-results',
 reporter:[['json',{outputFile:process.env.KNOWLEDGE_RUNTIME_ROOT+'/results.json'}],['list'],['html',{outputFolder:process.env.KNOWLEDGE_RUNTIME_ROOT+'/html-report',open:'never'}]],
 use:{baseURL:process.env.E2E_BASE_URL,headless:false,channel:'chrome',screenshot:'only-on-failure',trace:'retain-on-failure',video:'off'}});
