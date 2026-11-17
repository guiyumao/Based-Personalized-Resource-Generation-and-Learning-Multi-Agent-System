import {test as base,expect} from '@playwright/test';
const test=base.extend({page:async({page},use,testInfo)=>{
 const events=[];
 page.on('console',m=>events.push({type:m.type(),text:m.text()}));
 page.on('pageerror',e=>events.push({type:'pageerror',text:e.message}));
 page.on('response',r=>{if(r.status()>=400)events.push({type:'response',url:r.url(),status:r.status()});});
 await use(page);
 if(testInfo.status!==testInfo.expectedStatus)await testInfo.attach('browser-diagnostics',{body:JSON.stringify(events,null,2),contentType:'application/json'});
}});
const api=process.env.ADMIN_NAV_API,password=process.env.ADMIN_NAV_PASSWORD;
async function token(request,role){const r=await request.post(api+'/user/users/login',{data:{username:'navigation-'+role,password}});expect(r.ok()).toBeTruthy();return (await r.json()).access_token;}
const headers=t=>({Authorization:'Bearer '+t});
test('@P0 @learning @student student daily checkin persists and notifications are isolated',async({request,page})=>{
 const student=await token(request,'student'), teacher=await token(request,'teacher');
 await page.goto('/login');
 const url=api+'/teacher/learning/checkin/daily';
 expect((await request.post(url,{headers:headers(student),data:{goal:'隔离学习目标',reflection:'测试反思'}})).ok()).toBeTruthy();
 const status=await (await request.get(url,{headers:headers(student)})).json();expect(status.data.checked_in).toBe(true);
 expect((await request.post(url,{headers:headers(teacher),data:{}})).status()).toBe(403);
 const notifications=await request.get(api+'/teacher/learning/notifications',{headers:headers(student)});expect(notifications.ok()).toBeTruthy();
});
test('@P0 @knowledge @admin @student knowledge review, publication and student search',async({request,page})=>{
 await page.goto('/login');const admin=await token(request,'admin'),student=await token(request,'student');
 const url=api+'/agent/knowledge-base/candidates';
 const list=await request.get(url,{headers:headers(admin)});expect(list.ok()).toBeTruthy();
 const data=await list.json(),items=Array.isArray(data)?data:(data.items||data.data?.items||data.data);
 const id=items[0].id;
 expect((await request.post(url+'/'+id+'/submit',{headers:headers(student)})).status()).toBe(403);
 expect((await request.post(url+'/'+id+'/submit',{headers:headers(admin)})).ok()).toBeTruthy();
 expect((await request.post(url+'/'+id+'/review',{headers:headers(admin),data:{decision:'APPROVE',notes:'隔离自有测试内容'}})).ok()).toBeTruthy();
 const published=await request.post(url+'/'+id+'/publish',{headers:headers(admin)});expect(published.ok(),await published.text()).toBeTruthy();
 const search=await request.get(api+'/agent/knowledge-base/search',{headers:headers(student),params:{q:'隔离审核候选',retrieval_mode:'lexical'}});expect(search.ok()).toBeTruthy();expect(JSON.stringify(await search.json())).toContain('隔离审核候选');
});
test('@P0 @users @admin administrator creates user; duplicate, invalid role and student escalation rejected',async({request,page})=>{
 await page.goto('/login');await expect(page.getByPlaceholder('请输入用户名')).toBeVisible();
 const admin=await token(request,'admin'),student=await token(request,'student');
 const data={username:'test-created-user',password:'Test-only-123',role:'student'};
 expect((await request.post(api+'/user/users',{headers:headers(admin),data})).status()).toBe(201);
 expect((await request.post(api+'/user/users',{headers:headers(admin),data})).status()).toBe(409);
 expect((await request.post(api+'/user/users',{headers:headers(student),data:{...data,username:'forbidden'}})).status()).toBe(403);
 expect((await request.post(api+'/user/users',{headers:headers(admin),data:{...data,role:'superuser'}})).status()).toBe(422);
 expect((await request.post(api+'/user/users/register',{data:{...data,username:'escalation',role:'admin'}})).status()).toBe(422);
});
test('@P0 @classroom @teacher @student teacher class creation, student joining and teacher refresh persist across role contexts',async({browser,request})=>{
 const contexts=[];
 async function login(role){const c=await browser.newContext();contexts.push(c);const p=await c.newPage();await p.goto(process.env.E2E_BASE_URL+'/login');await p.getByPlaceholder('请输入用户名').fill('navigation-'+role);await p.getByPlaceholder('请输入密码',{exact:true}).fill(password);await p.getByRole('button',{name:'登录工作台',exact:true}).click();await p.waitForURL(u=>u.pathname!='/login');return p;}
 try{const teacher=await login('teacher'),student=await login('student');
 await teacher.goto(process.env.E2E_BASE_URL+'/teacher/classes');
 await teacher.getByPlaceholder('请输入班级名称').fill('Playwright隔离班');await teacher.getByPlaceholder('请输入学科',{exact:true}).fill('数学');await teacher.getByPlaceholder('请输入教师姓名').fill('隔离测试教师');await teacher.getByRole('button',{name:'创建班级',exact:true}).click();
 const t=await token(request,'teacher');let cls;
 await expect.poll(async()=>{cls=(await (await request.get(api+'/teacher/teacher/classes',{headers:headers(t)})).json()).data.find(c=>c.name==='Playwright隔离班');return Boolean(cls);}).toBe(true);
 const code=cls.invite_code;
 await student.goto(process.env.E2E_BASE_URL+'/student/classroom');await student.getByPlaceholder('输入教师提供的课堂邀请码（邀请制课堂）').fill(code);await student.getByRole('button',{name:'查找课堂',exact:true}).click();await student.getByRole('button',{name:'确认加入课堂',exact:true}).click();await expect(student.getByText('Playwright隔离班',{exact:true}).first()).toBeVisible();
 await teacher.reload();await expect(teacher.getByText('Playwright隔离班',{exact:true}).first()).toBeVisible();
 const members=await request.get(api+'/teacher/teacher/classes/'+cls.id+'/members',{headers:headers(t)});expect(JSON.stringify(await members.json())).toContain('navigation-student');
 const scope=await request.post(api+'/teacher/teacher/teaching-scopes',{headers:headers(t),data:{class_id:cls.id,knowledge_points:['一元一次方程'],learning_direction:'理解等式变形',courseware_title:'隔离数学课程',courseware_content:'先移项再检验'}});expect(scope.ok()).toBeTruthy();
 const r=await request.post(api+'/teacher/teacher/homework/assign',{headers:headers(t),data:{class_id:cls.id,title:'隔离学习任务',description:'完成自查并说明思路'}});expect(r.ok()).toBeTruthy();
 await student.getByRole('button',{name:'刷新课堂与作业',exact:true}).click();await expect(student.locator('.task-card').filter({hasText:'隔离学习任务'})).toBeVisible();
 await student.reload();await expect(student.getByText('Playwright隔离班',{exact:true}).first()).toBeVisible();
 const st=await token(request,'student');
 const assignment=(await r.json()).data;
 const submitted=await request.post(api+'/teacher/teacher/students/me/homework/'+assignment.id+'/submit',{headers:headers(st),data:{content:'依据等式变形得到答案，并代回验证。'}});
 expect(submitted.ok()).toBeTruthy();const submission=(await submitted.json()).data;
 const reviewed=await request.post(api+'/teacher/teacher/homework/'+submission.id+'/review',{headers:headers(t),data:{score:88,comment:'测试教师确认解题过程'}});
 expect(reviewed.ok()).toBeTruthy();
 const teacherSubmissions=await request.get(api+'/teacher/teacher/homework/'+assignment.id+'/submissions',{headers:headers(t)});
 expect(JSON.stringify(await teacherSubmissions.json())).toContain('88');
 const me=await (await request.get(api+'/user/users/me',{headers:headers(st)})).json();
 const plan=await request.get(api+'/agent/paths/'+me.id,{headers:headers(st)});expect(plan.ok()).toBeTruthy();expect(JSON.stringify(await plan.json())).toContain('一元一次方程');
 const notificationUrl=api+'/teacher/learning/notifications';
 const notice=await request.get(notificationUrl,{headers:headers(st)});expect(JSON.stringify(await notice.json())).toContain('隔离学习任务');
 expect((await request.post(notificationUrl+'/read-all',{headers:headers(st)})).ok()).toBeTruthy();
 expect((await (await request.get(notificationUrl+'/unread-count',{headers:headers(st)})).json()).data.unread_count).toBe(0);
 }finally{for(const c of contexts)await c.close();}
});


