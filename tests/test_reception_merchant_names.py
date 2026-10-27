from copy import deepcopy
import pytest
from backend.services.reception_merchant_names import compare_merchant_names
from backend.services.reception_material_rules import review_material
from test_reception_menu_confirmed_rules import sample


@pytest.mark.parametrize('stamp,seller,state', [
    ('江北新区魏萍一龙虾店 发票专用章', '江北新区魏萍一龙虾店', 'pass'),
    ('江北新区魏萍一龙虾店（财务专用章）', '江北新区魏萍一龙虾店', 'pass'),
    ('北新区魏萍一龙虾店发票专用章', '江北新区魏萍一龙虾店', 'review'),
    ('江北新区魏萍一龙虾店一分店', '江北新区魏萍一龙虾店二分店', 'issue'),
    ('江北新区魏萍龙虾店', '江北新区魏萍一龙虾店', 'issue'),
    ('江北新区魏萍一龙虾店', '江南新区魏萍一龙虾店', 'issue'),
    ('', '江北新区魏萍一龙虾店', 'review'),
])
def test_name_comparison(stamp, seller, state):
    assert compare_merchant_names(stamp, seller) == state


def test_invoice_names_keep_raw_evidence_and_history_uses_clean_name():
    pages = sample()
    pages[1]['data'].update(stamp='北新区魏萍一龙虾店发票专用章', restaurant='江北新区魏萍一龙虾店')
    pages[2]['data']['seller'] = '江北新区魏萍一龙虾店'
    original = deepcopy(pages)
    result = review_material('menu', {}, pages)
    for code in ('I06', 'I07'):
        finding = next(f for f in result if f['rule'] == code)
        assert finding['status'] == 'review' and '识别漏字' in finding['message']
        assert '发票专用章' in finding['message']
    assert original == pages
    pages[1]['data']['stamp'] = '江北新区魏萍一龙虾店发票专用章'
    old = deepcopy(pages[1]); old.update(claim_id=7, process_number='TEST-7')
    old['data']['stamp'] = '江北新区魏萍一龙虾店'
    result = review_material('menu', {}, pages, [old])
    assert all(f['status'] == 'pass' for f in result if f['rule'] in ('I06', 'I07', 'H02'))
