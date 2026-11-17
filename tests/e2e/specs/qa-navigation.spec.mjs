import {test,expect} from '@playwright/test';
import fs from 'node:fs';
const data=JSON.parse(fs.readFileSync(new URL('../../../docs/qa/discovered-features.json',import.meta.url),'utf8'));
for(const f of data.features){const role=f.route.split('/')[1];if(!['admin','teacher','student'].includes(role))continue;
 test('@P1 @navigation @'+role+' '+f.route+' authenticated read-only page smoke',async({page})=>{
  const errors=[];page.on('pageerror',e=>errors.push(e.message));
  await page.goto('/login');
  await page.getByPlaceholder('请输入用户名').fill('navigation-'+role);
  await page.getByPlaceholder('请输入密码',{exact:true}).fill(process.env.ADMIN_NAV_PASSWORD);
  await page.getByRole('button',{name:'登录工作台',exact:true}).click();
  await page.waitForURL(u=>u.pathname!='/login');
  const response=await page.goto(f.route);expect(response.status()).toBe(200);
  await expect(page.locator('.app-sidebar')).toBeVisible();
  expect(new URL(page.url()).pathname).toBe(f.route);
  expect(errors).toEqual([]);
 });
}

