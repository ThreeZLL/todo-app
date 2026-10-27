import copy
import io
from PIL import Image
from test_receptions import client, sample, page
from backend.services.reception_material_rules import review_material, digest
from backend.services.reception_engine import audit


def results(pages, candidates=None):
    return review_material('invoice', {}, pages, candidates)


def status(rows, code):
    return [r['status'] for r in rows if r['rule']==code]


def test_invoice_six_rules_and_dependencies():
    info,pages=sample()
    pages[0]['data']['actual_meal_amount']='2978'
    pages[2]['data'].update(buyer='南京西坝港务有限公司', signature_count=2)
    rows=results(pages)
    assert {r['rule'] for r in rows}=={'M05','I09','I04','I01','I05','I10'}
    assert all(r['status']=='pass' for r in rows)
    previous=digest('invoice',info,pages)
    pages[0]['data']['actual_meal_amount']='1'
    assert status(results(pages),'I09')==['issue']
    assert digest('invoice',info,pages)!=previous
    pages[0]['reviewed']=False
    pages[0]['data']['actual_meal_amount']='2978'
    assert status(results(pages),'I09')==['review']
    pages[0]['data']['actual_meal_amount']=None
    assert status(results(pages),'I09')==['review']


def test_duplicates_codes_continuations_and_deleted():
    _,pages=sample(); pages[2]['file_id']=10
    other=copy.deepcopy(pages[2]); other.update(id=4,file_id=11)
    assert status(results(pages+[other]),'I10')==['issue','issue']
    other['active']=False
    assert status(results(pages+[other]),'I10')==['pass']
    other['active']=True; other['data']['code']='different'
    assert status(results(pages+[other]),'I10')==['issue','issue']
    other['data']['code']=''; other['data']['continuation']=True; other['file_id']=10
    assert status(results(pages+[other]),'I10')==['issue','issue']
    other['file_id']=11
    assert status(results(pages+[other]),'I10')==['issue','issue']
    pages[2]['data']['number']=''
    assert status(results(pages),'I10')==['review']


def test_invoice_totals_dates_buyers_signatures():
    _,pages=sample(); pages[0]['data']['actual_meal_amount']='3000'
    other=copy.deepcopy(pages[2]); other.update(id=4); other['data'].update(number='I2',total='22')
    assert status(results(pages+[other]),'I09')==['pass']
    other['data']['total']=None
    assert status(results(pages+[other]),'I09')==['review']
    for buyer in ('南京西坝港务有限公司','南京西坝码头有限公司'):
        pages[2]['data']['buyer']=buyer
        assert status(results(pages),'I05')==['pass']
    pages[2]['data']['issued_on']='2026-06-10'
    assert status(results(pages),'I01')==['issue']
    assert status(results(pages),'I04')==['issue']
    pages[2]['data']['issued_on']='2026-08-01'
    assert status(results(pages),'I01')==['pass']


def test_menu_checks_moved_and_overall_excludes_duplicates():
    info,pages=sample()
    rows=review_material('menu',info,pages)
    for code in ('I02','I06','F05'): assert status(rows,code)==['pass']
    before=digest('menu',info,pages)
    pages[2]['data'].update(seller='不同饭店',total='1',issued_on='2026-01-01')
    assert before!=digest('menu',info,pages)
    rows=review_material('menu',info,pages)
    for code in ('I06','F05'): assert status(rows,code)==['issue']
    assert status(rows,'I02')==['review']
    forbidden={'M04','M05','F04','F05','I01','I02','I03','I04','I05','I06','I09','I10'}
    assert not forbidden.intersection(r['rule'] for r in audit(info,pages,[]))
    rows=review_material('menu',info,pages[:2])
    for code in ('I06','F05'): assert status(rows,code)==['issue']
    assert status(rows,'I02')==['review']


def upload_invoice(test, claim, color):
    root=f'/api/v1/receptions/{claim["id"]}'
    image=io.BytesIO(); Image.new('RGB',(20,20),(color,0,0)).save(image,format='PNG')
    response=test.post(root+'/files',data={'version':claim['version'],'kind':'invoice'},files={'file':('invoice.png',image.getvalue(),'image/png')})
    assert response.status_code==201,response.text
    claim=response.json(); p=claim['pages'][-1]
    _,sample_pages=sample()
    response=test.put(root+f'/pages/{p["id"]}',json={'version':claim['version'],'kind':'invoice','data':sample_pages[2]['data'],'reviewed':True})
    assert response.status_code==200,response.text
    return response.json()


def test_database_duplicate_and_external_changes_stale(client):
    test,actor,_=client
    first=upload_invoice(test,test.post('/api/v1/receptions',json={}).json(),71)
    root=f'/api/v1/receptions/{first["id"]}'
    response=test.post(root+'/materials/invoice/reviews',json={'version':first['version']})
    assert response.status_code==200,response.text
    assert status(response.json()['material_reviews']['invoice']['findings'],'I10')==['pass']
    actor.id=2
    second=upload_invoice(test,test.post('/api/v1/receptions',json={}).json(),72)
    actor.id=1
    assert test.get(root).json()['material_reviews']['invoice']['stale']
    response=test.post(root+'/materials/invoice/reviews',json={'version':first['version']})
    finding=next(r for r in response.json()['material_reviews']['invoice']['findings'] if r['rule']=='I10')
    assert finding['status']=='issue' and not finding['related_claims']
    assert '无权查看' in finding['message'] and 'invoice.png' not in finding['message']
    actor.id=2
    target=second['pages'][0]
    response=test.put(f'/api/v1/receptions/{second["id"]}/pages/{target["id"]}',json={'version':second['version'],'kind':'invoice','data':target['data'],'reviewed':True,'active':False})
    assert response.status_code==200,response.text
    actor.id=1
    assert test.get(root).json()['material_reviews']['invoice']['stale']
    response=test.post(root+'/materials/invoice/reviews',json={'version':first['version']})
    assert status(response.json()['material_reviews']['invoice']['findings'],'I10')==['pass']


def test_duplicate_message_uses_process_number():
    _,pages=sample()
    other=copy.deepcopy(pages[2]); other.update(id=100,claim_id=14,process_number='SWJD-20260622-031')
    finding=next(r for r in results(pages,[other]) if r['rule']=='I10')
    assert '流程编号 SWJD-20260622-031' in finding['message']
    assert '报销事项 #14' not in finding['message']
    other['process_number']=''
    assert '流程编号未填写 在编号14#报销事项中重复出现' in next(r for r in results(pages,[other]) if r['rule']=='I10')['message']
    other.update(restricted=True,process_number='SECRET')
    assert 'SECRET' not in next(r for r in results(pages,[other]) if r['rule']=='I10')['message']


def test_application_duplicate_number_and_continuations():
    from backend.services.reception_application_rules import application_duplicate_check
    _,pages=sample()
    own=[pages[0]]
    continuation=copy.deepcopy(pages[0]); continuation['id']=9
    assert application_duplicate_check(own+[continuation],[])['status']=='pass'
    candidate=dict(id=99,claim_id=14,data={'number':'A1'},filename='申请单.pdf',page_number=2,reviewed=True)
    result=application_duplicate_check(own,[candidate])
    assert result['status']=='issue' and '流程编号 A1' in result['message'] and result['related_claims']==[14]
    candidate['restricted']=True
    result=application_duplicate_check(own,[candidate])
    assert '申请单.pdf' not in result['message'] and not result['related_claims']
    own[0]['data']['number']=''
    assert application_duplicate_check(own,[])['status']=='review'
    own[0]['data']['number']='A2'
    assert application_duplicate_check(own,[])['status']=='pass'
    own[0]['active']=False
    assert application_duplicate_check(own,[candidate])['status']=='review'


def test_application_duplicates_group_and_sort_claim_numbers():
    from backend.services.reception_application_rules import application_duplicate_check
    _,pages=sample()
    candidates=[dict(claim_id=i,data={'number':'A1'}) for i in (14,1,4,1,9)]
    result=application_duplicate_check([pages[0]],candidates)
    assert result['message']=='发现重复申请单，请核实是否重复报销：流程编号 A1 在编号1#、4#、9#、14#报销事项中重复出现，请核实是否为测试记录或重复报销。'
    assert result['related_claims']==[1,4,9,14]


def test_menu_matches_without_invoice_groups_and_handles_ambiguity():
    info,pages=sample()
    pages[2]['group']='unrelated'
    assert status(review_material('menu',info,pages),'F05')==['pass']
    pages[2]['data']['total']='2000'
    extra=copy.deepcopy(pages[2]); extra['id']=4; extra['data'].update(number='I2',total='978')
    assert status(review_material('menu',info,pages+[extra]),'F05')==['pass']
    extra['data']['total']='979'
    assert status(review_material('menu',info,pages+[extra]),'F05')==['issue']
    extra['data']['total']='978'
    duplicate=copy.deepcopy(extra); duplicate['id']=5
    assert status(review_material('menu',info,pages+[extra,duplicate]),'F05')==['issue']
    second_menu=copy.deepcopy(pages[1]); second_menu.update(id=6,group='2')
    assert status(review_material('menu',info,pages+[extra,second_menu]),'F05')==['issue']


def test_invoice_duplicate_message_groups_process_and_sorts_claims():
    _,pages=sample()
    candidates=[]
    for index, claim_id in enumerate((14,1,4,1,9)):
        other=copy.deepcopy(pages[2])
        other.update(id=100+index,claim_id=claim_id,process_number='SWJD-20260622-031')
        candidates.append(other)
    finding=next(r for r in results(pages,candidates) if r['rule']=='I10')
    assert finding['message']=='发现重复发票，请核实是否重复报销：流程编号 SWJD-20260622-031 在编号1#、4#、9#、14#报销事项中重复出现，请核实是否为测试记录或重复报销。'
    assert finding['related_claims']==[1,4,9,14]


def test_menu_amount_candidates_then_seller_validation():
    info, pages = sample()
    pages[2]['data']['seller'] = '其他饭店'
    found = review_material('menu', info, pages)
    mismatch = next(f for f in found if f['rule'] == 'F05')
    assert mismatch['status'] == 'pass'  # 金额相等，名称差异独立提示
    assert status(found, 'I06') == ['issue']
    correct = copy.deepcopy(pages[2])
    correct['id'] = 4
    correct['data']['seller'] = pages[1]['data']['stamp']
    assert status(review_material('menu', info, pages + [correct]), 'F05') == ['issue']
    pages[2]['data']['seller'] = ''
    assert status(review_material('menu', info, pages + [correct]), 'F05') == ['issue']
