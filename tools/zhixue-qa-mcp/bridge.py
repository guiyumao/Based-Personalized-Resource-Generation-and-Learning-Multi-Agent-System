"""No production dotenv imports here. Child operations run under existing guard."""
import json, os, sys, subprocess, secrets, shutil
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'scripts'))
from run_no_cost_tests import isolated_environment
op=sys.argv[1]; batch=Path(sys.argv[2]).resolve()
base=(ROOT/'artifacts/zhixue-qa').resolve()
if batch.parent != base or not (batch/'batch.json').is_file():
    raise RuntimeError('Invalid isolated batch')
if op=='run':
    attempt=Path(sys.argv[3]).resolve()
    if attempt.parent!=batch: raise RuntimeError('Invalid attempt')
    shutil.copy2(batch/'runtime.sqlite',attempt/'runtime.sqlite')
    shutil.copy2(batch/'secrets.json',attempt/'secrets.json')
    request=json.loads((attempt/'request.json').read_text())
    env=isolated_environment(attempt,[15187,18206])
    env['QA_REQUEST']=str(attempt/'request.json')
    env['JWT_SECRET_KEY']=json.loads((batch/'secrets.json').read_text())['jwt']
    code=subprocess.call([sys.executable,'tests/fixtures/qa_runtime.py'],cwd=ROOT,env=env)
    report=attempt/'results.json'
    if report.exists():
        data=json.loads(report.read_text(encoding='utf-8'))
        stats=data.get('stats',{})
        summary={'exit_code':code,'passed':stats.get('expected',0),'failed':stats.get('unexpected',0),'skipped':stats.get('skipped',0),'duration_ms':stats.get('duration'),'controlled_failure':request['controlled_failure']}
    else: summary={'exit_code':code,'state':'ENVIRONMENT_ERROR','failed':1}
    (attempt/'summary.json').write_text(json.dumps(summary),encoding='utf-8')
    sys.exit(code)
secret=batch/'secrets.json'
if not secret.exists():secret.write_text(json.dumps({'jwt':secrets.token_urlsafe(40),'password':secrets.token_urlsafe(24)}))
env=isolated_environment(batch)
env['JWT_SECRET_KEY']=json.loads(secret.read_text())['jwt']
sys.exit(subprocess.call([sys.executable,'tests/fixtures/qa_data.py',op],cwd=ROOT,env=env))

