"""跨事项人员风险筛查；无结束时间和身份依据时只提示待核实。"""
from collections import defaultdict
from backend.schemas.reception import Finding
from backend.services.reception_checks import merge_application
from backend.services.reception_rules import normalized


def application_people_checks(pages: list[dict], candidates: list[dict]) -> list[dict]:
    own=[p for p in pages if p['active'] and p['kind']=='application']
    app,conflicts=merge_application(own)
    groups=defaultdict(list)
    for p in candidates:
        if p.get('active',True): groups[p['claim_id']].append(p)
    current_people=app.get('guest_list',[])+app.get('host_list',[])
    messages={15:[],16:[]}; related={15:set(),16:set()}
    def add(n, text, claim_id, restricted):
        if restricted: text='其他无权查看的报销事项存在同名人员相关风险，请联系管理员核实。'
        elif claim_id: related[n].add(claim_id)
        if text not in messages[n]: messages[n].append(text)
    if not current_people or any(not normalized(p.get('name')) for p in current_people):
        add(15,'当前人员名单缺失或姓名不完整，无法完整检查。',None,False)
    if not app.get('reception_date') or not (app.get('dining_time') or app.get('meal') in ('breakfast','lunch','dinner')):
        add(15,'接待日期、餐次或用餐时间不足，无法完整检查时间冲突。',None,False)
    if not app.get('guest_list'):
        add(16,'招待人员名单缺失，无法检查所属单位。',None,False)
    for person in app.get('guest_list',[]):
        if not normalized(person.get('name')) or not normalized(person.get('organization') or app.get('organization')):
            add(16,'招待人员姓名或所属单位缺失，请补充核实。',None,False)
    if conflicts or not all(p['reviewed'] for p in own):
        for n in (15,16): add(n,'当前申请页尚未全部复核或存在字段冲突，请核实。',None,False)
    def same_name(a,b):
        if not normalized(a.get('name')) or normalized(a.get('name'))!=normalized(b.get('name')): return False
        return not (a.get('identity') and b.get('identity') and a['identity']!=b['identity'])
    for claim_id, rows in sorted(groups.items()):
        old,_=merge_application(rows)
        if normalized(app.get('number')) and normalized(app.get('number'))==normalized(old.get('number')): continue
        restricted=any(p.get('restricted') for p in rows)
        label=f"流程编号 {old.get('number') or '未填写'}（编号{claim_id}#报销事项）"
        others=old.get('guest_list',[])+old.get('host_list',[])
        pairs=[(a,b) for a in current_people for b in others if same_name(a,b)]
        if pairs:
            day,other_day=app.get('reception_date'),old.get('reception_date')
            meal,other_meal=app.get('meal'),old.get('meal')
            tm,other_tm=app.get('dining_time'),old.get('dining_time')
            same_meal=meal in ('breakfast','lunch','dinner') and meal==other_meal
            same_time=bool(tm and other_tm and tm==other_tm)
            missing=not day or not other_day or (day==other_day and (not tm or not other_tm) and not (meal in ('breakfast','lunch','dinner') and other_meal in ('breakfast','lunch','dinner')))
            if missing or (day==other_day and (same_meal or same_time)):
                names='、'.join(sorted({a['name'] for a,b in pairs}))
                text=f"{names} 与{label}名单重名；本次 {day} {meal} {tm}，其他事项 {other_day} {other_meal} {other_tm}。"+('时间资料不足，请核实是否同一人及用餐时间。' if missing else '存在同日同餐次或相同时间的用餐冲突线索，请核实是否同一人、是否同时参加。')
                add(15,text,claim_id,restricted)
        for person in app.get('guest_list',[]):
            for other in old.get('guest_list',[]):
                if not same_name(person,other): continue
                unit=normalized(person.get('organization')) or normalized(app.get('organization'))
                other_unit=normalized(other.get('organization')) or normalized(old.get('organization'))
                if not unit or not other_unit or unit!=other_unit:
                    add(16,f"{person['name']}：本次单位 {unit or '未填写'}；{label}单位 {other_unit or '未填写'}。请核实是否同名人员、调岗或单位更名。",claim_id,restricted)
    results=[]
    for n,title in ((15,'人员用餐时间冲突'),(16,'招待人员所属单位不一致')):
        results.append(Finding(key=f'AP{n}',rule=f'AP{n}',title=title,status='review' if messages[n] else 'pass',
            message='；'.join(messages[n]) if messages[n] else '在数据库其他有效申请单的已记录信息中未发现对应风险线索；不代表未上传的接待活动不存在。',
            pages=[p['id'] for p in own],related_claims=sorted(related[n]),source='人员历史比对规则',attention=bool(related[n])).model_dump(mode='json'))
    return results
