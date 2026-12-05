/**
 * UI 巡检脚本：用系统 Chrome 登录三角色，遍历关键页面，
 * 采集 console 错误 / 页面异常 / 空白页 / 元素溢出，并截图留证。
 *
 * 用法：
 *   node scripts/ui_inspect.cjs [student|teacher|admin|all]
 * 依赖：workspace/node_modules/playwright（项目已自带），系统 Chrome。
 * 输出：artifacts/ui-inspect/<role>/<route>.png + report.json
 */
const path = require('path');
const fs = require('fs');
const { createRequire } = require('module');

const ROOT = path.resolve(__dirname, '..');
const req = createRequire(path.join(ROOT, 'workspace', 'package.json'));
const { chromium } = req('playwright');

const BASE = process.env.E2E_BASE_URL || 'http://127.0.0.1:5175';
const OUT = path.join(ROOT, 'artifacts', 'ui-inspect');
const PW = 'Demo@2026';

const ROUTES = {
  student: [
    ['dashboard', '/student/dashboard'],
    ['learning-path', '/student/learning-path'],
    ['classroom', '/student/classroom'],
    ['classroom-plaza', '/student/classroom-plaza'],
    ['timetable', '/student/timetable'],
    ['checkin', '/student/checkin'],
    ['knowledge-base', '/student/knowledge-base'],
    ['exercise', '/student/exercise'],
    ['mistakes', '/student/mistakes'],
    ['favorites', '/student/favorites'],
    ['study-tools', '/student/study-tools'],
    ['knowledge-graph', '/student/knowledge-graph'],
    ['report', '/student/report'],
    ['analytics', '/student/analytics'],
    ['profile', '/student/profile'],
    ['transcripts', '/student/transcripts'],
    ['qa', '/student/qa'],
    ['resources', '/student/resources'],
    ['profile-analysis', '/student/profile-analysis'],
    ['notifications', '/student/notifications'],
  ],
  teacher: [
    ['overview', '/teacher/overview'],
    ['classes', '/teacher/classes'],
    ['knowledge-base', '/teacher/knowledge-base'],
    ['scopes', '/teacher/scopes'],
    ['students', '/teacher/students'],
    ['analytics', '/teacher/analytics'],
    ['transcripts', '/teacher/transcripts'],
    ['homework', '/teacher/homework'],
    ['checkin', '/teacher/checkin'],
    ['schedule', '/teacher/schedule'],
    ['notifications', '/teacher/notifications'],
  ],
  admin: [
    ['overview', '/admin'],
    ['users', '/admin/users'],
    ['subjects', '/admin/subjects'],
    ['construction', '/admin/knowledge/construction'],
    ['knowledge', '/admin/knowledge'],
    ['review', '/admin/knowledge/review'],
    ['maintenance', '/admin/knowledge/maintenance'],
    ['resources', '/admin/resources'],
    ['tasks', '/admin/tasks'],
    ['prompts', '/admin/prompts'],
    ['checkin', '/admin/checkin'],
    ['logs', '/admin/logs'],
    ['settings', '/admin/settings'],
    ['notifications', '/admin/notifications'],
  ],
};

const ACCOUNTS = {
  student: 'demo_s01',
  teacher: 'demo_zhangming',
  admin: 'demo_admin',
};

function slug(role, name) { return path.join(OUT, role); }

async function loginViaUI(page, user) {
  await page.goto(BASE + '/login', { waitUntil: 'domcontentloaded', timeout: 30000 });
  await page.waitForTimeout(500);
  // 已登录会被重定向；若不在 login 则直接返回
  if (!page.url().includes('/login')) return true;
  const u = page.getByPlaceholder('请输入用户名');
  const p = page.getByPlaceholder('请输入密码', { exact: true });
  await u.fill(user, { timeout: 10000 });
  await p.fill(PW, { timeout: 10000 });
  const btn = page.getByRole('button', { name: '登录工作台', exact: true });
  if (await btn.count()) await btn.click({ timeout: 10000 });
  else await page.getByRole('button', { name: /登录/ }).first().click({ timeout: 10000 });
  await page.waitForTimeout(1500);
  return !page.url().includes('/login');
}

async function inspectRole(browser, role) {
  const dir = slug(role);
  fs.mkdirSync(dir, { recursive: true });
  const context = await browser.newContext({ viewport: { width: 1440, height: 900 }, locale: 'zh-CN' });
  const page = await context.newPage();
  const errors = [];
  const aborted = [];
  page.on('console', m => { if (m.type() === 'error') errors.push('[console] ' + m.text().slice(0, 300)); });
  page.on('pageerror', e => errors.push('[pageerror] ' + String(e.message).slice(0, 300)));
  page.on('response', r => { if (r.status() >= 400) errors.push(`[http ${r.status()}] ${r.url().slice(0, 200)}`); });
  // ERR_ABORTED 多为巡检快速翻页导致组件卸载取消请求，单独归类，不计入真实错误。
  page.on('requestfailed', r => {
    const t = r.failure()?.errorText || '';
    const line = `[reqfail ${t}] ${r.url().slice(0, 160)}`;
    if (t.includes('ERR_ABORTED')) aborted.push(line); else errors.push(line);
  });

  let loginOk = false;
  try { loginOk = await loginViaUI(page, ACCOUNTS[role]); }
  catch (e) { errors.push('[login] ' + String(e.message).slice(0, 300)); }
  if (!loginOk) {
    // 登录失败诊断：截图 + 当前 URL + 页面文本 + 报错提示
    try {
      const diag = await page.evaluate(() => ({
        url: location.href,
        text: (document.body.innerText || '').trim().slice(0, 500).replace(/\s+/g, ' '),
      }));
      errors.push('[login-diag] url=' + diag.url + ' text=' + diag.text);
      await page.screenshot({ path: path.join(dir, '_login_failed.png') });
    } catch (e) { errors.push('[login-diag] ' + e.message); }
  }

  const results = [];
  if (loginOk) {
    const only = process.env.ONLY_ROUTE;   // 可选：只巡检一条路由（慢速诊断用）
    const dwell = Number(process.env.DWELL_MS || 0); // 可选：每页额外停留毫秒
    for (const [name, route] of ROUTES[role].filter(([n]) => !only || n === only)) {
      const before = errors.length;
      const beforeAborted = aborted.length;
      let row = { name, route, url: '', title: '', textLen: 0, contentTextLen: 0, contentHead: '', durationText: '',
        errorWords: [], emptyHint: false, tableRows: 0, cards: 0, stuckLoading: false, overflowX: 0,
        landed: '', errors: [], aborted: [], shot: '' };
      try {
        await page.goto(BASE + route, { waitUntil: 'domcontentloaded', timeout: 30000 });
        await page.waitForTimeout(800);
        // 等待全屏 loading 遮罩消失（最多 8s），避免把"加载中"误判为正常页。
        let stuckLoading = false;
        try {
          await page.waitForFunction(() => {
            const mask = document.querySelector('.el-loading-mask, .el-skeleton, [data-testid="loading"], .loading-overlay');
            return !mask || mask.offsetParent === null;
          }, { timeout: 8000 });
        } catch { stuckLoading = true; }
        await page.waitForTimeout(400 + dwell);
        const info = await page.evaluate(() => {
          const body = document.body;
          const text = (body.innerText || '').trim();
          // 侧边栏导航文字会让 body 文本虚高；门禁只看主内容区。
          const main = document.querySelector('.app-content, .app-main, main, .el-main');
          const contentText = (main && main.innerText ? main.innerText : '').trim();
          const dur = contentText.match(/(?:已运行|已进行)[^\n]{0,40}/);
          return {
            url: location.pathname,
            title: document.title,
            textLen: text.length,
            head: text.slice(0, 160).replace(/\s+/g, ' '),
            contentTextLen: contentText.length,
            contentHead: contentText.slice(0, 240).replace(/\s+/g, ' '),
            durationText: dur ? dur[0].slice(0, 80) : '',
            errorWords: ['加载失败', '请求失败', '网络异常', '系统异常', '服务器错误', '出错了', '页面不存在']
              .filter(w => contentText.includes(w)),
            emptyHint: /暂无(数据|内容|记录|结果)/.test(contentText),
            // 不限定容器：Element Plus 表格行可能渲染在 .app-content 之外的浮层中。
            tableRows: document.querySelectorAll('.el-table__row, tbody tr').length,
            cards: document.querySelectorAll('.el-card, .list-card, .stat-card, .insight-card').length,
            dataItems: document.querySelectorAll('[class*="list-item"], [class*="-row"], [class*="item-"]').length,
            overflowX: Math.max(0, document.documentElement.scrollWidth - document.documentElement.clientWidth),
            hasApp: !!document.querySelector('#app')?.children.length,
          };
        });
        info.stuckLoading = stuckLoading;
        row = { ...row, ...info };
        row.landed = info.url; // 此前字段恒空，重定向检测形同虚设
        row.errors = errors.slice(before);
        row.aborted = aborted.slice(beforeAborted);
        const shot = path.join(dir, name + '.png');
        await page.screenshot({ path: shot, fullPage: false });
        row.shot = path.relative(ROOT, shot);
      } catch (e) {
        row.errors = ['[nav] ' + String(e.message).slice(0, 300)];
      }
      results.push(row);
    }
  }
  await context.close();
  const report = { role, account: ACCOUNTS[role], loginOk, results, globalErrors: errors };
  fs.writeFileSync(path.join(dir, 'report.json'), JSON.stringify(report, null, 2), 'utf8');
  return report;
}

(async () => {
  const which = process.argv[2] || 'all';
  fs.mkdirSync(OUT, { recursive: true });
  const browser = await chromium.launch({ headless: true, channel: 'chrome', args: ['--no-proxy-server'] });
  const roles = which === 'all' ? ['student', 'teacher', 'admin'] : [which];
  const summary = [];
  for (const role of roles) {
    try {
      const r = await inspectRole(browser, role);
      const bad = r.results.filter(x => x.errors.length || x.contentTextLen < 40 || x.overflowX > 20 || x.stuckLoading);
      summary.push({ role, loginOk: r.loginOk, pages: r.results.length, problems: bad.length });
      console.log(`\n=== ${role} (${r.account}) login=${r.loginOk} pages=${r.results.length} problems=${bad.length} ===`);
      for (const x of r.results) {
        const flags = [];
        if (x.contentTextLen < 40) flags.push('EMPTY_MAIN?');
        if (x.emptyHint) flags.push('NO_DATA');
        if (x.durationText) flags.push('DUR:' + x.durationText.slice(0, 24));
        if (x.stuckLoading) flags.push('STUCK_LOADING');
        if (x.overflowX > 20) flags.push('OVERFLOW+' + x.overflowX);
        if (x.errors.length) flags.push('ERR(' + x.errors.length + ')');
        if (x.landed && x.landed !== x.route) flags.push('REDIRECT→' + x.landed);
        console.log(`  ${flags.length ? '⚠' : '✓'} ${x.name.padEnd(20)} main=${String(x.contentTextLen).padStart(5)} rows=${String(x.tableRows).padStart(3)} ${flags.join(' ')}`);
        x.errors.slice(0, 3).forEach(e => console.log('      ' + e.replace(/\s+/g, ' ').slice(0, 200)));
      }
    } catch (e) {
      console.log(`\n=== ${role} FAILED: ${e.message} ===`);
      summary.push({ role, error: e.message });
    }
  }
  await browser.close();
  fs.writeFileSync(path.join(OUT, 'summary.json'), JSON.stringify(summary, null, 2), 'utf8');
  console.log('\nSUMMARY ' + JSON.stringify(summary));
  // 仅采集层致命错误（登录失败 / 角色未跑）才非零；业务断言由 run_ui_regression.py 负责。
  process.exitCode = summary.some(s => s.error || !s.loginOk) ? 1 : 0;
})();
