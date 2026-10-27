"""菜单同酒店历史菜价比对，名称与计价口径明确才比较。"""
from backend.services.reception_rules import Checks, normalized, money
from backend.services.reception_merchant_names import merchant_name


def hotel(data: dict) -> str:
    return merchant_name(data.get('stamp') or data.get('restaurant'))


def menu_history_checks(pages: list[dict], candidates: list[dict]) -> list[dict]:
    menus=[p for p in pages if p['active'] and p['kind']=='menu']
    c=Checks(menus)
    for p in menus:
        merchant=hotel(p['data'])
        for index,item in enumerate(p['data'].get('items',[])):
            name=normalized(item.get('name')); price=money(item.get('unit_price'))
            key=f'{p["id"]}-{index}'
            if not merchant or not name:
                c.add('H02','review','酒店名称或菜品名称缺失，无法比较数据库历史菜价。',[p['id']],key)
                continue
            matches=[(old,d) for old in candidates if hotel(old['data'])==merchant for d in old['data'].get('items',[]) if normalized(d.get('name'))==name]
            if not matches:
                c.add('H02','na',f'{merchant}：{name}，可访问的已复核历史菜单中暂无同店同菜记录。',[p['id']],key)
            for n,(old,d) in enumerate(matches):
                previous=money(d.get('unit_price'))
                unit=normalized(item.get('unit')); old_unit=normalized(d.get('unit'))
                same_basis=bool(unit and unit==old_unit and normalized(item.get('specification'))==normalized(d.get('specification')))
                basis='单价' if same_basis else '行金额'
                current,value=(price,previous) if same_basis else (money(item.get('amount')),money(d.get('amount')))
                state='review' if current is None or value is None else 'pass' if current==value else 'issue'
                process=old.get('process_number') or f'未填写（事项#{old["claim_id"]}）'
                message=f'{merchant} · {name}：与流程编号 {process} 中的历史{basis}'+('存在差异' if state=='issue' else '一致' if state=='pass' else '无法比较')+f'；本次{basis} {current} 元，历史{basis} {value} 元。'
                if not same_basis: message+='单位缺失、单位或规格不一致，按行金额比较。'
                c.add('H02',state,message,[p['id']],key+f'-{n}',[old['claim_id']])
    return [f.model_dump(mode='json') for f in c.finish() if f.rule == 'H02'] if c.results else []
