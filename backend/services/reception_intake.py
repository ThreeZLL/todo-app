"""材料采集与确认：整理信息但不修平材料差异，不作业务合规判断。"""
from decimal import Decimal
from backend.schemas.reception import ClaimInfo


def collect_info(pages: list[dict]) -> dict:
    """生成可追溯的汇总建议；存在多个不同值时留空，原附件数据保持独立。"""
    active=[p for p in pages if p['active']]
    suggestions={}

    def scalar(field: str, kind: str, source_field: str, note: str) -> None:
        rows=[p for p in active if p['kind']==kind and p['data'].get(source_field) not in (None,'','unknown')]
        values={str(p['data'][source_field]):p['data'][source_field] for p in rows}
        suggestions[field]=dict(value=next(iter(values.values())) if len(values)==1 else None,
            pages=[p['id'] for p in rows],note=note,conflict=len(values)>1)

    for field in ('number','department','applicant','organization'):
        scalar(field,'application',field,'来自申请单，请核对')
    scalar('entity','invoice','buyer','来自发票购买方，请确认确为本单位报销主体')
    scalar('reception_date','menu','dining_date','来自菜单日期，请确认实际接待日期；申请日期单独保留用于比较')
    scalar('venue','menu','restaurant','来自菜单饭店名')
    from backend.services.reception_invoice_rules import primary_invoices, invoice_key
    invoices=primary_invoices(active)
    numbers=[invoice_key(p) for p in invoices]
    valid=bool(invoices) and all(numbers) and len(set(numbers))==len(numbers) and all(p['data'].get('total') is not None for p in invoices)
    suggestions['amount']=dict(value=str(sum((Decimal(str(p['data']['total'])) for p in invoices),Decimal(0))) if valid else None,
        pages=[p['id'] for p in invoices],note='来自发票价税合计，请确认本次报销餐费；缺号、重复发票或缺金额时不累计',conflict=bool(invoices) and not valid)
    menus=[p for p in active if p['kind']=='menu']
    counts={}
    for p in menus:
        if p['data'].get('diners') is not None:
            counts.setdefault(p['group'],set()).add((p['data']['diners'],p['data'].get('diners_scope','unknown')))
    entries=[next(iter(v)) for v in counts.values() if len(v)==1]
    known=bool(menus) and len(entries)==len({p['group'] for p in menus})
    diners=None
    if known and all(scope=='total' for _,scope in entries) and len({n for n,_ in entries})==1:
        diners=entries[0][0]
    elif known and all(scope=='group' for _,scope in entries):
        diners=sum(n for n,_ in entries)
    suggestions['actual_diners']=dict(value=diners if diners and diners<=10000 else None,pages=[p['id'] for p in menus],
        note='来自已明确人数含义的菜单，续页不重复相加；请确认包含陪同人员',conflict=bool(counts) and diners is None)
    return suggestions


def merge_info(info: dict, origins: dict | None, pages: list[dict]) -> tuple[dict,dict]:
    """自动值随材料刷新，人工值永不被识别覆盖；兼容旧记录人工填写值。"""
    defaults=ClaimInfo().model_dump(mode='json')
    result=dict(info); metadata=dict(origins or {})
    for field,proposal in collect_info(pages).items():
        previous=metadata.get(field)
        manual=(previous and previous.get('mode')=='manual') or (not previous and result.get(field)!=defaults[field])
        value=proposal['value'] if proposal['value'] is not None else defaults[field]
        if field=='number': manual=False
        if not manual: result[field]=value
        metadata[field]={**proposal,'mode':'manual' if manual else 'auto'}
    return ClaimInfo.model_validate(result).model_dump(mode='json'),metadata


def confirmation_issues(info: dict, pages: list[dict]) -> list[str]:
    """确认只检查采集完成度；金额不等、人数不符等交给入库后的规则分析。"""
    active=[p for p in pages if p['active']]
    kinds={p['kind'] for p in active}
    issues=[]
    for kind,label in [('application','业务招待申请单'),('invoice','发票'),('menu','菜单')]:
        if kind not in kinds: issues.append('请上传'+label)
    if 'bundle' in kinds: issues.append('请完成整包附件逐页分类')
    unreviewed=sum(not p['reviewed'] for p in active)
    if unreviewed: issues.append(f'还有 {unreviewed} 页材料未保存人工复核确认')
    stock=info.get('stock_alcohol','unknown')
    if stock=='unknown': issues.append('请确认是否领用公司酒水；未领用选择“不涉及”')
    if stock=='yes' and 'alcohol' not in kinds: issues.append('领用了公司酒水，请上传酒水领料单')
    if stock=='no' and 'alcohol' in kinds: issues.append('已标记未领用酒水，请核对领用选择或停用不属于本次的领料单')
    return issues
