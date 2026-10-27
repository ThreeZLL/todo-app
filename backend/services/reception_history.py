"""历史规则只比较可见、已复核记录，明确证据范围与限制。"""
from backend.services.reception_rules import Checks, normalized, money
from backend.services.reception_checks import merge_application


def inspect_history(c: Checks, info: dict, pages: list[dict], app: dict, history: list[dict]) -> None:
    menus=[p for p in pages if p['kind']=='menu']
    for p in menus:
        items=p['data'].get('items',[])
        for i,d in enumerate(items):
            name=normalized(d.get('match_name') or d.get('name')); price=money(d.get('unit_price'))
            for j,other in enumerate(items[:i]):
                if name and name==normalized(other.get('match_name') or other.get('name')):
                    op=money(other.get('unit_price')); key=f'{p["id"]}-{i}-{j}'
                    c.add('H01','review' if price is None or op is None else ('issue' if price!=op else 'pass'),
                          f'{name}：第{j+1}行 {op} 与第{i+1}行 {price}；规格 {other.get("specification")} / {d.get("specification")}',[p['id']],key)
            c.add('H03','pass' if name and price is not None else 'review',f'{name}：单价 {price}；行金额不代替单价。',[p['id']],f'{p["id"]}-{i}')
    if menus and not any(r.rule=='H01' for r in c.results.values()):
        c.add('H01','na','未找到同页重复菜品；跨页同菜单另按对应组比较。')
    # 续页也属于同一菜单。
    for pi,p in enumerate(menus):
        for q in menus[:pi]:
            if p['group']!=q['group']: continue
            for i,d in enumerate(p['data'].get('items',[])):
                for j,e in enumerate(q['data'].get('items',[])):
                    if normalized(d.get('match_name') or d.get('name')) and normalized(d.get('match_name') or d['name'])==normalized(e.get('match_name') or e.get('name')):
                        a,b=money(d.get('unit_price')),money(e.get('unit_price'))
                        c.add('H01','review' if a is None or b is None else 'issue' if a!=b else 'pass',f'同菜单续页 {d["name"]} 单价 {a} / {b}',[p['id'],q['id']],f'{p["id"]}-{q["id"]}-{i}-{j}')
    comparable=0; identities=app.get('guest_list',[])+app.get('host_list',[])
    event=app.get('number'); day=info.get('reception_date')
    for old in history:
        opages=[p for p in old['pages'] if p['active'] and p['reviewed']]
        oa,_=merge_application([p for p in opages if p['kind']=='application'])
        if event and normalized(event)==normalized(oa.get('number')): continue
        if old.get('same_files'): continue
        for p in menus:
            merchant=normalized(p['data'].get('merchant_key'))
            for q in [x for x in opages if x['kind']=='menu']:
                if not merchant or merchant!=normalized(q['data'].get('merchant_key')): continue
                comparable+=1
                for i,d in enumerate(p['data'].get('items',[])):
                    matching=[e for e in q['data'].get('items',[]) if normalized(d.get('match_name') or d.get('name')) and normalized(d.get('match_name') or d['name'])==normalized(e.get('match_name') or e.get('name'))]
                    distinct={}
                    for e in matching: distinct.setdefault(str(e.get('unit_price')),e)
                    for price,e in distinct.items():
                        a,b=money(d.get('unit_price')),money(e.get('unit_price'))
                        c.add('H02','review' if a is None or b is None else 'issue' if a!=b else 'pass',
                              f'{d["name"]}：本次 {a}；历史 {b}（{q["data"].get("dining_date")}）；规格 {d.get("specification")} / {e.get("specification")}；单位 {d.get("unit")} / {e.get("unit")}',
                              [p['id'],q['id']],f'{p["id"]}-{q["id"]}-{i}-{price}',[old['id']])
                features=('style_layout','style_heading','style_columns','style_stamp')
                known=all(p['data'].get(k) not in (None,'','unknown') and q['data'].get(k) not in (None,'','unknown') for k in features)
                differences=[f'{k}: {p["data"].get(k)} / {q["data"].get(k)}' for k in features if normalized(p['data'].get(k))!=normalized(q['data'].get(k))]
                c.add('H04','review' if not known else ('issue' if differences else 'pass'),
                      '已比较版式、印刷标题、列名和印章形状（排除拍摄差异）；'+('；'.join(differences) if differences else '已知特征一致。')+' 更细微差异可对照原图核实。',
                      [p['id'],q['id']],f'{p["id"]}-{q["id"]}',[old['id']])
        if day and day==old['info'].get('reception_date'):
            people=oa.get('guest_list',[])+oa.get('host_list',[])
            for i,p in enumerate(identities):
                for j,q in enumerate(people):
                    if not normalized(p.get('name')) or normalized(p['name'])!=normalized(q.get('name')): continue
                    same=bool(p.get('identity') and p['identity']==q.get('identity'))
                    code='H05' if same else 'H06'
                    c.add(code,'issue' if same else 'review',f'{p["name"]} 在 {day} 两笔名单出现；单位 {p.get("organization")} / {q.get("organization")}。'+('人工人员标识相同，提示同日重复参加。' if same else '尚未确认同名人员是否同一人，请填写人员标识或记录核实说明。'),
                          [p['id'] for p in pages if p['kind']=='application']+[p['id'] for p in opages if p['kind']=='application'],f'{old["id"]}-{i}-{j}',[old['id']],attention=True)
        for key,decision in old.get('decisions',{}).items():
            if decision.get('outcome')!='confirmed': continue
            code=key.split(':')[0]
            hits=[r for r in c.results.values() if r.rule==code and r.status=='issue']
            if hits: c.add('H08','review',f'历史事项 #{old["id"]} 已确认规则 {code} 的问题；本次再次触发，请独立核实。',[],f'{old["id"]}-{code}',[old['id']],attention=True)
    c.add('H07','review',f'历史范围：当前用户可见的 {len(history)} 笔报销；已确认同店的历史菜单 {comparable} 页。未覆盖的数据不能作无异常结论。',limitation=True)
    for code in ('H02','H04','H05','H06','H08'):
        if not any(r.rule==code for r in c.results.values()):
            c.add(code,'review','当前已复核历史中没有足够的可比记录或确认命中；不代表全部历史无异常。',limitation=True)
