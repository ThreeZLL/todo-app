"""按金额建立不重复使用的菜单／发票组合，再独立核对名称和日期。"""
from decimal import Decimal
from backend.services.reception_rules import Checks, normalized, money
from backend.services.reception_invoice_rules import primary_invoices
from backend.services.reception_merchant_names import merchant_name, compare_merchant_names


def amount_partitions(menu_amounts: list[Decimal], invoice_amounts: list[Decimal]) -> tuple[list, bool]:
    """寻找覆盖全部材料、分组最细的金额对应关系；保留歧义，不任意复用发票。

    有界搜索避免组合爆炸。达到边界时返回不确定，不能把未完成搜索当作通过。
    """
    if len(menu_amounts) + len(invoice_amounts) > 20:
        return [], True
    def sums(values):
        result = {0: Decimal(0)}
        for mask in range(1, 1 << len(values)):
            bit = mask & -mask
            result[mask] = result[mask ^ bit] + values[bit.bit_length()-1]
        return result
    ms, fs = sums(menu_amounts), sums(invoice_amounts)
    by_amount = {}
    for mask, value in fs.items():
        if mask: by_amount.setdefault(value, []).append(mask)
    best, solutions, visits, exhausted = -1, [], 0, False
    def search(mm, fm, blocks):
        nonlocal best, solutions, visits, exhausted
        visits += 1
        if visits > 20000:
            exhausted = True
            return
        if not mm and not fm:
            if len(blocks) > best:
                best, solutions = len(blocks), [blocks]
            elif len(blocks) == best and len(solutions) < 2:
                solutions.append(blocks)
            return
        if not mm or not fm or len(blocks) + min(mm.bit_count(), fm.bit_count()) < best:
            return
        anchor = mm & -mm
        # 小组合优先；后续仍搜索所有更优/等优解，不能因先命中而误判唯一。
        subsets = []; sub = mm
        while sub:
            if sub & anchor: subsets.append(sub)
            sub = (sub-1) & mm
        for sub in sorted(subsets, key=int.bit_count):
            for inv in by_amount.get(ms[sub], []):
                if inv & fm == inv:
                    search(mm ^ sub, fm ^ inv, blocks + [(sub, inv)])
                    if exhausted: return
    search((1 << len(menu_amounts))-1, (1 << len(invoice_amounts))-1, [])
    return solutions, exhausted


def menu_invoice_checks(pages: list[dict]) -> list[dict]:
    active = [p for p in pages if p['active']]
    menus = [p for p in active if p['kind'] == 'menu']
    invoices = primary_invoices(active)
    if not menus: return []
    c = Checks(active)
    groups = [[p for p in menus if p['group'] == group] for group in sorted({p['group'] for p in menus})]
    amounts = []
    for rows in groups:
        values = [money(p['data'].get('total')) for p in rows if p['data'].get('total') is not None]
        amounts.append(values[0] if len(values) == 1 else None)
    inv_amounts = [money(p['data'].get('total')) for p in invoices]
    refs = [p['id'] for p in menus+invoices]
    menu_total = sum(amounts, Decimal(0)) if None not in amounts else None
    invoice_total = sum(inv_amounts, Decimal(0)) if invoices and None not in inv_amounts else None
    complete = menu_total is not None and invoice_total is not None
    state = 'review' if not complete else 'pass' if menu_total == invoice_total else 'issue'
    if not invoices: state = 'issue'
    difference = menu_total-invoice_total if complete else None
    c.add('F05', state, ('菜单金额与发票金额不一致。' if state == 'issue' else '') + f'菜单总应付金额合计 {menu_total} 元；发票价税合计 {invoice_total} 元；差额 {difference} 元。', refs)
    solutions, exhausted = amount_partitions(amounts, inv_amounts) if complete and state == 'pass' else ([], False)
    if state == 'issue':
        c.add('I06', 'issue', '菜单找不到对应发票，菜单盖章名称与发票销售方不一致。'+f'菜单合计 {menu_total} 元；发票合计 {invoice_total} 元。', refs)
        c.add('I02', 'review', '金额未匹配，无法确定对应发票的开票日期。', refs)
    elif not complete or exhausted or len(solutions) != 1:
        message = '金额缺失或同组菜单总金额不唯一。' if not complete else '金额组合过多，需核实对应关系。' if exhausted else '存在多种等价金额对应关系，需核实对应发票。'
        c.add('I06', 'review', message, refs)
        c.add('I02', 'review', message+'无法确定日期对应关系。', refs)
    else:
        for index, (mm, fm) in enumerate(solutions[0]):
            rows = [p for i, group in enumerate(groups) if mm & (1 << i) for p in group]
            selected = [p for i, p in enumerate(invoices) if fm & (1 << i)]
            linked = [p['id'] for p in rows+selected]
            stamps = {merchant_name(p['data'].get('stamp')) for p in rows}
            sellers = {merchant_name(p['data'].get('seller')) for p in selected}
            # 同一金额组合包含不同饭店时，还需核实各名称对应金额，避免互换金额被掩盖。
            menu_by_name, invoice_by_name = {}, {}
            for i, group in enumerate(groups):
                if not mm & (1 << i): continue
                names = {merchant_name(p['data'].get('stamp')) for p in group}
                if len(names) == 1:
                    name = next(iter(names)); menu_by_name[name] = menu_by_name.get(name, Decimal(0)) + amounts[i]
            for p in selected:
                name = merchant_name(p['data'].get('seller'))
                invoice_by_name[name] = invoice_by_name.get(name, Decimal(0)) + money(p['data']['total'])
            name_state = 'review' if '' in stamps or '' in sellers else 'pass' if stamps == sellers and menu_by_name == invoice_by_name else 'issue'
            suspected = bool(stamps != sellers and '' not in stamps and '' not in sellers and
                             all(any(compare_merchant_names(a, b) != 'issue' for b in sellers) for a in stamps) and
                             all(any(compare_merchant_names(a, b) != 'issue' for a in stamps) for b in sellers))
            if suspected: name_state = 'review'
            message = '疑似同一商户，名称可能存在识别漏字，请核实。' if suspected else '菜单盖章名称与发票销售方不一致。' if name_state == 'issue' else '商户名称缺失，请核实。' if name_state == 'review' else '金额匹配成功，清理印章用途文字后商户名称一致。'
            raw_stamps = '、'.join(sorted({p['data'].get('stamp') or '未填写' for p in rows}))
            raw_sellers = '、'.join(sorted({p['data'].get('seller') or '未填写' for p in selected}))
            c.add('I06', name_state, message + f'菜单盖章名称：{raw_stamps}；发票销售方：{raw_sellers}。', linked, str(index))
            dates = [p['data'].get('dining_date') for p in rows]
            issued = [p['data'].get('issued_on') for p in selected]
            date_state = 'review' if not all(dates) or not all(issued) else 'pass' if min(issued) >= max(dates) else 'issue'
            c.add('I02', date_state, ('开票日期早于菜单日期。' if date_state == 'issue' else '') + f'菜单日期：{dates}；开票日期：{issued}。', linked, str(index))
    return [r.model_dump(mode='json') for r in c.finish() if r.rule in {'F05', 'I06', 'I02'}]
