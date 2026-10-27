"""费用运算、逐行风险与酒水限价。"""
from decimal import Decimal
from backend.services import reception_wines
from backend.services.reception_rules import Checks, POLICY, money, cents, normalized


def inspect_finance(c: Checks, info: dict, pages: list[dict], app: dict, wines: list[dict] | None = None) -> None:
    from backend.services.reception_invoice_rules import primary_invoices
    menus=[p for p in pages if p['kind']=='menu']; invoices=primary_invoices(pages)
    groups=sorted({p['group'] for p in menus+invoices})
    all_totals=[]
    for group in groups:
        ms=[p for p in menus if p['group']==group]; fs=[p for p in invoices if p['group']==group]
        refs=[p['id'] for p in ms+fs]
        totals=[money(p['data'].get('total')) for p in ms if p['data'].get('total') is not None]
        # 同一菜单的续页只允许一个最终合计，避免重复计算。
        total=totals[0] if len(totals)==1 else None
        if total is not None: all_totals.append(total)
        dishes=[(p,d) for p in ms for d in p['data'].get('items',[])]
        discounts=[money(p['data'].get('discount')) for p in ms if p['data'].get('total') is not None]
        valid_rows=bool(dishes) and all(d.get('amount') is not None and d.get('amount_confirmed') for _,d in dishes)
        calculated=sum((money(d['amount']) for _,d in dishes),Decimal(0)) if valid_rows else None
        if calculated is not None and len(discounts)==1 and discounts[0] is not None:
            calculated-=discounts[0]
        else: calculated=None
        c.add('F03','review' if total is None or calculated is None else ('pass' if calculated==total else 'issue'),
              f'对应组 {group}：明细减优惠={calculated}；应付={total}。同菜单续页只在最终页填写总额和优惠；明确无优惠填0。',refs,group)
        invoice_totals=[money(p['data'].get('total')) for p in fs]
        known=bool(fs) and all(v is not None for v in invoice_totals) and total is not None
        sum_inv=sum(invoice_totals,Decimal(0)) if known else None
        c.add('F05','review' if not known else ('pass' if sum_inv==total else 'issue'),f'对应组 {group}：发票价税合计 {sum_inv}；菜单应付 {total}',refs,group)
    menu_total=sum(all_totals,Decimal(0)) if menus and len(all_totals)==len({p['group'] for p in menus}) else None
    all_invoice=[money(p['data'].get('total')) for p in invoices]
    invoice_total=sum(all_invoice,Decimal(0)) if invoices and all(v is not None for v in all_invoice) else None
    c.add('F01','pass' if menu_total is not None and invoice_total is not None else 'review',f'菜单总额 {menu_total}；发票价税合计 {invoice_total}',[p['id'] for p in menus+invoices])
    for p in invoices:
        d=p['data']; net,tax,total=[money(d.get(k)) for k in ('net','tax','total')]
        c.add('F04','review' if None in (net,tax,total) else ('pass' if net+tax==total else 'issue'),f'不含税 {net} + 税额 {tax}；价税合计 {total}',[p['id']],str(p['id']))
    amount=money(info.get('amount'))
    c.add('F06','review' if None in (amount,menu_total) else ('pass' if amount==menu_total else 'issue'),
          f'报销餐费 {amount}；菜单 {menu_total}。发票与菜单金额在菜单单项审核核对。',[p['id'] for p in menus])
    extra=money(info.get('external_alcohol')); budget=money(app.get('budget')); scope=app.get('budget_scope')
    cost=menu_total if scope=='meal' else menu_total+extra if scope=='meal_and_alcohol' and menu_total is not None and extra is not None else None
    c.add('F07','review' if cost is None or budget is None else ('pass' if cost<=budget else 'issue'),f'预算范围 {scope}；预算 {budget}；同口径费用 {cost}',[p['id'] for p in pages if p['kind']=='application']+[p['id'] for p in menus])
    diners=info.get('actual_diners'); level=app.get('level'); rate=money(POLICY['rates'].get(level))
    complete=menu_total is not None and extra is not None and diners and rate is not None
    full=menu_total+extra if complete else None
    c.add('F08','review' if not complete else ('pass' if full<=rate*diners else 'issue'),
          f'餐费 {menu_total} + 额外酒水 {extra}；确认总人数 {diners}；级别 {level}；标准 {rate} 元/人。'+
          (f'费用 {full}；上限 {rate*diners}；人均显示 {cents(full/diners)}。' if complete else '信息不足不能按0计。'),[p['id'] for p in pages if p['kind'] in ('application','menu','alcohol')])
    c.add('F09','pass' if extra is not None else 'review',f'人工确认额外应计酒水 {extra} 元；菜单内酒水不重复相加。')
    wine_index = reception_wines.lookup(wines or [])
    kind_of: dict[tuple[int, int], str] = {}
    dishes=[(p,i,d) for p in pages if p['kind'] in ('menu','alcohol') for i,d in enumerate(p['data'].get('items',[]))]
    for p,i,d in dishes:
        ref=[p['id']]; key=f'{p["id"]}-{i+1}'; label=f'第{i+1}项 {d.get("name", "")}：'
        alcohol=d.get('alcohol_type','unknown')
        if p['kind']=='menu':
            price,quantity,amount=[money(d.get(k)) for k in ('unit_price','quantity','amount')]
            ready=None not in (price,quantity,amount) and d.get('pricing_confirmed') and d.get('amount_confirmed')
            computed=cents(price*quantity) if ready else None
            source=amount
            c.add('F02','review' if not ready or source is None else ('pass' if computed==source else 'issue'),label+f'{price}×{quantity}={computed}；原单行金额 {source}',ref,key)
            known=amount is not None and d.get('amount_confirmed')
            c.add('F10','review' if not known else ('issue' if amount>500 else 'pass'),label+f'行金额 {amount}；超过500元重点关注，不直接认定违规。',ref,key,attention=bool(known and amount>500))
            risk=d.get('risk','unknown')
            c.add('C01','pass' if d.get('name') and risk!='unknown' else 'review',label+'需能明确消费内容，笼统套餐需补充明细。',ref,key)
            for code,hit in [('C02','protected_suspected'),('C03','prohibited'),('C04','luxury_suspected'),('C05','cigarette')]:
                status='review' if risk=='unknown' or risk==hit and 'suspected' in hit else 'issue' if risk==hit else 'pass'
                c.add(code,status,label+d.get('evidence','')+f'；提取风险类别 {risk}。不凭模糊关键词直接认定。',ref,key,attention=risk==hit)
            prohibited=alcohol in ('white','red','other') or risk in ('poker','beverage') or normalized(d.get('name')) in ('扑克','扑克牌')
            state='issue' if prohibited else 'review' if risk=='unknown' or alcohol=='unknown' else 'pass'
            c.add('C11',state,label+('菜单不得包含酒水、饮料或扑克，请核实并处理。' if prohibited else '消费内容不明确，需核实是否包含酒水或扑克。' if state=='review' else '未识别出酒水或扑克。')+' 原文依据：'+d.get('evidence',''),ref,key)
        if p['kind']=='menu' and alcohol not in ('white','red','other'):
            # 酒水审核只核对菜单中的酒水项目；普通菜品由菜单单项审核负责。
            kind_of[(p['id'],i)] = alcohol
            c.add('C06','na',label+'菜单项目未归类为酒水，酒水审核不重复核对。',ref,key)
            for code in ('C07','C08'): c.add(code,'na',label+'非酒水项目。',ref,key)
            continue
        wine, ambiguous = reception_wines.match(wine_index, d.get('name'), d.get('specification')) if (p['kind']=='alcohol' or alcohol in ('white','red','other')) else (None, False)
        if p['kind']=='alcohol':
            alcohol = (wine.get('kind') if wine else 'unknown')
        kind_of[(p['id'],i)] = alcohol
        price,volume=(money(wine.get('bottle_price')),money(wine.get('bottle_ml'))) if wine else (None,None)
        if p['kind']=='alcohol' or alcohol in ('white','red','other'):
            if ambiguous:
                c.add('C06','review',label+'酒水库存在多个同名品种记录，无法区分规格，请先整理酒水库。',ref,key)
            elif wine is None:
                c.add('C06','review',label+'酒水库无对应品种记录，请补充酒水库后重新审核。',ref,key)
            elif price is None or volume is None or volume<=0:
                c.add('C06','review',label+'酒水库记录缺少售价或容量，无法计算限价价格。',ref,key)
            else:
                c.add('C06','pass',label+f'匹配酒水库：{wine["name"]}／{wine.get("specification") or "未注规格"}，类型 {wine["kind"]}，售价 {price}，容量 {volume}；用于限价折算。',ref,key)
        else:
            c.add('C06','review' if alcohol=='unknown' else 'pass',label+'酒水类别：'+alcohol,ref,key)
        if wine is None and (p['kind']=='alcohol' or alcohol in ('white','red','other')):
            for code in ('C07','C08'):
                c.add(code,'review',label+'酒水库未能唯一匹配品种及规格，无法核对类型、容量与售价，请核实。',ref,key)
            continue
        if alcohol in ('white','red'):
            ready=price is not None and volume is not None and volume>0
            code='C07' if alcohol=='white' else 'C08'; ml=Decimal(500 if alcohol=='white' else 750)
            c.add('C08' if alcohol=='white' else 'C07','na',label+'不属于该类酒水。',ref,key)
            folded=price/volume*ml if ready else None
            c.add(code,'review' if not ready else ('pass' if folded<=500 else 'issue'),
                  label+('酒水库缺少售价或容量，无法折算限价。' if not ready else f'酒水库售价 {price}／容量 {volume} × {ml}ml；折算 {cents(folded)} 元，上限500元。'),ref,key)
        elif alcohol=='none':
            for code in ('C07','C08'): c.add(code,'na',label+'非酒水项目。',ref,key)
        elif alcohol=='other':
            for code in ('C07','C08'): c.add(code,'na',label+'其他酒类不套用白酒／红酒折算。',ref,key)
    c.add('C09','na','酒水价格依据已并入C06酒水识别，不再单独检查。')
    has_alcohol=any(kind_of.get((p['id'],i)) in ('white','red','other') for p,i,_ in dishes)
    unknown=any(kind_of.get((p['id'],i),'unknown')=='unknown' for p,i,_ in dishes)
    declared=app.get('uses_alcohol','unknown')
    status='review' if unknown or declared=='unknown' else 'issue' if declared=='no' and has_alcohol else 'review' if declared=='yes' and not has_alcohol else 'pass'
    c.add('C10',status,
          f'申请使用酒水：{declared}；实际识别酒水：{has_alcohol}；申请明细：{app.get("alcohol_details", "")}。数量比对由C12用酒数量识别执行。',
          [p['id'] for p in pages if p['kind'] in ('application','menu','alcohol')])
    # C12 用酒数量识别：实际领用数量＝领用数量－退回数量，与申请单酒水数量合计比较。
    alcohol_pages=[p for p in pages if p['kind']=='alcohol']
    refs=[p['id'] for p in alcohol_pages]+[p['id'] for p in pages if p['kind']=='application']
    if not alcohol_pages:
        c.add('C12','na','未上传酒水领料单，用酒数量比对不适用。',refs)
        return
    rows=[d for p in alcohol_pages for d in p['data'].get('items',[])]
    invalid_returns=[f'{p.get("filename") or "领料单"}第{p.get("page_number", 1)}页第{i+1}项 {row.get("name", "")}'
                     for p in alcohol_pages for i,row in enumerate(p['data'].get('items',[]))
                     if row.get('quantity') is not None and row.get('return_quantity') is not None
                     and money(row['return_quantity']) > money(row['quantity'])]
    used=Decimal(0); returns_total=None; actual=None
    complete=bool(rows) and all(row.get('name') and row.get('quantity') is not None and row.get('return_quantity') is not None for row in rows)
    if complete:
        used=sum((money(row['quantity']) for row in rows),Decimal(0))
        returns_total=sum((money(row['return_quantity']) for row in rows),Decimal(0))
        actual=used-returns_total
    app_rows=app.get('alcohol_items',[])
    requested=None
    if app_rows and all((normalized(row.get('name')) or normalized(row.get('brand')))
                        and row.get('quantity') is not None for row in app_rows):
        requested=sum((money(row['quantity']) for row in app_rows),Decimal(0))
    if invalid_returns:
        c.add('C12','review','；'.join(invalid_returns)+'：单行退回数量超过领用数量，无法使用其他行数量抵消，请核实后再比较实际领用数量。',refs,'quantity')
    elif not complete or requested is None:
        c.add('C12','review','领料单品种、数量或申请单酒品名称／品牌、数量不完整，无法比较实际领用数量。',refs,'quantity')
    elif actual<0:
        c.add('C12','review',f'退回数量合计 {returns_total} 大于领用数量合计 {used}，实际领用数量为负，请核实。',refs,'quantity')
    elif actual>requested:
        c.add('C12','issue',f'实际领用数量 {actual}（领用 {used}－退回 {returns_total}）；申请单酒水数量合计 {requested}，超过申请数量。',refs,'quantity')
    else:
        c.add('C12','pass',f'实际领用数量 {actual}（领用 {used}－退回 {returns_total}）；申请单酒水数量合计 {requested}，未超过。',refs,'quantity')
    declared_return=money(app.get('alcohol_return_quantity'))
    if invalid_returns:
        c.add('C12','review','存在单行退回数量超过领用数量的异常，退回数量合计暂不能作为有效回库比对依据。',refs,'return')
    elif declared_return is None or returns_total is None:
        c.add('C12','review','领料单退回数量或申请单回库数量不完整，无法比较退回数量。',refs,'return')
    elif returns_total<declared_return:
        c.add('C12','issue',f'领料单退回数量合计 {returns_total}；申请单回库数量 {declared_return}，退回数量少于回库数量。',refs,'return')
    else:
        c.add('C12','pass',f'领料单退回数量合计 {returns_total}；申请单回库数量 {declared_return}，未少于回库数量。',refs,'return')
