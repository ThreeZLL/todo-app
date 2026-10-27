"""单类材料独立审核；按类别纳入已确认的跨材料比对规则。"""
import hashlib
import json
from backend.services.reception_engine import audit
from backend.services.reception_rules import RULE_VERSION, Checks
from backend.services.reception_application_rules import APPLICATION_RULE_VERSION, application_checks
from backend.services import reception_wines

MATERIALS={'application':'业务招待申请单','invoice':'发票','menu':'菜单','alcohol':'业务用酒领料单','supplement':'补充材料'}
# 当前工作流不再要求补充材料；保留标签用于历史页面与旧审核记录。
REQUIRED_MATERIALS={kind:label for kind,label in MATERIALS.items() if kind!='supplement'}
RULES={
    'application':{f'AP{n:02}' for n in range(1,17)},
    'invoice':{'M05','I01','I04','I05','I09','I10'},
    'menu':{'P04','P07','P08','I02','I06','F05','F02','F03','F10','I07','C02','C03','C04','C11','H01','H02'},
    'alcohol':{'M08','M09','M12','C06','C07','C08','C12'},
    'supplement':{'M11','M12'},
}
CONTEXT={'application':(),'invoice':(),'menu':(),
         'alcohol':('reception_date','stock_alcohol'),'supplement':('special_required',)}


def material_input(kind: str, info: dict, pages: list[dict], wines: list[dict] | None = None) -> dict:
    """签名仅依赖本类材料和其实际使用的补充字段，不因上传另一类而作废。"""
    own=[{k:p[k] for k in ('id','kind','group','data','reviewed')} for p in pages if p['active'] and p['kind']==kind]
    context={k:info.get(k) for k in CONTEXT[kind]}
    if kind=='alcohol' and not own: context.pop('reception_date',None)
    if kind in ('invoice','menu','alcohol'):
        dependencies={'application'} if kind=='invoice' else {'invoice','application'} if kind=='menu' else {'menu','application'}
        context['dependencies']=[{k:p[k] for k in ('id','kind','group','data','reviewed')} for p in pages if p['active'] and p['kind'] in dependencies]
    result={'kind':kind,'rule_version':RULE_VERSION,'context':context,'pages':own}
    if kind=='alcohol': result['wines_digest']=reception_wines.fingerprint(wines or [])
    if kind=='application': result['application_rule_version']=APPLICATION_RULE_VERSION
    return result


def digest(kind: str, info: dict, pages: list[dict], wines: list[dict] | None = None) -> str:
    return hashlib.sha256(json.dumps(material_input(kind,info,pages,wines),ensure_ascii=False,sort_keys=True).encode()).hexdigest()


def opinion(findings: list[dict], heading: str) -> str:
    """自动填写可追溯意见摘要，详细结果另行完整保存。"""
    issues=[f for f in findings if f['status']=='issue']
    reviews=[f for f in findings if f['status'] in ('review','incomplete')]
    lines=[f'{heading}：发现问题或差异 {len(issues)} 项，待核实 {len(reviews)} 项。']
    for f in (issues+reviews)[:20]: lines.append(f'【{f["rule"]} {f["title"]}】{f["message"]}')
    return '\n'.join(lines)


def review_material(kind: str, info: dict, pages: list[dict], candidates: list[dict] | None = None, wildlife_terms: list[dict] | None = None, wildlife_decisions: dict | None = None, wines: list[dict] | None = None) -> list[dict]:
    own=[p for p in pages if p['active'] and p['kind']==kind]
    context={k:info.get(k) for k in CONTEXT[kind]}
    if kind=='application':
        from backend.services.reception_application_rules import application_duplicate_check
        from backend.services.reception_people_rules import application_people_checks
        return application_checks(own)+[application_duplicate_check(own,candidates or [])]+application_people_checks(own,candidates or [])
    if kind=='invoice':
        from backend.services.reception_invoice_rules import invoice_checks
        return invoice_checks(pages, candidates or [])
    if kind=='menu':
        from backend.services.reception_menu_checks import menu_checks
        return menu_checks(pages, candidates or [], wildlife_terms, wildlife_decisions)
    if kind=='supplement':
        c=Checks(own)
        for p in own:
            d=p['data']
            c.add('M11','pass' if d.get('readable')=='yes' and (d.get('description') or d.get('raw_text')) else 'review',
                  '核对补充材料是否完整可读并记录了说明内容；其依据能否支持其他材料的差异，由整体审核核实。',[p['id']],str(p['id']))
            c.add('M12','pass' if d.get('belongs')=='yes' else 'review','核实本页是否属于本次接待。',[p['id']],str(p['id']))
        return [f.model_dump(mode='json') for f in c.results.values()]
    findings=[f for f in audit(context,own,[],material=True,wines=wines) if f['rule'] in RULES[kind]]
    if kind=='alcohol':
        # 菜单中的酒水也统一在酒水审核核对；数量和归属同时引用业务招待申请单。
        wine_rules={'M09','C06','C07','C08','C12','M12'}
        menus=[p for p in pages if p['active'] and p['kind']=='menu']
        apps=[p for p in pages if p['active'] and p['kind']=='application']
        wine_checks=audit(context,own+menus+apps,[],material=True,wines=wines)
        alcohol_ids={str(p['id']) for p in own}
        menu_ids={p['id'] for p in menus}
        # M12 只保留领料单本页的接待单位比对；菜单普通菜品的不适用记录不进入酒水明细。
        kept=[f for f in wine_checks if f['rule'] in wine_rules
              and (f['rule']!='M12' or f['key'].split(':')[-1] in alcohol_ids)
              and not (f['status']=='na' and f['pages'] and set(f['pages']) <= menu_ids)]
        findings=[f for f in findings if f['rule'] not in wine_rules]+kept
    return findings
