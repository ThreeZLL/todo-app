"""菜单单项审核：仅执行已确认的14项规则，不依赖已移除的人工开关。"""
from decimal import Decimal
from backend.services.wildlife import finding as wildlife_finding
from backend.services.reception_rules import Checks, money, cents, normalized
from backend.services.reception_checks import merge_application, menu_meal
from backend.services.reception_menu_invoices import menu_invoice_checks
from backend.services.reception_menu_history import menu_history_checks
from backend.services.reception_merchant_names import compare_merchant_names


def menu_checks(pages: list[dict], candidates: list[dict], wildlife_terms: list[dict] | None = None, wildlife_decisions: dict | None = None) -> list[dict]:
    active = [p for p in pages if p['active']]
    menus = [p for p in active if p['kind'] == 'menu']
    apps = [p for p in active if p['kind'] == 'application']
    app, _ = merge_application(apps)
    c = Checks(active)
    expected = app['guests'] + app['hosts'] if app.get('guests') is not None and app.get('hosts') is not None else None
    app_refs = [p['id'] for p in apps]
    # 兼容已明确保存的分桌记录；新记录无须填写已隐藏的人数含义。
    split_groups = all(p['data'].get('diners_scope') == 'group' for p in menus) and bool(menus)
    split_counts = []
    for group in sorted({p['group'] for p in menus}):
        rows = [p for p in menus if p['group'] == group]
        refs = [p['id'] for p in rows]
        counts = {p['data'].get('diners') for p in rows}
        count = next(iter(counts)) if len(counts) == 1 else None
        state = 'review' if count is None or expected is None else 'pass' if count == expected else 'issue'
        if split_groups:
            split_counts.append(count)
        else:
            c.add('P04', state, ('菜单人数与申请人数不一致。' if state == 'issue' else '') + f'菜单人数 {count}；业务招待申请单招待人数＋陪同人数 {expected}。', app_refs + refs, group)
        items = [(p, i, d) for p in rows for i, d in enumerate(p['data'].get('items', []))]
        totals = [(p['data'].get('total'), p['data'].get('discount')) for p in rows if p['data'].get('total') is not None]
        total = money(totals[0][0]) if len(totals) == 1 else None
        discount = money(totals[0][1]) if len(totals) == 1 else None
        amounts = [money(d.get('amount')) for _, _, d in items]
        calculated = sum(amounts, Decimal(0)) - discount if amounts and None not in amounts and discount is not None else None
        state = 'review' if total is None or calculated is None else 'pass' if total == calculated else 'issue'
        c.add('F03', state, ('明细合计与菜单总金额不一致。' if state == 'issue' else '') + f'行金额合计减优惠／抹零金额 {calculated} 元；菜单总金额 {total} 元。', refs, group)
        repeated = False
        for n, (p, i, d) in enumerate(items):
            key = f'{p["id"]}-{i}'
            label = f'第{i+1}项 {d.get("name", "")}：'
            price, qty, amount = [money(d.get(k)) for k in ('unit_price', 'quantity', 'amount')]
            state = 'na' if price is None or qty is None else 'review' if amount is None else 'pass' if cents(price * qty) == amount else 'issue'
            message = '单价或数量缺失，不做乘积比较。' if state == 'na' else ('单价×数量与行金额不一致。' if state == 'issue' else '') + f'单价 {price}；数量 {qty}；行金额 {amount}。'
            c.add('F02', state, label + message, [p['id']], key)
            quantity_state = 'na' if qty is None else 'review' if count is None else 'issue' if qty > count else 'pass'
            c.add('F02', quantity_state, label + ('菜品数量大于菜单人数。' if quantity_state == 'issue' else '') + f'菜品数量 {qty}；菜单人数 {count}。', refs, key + '-quantity')
            c.add('F10', 'review' if amount is None else 'issue' if amount > 500 else 'pass', label + ('该项目金额超过500元，请核实。' if amount is not None and amount > 500 else '') + f'行金额 {amount} 元。', [p['id']], key)
            risk = d.get('risk', 'unknown')
            wildlife_state, wildlife_message = wildlife_finding(d.get('name', ''), wildlife_terms)
            decision = (wildlife_decisions or {}).get(d.get('name', ''))
            if decision:
                wildlife_state, wildlife_message = decision['status'], decision['message']
            c.add('C02', wildlife_state, label + wildlife_message, [p['id']], key)
            for code, category in [('C03', 'prohibited'), ('C04', 'luxury_suspected')]:
                status = 'review' if risk == category and category.endswith('suspected') else 'issue' if risk == category else 'pass'
                c.add(code, status, label + f'食材／消费类别 {risk}；原文依据：{d.get("evidence", "")}。', [p['id']], key)
            alcohol = d.get('alcohol_type', 'unknown')
            name = normalized(d.get('name'))
            forbidden = risk in ('cigarette', 'poker') or alcohol in ('white', 'red', 'other') or name in ('香烟', '扑克', '扑克牌', '白酒', '红酒', '啤酒', '葡萄酒', '黄酒', '威士忌')
            # unknown 仅表示分类未填写，不能推断文字不清；不按“醉”“酒”等单字匹配菜名。
            status = 'issue' if forbidden else 'pass' if name else 'review'
            message = '菜单包含香烟、酒水或扑克。' if forbidden else '当前菜品／收费项未发现香烟、酒水或扑克的明确线索。' if name else '菜品／收费项名称缺失，请补充名称后核实。'
            c.add('C11', status, label + message, [p['id']], key)
            for q, j, other in items[:n]:
                if not normalized(d.get('name')) or normalized(d.get('name')) != normalized(other.get('name')):
                    continue
                repeated = True
                previous = money(other.get('unit_price'))
                state = 'review' if price is None or previous is None else 'issue' if price != previous else 'pass'
                c.add('H01', state, ('同一菜单同菜价格不一致。' if state == 'issue' else '') + f'{d.get("name")}：单价 {price} / {previous}。', list(dict.fromkeys([p['id'], q['id']])), f'{key}-{q["id"]}-{j}')
        if not repeated:
            c.add('H01', 'na', '同一菜单中未发现同名菜品。', refs, group)
    if split_groups:
        count = sum(split_counts) if None not in split_counts else None
        state = 'review' if count is None or expected is None else 'pass' if count == expected else 'issue'
        c.add('P04', state, ('菜单人数与申请人数不一致。' if state == 'issue' else '') + f'已确认分桌菜单人数合计 {count}；申请人数 {expected}。', app_refs + [p['id'] for p in menus])
    labels = {'breakfast': '早餐', 'lunch': '午餐', 'dinner': '晚餐', 'unknown': '未填写'}
    for p in menus:
        d = p['data']; refs = app_refs + [p['id']]; key = str(p['id'])
        day, actual_day = app.get('reception_date'), d.get('dining_date')
        state = 'review' if not day or not actual_day else 'pass' if day == actual_day else 'issue'
        c.add('P07', state, ('菜单日期与申请日期不一致。' if state == 'issue' else '') + f'业务招待申请单接待日期 {day}；菜单日期 {actual_day}。', refs, key)
        meal, actual_meal = app.get('meal') or 'unknown', menu_meal(d.get('dining_time'))
        state = 'review' if 'unknown' in (meal, actual_meal) else 'pass' if meal == actual_meal else 'issue'
        c.add('P08', state, ('菜单餐次与申请餐次不一致。' if state == 'issue' else '') + f'业务招待申请单餐次 {labels.get(meal, meal)}；菜单时间 {d.get("dining_time")}，判定为{labels[actual_meal]}。', refs, key)
        restaurant, stamp = normalized(d.get('restaurant')), normalized(d.get('stamp'))
        state = compare_merchant_names(restaurant, stamp)
        message = '菜单饭店名与盖章名称不一致。' if state == 'issue' else '疑似同一商户，名称可能存在识别漏字，请核实。' if state == 'review' and restaurant and stamp else ''
        c.add('I07', state, message + f'菜单饭店名：{restaurant}；盖章名称：{stamp}。', [p['id']], key)
    codes = {r.rule for r in c.results.values()}
    return [r.model_dump(mode='json') for r in c.finish() if r.rule in codes] + menu_invoice_checks(active) + menu_history_checks(active, candidates)
