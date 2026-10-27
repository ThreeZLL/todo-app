"""固定规则编排；输入/版本随审核快照持久化。"""
from backend.services.reception_rules import Checks, POLICY
from backend.services.reception_checks import merge_application, inspect_basics
from backend.services.reception_finance import inspect_finance
from backend.services.reception_history import inspect_history
from backend.services.reception_application_rules import application_checks, LEGACY_APPLICATION_RULES


def audit(info: dict, pages: list[dict], history: list[dict], *, material: bool = False, wines: list[dict] | None = None) -> list[dict]:
    pages=[p for p in pages if p['active']]
    app,conflicts=merge_application([p for p in pages if p['kind']=='application'])
    checks=Checks(pages)
    inspect_basics(checks,info,pages,app,conflicts)
    inspect_finance(checks,info,pages,app,wines)
    inspect_history(checks,info,pages,app,history)
    results=checks.finish()
    day=info.get('reception_date')
    # 不将2026制度强行套用到生效之前的历史记录。
    if not day or day<POLICY['effective_on']:
        for result in results:
            if result.rule in ('P05','F08','C02','C03','C05','C07','C08','R02','R06','R07','R09','R10') and result.status!='na':
                result.status='review'; result.message='接待日期缺失或早于当前制度生效日期，需补充适用制度。原计算仅供参考：'+result.message
    apps = [p for p in pages if p['kind']=='application']
    app_ids = {p['id'] for p in apps}
    menu_ids = {p['id'] for p in pages if p['kind']=='menu'}
    # 整体审核复用相同申请规则，避免旧申请时间、陪餐限制与新版相矛盾。
    results = [r for r in results if (material or r.rule not in {'M04','M05','F04','I01','I02','I03','I04','I05','I06','F05','I09','I10','H02'})
               and not (r.rule == 'M12' and any(p['kind']=='invoice' and p['id'] in r.pages for p in pages))
               and not (not material and r.rule in {'P04','P07','P08'} and (not r.pages or menu_ids.intersection(r.pages)))
               and not (not material and r.rule in {'M06','M07','C01','C05','C11','F02','F03','F10','I07','I08','C02','C03','C04','H01','H03'})
               and not (not material and r.rule in {'M12','P09'} and menu_ids.intersection(r.pages))
               and r.rule not in LEGACY_APPLICATION_RULES
               and not (r.rule in ('M12', 'P09') and r.pages and set(r.pages) <= app_ids)]
    return [r.model_dump(mode='json') for r in results] + application_checks(apps)
