from copy import deepcopy
import pytest
from backend.schemas.reception import Application
from backend.services.reception_application_rules import application_checks
from backend.services.reception_material_rules import review_material, digest


def pages(**changes):
    data = dict(reception_date='2026-10-09', dining_time='18:00', meal='dinner',
                approvals=[dict(person='申请人', at='2026-10-09T09:00:00', opinion='请审批')],
                guests=2, hosts=2, level='C', guest_list=[dict(name='客人甲'), dict(name='客人乙')],
                host_list=[dict(name='陪同甲', position='部门经理'), dict(name='陪同乙', position='职员')],
                estimated_meal_amount='1440', estimated_alcohol_amount='0', estimated_total_amount='1440',
                uses_alcohol='no', souvenir_name='无', souvenir_budget='0', souvenir_count=0)
    data.update(changes)
    return [dict(id=1, kind='application', group='1', active=True, reviewed=True,
                 data=Application(**data).model_dump(mode='json'))]


def check(n, **changes):
    return application_checks(pages(**changes))[n-1]


def test_sixteen_business_checks_and_legacy_fields_ignored():
    p = pages(number='SWJD-TEST', organization='测试公司')
    r = review_material('application', {}, p)
    assert len(r) == 16 and [x['rule'] for x in r] == [f'AP{n:02}' for n in range(1,17)]
    assert all(x['status'] in ('pass', 'na') for x in r)
    assert digest('application', {'approvals_confirmed': False}, p) == digest('application', {'approvals_confirmed': True}, p)


@pytest.mark.parametrize('tm,stamp,n,status', [
    ('16:59','2026-10-08T23:59:59',2,'pass'), ('16:59','2026-10-09T00:00:00',2,'issue'),
    ('17:00','2026-10-09T11:59:59',3,'pass'), ('17:00','2026-10-09T12:00:00',3,'issue'),
    ('18:00','2026-10-09T18:00:00',1,'issue'), ('18:00',None,1,'review')])
def test_first_record_time_boundaries(tm, stamp, n, status):
    assert check(n, dining_time=tm, submitted_at='2026-10-01T00:00:00',
                 approvals=[dict(person='第一人', at=stamp), dict(person='第二人', at='2026-10-01T00:00:00')])['status'] == status


def test_filing_exception_scoped_and_requires_evidence():
    data = dict(dining_time='12:00', related_process='备案001', related_process_verified='yes', filing_evidence='备案001对应本次接待')
    assert check(2, **data)['status'] == 'pass'
    assert check(2, **dict(data, filing_evidence=''))['status'] == 'review'
    data['approvals'] = [dict(person='第一人', at='2026-10-09T13:00:00')]
    assert check(1, **data)['status'] == 'issue'
    assert check(2, **data)['status'] == 'pass'
    assert check(3, **dict(data, dining_time='18:00'))['status'] == 'issue'


@pytest.mark.parametrize('guests,hosts,n,status', [(1,2,4,'pass'),(1,2,7,'pass'),(1,3,7,'issue'),(2,1,4,'issue'),(2,0,4,'issue'),(0,2,4,'issue'),(5,5,7,'pass'),(6,6,7,'issue'),(9,7,7,'pass'),(10,8,7,'issue')])
def test_people_counts(guests, hosts, n, status):
    assert check(n, guests=guests, hosts=hosts)['status'] == status


def test_lists_without_complete_flags():
    assert check(5)['status'] == 'pass'
    assert check(6, guests=9)['status'] == 'pass'
    assert check(5, guests=9)['status'] == 'issue'
    assert check(6, hosts=3)['status'] == 'issue'
    assert check(6, host_list=[dict(name=''), dict(name='乙')])['status'] == 'review'


@pytest.mark.parametrize('job,level,status', [('董事长','A','pass'),('董事长','B','pass'),('总经理','A','issue'),('副总经理','B','pass'),('部门经理','B','issue'),('董事长助理','A','issue'),('总经理助理','B','issue'),('','C','review'),('部门经理','C','pass')])
def test_position_levels(job, level, status):
    assert check(8, host_list=[dict(name='甲', position=job)], level=level)['status'] == status


@pytest.mark.parametrize('meal,wine,status', [('1240','200','pass'),('1240','200.01','issue'),(None,'0','review'),('1440',None,'review')])
def test_budget_includes_wine_without_using_total(meal, wine, status):
    assert check(9, uses_alcohol='yes', estimated_meal_amount=meal, estimated_alcohol_amount=wine, estimated_total_amount='9000', budget='1')['status'] == status


@pytest.mark.parametrize('total,person,opinion,status', [('5000','黄小刚','同意','na'),('5000.01','黄小刚','同意','issue'),('5001','沈剑','同意','pass'),('5001','沈剑','不同意','issue'),('5001','沈剑','请领导同意','review'),('5001','沈剑','原则同意，补材料后办理','review'),(None,'沈剑','同意','review')])
def test_chairman(total, person, opinion, status):
    assert check(10, estimated_total_amount=total, filing_records=[dict(person=person, opinion=opinion)])['status'] == status


@pytest.mark.parametrize('kind,volume,price,status', [('白酒','500','500','pass'),('白酒','500','500.01','issue'),('红酒','750','500','pass'),('红酒','375','251','issue'),('白酒',None,'500','review'),('其他','500','100','review')])
def test_alcohol_price(kind, volume, price, status):
    assert check(12, uses_alcohol='yes', alcohol_items=[dict(alcohol_type=kind, bottle_ml=volume, bottle_price=price, price_is_sale=True)])['status'] == status
    assert check(12, uses_alcohol='yes', alcohol_items=[dict(alcohol_type='白酒', unit_price='100', bottle_ml='500')])['status'] == 'review'


@pytest.mark.parametrize('count,budget,status', [(3,'1080','pass'),(3,'1080.01','issue'),(None,'100','review'),(0,'100','review')])
def test_souvenir_count_separate_from_diners(count, budget, status):
    assert check(13, souvenir_name='纪念品', souvenir_count=count, souvenir_budget=budget)['status'] == status


def test_merge_continuation_deleted_and_unreviewed():
    p = pages()
    second = deepcopy(p[0]); second['id'] = 2
    second['data'] = Application(approvals=[dict(person='沈剑', opinion='同意')]).model_dump(mode='json')
    p[0]['data']['estimated_total_amount'] = '6000'
    assert application_checks(p+[second])[9]['status'] == 'pass'
    assert application_checks(p+[second])[10]['status'] == 'pass'
    second['active'] = False
    assert application_checks(p+[second])[9]['status'] == 'issue'
    p[0]['reviewed'] = False
    assert application_checks(p)[0]['status'] == 'review'


def test_conflicting_amount_is_not_silently_used():
    p = pages(); second = deepcopy(p[0]); second['id'] = 2
    second['data']['estimated_meal_amount'] = '10'
    assert application_checks(p+[second])[8]['status'] == 'review'


def test_old_application_without_wine_amount_or_gifts():
    p = pages(guests=7, hosts=2, estimated_meal_amount='3000', estimated_total_amount='3000',
              estimated_alcohol_amount=None, uses_alcohol='no', souvenir_name='', souvenir_count=None, souvenir_budget=None)
    original = deepcopy(p)
    result = application_checks(p)
    assert result[8]['status'] == 'pass' and '3240' in result[8]['message']
    assert result[11]['status'] == 'na'
    assert result[12]['status'] == 'na'
    assert p == original  # Derived zero is not written over the source.


@pytest.mark.parametrize('changes', [dict(uses_alcohol='unknown'), dict(uses_alcohol='yes'),
    dict(estimated_alcohol_amount='100'), dict(alcohol_details='申请白酒一瓶'),
    dict(alcohol_items=[dict(alcohol_type='白酒', quantity='1')])])
def test_wine_information_is_not_silently_ignored(changes):
    p = pages(estimated_alcohol_amount=None, **{k:v for k,v in changes.items() if k!='estimated_alcohol_amount'})
    if 'estimated_alcohol_amount' in changes: p[0]['data']['estimated_alcohol_amount'] = changes['estimated_alcohol_amount']
    assert application_checks(p)[11]['status'] == 'review'
    if 'estimated_alcohol_amount' not in changes:
        assert application_checks(p)[8]['status'] == 'review'


@pytest.mark.parametrize('changes', [dict(souvenir_name='纪念品'), dict(souvenir_count=2), dict(souvenir_budget='100')])
def test_partially_filled_gift_is_not_not_applicable(changes):
    values = dict(souvenir_name='', souvenir_count=None, souvenir_budget=None)
    values.update(changes)
    assert application_checks(pages(**values))[12]['status'] == 'review'


def test_conflicting_wine_amount_is_not_zero():
    p = pages(estimated_alcohol_amount='0')
    second = deepcopy(p[0]); second['id'] = 2; second['data']['estimated_alcohol_amount'] = '100'
    r = application_checks(p+[second])
    assert r[8]['status'] == 'review' and r[11]['status'] == 'review'
