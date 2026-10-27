"""材料、申请、人数、日期和主体检查。"""
from datetime import date, datetime, time
from backend.services.reception_rules import Checks, normalized, next_month


def merge_application(pages: list[dict]) -> tuple[dict, list[str]]:
    """同一申请的续页可合并；冲突标量置空，不能最后一页静默覆盖。"""
    result, conflicts = {}, []
    for p in pages:
        for key, value in p['data'].items():
            if value is None or value is False or value == '' or value == 'unknown' or value == []:
                continue
            if isinstance(value, list):
                existing = result.setdefault(key, [])
                # 酒水明细按原单逐行累计，相同内容也可能是独立的申请数量。
                existing.extend(value if key == 'alcohol_items' else (v for v in value if v not in existing))
            elif key not in result:
                result[key] = value
            elif result[key] != value and key not in ('raw_text', 'notes', 'readable', 'belongs'):
                conflicts.append(key)
    for key in conflicts:
        result[key] = None
    return result, sorted(set(conflicts))


def menu_meal(dining_time: str | None) -> str:
    """按菜单时间判定餐次：12点前早餐，12至17点午餐，17点后晚餐。"""
    if not dining_time:
        return 'unknown'
    try:
        value = time.fromisoformat(dining_time)
    except (TypeError, ValueError):
        return 'unknown'
    return 'breakfast' if value < time(12) else 'lunch' if value <= time(17) else 'dinner'


def inspect_basics(c: Checks, info: dict, pages: list[dict], app: dict, conflicts: list[str]) -> None:
    by_kind = {k: [p for p in pages if p['kind'] == k] for k in ('application','invoice','menu','alcohol','supplement')}
    apps = by_kind['application']; menus = by_kind['menu']; invoices = by_kind['invoice']
    ap = [p['id'] for p in apps]
    for kind, presence, readable in [('application','M01','M02'),('invoice','M04','M05'),('menu','M06','M07')]:
        rows = by_kind[kind]
        c.compare(presence, bool(rows), '已上传对应材料。' if rows else '缺少对应附件，请上传。', [p['id'] for p in rows])
        for p in rows:
            d = p['data']
            fields = {'invoice':['number','issued_on','buyer','seller','total'], 'menu':['items'], 'application':[]}[kind]
            missing = [f for f in fields if d.get(f) in (None,'',[])]
            c.add(readable, 'pass' if d.get('readable') == 'yes' and not missing else 'review',
                  '页面完整可读。' if not missing and d.get('readable') == 'yes' else '页面未确认完整可读或缺少关键内容：'+', '.join(missing), [p['id']], str(p['id']))
    approvals = app.get('approvals', [])
    c.add('M03', 'pass' if approvals else 'review', '已提供审批记录。' if approvals else '未见对应审批记录，不能直接认定未审批。', ap)
    stock = info.get('stock_alcohol', 'unknown')
    alcohol_pages = by_kind['alcohol']
    if stock == 'unknown':
        c.add('M09', 'review', '公司酒水领用情况必须明确，请选择“有领用”或“未领用”。')
    elif not alcohol_pages:
        c.add('M09', 'na' if stock == 'no' else 'review',
              '本次未领用公司酒水。' if stock == 'no' else '已选择有领用，但未见酒水领料单。')
    if stock == 'no' and alcohol_pages:
        c.add('M09', 'review', '标记未领用但存在酒水领料单，请核实领用情况。', [], 'stock')
    if alcohol_pages:
        app_department = normalized(app.get('department'))
        for p in alcohol_pages:
            department = normalized(p['data'].get('department'))
            if not department or not app_department:
                c.add('M09', 'review', '领料单领用部门或申请单申办部门缺失，无法确认是否为同一部门。', [p['id']], str(p['id']))
            elif department == app_department:
                c.add('M09', 'pass', f'领料单领用部门 {department}；申请单申办部门 {app_department}，判断为同一部门。', [p['id']], str(p['id']))
            else:
                c.add('M09', 'issue', f'领料单领用部门 {department}；申请单申办部门 {app_department}，不一致，请核实。', [p['id']], str(p['id']))
    c.add('M08', 'na' if stock == 'no' else ('review' if stock == 'unknown' else ('pass' if by_kind['alcohol'] else 'issue')),
          '未领用时不要求领料单；有领用必须提供。', [p['id'] for p in by_kind['alcohol']])
    if stock == 'no' and not by_kind['alcohol']: c.add('M10','na','本笔未领用公司酒水。')
    for p in by_kind['alcohol']:
        d=p['data']; items=d.get('items') or []
        complete=bool(items) and all(item.get('name') and item.get('quantity') is not None and item.get('return_quantity') is not None for item in items)
        c.add('M10','pass' if complete and d.get('reception_reference') else 'review',
              '核对品种、领用数量、退回数量及接待单位；退回数量只核对记录，不计算净领用量。',[p['id']],str(p['id']))
    special = info.get('special_required')
    if not by_kind['supplement']:
        c.add('M11','na','补充材料阶段已移除，不再要求提供。')
    else:
        c.add('M11', 'na' if special=='no' else ('pass' if special=='yes' else 'review'),
              '检查已提及的特殊审批／备案材料。',[p['id'] for p in by_kind['supplement']])
    for p in pages:
        if p['kind']=='alcohol': continue
        c.add('M12','pass' if p['data'].get('belongs')=='yes' else 'review','请确认本页属于本次接待。',[p['id']],str(p['id']))
    org=normalized(app.get('organization'))
    for p in by_kind['alcohol']:
        ref=normalized(p['data'].get('reception_reference'))
        if not ref or not org:
            c.add('M12','review','领料单接待单位或申请单招待单位缺失，无法确认是否同一接待。',[p['id']],str(p['id']))
        elif ref==org:
            c.add('M12','pass',f'领料单接待单位 {ref}；申请单招待单位 {org}，判断为同一接待。',[p['id']],str(p['id']))
        elif ref in org or org in ref:
            c.add('M12','review',f'领料单接待单位 {ref}；申请单招待单位 {org}，名称仅部分相同，无法确认是否同一接待，请核实。',[p['id']],str(p['id']))
        else:
            c.add('M12','issue',f'领料单接待单位 {ref}；申请单招待单位 {org}，不一致，请核实是否同一接待。',[p['id']],str(p['id']))
    if conflicts: c.add('M12','review','申请续页字段冲突，未自动选取：'+', '.join(conflicts),ap,'conflict')
    submitted = datetime.fromisoformat(app['submitted_at']) if app.get('submitted_at') else None
    day = date.fromisoformat(app['reception_date']) if app.get('reception_date') else None
    tm = time.fromisoformat(app['dining_time']) if app.get('dining_time') else None
    c.add('A01','pass' if submitted else 'review','申请发起时间：'+str(submitted),ap)
    c.add('A02','pass' if day and tm else 'review','申请用餐时间：'+str(day)+' '+str(tm),ap)
    if submitted and day and tm:
        dining=datetime.combine(day,tm)
        early=tm < time(17)
        valid=submitted.date()<day or (not early and submitted.date()==day and submitted.time()<time(12))
        code='A03' if early else 'A04'; other='A04' if early else 'A03'
        c.add(other,'na','用餐时间属于另一时段。',ap)
        c.compare('A05',submitted<dining,f'申请 {submitted}；用餐 {dining}',ap)
        c.add(code,'na' if submitted>=dining else ('pass' if valid else 'issue'),
              '已由A05提示用餐后申请。' if submitted>=dining else ('17点前须最迟前一天申请。' if early else '17点及以后须最迟当天12:00之前申请。')+f'申请：{submitted}；用餐：{dining}',ap)
        required=[a for a in approvals if a.get('required')]
        known=info.get('approvals_confirmed') and required and all(a.get('at') and a.get('approved')!='unknown' for a in required)
        c.add('A06','review' if not known else ('pass' if all(datetime.fromisoformat(a['at'])<dining and a['approved']=='yes' for a in required) else 'issue'),
              '只核对人工确认的必要节点；须全部在接待开始前有效同意。',ap)
    required=[a for a in approvals if a.get('required')]
    c.add('A07','pass' if info.get('approvals_confirmed') and required and all(a.get('approved')=='yes' for a in required) else 'review',
          '根据人工选定的最终有效审批记录判断，历史退回不直接判未通过。',ap)
    c.add('A08','na' if special=='no' else 'review','存在特殊处理依据时由人工核实其适用性，不自动消除异常。',[p['id'] for p in by_kind['supplement']])
    guests,hosts=app.get('guests'),app.get('hosts')
    c.add('P01','pass' if guests is not None and guests>0 and hosts is not None else 'review',f'接待 {guests} 人；陪同 {hosts} 人。',ap)
    for code,field,count in [('P02','guest_list',guests),('P03','host_list',hosts)]:
        names=app.get(field,[])
        if app.get(field+'_complete')=='yes' and count is not None:
            c.compare(code,len(names)==count,f'名单 {len(names)} 人；填报 {count} 人。',ap)
    if guests is not None and hosts is not None:
        upper=guests if guests<=5 else 5+(guests-5)//2
        c.compare('P05',hosts<=upper,f'接待 {guests} 人；允许陪同 {upper} 人；申请陪同 {hosts} 人。',ap)
        groups={p['group'] for p in menus}
        table_counts=[]
        for group in groups:
            members=[p for p in menus if p['group']==group]
            counts={(p['data'].get('diners'),p['data'].get('diners_scope')) for p in members if p['data'].get('diners') is not None}
            refs=ap+[p['id'] for p in members]
            if len(counts)!=1:
                c.add('P04','review','同组人数缺失或续页人数含义冲突，不能重复累计。',refs,group)
                table_counts.append(None)
                continue
            n,meaning=next(iter(counts))
            if meaning=='group':
                table_counts.append(n)
            else:
                c.add('P04','review' if meaning!='total' else ('pass' if n==guests+hosts else 'issue'),f'菜单人数 {n}；申请 {guests}+{hosts}={guests+hosts} 人。须确认人数为总人数。',refs,group)
                table_counts.append(None)
        if table_counts and any(p['data'].get('diners_scope')=='group' for p in menus):
            known=all(v is not None for v in table_counts)
            total=sum(table_counts) if known else None
            c.add('P04','review' if not known else ('pass' if total==guests+hosts else 'issue'),f'人工确认互不重叠的分桌人数合计 {total}；申请总人数 {guests+hosts}。每组续页只计一次。',ap+[p['id'] for p in menus],'tables')
        actual=info.get('actual_diners')
        c.add('P04','review' if actual is None else ('pass' if actual==guests+hosts else 'issue'),f'确认实际总人数 {actual}；申请总人数 {guests+hosts}。',ap,'actual')
        count=info.get('summary_count'); scope=info.get('summary_scope')
        if count is not None and scope in ('guests','total'):
            expected=guests if scope=='guests' else guests+hosts
            c.compare('P06',count==expected,f'摘要 {count} 人；对应申请 {expected} 人。',ap)
    for p in menus:
        d=p['data']; refs=ap+[p['id']]; suffix=str(p['id'])
        c.add('P07','review' if not day or not d.get('dining_date') else ('pass' if str(day)==d['dining_date'] else 'issue'),f'申请日期 {day}；菜单日期 {d.get("dining_date")}',refs,suffix)
        meals=(app.get('meal','unknown'),menu_meal(d.get('dining_time')))
        labels={'breakfast':'早餐','lunch':'午餐','dinner':'晚餐','unknown':'待核实'}
        c.add('P08','review' if 'unknown' in meals or None in meals else ('pass' if meals[0]==meals[1] else 'issue'),f'申请餐次 {labels.get(meals[0], "待核实")}；菜单用餐时间 {d.get("dining_time") or "未填写"}，判定为{labels[meals[1]]}。12:00前为早餐，12:00至17:00（含17:00）为午餐，17:00后为晚餐。',refs,suffix)
    for p in apps+menus:
        d=p['data']; t=d.get('dining_time'); meal=menu_meal(t) if p['kind']=='menu' else d.get('meal')
        conflict=t and ((t>='18:00' and meal in ('breakfast','lunch')) or (t<'12:00' and meal=='dinner'))
        c.add('P09','review' if conflict or not t or meal in (None,'unknown') else 'pass',f'时间 {t}；餐次 {meal}。冲突时不得静默选取。',[p['id']],str(p['id']))
    actual_day=info.get('reception_date')
    c.add('P07','review' if not actual_day or not day else ('pass' if actual_day==str(day) else 'issue'),f'实际接待日期 {actual_day}；申请日期 {day}',ap,'actual')
    for p in invoices:
        d=p['data']; suffix=str(p['id']); linked=[m for m in menus if m['group']==p['group']]
        for code,target,refs in [('I01',actual_day,ap)]+[('I02',m['data'].get('dining_date'),[m['id']]) for m in linked]:
            c.add(code,'review' if not d.get('issued_on') or not target else ('pass' if d['issued_on']>=target else 'issue'),
                  f'开票日期 {d.get("issued_on")}；比较日期 {target}。不限制延迟天数。',[p['id']]+refs,suffix+'-'+str(refs))
        dates=bool(d.get('issued_on') and actual_day and linked and all(m['data'].get('dining_date') for m in linked))
        c.add('I03','pass' if dates else 'review','检查开票、接待及对应菜单日期是否齐全。',[p['id']],suffix)
        sig=d.get('signature_count')
        c.add('I04','review' if sig is None or d.get('readable')!='yes' else ('pass' if sig>=2 else 'issue'),
              f'可辨认签字痕迹 {sig} 处；{d.get("signature_evidence", "")}。打印开票人及审批名单不计入。',[p['id']],suffix)
        buyer=normalized(d.get('buyer')); entity=normalized(info.get('entity'))
        c.add('I05','review' if not buyer or not entity else ('pass' if buyer==entity else 'issue'),f'购买方：{buyer}；报销主体：{entity}',[p['id']],suffix)
        for m in linked:
            seller=normalized(d.get('seller')); stamp=normalized(m['data'].get('stamp'))
            c.add('I06','review' if not seller or not stamp else ('pass' if seller==stamp else 'issue'),f'销售方：{seller}；印章：{stamp}',[p['id'],m['id']],suffix+'-'+str(m['id']))
    for p in menus:
        d=p['data']; restaurant=normalized(d.get('restaurant')); stamp=normalized(d.get('stamp'))
        c.add('I07','review' if not restaurant or not stamp else ('pass' if restaurant==stamp else 'issue'),f'饭店：{restaurant}；印章：{stamp}',[p['id']],str(p['id']))
        c.add('I08','pass' if restaurant and stamp else 'review','须有可辨认的饭店名及印章名称，点菜单标题不算店名。',[p['id']],str(p['id']))
    end=info.get('reception_date'); reported=info.get('submitted_on')
    c.add('R01','pass' if end and reported else 'review',f'接待日期 {end}；报销发起 {reported}')
    if end and reported:
        deadline=next_month(date.fromisoformat(end)); submitted_day=date.fromisoformat(reported)
        c.compare('R02',submitted_day<=deadline,f'最迟 {deadline} 发起；实际 {reported}；逾期 {max(0,(submitted_day-deadline).days)} 天。')
        c.compare('R03',reported>=end,f'接待 {end}；报销 {reported}')
    events=info.get('independent_events')
    c.add('R04','review' if events is None or events!=1 else 'pass',f'人工确认独立接待次数：{events}。多附件不等于多次接待。')
    basis=info.get('verification_basis'); recipient=info.get('recipient_type','unknown'); venue=info.get('venue_type','unknown')
    c.add('R05','pass' if recipient!='unknown' and basis else 'review','接待对象性质：'+recipient+'；依据：'+(basis or '未提供'))
    c.add('R06','review' if recipient=='unknown' or not basis else ('issue' if recipient=='prohibited' else 'pass'),'按明确身份依据核对，不能凭单位名称推断。')
    c.add('R07','review' if recipient=='unknown' or (recipient=='municipal_soe' and (not basis or info.get('meal_type')=='unknown')) else ('issue' if recipient=='municipal_soe' and info.get('meal_type')=='banquet' else 'na' if recipient!='municipal_soe' else 'pass'),'市属国企间商务交流只可安排工作餐，不得商务宴请。')
    c.add('R08','pass' if info.get('venue') else 'review','实际场所：'+info.get('venue',''))
    c.add('R09','pass' if venue=='designated' and basis else 'review','非内部或定点须核实安排依据；无名单不得自动判定。')
    c.add('R10','review' if venue=='unknown' or not basis else ('issue' if venue=='prohibited' else 'pass'),'场所类型：'+venue+'；依据：'+(basis or '未提供'))
