from copy import deepcopy
from backend.services.reception_people_rules import application_people_checks
from backend.services.receptions import application_history_digest


def sample():
    data=dict(number='A',reception_date='2026-10-18',meal='dinner',dining_time='18:00:00',organization='甲公司',guest_list=[dict(name='张三',organization='')],host_list=[dict(name='李四')])
    page=dict(id=1,kind='application',active=True,reviewed=True,data=data)
    old=deepcopy(page); old.update(id=2,claim_id=9,restricted=False);old['data']['number']='B'
    return [page],[old]


def test_cross_roles_and_date_meal():
    own,old=sample()
    old[0]['data']['guest_list']=[]
    old[0]['data']['host_list']=[dict(name='张三')]
    assert application_people_checks(own,old)[0]['status']=='review'
    old[0]['data'].update(meal='lunch',dining_time='12:00:00')
    assert application_people_checks(own,old)[0]['status']=='pass'
    old[0]['data']['dining_time']='18:00:00'
    assert application_people_checks(own,old)[0]['status']=='review'
    old[0]['data']['reception_date']='2026-10-17'
    assert application_people_checks(own,old)[0]['status']=='pass'


def test_company_fallback_detail_priority_and_cross_date():
    own,old=sample();old[0]['data'].update(organization='乙公司',reception_date='2026-10-17')
    result=application_people_checks(own,old)[1]
    assert result['status']=='review' and '甲公司' in result['message'] and '乙公司' in result['message']
    old[0]['data']['guest_list'][0]['organization']='甲公司'
    assert application_people_checks(own,old)[1]['status']=='pass'


def test_duplicate_flow_inactive_identity_and_permissions():
    own,old=sample();old[0]['data']['number']='A'
    assert application_people_checks(own,old)[0]['status']=='pass'
    old[0]['data']['number']='B';old[0]['active']=False
    assert application_people_checks(own,old)[0]['status']=='pass'
    old[0]['active']=True;old[0]['restricted']=True
    result=application_people_checks(own,old)[0]
    assert '无权查看' in result['message'] and not result['related_claims'] and '编号9#' not in result['message']
    own[0]['data']['guest_list'][0]['identity']='one'
    old[0]['data']['guest_list'][0]['identity']='two'
    old[0]['data']['host_list']=[]
    assert application_people_checks(own,old)[0]['status']=='pass'


def test_missing_times_units_and_history_invalidation():
    own,old=sample();own[0]['data']['reception_date']=None
    assert application_people_checks(own,old)[0]['status']=='review'
    own[0]['data']['organization']=''
    assert application_people_checks(own,old)[1]['status']=='review'
    before=application_history_digest(old)
    old[0]['data']['guest_list'][0]['organization']='新单位'
    assert application_history_digest(old)!=before
