"""审核边界、权限、版本、PDF与完整事务链路的隔离测试。"""
import io
from datetime import date
from decimal import Decimal
from types import SimpleNamespace
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool
import main
from backend.core.database import get_db
from backend.core.deps import get_current_user
from backend.crud import permission
from backend.api.v1.endpoints.receptions import router
from backend.models.reception import ReceptionClaim,ReceptionFile,ReceptionPage,ReceptionAudit,ReceptionEvent,ReceptionWine,ReceptionAIJob
from backend.models.wildlife import WildlifeEntry, WildlifeChange
from backend.api.v1.endpoints.wildlife import router as wildlife_router
from backend.api.v1.endpoints.reception_wines import router as reception_wines_router
from backend.schemas.reception import ClaimInfo,Application,Menu,Invoice
from backend.services.reception_engine import audit
from backend.services.reception_rules import CATALOG,next_month
from backend.services.reception_documents import inspect_file,render_page
from backend.services.menu_recognition import MenuError


@pytest.fixture(autouse=True)
def isolated_wildlife_provider(monkeypatch):
    from backend.services import wildlife_ai
    async def offline(payload):
        raise ValueError('isolated_test')
    monkeypatch.setattr(wildlife_ai, 'request_decisions', offline)


def page(kind,data,id=1,reviewed=True,group='1'):
    return dict(id=id,kind=kind,data=data,reviewed=reviewed,active=True,group=group,filename='test.png',page_number=1)


def sample():
    info=ClaimInfo(entity='测试公司',reception_date='2026-06-11',submitted_on='2026-06-18',amount='2978',actual_diners=12,
                   external_alcohol='0',stock_alcohol='no',approvals_confirmed=True,independent_events=1,recipient_type='eligible',
                   venue='测试饭店',venue_type='designated',verification_basis='测试依据',special_required='no').model_dump(mode='json')
    app=Application(number='A1',submitted_at='2026-06-10T09:00:00',reception_date='2026-06-11',dining_time='19:00',meal='dinner',
                    guests=10,hosts=2,level='C',budget='3200',budget_scope='meal',uses_alcohol='no',readable='yes',belongs='yes').model_dump(mode='json')
    amounts=[68,68,128,88,168,258,168,228,258,158,178,268,178,138,182,168,158,118]
    menu=Menu(restaurant='测试饭店',stamp='测试饭店',dining_date='2026-06-11',dining_time='19:00',meal='dinner',diners=12,diners_scope='total',total='2978',discount='0',
              items=[dict(name=f'菜品{i}',amount=v,unit_price=v,quantity=1,unit='份',amount_confirmed=True,risk='none',alcohol_type='none') for i,v in enumerate(amounts)],readable='yes',belongs='yes').model_dump(mode='json')
    invoice=Invoice(number='I1',issued_on='2026-06-11',buyer='测试公司',seller='测试饭店',net='2948.51',tax='29.49',total='2978',signature_count=0,readable='yes',belongs='yes').model_dump(mode='json')
    return info,[page('application',app),page('menu',menu,2),page('invoice',invoice,3)]


def rule(results,code): return [r for r in results if r['rule']==code]


def test_sample_totals_and_missing_signatures():
    info,pages=sample(); r=audit(info,pages,[],material=True)
    for code in ('F03','F04','F05','F06','F07','F08','P04','AP07','R02','I01','I02'):
        assert all(x['status']=='pass' for x in rule(r,code)), (code,rule(r,code))
    assert rule(r,'I04')[0]['status']=='issue'
    assert all(x['status']=='review' for x in rule(r,'F02'))  # no guessed quantities
    from backend.services.reception_application_rules import LEGACY_APPLICATION_RULES
    assert {x['rule'] for x in r} == (set(CATALOG) - LEGACY_APPLICATION_RULES) | {f'AP{n:02}' for n in range(1,14)}


@pytest.mark.parametrize('dining,submitted,expected',[
    ('16:59','2026-06-11T08:00','issue'),('16:59','2026-06-10T23:59','pass'),
    ('17:00','2026-06-11T11:59','pass'),('17:00','2026-06-11T12:00','issue'),
    ('19:00','2026-06-10T23:59','pass'),('19:00','2026-06-11T15:00','issue'),
])
def test_application_cutoffs(dining,submitted,expected):
    info,pages=sample(); pages[0]['data'].update(dining_time=dining,approvals=[dict(person='申请人',at=submitted)])
    r=audit(info,pages,[]); code='AP02' if dining<'17:00' else 'AP03'
    assert rule(r,code)[0]['status']==expected


@pytest.mark.parametrize('guests,hosts,expected',[(5,5,'pass'),(6,6,'issue'),(8,6,'pass'),(9,7,'pass'),(10,8,'issue')])
def test_host_floor(guests,hosts,expected):
    info,pages=sample(); pages[0]['data'].update(guests=guests,hosts=hosts)
    assert rule(audit(info,pages,[]),'AP07')[0]['status']==expected


def test_invoice_date_and_money_boundaries():
    info,pages=sample(); pages[2]['data']['issued_on']='2026-06-10'
    assert rule(audit(info,pages,[],material=True),'I01')[0]['status']=='issue'
    pages[2]['data']['issued_on']='2027-06-11'
    assert rule(audit(info,pages,[],material=True),'I01')[0]['status']=='pass'
    pages[1]['data']['items'][0]['amount']='500.00'
    assert rule(audit(info,pages,[],material=True),'F10')[0]['status']=='pass'
    pages[1]['data']['items'][0]['amount']='500.01'
    assert rule(audit(info,pages,[],material=True),'F10')[0]['status']=='issue'
    assert next_month(date(2026,1,31))==date(2026,2,28)
    assert next_month(date(2028,1,31))==date(2028,2,29)


def test_unknowns_policy_and_review_gates():
    info,pages=sample(); info['external_alcohol']=None
    assert rule(audit(info,pages,[]),'F08')[0]['status']=='review'
    info,pages=sample(); info['reception_date']='2025-01-01'
    assert rule(audit(info,pages,[]),'F08')[0]['status']=='review'
    info,pages=sample(); pages[1]['reviewed']=False
    assert rule(audit(info,pages,[],material=True),'F03')[0]['status']=='review'


def test_history_same_person_same_day_and_duplicate_event():
    info,pages=sample(); pages[0]['data']['host_list']=[dict(name='同名',identity='person-1',organization='测试公司')]
    old_info,old_pages=sample(); old_pages[0]['data']['number']='A2'; old_pages[0]['data']['host_list']=pages[0]['data']['host_list']
    old={'id':99,'info':old_info,'pages':old_pages,'decisions':{}}
    assert rule(audit(info,pages,[old]),'H05')[0]['status']=='issue'
    old_pages[0]['data']['number']='A1'
    assert rule(audit(info,pages,[old]),'H05')[0]['status']=='review'


def test_pdf_validation_render_and_limits():
    import fitz
    with fitz.open() as doc:
        doc.new_page(); doc.new_page(); source=doc.tobytes()
    assert inspect_file(source,'test.pdf','application/pdf')==('application/pdf',2)
    assert render_page(source,'application/pdf',2).startswith(b'\x89PNG')
    with pytest.raises(MenuError): inspect_file(b'%PDF-broken','test.pdf','application/pdf')


def test_group_diners_alcohol_and_timezone():
    from backend.services.reception_material_rules import review_material
    info,pages=sample()
    pages[1]['data'].update(diners=6,diners_scope='group')
    import copy
    other=copy.deepcopy(pages[1]); other.update(id=4,group='2'); pages.append(other)
    assert all(r['status']=='pass' for r in rule(review_material('menu',info,pages),'P04'))
    other['data']['diners']=5
    assert any(r['status']=='issue' for r in rule(review_material('menu',info,pages),'P04'))
    info,pages=sample()
    pages[0]['data'].update(uses_alcohol='yes',alcohol_items=[dict(name='测试白酒',specification='500ml',quantity='2')])
    pages[1]['data']['items'].append(dict(name='测试白酒',specification='500ml',quantity='2',alcohol_type='white',risk='none',bottle_price='500',bottle_ml='500',price_is_sale=True))
    wines=[dict(id=1,name='测试白酒',specification='500ml',kind='white',bottle_ml='500',bottle_price='500',enabled=True)]
    r=audit(info,pages,[],wines=wines)
    assert rule(r,'C10')[0]['status']=='pass'
    assert all(f['status'] in ('pass','na') for f in rule(r,'C07')+rule(r,'C08'))
    pages[1]['data']['items'][-1]['alcohol_type']='other'
    assert all(f['status'] in ('pass','na') for f in rule(audit(info,pages,[],wines=wines),'C09'))
    assert Application(submitted_at='2026-06-10T01:00:00Z').submitted_at.hour==9
    info,pages=sample(); pages[0]['data']['hosts']=0
    assert rule(audit(info,pages,[]),'AP04')[0]['status']=='issue'


class AsyncFacade:
    def __init__(self,session): self.session=session
    def add(self,value): self.session.add(value)
    def __getattr__(self,name):
        async def call(*args,**kwargs): return getattr(self.session,name)(*args,**kwargs)
        return call


@pytest.fixture
def client(monkeypatch):
    engine=create_engine('sqlite://',poolclass=StaticPool,connect_args={'check_same_thread':False})
    for model in (ReceptionClaim,ReceptionFile,ReceptionPage,ReceptionAudit,ReceptionEvent,ReceptionWine,ReceptionAIJob,WildlifeEntry,WildlifeChange): model.__table__.create(engine)
    from backend.models.user import User
    User.__table__.create(engine)
    with engine.begin() as connection:
        connection.execute(User.__table__.insert().values(id=1, username='ai-test', password_hash='test', is_active=True, is_admin=False))
    actor=SimpleNamespace(id=1,is_admin=False); grants={'reception:view','reception:manage'}
    async def perms(_db,_id): return list(grants)
    async def db_dependency():
        with Session(engine,expire_on_commit=False) as session:
            try: yield AsyncFacade(session); session.commit()
            except Exception: session.rollback(); raise
    app=FastAPI(); app.include_router(router); app.include_router(wildlife_router); app.include_router(reception_wines_router); app.dependency_overrides[get_db]=db_dependency; app.dependency_overrides[get_current_user]=lambda:actor
    monkeypatch.setattr(permission,'get_user_permissions',perms)
    from contextlib import asynccontextmanager
    @asynccontextmanager
    async def ai_session():
        with Session(engine,expire_on_commit=False) as session:
            try: yield AsyncFacade(session); session.commit()
            except Exception: session.rollback(); raise
    from backend.services import reception_ai_worker
    from backend.schemas.reception_ai import AIResult
    async def provider(payload): return AIResult(summary='未发现新增疑点', findings=[], limitations=[]), {'model':'mock'}
    monkeypatch.setattr(reception_ai_worker,'request_review',provider)
    with TestClient(app) as test:
        test.ai_session = ai_session
        yield test,actor,grants
    engine.dispose()


def test_api_upload_revisions_audit_and_authorization(client):
    test,actor,grants=client
    r=test.post('/api/v1/receptions',json={}); assert r.status_code==201,r.text
    claim=r.json(); root=f'/api/v1/receptions/{claim["id"]}'
    image=io.BytesIO(); Image.new('RGB',(20,20),'white').save(image,format='PNG')
    r=test.post(root+'/files',data={'version':1,'kind':'menu'},files={'file':('../menu.png',image.getvalue(),'image/png')})
    assert r.status_code==201,r.text
    uploaded=r.json(); p=uploaded['pages'][0]; assert p['filename']=='menu.png'
    assert test.get(root+f'/pages/{p["id"]}/image').status_code==200
    assert test.put(root,json={'version':1,'info':{}}).status_code==409
    r=test.post(root+'/audits',json={'version':2}); assert r.status_code==409,r.text
    assert r.json()['detail']['code']=='AI_REVIEW_REQUIRED'
    assert test.post(root+'/confirmation',json={'version':2}).status_code==409
    assert test.post(root+'/completion',json={'version':2}).status_code==409
    r=test.put(root,json={'version':2,'info':{'department':'测试'}}); assert r.status_code==200
    assert r.json()['materials_confirmed'] is False
    assert test.post(root+'/decisions',json={'version':3,'finding_key':'M01','outcome':'explained','note':'说明'}).status_code==409
    actor.id=2
    assert test.post(root+'/confirmation',json={'version':3}).status_code==404
    assert test.get(root).status_code==404
    assert test.get(root+f'/pages/{p["id"]}/image').status_code==404
    assert test.get('/api/v1/receptions').json()['total']==0
    actor.id=1; grants.remove('reception:manage')
    assert test.post(root+'/audits',json={'version':3}).status_code==403
    assert test.post(root+'/confirmation',json={'version':3}).status_code==403


def test_duplicates_and_bad_fields(client):
    test,_,_=client; claim=test.post('/api/v1/receptions',json={}).json(); root=f'/api/v1/receptions/{claim["id"]}'
    image=io.BytesIO(); Image.new('RGB',(20,20)).save(image,format='PNG')
    args={'data':{'version':1,'kind':'menu'},'files':{'file':('a.png',image.getvalue(),'image/png')}}
    value=test.post(root+'/files',**args).json(); args['data']['version']=2
    assert test.post(root+'/files',**args).status_code==409
    p=value['pages'][0]
    assert test.put(root+f'/pages/{p["id"]}',json={'version':2,'kind':'menu','data':{'items':[{'name':'鱼','amount':'NaN'}]}}).status_code==422


def test_wildlife_dictionary_changes_invalidate_menu_review(client, monkeypatch):
    test, _, grants = client
    info, pages = sample()
    claim = test.post('/api/v1/receptions', json=info).json()
    root = f'/api/v1/receptions/{claim["id"]}'
    data = pages[1]['data']
    data['items'][0]['name'] = '烤禾花雀'
    image = io.BytesIO(); Image.new('RGB', (20, 20)).save(image, format='PNG')
    response = test.post(root + '/files', data={'version': claim['version'], 'kind': 'menu'}, files={'file': ('menu.png', image.getvalue(), 'image/png')})
    assert response.status_code == 201, response.text
    claim = response.json(); target = claim['pages'][0]
    response = test.put(root + f'/pages/{target["id"]}', json={'version': claim['version'], 'kind': 'menu', 'data': data, 'reviewed': True})
    assert response.status_code == 200, response.text
    claim = response.json()
    response = test.post(root + '/materials/menu/reviews', json={'version': claim['version']})
    assert response.status_code == 200, response.text
    before = response.json()['material_reviews']['menu']
    assert not before['stale']
    assert any(f['rule'] == 'C02' and f['status'] == 'review' for f in before['findings'])
    from backend.services import wildlife_ai
    with monkeypatch.context() as changed_prompt:
        changed_prompt.setattr(wildlife_ai, 'PROMPT_VERSION', 'next-version')
        assert test.get(root).json()['material_reviews']['menu']['stale']
    assert not test.get(root).json()['material_reviews']['menu']['stale']
    grants.add('reception:manage')
    term = next(e for e in test.get('/api/v1/wildlife-terms').json() if e['id'] == 'bunting')
    term['enabled'] = False
    assert test.put('/api/v1/wildlife-terms/bunting', json=term).status_code == 200
    assert test.get(root).json()['material_reviews']['menu']['stale']
    response = test.post(root + '/materials/menu/reviews', json={'version': claim['version']})
    assert response.status_code == 200, response.text
    after = response.json()['material_reviews']['menu']
    assert not after['stale']
    assert all(f['status'] == 'pass' for f in after['findings'] if f['rule'] == 'C02')


def test_completed_review_and_edit_invalidates_it(client):
    test,_,_=client; info,pages=sample()
    pages[0]['data']['approvals']=[dict(node='负责人',person='审批人',at='2026-06-10T12:00:00',approved='yes',required=True)]
    pages[0]['data'].update(estimated_meal_amount='2978', estimated_alcohol_amount='0', estimated_total_amount='2978', actual_meal_amount='2978',
        guest_list=[dict(name=f'客人{i}', organization='测试单位') for i in range(10)],
        host_list=[dict(name=f'陪同{i}', position='职员') for i in range(2)])
    claim=test.post('/api/v1/receptions',json=info).json(); root=f'/api/v1/receptions/{claim["id"]}'
    for index,p in enumerate(pages):
        image=io.BytesIO(); Image.new('RGB',(20,20),(index,0,0)).save(image,format='PNG')
        r=test.post(root+'/files',data={'version':claim['version'],'kind':p['kind']},files={'file':('test.png',image.getvalue(),'image/png')})
        assert r.status_code==201,r.text
        claim=r.json(); target=claim['pages'][-1]
        r=test.put(root+f'/pages/{target["id"]}',json={'version':claim['version'],'kind':p['kind'],'data':p['data'],'reviewed':True})
        assert r.status_code==200,r.text
        claim=r.json()
    assert test.post(root+'/audits',json={'version':claim['version']}).status_code==409
    claim=finish_material_reviews(test,root,claim)
    r=test.post(root+'/confirmation',json={'version':claim['version']}); assert r.status_code==200,r.text
    assert r.json()['materials_confirmed'] is True and r.json()['status']=='ready'
    assert not r.json()['audits']
    assert test.post(root+'/confirmation',json={'version':claim['version']-1}).status_code==409
    r=run_ai_review(test,root,claim); assert r.status_code==200,r.text
    claim=r.json()
    for finding in claim['audits'][0]['findings']:
        if finding['status'] in ('pass','na'): continue
        outcome='limited' if finding['limitation'] else 'confirmed' if finding['status']=='issue' else 'explained'
        r=test.post(root+'/decisions',json={'version':claim['version'],'finding_key':finding['key'],'outcome':outcome,'note':'已对照测试原件核实'})
        assert r.status_code==200,r.text
    claim=run_ai_review(test,root,test.get(root).json()).json()
    r=test.post(root+'/completion',json={'version':claim['version']}); assert r.status_code==200,r.text
    assert r.json()['status']=='completed'
    info['approvals_confirmed']=False
    r=test.put(root,json={'version':claim['version'],'info':info}); assert r.status_code==200
    assert r.json()['stale'] and r.json()['status']=='review'
    assert not r.json()['materials_confirmed']
    # The obsolete approvals_confirmed flag no longer invalidates application review.
    assert run_ai_review(test,root,r.json()).status_code==200


def test_attachment_summary_does_not_change_source_or_manual_values():
    from backend.services.reception_intake import merge_info,confirmation_issues
    info,pages=sample()
    pages[0]['data'].update(department='来源部门',organization='来源单位')
    pages[1]['data']['diners']=11  # Preserve disagreement with application 12.
    empty=ClaimInfo().model_dump(mode='json')
    summary,origins=merge_info(empty,None,pages)
    assert summary['actual_diners']==11 and pages[0]['data']['guests']==10
    assert summary['amount']=='2978' and summary['department']=='来源部门'
    assert summary['submitted_on'] is None and summary['external_alcohol'] is None
    summary['department']='人工部门'; origins['department']['mode']='manual'
    pages[0]['data']['department']='新版部门'
    summary,origins=merge_info(summary,origins,pages)
    assert summary['department']=='人工部门'
    pages[1]['active']=False
    summary,origins=merge_info(summary,origins,pages)
    assert summary['actual_diners'] is None and summary['reception_date'] is None
    assert '请上传菜单' in confirmation_issues(summary,pages)
    pages[1]['active']=True
    summary['stock_alcohol']='no'
    assert confirmation_issues(summary,pages)==[]  # Business disagreement doesn't block filing.
    import copy
    duplicate=copy.deepcopy(pages[2]); duplicate['id']=4
    summary,origins=merge_info(empty,None,pages+[duplicate])
    assert summary['amount'] is None and origins['amount']['conflict']


def test_recognition_summary_and_reconfirmation(client,monkeypatch):
    from backend.services import reception_documents
    test,_,_=client
    _,pages=sample()
    claim=test.post('/api/v1/receptions',json={}).json(); root=f'/api/v1/receptions/{claim["id"]}'
    for index,p in enumerate(pages):
        image=io.BytesIO(); Image.new('RGB',(20,20),(index+20,0,0)).save(image,format='PNG')
        claim=test.post(root+'/files',data={'version':claim['version'],'kind':p['kind']},files={'file':('a.png',image.getvalue(),'image/png')}).json()
        target=claim['pages'][-1]
        async def extract(*args): return p['kind'],p['data']
        monkeypatch.setattr(reception_documents,'extract',extract)
        r=test.post(root+f'/pages/{target["id"]}/recognitions',json={'version':claim['version']}); assert r.status_code==200,r.text
        claim=r.json()
        assert not claim['pages'][-1]['reviewed']
        assert test.post(root+'/confirmation',json={'version':claim['version']}).status_code==409
        claim=test.put(root+f'/pages/{target["id"]}',json={'version':claim['version'],'kind':p['kind'],'data':p['data'],'reviewed':True}).json()
    assert claim['info']['amount']=='2978' and claim['info']['actual_diners']==12
    info=claim['info']; info['stock_alcohol']='no'
    claim=test.put(root,json={'version':claim['version'],'info':info}).json()
    claim=finish_material_reviews(test,root,claim)
    r=test.post(root+'/confirmation',json={'version':claim['version']}); assert r.status_code==200,r.text
    confirmed=r.json(); count=len(confirmed['events'])
    assert len(test.post(root+'/confirmation',json={'version':claim['version']}).json()['events'])==count
    assert run_ai_review(test,root,claim).status_code==200
    last=claim['pages'][-1]
    claim=test.post(root+f'/pages/{last["id"]}/recognitions',json={'version':claim['version']}).json()
    assert not claim['materials_confirmed'] and claim['stale']
    assert test.post(root+'/confirmation',json={'version':claim['version']}).status_code==409


def finish_material_reviews(test,root,claim):
    for kind in ('application','invoice','menu','alcohol'):
        payload={'version':claim['version']}
        if kind=='alcohol': payload['skip_reason']='本次不涉及'
        r=test.post(root+f'/materials/{kind}/reviews',json=payload)
        assert r.status_code==200,r.text
        claim=r.json()
    return claim


def test_per_material_independence_and_saved_opinions(client):
    test,actor,grants=client; info,pages=sample()
    claim=test.post('/api/v1/receptions',json={}).json(); root=f'/api/v1/receptions/{claim["id"]}'
    assert test.post(root+'/materials/application/reviews',json={'version':1,'skip_reason':'跳过'}).status_code==409
    for index,p in enumerate(pages):
        image=io.BytesIO(); Image.new('RGB',(20,20),(index+40,0,0)).save(image,format='PNG')
        claim=test.post(root+'/files',data={'version':claim['version'],'kind':p['kind']},files={'file':('a.png',image.getvalue(),'image/png')}).json()
        target=claim['pages'][-1]
        assert test.post(root+f'/materials/{p["kind"]}/reviews',json={'version':claim['version']}).status_code==409
        claim=test.put(root+f'/pages/{target["id"]}',json={'version':claim['version'],'kind':p['kind'],'data':p['data'],'reviewed':True}).json()
        r=test.post(root+f'/materials/{p["kind"]}/reviews',json={'version':claim['version']}); assert r.status_code==200,r.text
        claim=r.json(); review=claim['material_reviews'][p['kind']]
        assert review['opinion'] and not review['stale'] and not claim['audits']
        assert not any(f['rule']=='H05' or (f['rule']=='P04' and p['kind']!='menu') for f in review['findings'])
        if p['kind']=='invoice': assert {f['rule'] for f in review['findings']}=={'M05','I01','I04','I05','I09','I10'}
        if index:
            assert not claim['material_reviews']['application']['stale']
    assert test.post(root+'/audits',json={'version':claim['version']}).status_code==409
    for kind in ('alcohol','supplement'):
        claim=test.post(root+f'/materials/{kind}/reviews',json={'version':claim['version'],'skip_reason':'本次不涉及'}).json()
        assert claim['material_reviews'][kind]['skipped']
    claim=test.post(root+'/materials/menu/reviews',json={'version':claim['version']}).json()
    assert claim['overall_issues']==[]
    r=run_ai_review(test,root,claim); assert r.status_code==200,r.text
    claim=r.json(); assert len(claim['audits'])==1 and 'AI复审' in claim['audits'][0]['opinion']
    invoice=claim['material_reviews']['invoice']; note_url=root+'/materials/invoice/note'
    r=test.put(note_url,json={'version':claim['version'],'review_id':invoice['id'],'note':'双签待补充'}); assert r.status_code==200,r.text
    assert r.json()['material_reviews']['invoice']['note']=='双签待补充'
    actor.id=2
    assert test.post(root+'/materials/invoice/reviews',json={'version':claim['version']}).status_code==404
    actor.id=1; grants.remove('reception:manage')
    assert test.post(root+'/materials/invoice/reviews',json={'version':claim['version']}).status_code==403
    grants.add('reception:manage')
    target=next(p for p in claim['pages'] if p['kind']=='menu'); target['data']['items'][0]['amount']='600'
    claim=test.put(root+f'/pages/{target["id"]}',json={'version':claim['version'],'kind':'menu','data':target['data'],'reviewed':True}).json()
    assert claim['material_reviews']['menu']['stale'] and not claim['material_reviews']['invoice']['stale']
    assert claim['stale']
    assert test.post(root+'/audits',json={'version':claim['version']}).status_code==409
    claim=test.post(root+'/materials/menu/reviews',json={'version':claim['version']}).json()
    assert not claim['material_reviews']['menu']['stale']
    assert claim['material_reviews']['alcohol']['stale']
    claim=test.post(root+'/materials/alcohol/reviews',json={'version':claim['version'],'skip_reason':'本次未领用公司酒水'}).json()
    assert run_ai_review(test,root,claim).status_code==200


def test_confirm_all_application_pages_is_scoped_and_atomic(client,monkeypatch):
    from backend.services import reception_documents
    test,actor,grants=client
    _,sample_pages=sample()
    async def extract(*args):
        return 'application',dict(sample_pages[0]['data'],belongs='no')
    monkeypatch.setattr(reception_documents,'extract',extract)
    claim=test.post('/api/v1/receptions',json={}).json()
    root=f'/api/v1/receptions/{claim["id"]}'
    url=root+'/materials/application/reviews'
    assert test.post(url,json={'version':claim['version'],'confirm_all':True}).status_code==409
    for index,kind in enumerate(('application','application','application','invoice')):
        image=io.BytesIO(); Image.new('RGB',(20,20),(index+80,0,0)).save(image,format='PNG')
        claim=test.post(root+'/files',data={'version':claim['version'],'kind':kind},files={'file':('a.png',image.getvalue(),'image/png')}).json()
    first,second,inactive,invoice=claim['pages']
    claim=test.put(root+f'/pages/{inactive["id"]}',json={'version':claim['version'],'kind':'application','data':inactive['data'],'active':False}).json()
    claim=test.post(root+f'/pages/{first["id"]}/recognitions',json={'version':claim['version']}).json()
    # The unrecognized second page blocks the entire confirmation; no first-page partial commit.
    assert test.post(url,json={'version':claim['version'],'confirm_all':True}).status_code==409
    unchanged=test.get(root).json()
    assert unchanged['version']==claim['version'] and not any(p['reviewed'] for p in unchanged['pages'])
    claim=test.post(root+f'/pages/{second["id"]}/recognitions',json={'version':claim['version']}).json()
    version=claim['version']
    assert test.post(url,json={'version':version-1,'confirm_all':True}).status_code==409
    actor.id=2
    assert test.post(url,json={'version':version,'confirm_all':True}).status_code==404
    actor.id=1; grants.remove('reception:manage')
    assert test.post(url,json={'version':version,'confirm_all':True}).status_code==403
    grants.add('reception:manage')
    response=test.post(url,json={'version':version,'confirm_all':True})
    assert response.status_code==200,response.text
    result=response.json()
    assert result['version']==version+1
    assert [p['reviewed'] for p in result['pages']]==[True,True,False,False]
    assert all(p['data']['belongs']=='no' for p in result['pages'][:2])
    assert not result['material_reviews']['application']['stale']
    assert result['material_reviews']['application']['opinion']
    assert any(e['action']=='一并确认申请单全部有效页' for e in result['events'])
    assert test.post(root+'/materials/invoice/reviews',json={'version':result['version'],'confirm_all':True}).status_code==422


def test_merged_application_save_is_atomic_and_scoped(client):
    test,actor,grants=client
    claim=test.post('/api/v1/receptions',json={}).json(); root=f'/api/v1/receptions/{claim["id"]}'
    for index in range(2):
        image=io.BytesIO(); Image.new('RGB',(20,20),(index+120,0,0)).save(image,format='PNG')
        claim=test.post(root+'/files',data={'version':claim['version'],'kind':'application'},files={'file':('app.png',image.getvalue(),'image/png')}).json()
    payload={'version':claim['version'],'pages':[{'id':p['id'],'data':dict(p['data'],department='合并部门')} for p in claim['pages']]}
    url=root+'/application-pages'
    bad={'version':claim['version'],'pages':[payload['pages'][0]]}
    assert test.put(url,json=bad).status_code==409
    invalid={'version':claim['version'],'pages':[payload['pages'][0],{'id':claim['pages'][1]['id'],'data':{'guests':-1}}]}
    assert test.put(url,json=invalid).status_code==422
    unchanged=test.get(root).json()
    assert unchanged['version']==claim['version'] and all(p['data']['department']=='' for p in unchanged['pages'])
    actor.id=2
    assert test.put(url,json=payload).status_code==404
    actor.id=1; grants.remove('reception:manage')
    assert test.put(url,json=payload).status_code==403
    grants.add('reception:manage')
    response=test.put(url,json=payload); assert response.status_code==200,response.text
    saved=response.json()
    assert saved['version']==claim['version']+1
    assert all(p['data']['department']=='合并部门' and not p['reviewed'] for p in saved['pages'])
    assert all(p['original'] is None for p in saved['pages'])
    assert test.put(url,json=payload).status_code==409


def test_delete_whole_attachment_and_reupload(client):
    import fitz
    test,actor,grants=client
    with fitz.open() as pdf:
        pdf.new_page(); pdf.new_page(); content=pdf.tobytes()
    claim=test.post('/api/v1/receptions',json={}).json(); root=f'/api/v1/receptions/{claim["id"]}'
    claim=test.post(root+'/files',data={'version':claim['version'],'kind':'application'},files={'file':('wrong.pdf',content,'application/pdf')}).json()
    file_id=claim['pages'][0]['file_id']; url=root+f'/files/{file_id}'
    for p in claim['pages']:
        claim=test.put(root+f'/pages/{p["id"]}',json={'version':claim['version'],'kind':'application','reviewed':True,'data':dict(p['data'],department='错传部门',readable='yes',belongs='yes')}).json()
    claim=test.post(root+'/materials/application/reviews',json={'version':claim['version']}).json()
    version=claim['version']
    assert test.delete(url,params={'version':version-1}).status_code==409
    actor.id=2
    assert test.delete(url,params={'version':version}).status_code==404
    actor.id=1; grants.remove('reception:manage')
    assert test.delete(url,params={'version':version}).status_code==403
    grants.add('reception:manage')
    other=test.post('/api/v1/receptions',json={}).json()
    assert test.delete(f'/api/v1/receptions/{other["id"]}/files/{file_id}',params={'version':other['version']}).status_code==404
    assert test.delete(url,params={'version':version}).status_code==204
    deleted=test.get(root).json()
    assert len(deleted['pages'])==2 and not any(p['active'] for p in deleted['pages'])
    assert deleted['version']==version+1 and deleted['material_reviews']['application']['stale']
    assert deleted['info']['department']!='错传部门'
    assert any(e['action']=='删除附件' for e in deleted['events'])
    # Already deleted is idempotent; same file can now be uploaded in its correct category.
    assert test.delete(url,params={'version':deleted['version']}).status_code==204
    response=test.post(root+'/files',data={'version':deleted['version'],'kind':'menu'},files={'file':('right.pdf',content,'application/pdf')})
    assert response.status_code==201,response.text
    current=response.json()
    assert len([p for p in current['pages'] if p['active'] and p['kind']=='menu'])==2
    menus=[p for p in current['pages'] if p['active'] and p['kind']=='menu']
    assert [p['group'] for p in menus]==['1','2']
    assert test.post(root+'/files',data={'version':current['version'],'kind':'menu'},files={'file':('right.pdf',content,'application/pdf')}).status_code==409
    second=menus[1]
    response=test.put(root+f'/pages/{second["id"]}',json={'version':current['version'],'kind':'menu','group':'1','data':second['data'],'reviewed':False})
    assert response.status_code==200,response.text
    current=response.json()
    assert [p['group'] for p in current['pages'] if p['active'] and p['kind']=='menu']==['1','1']
    with fitz.open() as pdf:
        pdf.new_page(); extra=pdf.tobytes()
    response=test.post(root+'/files',data={'version':current['version'],'kind':'menu'},files={'file':('extra.pdf',extra,'application/pdf')})
    assert response.status_code==201,response.text
    assert [p['group'] for p in response.json()['pages'] if p['active'] and p['kind']=='menu']==['1','1','3']


def test_estimated_alcohol_amount_nullable_validation_and_persistence(client):
    from pydantic import ValidationError
    assert Application().estimated_alcohol_amount is None
    assert Application(estimated_alcohol_amount='0').estimated_alcohol_amount==0
    for invalid in ('-1','1.001','not money'):
        with pytest.raises(ValidationError): Application(estimated_alcohol_amount=invalid)
    test,_,_=client
    config=test.get('/api/v1/receptions/configuration').json()
    assert config['documents']['application']['properties']['estimated_alcohol_amount']['title']=='预计酒水总金额'
    claim=test.post('/api/v1/receptions',json={}).json(); root=f'/api/v1/receptions/{claim["id"]}'
    image=io.BytesIO(); Image.new('RGB',(20,20),'white').save(image,format='PNG')
    claim=test.post(root+'/files',data={'version':claim['version'],'kind':'application'},files={'file':('app.png',image.getvalue(),'image/png')}).json()
    target=claim['pages'][0]
    for amount in ('1200.50','0',None):
        data=dict(target['data'],estimated_alcohol_amount=amount)
        response=test.put(root+'/application-pages',json={'version':claim['version'],'pages':[{'id':target['id'],'data':data}]})
        assert response.status_code==200,response.text
        claim=response.json(); target=claim['pages'][0]
        assert target['data']['estimated_alcohol_amount']==amount
        assert test.get(root).json()['pages'][0]['data']['estimated_alcohol_amount']==amount


@pytest.mark.parametrize('connection_failures',[0,2,3])
def test_application_template_extraction_mapping(client,monkeypatch,connection_failures):
    from backend.services import reception_documents as documents
    test,_,_=client
    extracted=Application(reception_location='西坝',related_process='备案2026-1',department='技术部',applicant='张亮亮',application_date='2026-10-09',
        reception_contact='张亮亮',customer_contact='客户甲',organization='来访公司',accommodation='是',accommodation_budget='800',
        transfer_location='机场',car_rental='租车',car_rental_budget='300',souvenir_name='纪念册',souvenir_count=2,souvenir_budget='100',
        welcome_location='公司',preparation_meeting_room='yes',preparation_photography='no',preparation_minutes='yes',level='employee',
        estimated_meal_amount='600',estimated_alcohol_amount='200',estimated_total_amount='2000',actual_meal_amount='580',
        settlement_department='技术部',alcohol_return='是',alcohol_return_quantity='1',filing_status='已备案',
        alcohol_items=[dict(alcohol_type='白酒',brand='品牌甲',unit_price='100',quantity='2',remark='接待用',amount='200')],
        approvals=[dict(person='审批甲',at='2026-10-09T10:00:00',opinion='同意')],
        filing_records=[dict(person='备案乙',at='2026-10-09T11:00:00',opinion='已统计')]).model_dump(mode='json')
    captured={}; calls=[]
    class FakeClient:
        def __init__(self,**kwargs): pass
        async def __aenter__(self): return self
        async def __aexit__(self,*args): pass
        async def post(self,*args,**kwargs):
            import json
            calls.append(1)
            if len(calls)<=connection_failures: raise documents.httpx.ConnectError('test connection unavailable')
            captured.update(kwargs['json'])
            return SimpleNamespace(raise_for_status=lambda:None,json=lambda:{'choices':[{'finish_reason':'stop','message':{'content':json.dumps({'kind':'application','data':extracted})}}]})
    monkeypatch.setattr(documents.settings,'deepseek_api_key','isolated-test-key')
    monkeypatch.setattr(documents.httpx,'AsyncClient',FakeClient)
    claim=test.post('/api/v1/receptions',json={}).json(); root=f'/api/v1/receptions/{claim["id"]}'
    image=io.BytesIO(); Image.new('RGB',(20,20),'white').save(image,format='PNG')
    claim=test.post(root+'/files',data={'version':claim['version'],'kind':'application'},files={'file':('app.png',image.getvalue(),'image/png')}).json()
    response=test.post(root+f'/pages/{claim["pages"][0]["id"]}/recognitions',json={'version':claim['version']})
    if connection_failures==3:
        assert response.status_code==503,response.text
        assert response.json()['detail']['code']=='RECEPTION_AI_CONNECTION'
        assert len(calls)==3
        saved=test.get(root).json()['pages'][0]
        assert saved['data']==claim['pages'][0]['data'] and saved['original'] is None
        return
    assert response.status_code==200,response.text
    assert len(calls)==connection_failures+1
    data=response.json()['pages'][0]['data']
    for key in ('estimated_meal_amount','estimated_alcohol_amount','estimated_total_amount','actual_meal_amount','application_date','alcohol_items','filing_records'):
        assert data[key]==extracted[key]
    assert data['submitted_at'] is None and data['level']=='employee'
    assert data['approvals'][0]['person']=='审批甲' and data['filing_records'][0]['person']=='备案乙'
    prompt=captured['messages'][0]['content']
    assert '不得用打印时间或领导审批时间代替申请发起时间' in prompt
    assert '不得把字段标签、必填星号或候选选项当作值' in prompt


def test_list_process_number_comes_from_application(client):
    test,_,_=client
    claim=test.post('/api/v1/receptions',json={'number':'旧编号'}).json()
    root=f'/api/v1/receptions/{claim["id"]}'
    image=io.BytesIO(); Image.new('RGB',(20,20),(55,77,99)).save(image,format='PNG')
    claim=test.post(root+'/files',data={'version':claim['version'],'kind':'application'},files={'file':('application.png',image.getvalue(),'image/png')}).json()
    target=claim['pages'][0]
    response=test.put(root+f'/pages/{target["id"]}',json={'version':claim['version'],'kind':'application','data':{'number':'SWJD-20260622-031'},'reviewed':True})
    assert response.status_code==200,response.text
    claim=response.json()
    assert claim['info']['number']=='SWJD-20260622-031'
    listing=test.get('/api/v1/receptions',params={'keyword':'SWJD-20260622-031'}).json()
    assert listing['total']==1 and listing['items'][0]['info']['number']=='SWJD-20260622-031'
    assert test.get('/api/v1/receptions',params={'keyword':'旧编号'}).json()['total']==0
    response=test.put(root+f'/pages/{target["id"]}',json={'version':claim['version'],'kind':'application','data':{'number':'SWJD-20260622-031'},'reviewed':True,'active':False})
    assert response.status_code==200,response.text
    listing=test.get('/api/v1/receptions').json()
    assert listing['items'][0]['info']['number']==''


def test_unified_reception_keyword_search(client):
    test,actor,_=client
    response=test.post('/api/v1/receptions',json={'department':'商务测试部门','applicant':'查询经办人','organization':'测试接待单位'})
    assert response.status_code==201
    for term in ('商务','经办','接待单位'):
        result=test.get('/api/v1/receptions',params={'keyword':term}).json()
        assert result['total']==1
    assert test.get('/api/v1/receptions',params={'keyword':'无匹配'}).json()['total']==0
    actor.id=2
    assert test.get('/api/v1/receptions',params={'keyword':'商务'}).json()['total']==0


def test_menu_application_comparisons_are_material_checks():
    from copy import deepcopy
    from backend.services.reception_material_rules import review_material, digest
    info, pages = sample()
    codes = {'P04', 'P07', 'P08'}
    findings = review_material('menu', info, pages)
    checks = [f for f in findings if f['rule'] in codes]
    assert {f['rule'] for f in checks} == codes
    assert all(f['status'] == 'pass' for f in checks)
    assert not any(f['rule'] in codes and 2 in f['pages'] for f in audit(info, pages, []))
    changed = deepcopy(pages)
    changed[0]['data'].update(guests=9, reception_date='2026-06-12', meal='lunch')
    assert digest('menu', info, changed) != digest('menu', info, pages)
    assert all(f['status'] == 'issue' for f in review_material('menu', info, changed) if f['rule'] in codes)
    changed[0]['reviewed'] = False
    assert all(f['status'] == 'review' for f in review_material('menu', info, [dict(p, reviewed=False) for p in pages]) if f['rule'] in codes)
    missing = [p for p in pages if p['kind'] != 'application']
    assert all(f['status'] == 'review' for f in review_material('menu', info, missing) if f['rule'] in codes)


@pytest.mark.parametrize('clock,expected', [('11:59:59','breakfast'),('12:00','lunch'),('16:59:59','lunch'),('17:00','lunch'),('17:00:01','dinner'),('18:00','dinner'),(None,'unknown'),('bad','unknown')])
def test_menu_meal_time_boundaries(clock, expected):
    from backend.services.reception_checks import menu_meal
    from backend.services.reception_material_rules import review_material
    assert menu_meal(clock) == expected
    info, pages = sample()
    pages[1]['data'].update(dining_time=clock, meal='breakfast')
    pages[0]['data']['meal'] = expected
    results = review_material('menu', info, pages)
    assert rule(results, 'P08')[0]['status'] == ('review' if expected == 'unknown' else 'pass')
    if expected != 'unknown':
        pages[0]['data']['meal'] = 'lunch' if expected != 'lunch' else 'dinner'
        assert rule(review_material('menu', info, pages), 'P08')[0]['status'] == 'issue'


def test_menu_wine_checks_move_to_alcohol():
    from copy import deepcopy
    from backend.services.reception_material_rules import review_material, digest
    info, pages = sample()
    pages[1]['data']['items'] = [dict(name='白酒', amount='600', alcohol_type='white', bottle_price='600', bottle_ml='500', price_is_sale=True)]
    codes = {'C06','C07','C08','C09'}
    assert not any(f['rule'] in codes for f in review_material('menu', info, pages))
    wines = [dict(id=1, name='白酒', specification='', kind='white', bottle_ml='500', bottle_price='600', enabled=True)]
    findings = review_material('alcohol', info, pages, wines=wines)
    assert any(f['rule']=='C07' and f['status']=='issue' and 2 in f['pages'] for f in findings)
    changed = deepcopy(pages)
    changed[1]['data']['items'][0]['bottle_price'] = '400'
    assert digest('alcohol', info, pages, wines) != digest('alcohol', info, changed, wines)
    assert digest('alcohol', info, pages, wines) != digest('alcohol', info, pages, [{**wines[0], 'bottle_price': '400'}])


def test_menu_saved_amount_is_independent(client):
    test,_,_=client
    claim=test.post('/api/v1/receptions',json={}).json()
    root=f'/api/v1/receptions/{claim["id"]}'
    image=io.BytesIO(); Image.new('RGB',(10,10)).save(image,format='PNG')
    claim=test.post(root+'/files',data={'version':claim['version'],'kind':'menu'},files={'file':('m.png',image.getvalue(),'image/png')}).json()
    p=claim['pages'][0]
    payload={'version':claim['version'],'kind':'menu','group':'1','data':dict(p['data'],stamp='测试饭店',dining_date='2026-10-18',diners=9,items=[dict(name='鱼',unit_price='0.29',quantity='3',amount='999',source_amount='1.00')]),'reviewed':True}
    response=test.put(root+f'/pages/{p["id"]}',json=payload)
    assert response.status_code==200,response.text
    saved=response.json()['pages'][0]['data']['items'][0]
    assert saved['amount']=='999' and saved['source_amount']=='1.00'
    payload['version']=response.json()['version']
    payload['data']['items'][0]['quantity']=None
    payload['data']['items'][0]['unit_price']=None
    response=test.put(root+f'/pages/{p["id"]}',json=payload)
    assert response.status_code==200,response.text
    assert response.json()['pages'][0]['data']['items'][0]['amount'] == '999'
    assert response.json()['pages'][0]['data']['items'][0]['quantity'] == '1'


def test_alcohol_quantity_return_and_reception_owner():
    from backend.services.reception_material_rules import review_material
    info, pages = sample()
    info['stock_alcohol'] = 'yes'
    pages[0]['data'].update(organization='测试饭店', uses_alcohol='yes',
                            alcohol_items=[dict(name='白酒', specification='500ml', quantity='2')],
                            alcohol_return_quantity='1')
    pages.append(page('alcohol', dict(department='技术部', reception_reference='测试饭店',
                                      issued_on='2026-06-11',
                                      items=[dict(name='白酒', specification='500ml', quantity='2', return_quantity='1')]), id=4))
    wines = [dict(id=1, name='白酒', specification='500ml', kind='white', bottle_ml='500', bottle_price='500', enabled=True)]
    findings = review_material('alcohol', info, pages, wines=wines)
    assert {f['key']: f['status'] for f in rule(findings, 'C12')} == {'C12:quantity': 'pass', 'C12:return': 'pass'}
    assert next(f for f in findings if f['key'] == 'M12:4')['status'] == 'pass'
    assert not any(f['rule'] == 'M10' for f in findings)
    pages[-1]['data']['items'][0]['quantity'] = '4'
    assert {f['key']: f['status'] for f in rule(review_material('alcohol', info, pages, wines=wines), 'C12')}['C12:quantity'] == 'issue'
    pages[-1]['data']['items'][0].update(quantity='2', return_quantity='0')
    assert {f['key']: f['status'] for f in rule(review_material('alcohol', info, pages, wines=wines), 'C12')}['C12:return'] == 'issue'
    pages[-1]['data']['reception_reference'] = '其他单位'
    assert next(f for f in review_material('alcohol', info, pages, wines=wines) if f['key'] == 'M12:4')['status'] == 'issue'


def test_wine_library_api(client):
    test, actor, grants = client
    payload = {'name': '茅台', 'specification': '500ml', 'kind': 'white', 'bottle_ml': '500',
               'bottle_price': '500', 'enabled': True, 'notes': '测试'}
    created = test.post('/api/v1/reception-wines', json=payload)
    assert created.status_code == 201, created.text
    entry = created.json(); assert entry['name'] == '茅台' and entry['version'] == 1
    assert len(test.get('/api/v1/reception-wines').json()) == 1
    updated = test.put(f"/api/v1/reception-wines/{entry['id']}", json={**payload, 'bottle_price': '600', 'version': 1})
    assert updated.status_code == 200, updated.text
    assert Decimal(str(updated.json()['bottle_price'])) == Decimal('600') and updated.json()['version'] == 2
    assert test.put(f"/api/v1/reception-wines/{entry['id']}", json={**payload, 'version': 1}).status_code == 409
    grants.remove('reception:manage')
    assert test.post('/api/v1/reception-wines', json=payload).status_code == 403


def test_alcohol_review_ignores_menu_food_items():
    from backend.services.reception_material_rules import review_material
    info, pages = sample()
    info['stock_alcohol'] = 'yes'
    pages.append(page('alcohol', dict(readable='yes', department='技术部', reception_reference='测试饭店',
                                      items=[dict(name='白酒', specification='500ml', quantity='1', return_quantity='0')]), id=4))
    wines = [dict(id=1, name='白酒', specification='500ml', kind='white', bottle_ml='500', bottle_price='500', enabled=True)]
    findings = review_material('alcohol', info, pages, wines=wines)
    assert not any(f['rule'] in {'C06','C07','C08','C09'} and 2 in f['pages'] for f in findings)
    assert {f['key'] for f in findings if f['rule']=='M12'} == {'M12:4'}


def test_alcohol_wine_matches_name_and_available_specification():
    from backend.services.reception_material_rules import review_material
    info, pages = sample()
    info['stock_alcohol'] = 'yes'
    pages[0]['data'].update(department='技术部', organization='测试饭店')
    pages.append(page('alcohol', dict(department='技术部', reception_reference='测试饭店',
                                      items=[dict(name='口子窖（6年）', specification='500ml', quantity='2', return_quantity='1')]), id=4))
    wines = [dict(id=1, name='口子窖（6年）', specification='500ml', kind='white', bottle_ml='500', bottle_price='400', enabled=True)]
    findings = review_material('alcohol', info, pages, wines=wines)
    assert next(f for f in findings if f['key'] == 'C06:4-1')['status'] == 'pass'
    wines.append(dict(id=2, name='口子窖（6年）', specification='1000ml', kind='white', bottle_ml='1000', bottle_price='800', enabled=True))
    findings = review_material('alcohol', info, pages, wines=wines)
    assert next(f for f in findings if f['key'] == 'C06:4-1')['status'] == 'pass'
    pages[-1]['data']['items'][0]['specification'] = ''
    findings = review_material('alcohol', info, pages, wines=wines)
    assert next(f for f in findings if f['key'] == 'C06:4-1')['status'] == 'review'


def test_alcohol_department_matches_application():
    from backend.services.reception_material_rules import review_material
    info, pages = sample()
    info['stock_alcohol'] = 'yes'
    pages[0]['data'].update(department='技术部', organization='测试饭店')
    pages.append(page('alcohol', dict(department='技术部', reception_reference='测试饭店',
                                      items=[dict(name='白酒', specification='500ml', quantity='1', return_quantity='0')]), id=4))
    wines = [dict(id=1, name='白酒', specification='500ml', kind='white', bottle_ml='500', bottle_price='500', enabled=True)]
    findings = review_material('alcohol', info, pages, wines=wines)
    assert next(f for f in findings if f['key'] == 'M09:4')['status'] == 'pass'
    pages[-1]['data']['department'] = '行政部'
    findings = review_material('alcohol', info, pages, wines=wines)
    assert next(f for f in findings if f['key'] == 'M09:4')['status'] == 'issue'


def test_alcohol_review_requires_stock_choice(client):
    test, _, _ = client
    claim = test.post('/api/v1/receptions', json={}).json()
    root = f'/api/v1/receptions/{claim["id"]}'
    image = io.BytesIO(); Image.new('RGB', (10, 10)).save(image, format='PNG')
    claim = test.post(root + '/files', data={'version': claim['version'], 'kind': 'alcohol'},
                      files={'file': ('a.png', image.getvalue(), 'image/png')}).json()
    page_id = claim['pages'][0]['id']
    claim = test.put(root + f'/pages/{page_id}', json={
        'version': claim['version'], 'kind': 'alcohol', 'group': '1',
        'data': {'department': '技术部', 'reception_reference': '测试饭店',
                 'items': [{'name': '白酒', 'specification': '500ml', 'quantity': '1', 'return_quantity': '0'}]},
        'reviewed': True}).json()
    response = test.post(root + '/materials/alcohol/reviews', json={'version': claim['version']})
    assert response.status_code == 422, response.text
    assert response.json()['detail']['code'] == 'RECEPTION_STOCK_REQUIRED'


def test_alcohol_recognition_fields(client):
    from backend.schemas.reception import Alcohol
    empty = Alcohol()
    assert empty.department == '' and empty.reception_reference == ''
    assert 'recipient' not in empty.model_dump()
    test, _, _ = client
    config = test.get('/api/v1/receptions/configuration').json()
    properties = config['documents']['alcohol']['properties']
    assert properties['department']['title'] == '领用部门'
    assert properties['reception_reference']['title'] == '接待单位'
    assert 'recipient' not in properties
    item = config['documents']['alcohol']['$defs']['AlcoholItem']['properties']
    assert set(item) == {'name', 'specification', 'quantity', 'return_quantity', 'evidence'}


def run_ai_review(test, root, claim):
    import asyncio
    from backend.services.reception_ai_worker import execute
    response=test.post(root+'/ai-reviews',json={'version':claim['version'],'force':True})
    assert response.status_code==202,response.text
    asyncio.run(execute(response.json()['id'],test.ai_session))
    state=test.get(root+f"/ai-review-jobs/{response.json()['id']}").json()
    assert state['status']=='completed',state
    return test.get(root)
