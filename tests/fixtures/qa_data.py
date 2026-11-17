"""Isolated QA fixtures; API creation evidence is distinct from synthetic history."""
import os,json,sys
from pathlib import Path
from datetime import datetime,timedelta
assert os.environ.get('NO_COST_GUARD_ACTIVE')=='1'
from common.db.bootstrap import ensure_database_schema
from common.db.session import SessionLocal
from common.models.learning import User,KnowledgePoint,Exercise,AnswerRecord,StudyActivity
from common.security.auth import hash_password
from services.user_service.app.main import app as user_app
from services.teacher_service.app.main import app as teacher_app
from fastapi.testclient import TestClient
from sqlalchemy import text
root=Path(os.environ['KNOWLEDGE_RUNTIME_ROOT'])
secret=json.loads((root/'secrets.json').read_text());password=secret['password']
ensure_database_schema()
u=TestClient(user_app);t=TestClient(teacher_app)
def call(client,method,url,token=None,data=None):
    r=getattr(client,method)(url,headers={'Authorization':'Bearer '+token} if token else {},**({'json':data} if data is not None else {}))
    if r.status_code>=400: raise RuntimeError(f'{method} {url}: {r.status_code}')
    return r.json()
def login(name):return call(u,'post','/users/login',data={'username':name,'password':password})['access_token']
names={'admin':['navigation-admin','qa-admin-2'],'teacher':['navigation-teacher','qa-teacher-2','qa-teacher-3'],'student':['navigation-student']+[f'qa-student-{i}' for i in range(2,11)]}
op=sys.argv[1]
if op=='users':
    with SessionLocal() as db:
        if not db.query(User).filter_by(username='navigation-admin').first():
            db.add(User(username='navigation-admin',role='admin',password_hash=hash_password(password),is_active=True));db.commit()
    token=login('navigation-admin');created=[]
    with SessionLocal() as db:existing={x.username for x in db.query(User).all()}
    for role,values in names.items():
        for name in values:
            if name not in existing:
                call(u,'post','/users',token,{'username':name,'password':password,'role':role})
                created.append({'username':name,'role':role,'creation':'real API'})
    result={'counts':{r:len(n) for r,n in names.items()},'bootstrap_admin':1,'created_via_api':created}
elif op=='seed':
    if (root/'seed.json').exists():print('Already seeded');sys.exit(0)
    classes=[]
    for i,teacher in enumerate(names['teacher']):
        token=login(teacher)
        cls=call(t,'post','/teacher/classes',token,{'name':f'QA班级{i+1}','subject':['数学','物理','英语'][i],'teacher_name':teacher})['data']
        members=[]
        for j,student in enumerate(names['student']):
            if j%3==i:
                st=login(student)
                call(t,'post','/teacher/students/me/classes/join',st,{'invite_code':cls['invite_code']})
                call(t,'post','/learning/checkin/daily',st,{'goal':'QA目标','reflection':'隔离测试'})
                members.append(student)
        call(t,'post','/teacher/teaching-scopes',token,{'class_id':cls['id'],'knowledge_points':[f'QA知识点{i+1}'],'learning_direction':'掌握本课核心概念','courseware_title':f'QA课程{i+1}','courseware_content':'隔离测试材料，不是 AI 生成结果'})
        assignment=call(t,'post','/teacher/homework/assign',token,{'class_id':cls['id'],'title':f'QA任务{i+1}','description':'完成本课自查'})['data']
        classes.append({'id':cls['id'],'course_id':cls.get('course_id'),'students':members,'task_id':assignment['id']})
    with SessionLocal() as db:
        for i,name in enumerate(names['student']):
            user=db.query(User).filter_by(username=name).one()
            point=KnowledgePoint(name=f'QA练习知识点{i%3+1}');db.add(point);db.flush()
            exercise=Exercise(knowledge_point_id=point.id,type='choice',content='1+1=?',answer='2');db.add(exercise);db.flush()
            db.add(AnswerRecord(user_id=user.id,exercise_id=exercise.id,user_answer='2',is_correct=True,evaluation_json={'source':'SYNTHETIC_HISTORY','score':100}))
            start=datetime(2026,1,1,8,0)+timedelta(minutes=i)
            db.add(StudyActivity(user_id=user.id,started_at=start,ended_at=start+timedelta(seconds=30),page='qa-fixture'))
        db.commit()
    result={'classes':classes,'creation':'class/course/task/plan/enrollment/checkin via real API','synthetic_history':['exercise','answer score','study activity'],'ai':'not called'}
elif op=='verify':
    with SessionLocal() as db:
        counts={r:db.query(User).filter_by(role=r).count() for r in names}
        violations=db.execute(text('PRAGMA foreign_key_check')).fetchall()
        tables=['courses','classrooms','class_enrollments','assignments','learning_paths','answer_records','study_activities']
        available=set(db.execute(text("SELECT name FROM sqlite_master WHERE type='table'")).scalars())
        counts_by_table={name:db.execute(text('SELECT count(*) FROM '+name)).scalar() for name in tables if name in available}
        assert counts=={'admin':2,'teacher':3,'student':10},counts
        assert not violations,violations
        assert counts_by_table.get('learning_paths',0)>=10
        assert counts_by_table.get('answer_records',0)==10
        assert counts_by_table['classrooms']==3
        assert counts_by_table['class_enrollments']==10
        assert counts_by_table['courses']==3
    result={'role_counts':counts,'foreign_key_violations':len(violations),'table_counts':counts_by_table,'valid':True}
else:raise RuntimeError('Unsupported operation')
(root/(op+'.json')).write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')

