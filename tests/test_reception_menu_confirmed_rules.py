"""2026-10-18确认的菜单14项规则：组合、缺失值、历史价格和移除项。"""
from copy import deepcopy
from decimal import Decimal
import pytest
from backend.services.reception_material_rules import review_material, digest
from backend.services.reception_menu_invoices import amount_partitions


def page(kind, data, id, group='1'):
    return dict(kind=kind, data=data, id=id, group=group, active=True, reviewed=True)


def sample():
    return [
        page('application', dict(guests=7, hosts=2, reception_date='2026-10-18', meal='dinner'), 1),
        page('menu', dict(stamp='饭店A', restaurant='饭店A', dining_date='2026-10-18', dining_time='18:00', diners=9,
                         total='100', discount='0', items=[dict(name='鱼', amount='100', unit_price='100', quantity='1', unit='份', risk='none', alcohol_type='none')]), 2),
        page('invoice', dict(seller='饭店A', total='100', issued_on='2026-10-18', number='F1'), 3),
    ]


def findings(pages, code, candidates=None):
    return [f for f in review_material('menu', {}, pages, candidates) if f['rule'] == code]


def test_removed_rules_and_hidden_fields_do_not_gate_menu():
    pages = sample()
    results = review_material('menu', {}, pages)
    assert not {f['rule'] for f in results} & {'M06', 'M07', 'M12', 'P09', 'I08', 'C01', 'C05', 'H03'}
    assert all(f['status'] in ('pass', 'na') for f in results)
    assert findings(pages, 'P04')[0]['status'] == 'pass'
    pages[1]['data']['diners'] = 8
    assert '菜单人数与申请人数不一致' in findings(pages, 'P04')[0]['message']


@pytest.mark.parametrize('price,quantity,amount,expected', [(None, '1', '100', 'na'), ('100', None, '100', 'na'), ('100', '1', '99', 'issue'), ('0.29', '3', '0.87', 'pass')])
def test_arithmetic_and_independent_quantity(price, quantity, amount, expected):
    pages = sample(); pages[1]['data']['items'][0].update(unit_price=price, quantity=quantity, amount=amount)
    assert next(f for f in findings(pages, 'F02') if not f['key'].endswith('quantity'))['status'] == expected
    pages[1]['data']['items'][0].update(unit_price=None, quantity='10')
    assert any(f['status'] == 'issue' and '菜品数量大于菜单人数' in f['message'] for f in findings(pages, 'F02'))


@pytest.mark.parametrize('name,risk,alcohol,state', [('烟','cigarette','none','issue'), ('扑克','none','none','issue'), ('啤酒','none','other','issue'), ('果汁','beverage','unknown','pass'), ('啤酒鸭','none','none','pass')])
def test_combined_prohibited_rule_excludes_drinks(name, risk, alcohol, state):
    pages = sample(); pages[1]['data']['items'][0].update(name=name, risk=risk, alcohol_type=alcohol)
    assert findings(pages, 'C11')[0]['status'] == state


@pytest.mark.parametrize('name', ['冰醉大虾', '冷菜六味碟', '头道菜', '烧仔鸡', '长鱼烧鸡腰', '烧羊肉', '炒茭白肉丝', '蒜泥油麦菜', '南瓜饮食羹', '金品蟹黄汤包', '红烧鲍鱼', '白灼罗氏虾', '脆皮大肠头', '烧牛肉', '烧四件', '桂鱼打边炉', '啤酒鸭'])
def test_reviewed_dishes_unknown_is_not_unclear_text(name):
    pages = sample()
    pages[1]['data']['items'][0].update(name=name, risk='unknown', alcohol_type='unknown', evidence='旧识别依据：菜名含醉字，疑似处理')
    result = findings(pages, 'C11')[0]
    assert result['status'] == 'pass'
    assert '项目文字不清' not in result['message'] and '旧识别' not in result['message']


@pytest.mark.parametrize('name,state', [('香烟', 'issue'), ('扑克牌', 'issue'), ('啤酒', 'issue'), ('', 'review')])
def test_c11_explicit_names_and_actual_missing_name(name, state):
    pages = sample()
    pages[1]['data']['items'][0].update(name=name, risk='unknown', alcohol_type='unknown')
    assert findings(pages, 'C11')[0]['status'] == state


def test_many_menus_match_one_and_many_invoices():
    pages = sample()
    second = deepcopy(pages[1]); second.update(id=4, group='2'); second['data']['total'] = '60'
    pages.append(second); pages[2]['data']['total'] = '160'
    assert findings(pages, 'F05')[0]['status'] == 'pass'
    assert findings(pages, 'I06')[0]['status'] == 'pass'
    pages[2]['data']['total'] = '70'
    pages.append(page('invoice', dict(total='90', seller='饭店A', issued_on='2026-10-18'), 5))
    assert findings(pages, 'F05')[0]['status'] == 'pass'
    assert findings(pages, 'I06')[0]['status'] == 'pass'
    pages[2]['data']['seller'] = '饭店B'
    assert findings(pages, 'F05')[0]['status'] == 'pass'  # 金额与名称独立
    assert '菜单盖章名称与发票销售方不一致' in findings(pages, 'I06')[0]['message']


def test_mismatch_dates_ambiguity_and_unreviewed():
    pages = sample(); pages[2]['data']['total'] = '99'
    assert '差额 1' in findings(pages, 'F05')[0]['message']
    assert '菜单找不到对应发票，菜单盖章名称与发票销售方不一致' in findings(pages, 'I06')[0]['message']
    pages = sample(); pages[2]['data']['issued_on'] = '2026-10-17'
    assert '开票日期早于菜单日期' in findings(pages, 'I02')[0]['message']
    second = deepcopy(pages[1]); second.update(id=4, group='2'); pages.append(second)
    inv = deepcopy(pages[2]); inv['id'] = 5; pages.append(inv)
    assert findings(pages, 'I06')[0]['status'] == 'review'
    assert findings(pages, 'F05')[0]['status'] == 'pass'
    pages = sample(); pages[1]['reviewed'] = False
    assert findings(pages, 'I06')[0]['status'] == 'review'
    assert amount_partitions([Decimal(1)] * 11, [Decimal(1)] * 11)[1]


def test_history_amount_fallback_and_flow_number():
    pages = sample(); old = deepcopy(pages[1]); old.update(claim_id=8, process_number='SWJD-HISTORY')
    old['data']['items'][0]['unit_price'] = '90'
    result = findings(pages, 'H02', [old])[0]
    assert result['status'] == 'issue' and 'SWJD-HISTORY' in result['message'] and '历史单价' in result['message']
    old['data']['items'][0].update(unit='', amount='80')
    result = findings(pages, 'H02', [old])[0]
    assert result['status'] == 'issue' and '历史行金额' in result['message']
    old['data']['items'][0]['amount'] = None
    assert findings(pages, 'H02', [old])[0]['status'] == 'review'
    assert findings(pages, 'H02', [])[0]['status'] == 'na'


def test_same_menu_continuation_and_dependency_digest():
    pages = sample(); second = deepcopy(pages[1]); second['id'] = 4; second['data']['total'] = None
    second['data']['items'][0]['unit_price'] = '80'; pages.append(second)
    assert any(f['status'] == 'issue' for f in findings(pages, 'H01'))
    before = digest('menu', {}, pages); pages[2]['data']['total'] = '101'
    assert digest('menu', {}, pages) != before
