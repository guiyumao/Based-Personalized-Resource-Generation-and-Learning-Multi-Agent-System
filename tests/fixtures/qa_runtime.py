"""Isolated HTTP/browser acceptance with real application routers, no Worker/LLM.

Invoke through scripts/run_no_cost_tests.py; never against the shared database.
"""
import json
import os
from pathlib import Path
import secrets
import subprocess
import threading
import time

import httpx
import uvicorn
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

assert os.environ.get('NO_COST_GUARD_ACTIVE') == '1'
from common.db.bootstrap import ensure_database_schema
from common.db.session import SessionLocal
from common.models.learning import KnowledgeBuildTask, KnowledgeCandidate, Resource, SystemConfig, User, UserProfile
from common.security.auth import hash_password
from services.user_service.app.main import app as user_app
from services.system_service.app.main import app as system_app
from services.resource_service.app.main import app as resource_app
from services.agent_service.app.main import app as agent_app
from services.teacher_service.app.main import app as teacher_app
from services.evaluation_service.app.main import app as evaluation_app

root = Path(os.environ['KNOWLEDGE_RUNTIME_ROOT'])
ensure_database_schema()
password = json.loads((root / 'secrets.json').read_text())['password']
with SessionLocal() as db:
    hashed = hash_password(password)
    db.add(SystemConfig(key='ui.theme', value='light'))
    db.commit()
    learner = db.query(User).filter_by(username='navigation-student').one()
    # Profiles already created through the real user API.
    db.add(Resource(title='隔离验收资源', type='article', content='# 隔离验收资源\n\n本内容仅用于隔离导航测试。', generated_for_user_id=learner.id, audit_status='passed', publish_status='draft'))
    admin = db.query(User).filter_by(username='navigation-admin').one()
    task = KnowledgeBuildTask(actor_user_id=admin.id, client_request_id='navigation-fixture', request_hash='nav-fixture', trigger_source='ADMIN', operation_type='FETCH_SOURCE', subject='python', status='COMPLETED')
    db.add(task)
    db.flush()
    db.add(KnowledgeCandidate(creator_user_id=admin.id, source_task_id=task.id, subject='python', knowledge_point='导航测试', title='隔离审核候选', content='# 隔离审核候选\n\n本内容仅用于隔离验收。', source_url='https://example.com/isolated-fixture', source_hash='fixture', content_hash='fixture', license_name='INTERNAL_TEST_ONLY', license_evidence_url='https://example.com/license', publication_allowed=True))
    db.commit()

# Mount unmodified service apps on one isolated listener. Their route dependencies,
# schemas, persistence, login and RBAC are real; service deployment is not tested.
app = FastAPI()
app.add_middleware(CORSMiddleware, allow_origins=['http://127.0.0.1:15187'], allow_methods=['*'], allow_headers=['*'])
for prefix, service in [('user', user_app), ('system', system_app), ('resource', resource_app), ('agent', agent_app), ('teacher', teacher_app), ('evaluation', evaluation_app)]:
    app.mount('/' + prefix, service)
server = uvicorn.Server(uvicorn.Config(app, host='127.0.0.1', port=18206, log_level='warning'))
thread = threading.Thread(target=server.run, daemon=True)
thread.start()
env = dict(os.environ)
for service in ['USER', 'SYSTEM', 'RESOURCE', 'AGENT', 'TEACHER', 'EVALUATION']:
    env[f'VITE_{service}_API_BASE_URL'] = f'http://127.0.0.1:18206/{service.lower()}'
env.update(E2E_BASE_URL='http://127.0.0.1:15187', ADMIN_NAV_API='http://127.0.0.1:18206', ADMIN_NAV_PASSWORD=password, ADMIN_NAV_ARTIFACTS=str(root))
with (root / 'vite.log').open('w', encoding='utf-8') as log:
    vite = subprocess.Popen(['node', 'node_modules/vite/bin/vite.js', '--host', '127.0.0.1', '--port', '15187', '--strictPort'], cwd='web-app', env=env, stdout=log, stderr=subprocess.STDOUT)
    try:
        for _ in range(100):
            try:
                if server.started and httpx.get(env['E2E_BASE_URL'], timeout=1).status_code == 200:
                    break
            except Exception:
                pass
            time.sleep(.2)
        else:
            raise RuntimeError('Isolated runtime did not become ready')
        request = json.loads(Path(os.environ['QA_REQUEST']).read_text())
        filters={'users':'administrator','classroom':'teacher class','learning':'daily checkin','knowledge':'knowledge review','control':'controlled failure'}
        env['QA_CONTROLLED_FAILURE']='1' if request['controlled_failure'] else '0'
        command=['node','tests/e2e/node_modules/@playwright/test/cli.js','test','--config=tests/e2e/playwright.config.mjs']
        patterns=[]
        if request['module']!='all': patterns.append(filters[request['module']])
        if request['priority']!='all': patterns.append('@'+request['priority'])
        if request['role']!='all': patterns.append('@'+request['role'])
        if patterns: command += ['--grep',''.join('(?=.*'+p+')' for p in patterns)]
        if request['ui_mode']:command.append('--ui')
        result = subprocess.run(command, env=env, timeout=300)
        raise SystemExit(result.returncode)
    finally:
        vite.terminate()
        vite.wait(timeout=20)
        server.should_exit = True
        thread.join(timeout=15)

