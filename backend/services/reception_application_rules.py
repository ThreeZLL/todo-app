"""人工确认后的申请单13项审核，金额以Decimal运算。"""
import re
from datetime import datetime, date, time
from decimal import Decimal
from backend.schemas.reception import Finding
from backend.services.reception_checks import merge_application
from backend.services.reception_rules import POLICY, normalized, money

APPLICATION_RULE_VERSION = '2026-10-18.2'
TITLES = ['申请时间是否早于用餐', '17点前用餐是否提前申请或关联备案', '17点及以后用餐是否提前申请',
          '招待与陪餐人数是否有效', '招待人员名单与人数是否一致', '陪同人员名单与人数是否一致',
          '陪餐人数是否超标', '接待等级是否符合陪同人员职务', '预计餐饮费用是否超标',
          '超5000元是否有董事长审批', '用餐时间与餐次是否矛盾', '申请酒水价格是否符合标准', '纪念品预算是否符合标准', '申请单是否重复上传', '人员用餐时间冲突', '招待人员所属单位不一致']
LEGACY_APPLICATION_RULES = {'M01', 'M02', 'M03', 'A01', 'A02', 'A03', 'A04', 'A05', 'A06', 'A07', 'P01', 'P02', 'P03', 'P05'}


def approval_opinion(value: str) -> str:
    """只接受明确意见，优先排除否定、请示、条件和歧义表达。"""
    text = normalized(value)
    if re.search(r'不同意|不予同意|驳回|拒绝|退回', text):
        return 'no'
    if re.fullmatch(r'(?:同意|拟同意|批准|同意办理|同意接待)[。.!！]*(?:来自企业微信)?', text):
        return 'yes'
    return 'unknown'


def allowed_levels(rows: list[dict]) -> set[str] | None:
    """匹配职务而非姓名或审批身份，避免将董事长助理误判为董事长。"""
    if not rows:
        return None
    positions = [normalized(r.get('position')) for r in rows]
    tokens = [t for p in positions for t in re.split(r'[、/，,；;兼\s]+', p)]
    if '董事长' in tokens:
        return {'A', 'B', 'C'}
    if any(t in ('总经理', '副总经理', '常务副总经理', '执行副总经理') for t in tokens):
        return {'B', 'C'} if all(positions) else None
    if any(not p or p in ('未知', '不详', '待确认', '领导', '管理层') for p in positions):
        return None
    return {'C'}


def application_checks(pages: list[dict]) -> list[dict]:
    """仅有效申请页；不使用实际消费或已删除材料替代申请事实。"""
    pages = [p for p in pages if p.get('active', True) and p.get('kind', 'application') == 'application']
    app, conflicts = merge_application(pages)
    refs = [p['id'] for p in pages]
    results = []
    def add(number: int, status: str, message: str, source: str = '已确认业务审核口径（2026-10-09）') -> None:
        if status == 'pass' and (not pages or any(not p['reviewed'] for p in pages)):
            status = 'review'
            message += '；引用材料尚未人工确认。'
        code = f'AP{number:02}'
        results.append(Finding(key=code, rule=code, title=TITLES[number-1], status=status,
                               message=message, pages=refs, source=source).model_dump(mode='json'))
    approvals = app.get('approvals', []) + app.get('filing_records', [])
    first = approvals[0] if approvals else {}
    submitted = datetime.fromisoformat(first['at']) if first.get('at') else None
    day = date.fromisoformat(app['reception_date']) if app.get('reception_date') else None
    tm = time.fromisoformat(app['dining_time']) if app.get('dining_time') else None
    dining = datetime.combine(day, tm) if day and tm else None
    timing = f'第一位人员：{first.get("person") or "未提供"}；审批时间：{submitted or "缺失"}；用餐时间：{dining or "缺失"}。'
    add(1, 'review' if not submitted or not dining else 'pass' if submitted < dining else 'issue', timing)
    for n, early in [(2, True), (3, False)]:
        if tm is None:
            add(n, 'review', '用餐时间缺失，无法确定适用时段。'); continue
        if (tm < time(17)) != early:
            add(n, 'na', '本次用餐属于另一时段。'); continue
        valid = bool(submitted and day and (submitted.date() < day or
                     (not early and submitted.date() == day and submitted.time() < time(12))))
        if valid:
            add(n, 'pass', timing); continue
        if early and app.get('related_process'):
            verified = app.get('related_process_verified') == 'yes' and bool(app.get('filing_evidence'))
            add(n, 'pass' if verified else 'review', timing + ('已核实关联本次接待的备案申请，按备案例外通过；依据：' + app['filing_evidence'] if verified else '已填写关联备案，但对应关系及核实依据尚未确认。'))
        else:
            add(n, 'review' if not submitted or not day else 'issue', timing + ('须于前一天或更早申请，或关联可核实的本次备案申请。' if early else '须于当天12:00之前或更早申请。'))
    guests, hosts = app.get('guests'), app.get('hosts')
    valid_counts = guests is not None and guests > 0 and hosts is not None and hosts >= 2
    add(4, 'review' if guests is None or hosts is None else 'pass' if valid_counts else 'issue', f'招待{guests}人，陪餐{hosts}人；招待须大于0，陪餐至少2人。')
    for n, key, count in [(5, 'guest_list', guests), (6, 'host_list', hosts)]:
        rows = app.get(key, [])
        complete = all(normalized(r.get('name')) for r in rows)
        status = 'review' if count is None else 'issue' if len(rows) != count else 'pass' if complete else 'review'
        add(n, status, f'名单{len(rows)}条，填报{count}人；空白姓名须核实。')
    upper = None if guests is None or guests <= 0 else 2 if guests == 1 else guests if guests <= 5 else 5 + (guests-5)//2
    add(7, 'review' if upper is None or hosts is None else 'pass' if hosts <= upper else 'issue', f'招待{guests}人，陪餐{hosts}人，陪餐上限{upper}人；至少2人的要求另按第4项核对。', '制度第十二条及已确认的1人接待例外')
    levels = allowed_levels(app.get('host_list', []))
    level = app.get('level')
    add(8, 'review' if levels is None or level in (None, 'unknown', '') else 'pass' if level in levels else 'issue',
        f'申请等级：{level}；陪同职务允许等级：{ "、".join(sorted(levels)) if levels else "职务信息不足，待核实" }。')
    rate = money(POLICY['rates'].get(level))
    meal, wine = money(app.get('estimated_meal_amount')), money(app.get('estimated_alcohol_amount'))
    # 旧版表单没有酒水预算栏：明确不用酒且无相反信息时，仅审核计算按0，原始字段仍留空。
    no_wine = (app.get('uses_alcohol') == 'no' and not app.get('alcohol_items')
               and not app.get('alcohol_details') and wine in (None, Decimal(0))
               and 'estimated_alcohol_amount' not in conflicts)
    if no_wine and wine is None:
        wine = Decimal(0)
    ready = valid_counts and rate is not None and meal is not None and wine is not None
    if ready:
        ceiling = (guests + hosts) * rate
        add(9, 'pass' if meal + wine <= ceiling else 'issue', f'预计餐费{meal}＋酒水{wine}＝{meal+wine}元；{guests+hosts}人×{rate}元＝上限{ceiling}元。' + ('明确不用酒且无酒水明细，酒水按0元计。' if no_wine else ''), '制度第九条，餐费及酒水合计')
    else:
        add(9, 'review', '须明确有效的招待与陪餐人数、A/B/C等级、预计用餐费用及应计酒水金额；仅明确不用酒且无相反信息时酒水按0元计。')
    total = money(app.get('estimated_total_amount'))
    chairman = [r for r in approvals if normalized(r.get('person')) == '沈剑']
    opinions = [approval_opinion(r.get('opinion', '')) for r in chairman]
    if total is None:
        add(10, 'review', '预计总费用缺失，无法判断是否触发董事长审批。')
    elif total <= 5000:
        add(10, 'na', f'预计总费用{total}元，未超过5000元。')
    else:
        status = 'issue' if not chairman or 'no' in opinions else 'pass' if 'yes' in opinions else 'review'
        add(10, status, f'预计总费用{total}元，须沈剑明确同意；' + ('未找到沈剑审批记录。' if not chairman else '审批意见：' + '；'.join(r.get('opinion') or '缺失' for r in chairman)), '制度第七条；董事长审批人：沈剑')
    meal_type = app.get('meal')
    conflict = tm and ((tm >= time(18) and meal_type in ('breakfast', 'lunch')) or (tm < time(12) and meal_type == 'dinner'))
    add(11, 'review' if not tm or meal_type in (None, 'unknown') or conflict else 'pass', f'用餐时间{tm}，餐次{meal_type}；18点后早餐/午餐或12点前晚餐须核实。')
    items = app.get('alcohol_items', [])
    statuses, messages = [], []
    for index, item in enumerate(items, 1):
        kind = normalized(item.get('alcohol_type'))
        unit = 500 if kind in ('白酒', 'white') else 750 if kind in ('红酒', '红葡萄酒', 'red') else None
        if unit is None:
            statuses.append('review'); messages.append(f'第{index}行酒水类型尚不能套用白酒/红酒限价，须核实。'); continue
        volume, price = money(item.get('bottle_ml')), money(item.get('bottle_price'))
        if not volume or price is None or not item.get('price_is_sale'):
            statuses.append('review'); messages.append(f'第{index}行缺少容量、售价或售价确认，不以库存成本代替售价。'); continue
        over = price * unit > Decimal(500) * volume
        statuses.append('issue' if over else 'pass')
        messages.append(f'第{index}行：售价{price}元/{volume}毫升，按{unit}毫升核对500元限价，' + ('超过标准。' if over else '符合标准。'))
    status = 'issue' if 'issue' in statuses else 'review' if 'review' in statuses else 'pass' if statuses else 'na' if no_wine else 'review'
    add(12, status, '；'.join(messages) or ('明确不用酒且无酒水明细，本项不适用。' if status == 'na' else '缺少可核对的申请酒水价格资料。'), '制度第十一条，已确认售价及容量')
    gift, count = money(app.get('souvenir_budget')), app.get('souvenir_count')
    name = normalized(app.get('souvenir_name'))
    gift_conflict = bool(set(conflicts) & {'souvenir_name', 'souvenir_count', 'souvenir_budget'})
    if not name and gift is None and count is None and not gift_conflict:
        add(13, 'na', '纪念品名称、赠送人数及预算均未填写，按未申报纪念品处理，本项不适用。', '申请纪念品预算审核范围')
    elif name in ('无', '不涉及', '无纪念品', '不赠送') and gift == 0 and count in (None, 0) and not gift_conflict:
        add(13, 'na', '明确无纪念品且预算为0。', '制度第九条')
    elif gift is None or count is None or count <= 0 or rate is None:
        add(13, 'review', '须核实是否赠送纪念品、赠送人数、纪念品预算及接待等级；不能用总用餐人数替代赠送人数。', '制度第九条')
    else:
        ceiling = count * rate
        add(13, 'pass' if gift <= ceiling else 'issue', f'纪念品预算{gift}元，赠送{count}人×{rate}元/人/次＝上限{ceiling}元。', '制度第九条，纪念品独立核算')
    return results


def application_duplicate_check(pages: list[dict], candidates: list[dict]) -> dict:
    """同一事项多页为同一申请，不互报重复；跨事项按有效流程编号比较。"""
    own=[p for p in pages if p['active'] and p['kind']=='application']
    numbers={normalized(p['data'].get('number')) for p in own if normalized(p['data'].get('number'))}
    matches=[p for p in candidates if normalized(p['data'].get('number')) in numbers]
    related=set(); grouped={}; restricted=False
    for p in matches:
        if p.get('restricted'):
            restricted=True
        else:
            number=normalized(p['data'].get('number'))
            grouped.setdefault(number,set()).add(p['claim_id'])
            related.add(p['claim_id'])
    descriptions=[]
    for number, ids in sorted(grouped.items()):
        labels='、'.join(f'{claim_id}#' for claim_id in sorted(ids))
        descriptions.append(f'流程编号 {number} 在编号{labels}报销事项中重复出现，请核实是否为测试记录或重复报销。')
    if restricted:
        descriptions.append('其他无权查看的报销事项存在相同流程编号，请联系管理员核实是否为测试记录或重复报销。')
    status='issue' if matches else 'review' if len(numbers)!=1 or not all(p['reviewed'] for p in own) else 'pass'
    message=('发现重复申请单，请核实是否重复报销：'+'；'.join(descriptions) if matches else
             '流程编号缺失、存在冲突或材料未确认，无法完成查重。' if status=='review' else
             f'流程编号 {next(iter(numbers))}：数据库其他事项未发现相同编号的有效申请单。')
    return Finding(key='AP14',rule='AP14',title=TITLES[13],status=status,message=message,
        pages=[p['id'] for p in own],related_claims=sorted(related),source='流程编号重复上传检查').model_dump(mode='json')
