"""发票单项核对及续页归并；历史候选由服务层提供并按权限脱敏。"""
from decimal import Decimal
from backend.services.reception_checks import merge_application
from backend.services.reception_rules import Checks, normalized, money

BUYERS = {'南京西坝港务有限公司', '南京西坝码头有限公司'}


def invoice_key(p: dict) -> tuple[str, str] | None:
    d = p['data']
    number = normalized(d.get('number'))
    return ('', number) if number else None


def primary_invoices(pages: list[dict]) -> list[dict]:
    """每个有效发票页独立参与核对；兼容保留的旧续页标记不再影响金额。"""
    return [p for p in pages if p['active'] and p['kind']=='invoice']


def invoice_checks(pages: list[dict], candidates: list[dict]) -> list[dict]:
    active = [p for p in pages if p['active']]
    invoices = primary_invoices(active)
    apps = [p for p in active if p['kind']=='application']
    app, _ = merge_application(apps)
    c = Checks(active)
    refs = [p['id'] for p in invoices+apps]
    totals = [money(p['data'].get('total')) for p in invoices]
    total = sum(totals, Decimal(0)) if totals and all(v is not None for v in totals) else None
    actual = money(app.get('actual_meal_amount'))
    c.add('I09', 'review' if total is None or actual is None else 'pass' if total==actual else 'issue',
          f'本次发票价税合计 {total}；申请单实际用餐金额 {actual}。', refs)
    for p in invoices:
        d=p['data']; ref=[p['id']]; suffix=str(p['id'])
        missing=[k for k in ('number','issued_on','buyer','seller','total') if d.get(k) in (None,'')]
        c.add('M05','review' if missing or d.get('readable')!='yes' else 'pass',
              '发票关键内容缺失或未确认可读。' if missing or d.get('readable')!='yes' else '发票信息齐全且完整可读。',ref,suffix)
        sig=d.get('signature_count')
        c.add('I04','review' if sig is None or d.get('readable')!='yes' else 'pass' if sig>=2 else 'issue',
              f'不同人员签字痕迹数：{sig}；打印开票人和印章不计入。',ref,suffix)
        issued=d.get('issued_on'); day=app.get('reception_date')
        c.add('I01','review' if not issued or not day else 'pass' if issued>=day else 'issue',
              f'开票日期 {issued}；申请单接待日期 {day}。允许延迟开票，不限制天数。',ref+[a['id'] for a in apps],suffix)
        buyer=normalized(d.get('buyer'))
        c.add('I05','review' if not buyer else 'pass' if buyer in BUYERS else 'issue',
              f'购买方：{buyer or "未识别"}；应为南京西坝港务有限公司或南京西坝码头有限公司。',ref,suffix)
        key=invoice_key(p)
        matches=[q for q in invoices+candidates if q['id']!=p['id'] and key and invoice_key(q)==key]
        details=[]; related=set(); grouped={}; restricted=False; current=False
        for q in matches:
            if q.get('restricted'):
                restricted=True
            elif q.get('claim_id'):
                label=('流程编号 '+q['process_number']) if q.get('process_number') else ('申请单编号存在冲突' if q.get('process_number_conflict') else '流程编号未填写')
                grouped.setdefault(label,set()).add(q['claim_id'])
                related.add(q['claim_id'])
            else:
                current=True
        for label, ids in sorted(grouped.items()):
            numbers='、'.join(f'{claim_id}#' for claim_id in sorted(ids))
            details.append(f'{label} 在编号{numbers}报销事项中重复出现，请核实是否为测试记录或重复报销。')
        if current:
            details.append(f"本次流程 {app.get('number') or '编号未填写'} 中重复上传了相同发票，请核实是否为测试记录或重复报销。")
        if restricted:
            details.append('其他无权查看的报销事项存在相同发票，请联系管理员核实是否为测试记录或重复报销。')
        c.add('I10','review' if not key else 'issue' if matches else 'pass',
              '发票号码缺失，无法查重。' if not key else '发现重复发票，请核实是否重复报销：'+'；'.join(details) if matches else '未发现相同号码的有效发票。',
              ref,suffix,related=sorted(set(related)))
    return [r.model_dump(mode='json') for r in c.finish() if r.rule in {'M05','I09','I04','I01','I05','I10'}]
