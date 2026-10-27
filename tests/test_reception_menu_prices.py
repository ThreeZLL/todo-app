from backend.services.reception_menu_history import menu_history_checks
from backend.services.reception_material_rules import review_material
from test_receptions import sample, rule


def test_history_price_comparison():
    info,pages=sample()
    item=pages[1]['data']['items'][0]
    old=dict(id=88,claim_id=9,data=dict(stamp='测试饭店',dining_date='2026-01-01',items=[dict(item,unit_price='99')]))
    result=menu_history_checks(pages,[old])
    assert result[0]['status']=='issue' and result[0]['related_claims']==[9]
    old['data']['items'][0]['unit']='斤'
    assert menu_history_checks(pages,[old])[0]['status']=='pass'  # 单位变化后比较相同的行金额
    old['data']['stamp']='另一饭店'
    assert menu_history_checks(pages,[old])[0]['status']=='na'
    old['data']['stamp']='测试饭店'
    old['data']['items'][0]=dict(item)
    assert menu_history_checks(pages,[old])[0]['status']=='pass'
    assert rule(review_material('menu',info,pages,[old]),'H02')[0]['status']=='pass'


def test_entered_amount_is_checked_without_overwriting():
    info,pages=sample()
    pages[1]['data']['items'][0].update(unit_price='10',quantity='3',amount='24',source_amount='20',pricing_confirmed=True)
    assert rule(review_material('menu',info,pages),'F02')[0]['status']=='issue'


def test_menu_defaults_and_forbidden_consumption():
    from backend.schemas.reception import Menu
    menu=Menu(items=[dict(name='菜'),dict(name='鱼',quantity='1.5',unit='斤')])
    assert menu.items[0].quantity == 1 and menu.items[0].unit == '份'
    assert str(menu.items[1].quantity) == '1.5' and menu.items[1].unit == '斤'
    info,pages=sample()
    for name,risk,alcohol,expected in [('扑克','none','none','issue'),('啤酒','none','other','issue'),('果汁','beverage','none','pass'),('模糊项目','unknown','unknown','review'),('啤酒鸭','none','none','pass')]:
        pages[1]['data']['items']=[dict(name=name,risk=risk,alcohol_type=alcohol)]
        assert rule(review_material('menu',info,pages),'C11')[0]['status']==expected
