import {test,expect} from '@playwright/test';
test('@P0 @control @student controlled failure evidence pipeline',async({page},info)=>{
 await page.goto('/login');await expect(page.getByPlaceholder('请输入用户名')).toBeVisible();
 await page.evaluate(()=>console.error('QA_CONTROLLED_DIAGNOSTIC'));
 await info.attach('controlled-interface',{body:JSON.stringify({endpoint:'/login',status:200,synthetic:true}),contentType:'application/json'});
 expect(process.env.QA_CONTROLLED_FAILURE==='1','Deliberate failure; disable injection and rerun without changing assertions').toBe(false);
});

