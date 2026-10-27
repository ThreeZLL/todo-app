"""酒水领料单异常数量、品种、归属与重复明细的回归检查。"""
from copy import deepcopy

import pytest

from backend.services.reception_material_rules import review_material
from backend.services.reception_checks import merge_application
from test_receptions import page, sample


def alcohol_findings(items, app_items, returned='0', organization='甲公司', reference='甲公司'):
    info, pages = sample()
    info['stock_alcohol'] = 'yes'
    pages[0]['data'].update(department='技术部', organization=organization, uses_alcohol='yes',
                            alcohol_items=app_items, alcohol_return_quantity=returned)
    pages.append(page('alcohol', dict(department='技术部', reception_reference=reference, items=items), id=4))
    wines = [dict(id=1, name='白酒', specification='500ml', kind='white', bottle_ml='500', bottle_price='400', enabled=True)]
    return {f['key']: f for f in review_material('alcohol', info, pages, wines=wines)}


def test_single_row_invalid_return_cannot_be_offset_by_another_row():
    findings = alcohol_findings(
        [dict(name='白酒', quantity='1', return_quantity='2'), dict(name='白酒', quantity='2', return_quantity='0')],
        [dict(name='白酒', quantity='1')], returned='2')
    assert findings['C12:quantity']['status'] == 'review'
    assert '单行退回数量超过领用数量' in findings['C12:quantity']['message']
    assert findings['C12:return']['status'] == 'review'


@pytest.mark.parametrize('identity,status', [({}, 'review'), ({'name': '白酒'}, 'pass'), ({'brand': '品牌甲'}, 'pass')])
def test_application_variety_required_but_original_brand_is_supported(identity, status):
    findings = alcohol_findings([dict(name='白酒', quantity='1', return_quantity='0')],
                                [dict(quantity='1', **identity)])
    assert findings['C12:quantity']['status'] == status


@pytest.mark.parametrize('organization,reference,status', [
    ('甲公司', '甲公司', 'pass'), ('甲 公司', '甲公司', 'pass'),
    ('甲公司', '甲公司乙分公司', 'review'), ('甲公司乙分公司', '甲公司', 'review'),
    ('甲公司', '乙公司', 'issue'), ('', '甲公司', 'review'),
])
def test_reception_organization_partial_match_requires_review(organization, reference, status):
    findings = alcohol_findings([dict(name='白酒', quantity='1', return_quantity='0')],
                                [dict(name='白酒', quantity='1')], organization=organization, reference=reference)
    assert findings['M12:4']['status'] == status


def test_identical_application_alcohol_rows_are_independent_quantities():
    row = dict(name='白酒', quantity='1')
    findings = alcohol_findings([dict(name='白酒', quantity='2', return_quantity='0')], [row, deepcopy(row)])
    assert findings['C12:quantity']['status'] == 'pass'
    assert '申请单酒水数量合计 2' in findings['C12:quantity']['message']
    pages = [page('application', dict(alcohol_items=[row, deepcopy(row)], approvals=[{'person': '甲'}])),
             page('application', dict(alcohol_items=[deepcopy(row)], approvals=[{'person': '甲'}]), id=2)]
    merged, _ = merge_application(pages)
    assert len(merged['alcohol_items']) == 3
    assert len(merged['approvals']) == 1

@pytest.mark.parametrize('spec,expected', [('500ml', 1), ('750ml', 2), ('', None), ('100ml', None)])
def test_wine_match_uses_explicit_specification(spec, expected):
    from backend.services.reception_wines import lookup, match
    entries = [dict(id=1, name='同名酒', specification='500ml'), dict(id=2, name='同名酒', specification='750ml')]
    row, ambiguous = match(lookup(entries), '同名酒', spec)
    assert (row['id'] if row else None) == expected
    assert ambiguous == (spec == '')


def test_unknown_stock_does_not_skip_department_comparison():
    info, pages = sample()
    info['stock_alcohol'] = 'unknown'
    pages[0]['data']['department'] = '技术部'
    pages.append(page('alcohol', dict(department='财务部', items=[]), id=4))
    findings = review_material('alcohol', info, pages, wines=[])
    checks = [f for f in findings if f['rule'] == 'M09']
    assert any(f['status'] == 'review' for f in checks)
    assert any(f['status'] == 'issue' for f in checks)


def test_missing_wine_generates_both_limit_reviews_without_c09():
    findings = alcohol_findings([dict(name='未维护的酒', quantity='1', return_quantity='0')],
                                [dict(name='未维护的酒', quantity='1')])
    for code in ('C06', 'C07', 'C08'):
        assert any(f['rule'] == code and f['status'] == 'review' for f in findings.values())
    assert not any(f['rule'] == 'C09' for f in findings.values())


@pytest.mark.parametrize('returned', [None, ''])
def test_missing_return_is_not_zero(returned):
    findings = alcohol_findings([dict(name='白酒', quantity='1', return_quantity=None)],
                                [dict(name='白酒', quantity='1')], returned=returned)
    assert findings['C12:quantity']['status'] == 'review'
    assert findings['C12:return']['status'] == 'review'
