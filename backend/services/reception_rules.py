"""经用户确认的规则目录及共用运算；金额不使用浮点数。"""
import calendar
import unicodedata
from datetime import date
from decimal import Decimal, ROUND_HALF_UP
from backend.schemas.reception import Finding

RULE_VERSION = '2026-10-19.3'
POLICY = {'name': '商务接待管理办法（2026年修订版）', 'number': '宁西坝〔2026〕020号', 'effective_on': '2026-04-28',
          'rates': {'A': '400', 'B': '380', 'C': '360'}, 'business_rules_confirmed_on': '2026-10-09', 'application_rule_version': '2026-10-09.4', 'chairman': '沈剑'}
GROUPS = {
 'M': ('材料完整性', '制度第十七、十八条及材料检查规则', [
  '申请单上传','申请单完整可读','申请审批记录','发票上传','发票完整可读','菜单上传','菜单完整可读',
  '酒水领料单','领用情况明确','领料单完整可读','补充审批或备案','附件属于本次接待']),
 'A': ('申请与审批', '申请时间：已确认业务规则；事前审批：制度第六、八条', [
  '申请时间可确定','用餐时间可确定','17点前用餐申请时限','17点及以后申请时限','接待前发起申请','接待前完成必要审批','审批意见明确','特殊处理依据']),
 'P': ('人数与时间', '材料一致性；陪餐上限：制度第十二条及确认口径', [
  '人数有效','接待名单人数','陪同名单人数','菜单与申请人数','陪餐人数上限','摘要人数','菜单日期','菜单餐次','时间与餐次一致']),
 'F': ('金额与标准', '制度第九、十六条及金额核对规则；单行500元为业务提示', [
  '金额有效','行金额计算','菜单合计','发票金额勾稽','发票与菜单金额','报销金额','申请预算','人均标准','酒水费用信息','单行高金额']),
 'I': ('发票与名称', '已确认发票日期、双签及名称一致性业务规则', [
  '发票不早于接待','发票不早于菜单','日期可确定','发票双签痕迹','发票购买方','销售方与菜单印章','菜单抬头与印章','名称信息完整']),
 'C': ('菜品与酒烟', '制度第十一条；疑似名贵菜品为业务风险提示', [
  '菜名足以判断','保护动物及禁食野生动物相关菜品','明确禁止的高档菜品','疑似名贵高档菜品','香烟','酒水识别','白酒限价','红酒限价','酒水价格依据','酒水与申请一致']),
 'H': ('历史比对', '已确认历史比对业务规则', [
  '同单同菜不同价','同店历史菜价','价格可比性','菜单样式差异','同人同日重复参加','同名身份核实','历史覆盖范围','历史问题复现']),
 'R': ('期限与对象', '制度第三、十、十八条及已确认自然月计算口径', [
  '报销日期完整','一个月内报销','报销不早于接待','一单一报','接待对象信息','接待对象限制','市属国企工作餐','接待场所信息','内部或定点场所','禁止场所']),
}
CATALOG = {f'{prefix}{n:02}': {'title': title, 'group': group, 'source': source}
           for prefix, (group, source, titles) in GROUPS.items() for n, title in enumerate(titles, 1)}

CATALOG.update({
 'C11': {'title':'是否包含香烟、酒水或扑克', 'group':'菜品与酒烟', 'source':'2026-10-18确认业务规则'},
 'C12': {'title':'用酒数量识别', 'group':'菜品与酒烟', 'source':'2026-10-19确认业务规则'},
 'I09': {'title':'发票合计与实际用餐金额', 'group':'发票与名称', 'source':'2026-10-16确认规则'},
 'I10': {'title':'发票重复上传', 'group':'发票与名称', 'source':'2026-10-16确认规则'},
})

def normalized(value: str | None) -> str:
    return ''.join(unicodedata.normalize('NFKC', value or '').split())


def money(value) -> Decimal | None:
    return None if value is None or value == '' else Decimal(str(value))


def cents(value: Decimal) -> Decimal:
    return value.quantize(Decimal('.01'), rounding=ROUND_HALF_UP)


def next_month(day: date) -> date:
    year, month = (day.year + 1, 1) if day.month == 12 else (day.year, day.month + 1)
    return date(year, month, min(day.day, calendar.monthrange(year, month)[1]))


class Checks:
    """所有规则均有结果；未取得依据的规则默认待核实而不是通过。"""
    def __init__(self, pages: list[dict]):
        self.pages = pages
        self.results: dict[str, Finding] = {}

    def add(self, rule: str, status: str, message: str, pages: list[int] | None = None,
            suffix: str = '', related: list[int] | None = None, attention: bool = False, limitation: bool = False) -> None:
        key = rule + (':' + suffix if suffix else '')
        self.results[key] = Finding(key=key, rule=rule, title=CATALOG[rule]['title'], status=status,
            message=message, pages=pages or [], related_claims=related or [], source=CATALOG[rule]['source'],
            attention=attention, limitation=limitation)

    def compare(self, rule: str, valid: bool, message: str, pages: list[int] | None = None, suffix: str = '') -> None:
        self.add(rule, 'pass' if valid else 'issue', message, pages, suffix)

    def finish(self) -> list[Finding]:
        present = {r.rule for r in self.results.values()}
        for code in CATALOG:
            if code not in present:
                self.add(code, 'review', '必要材料或已确认的信息不足，无法完成此项检查。')
        unreviewed = {p['id'] for p in self.pages if not p['reviewed']}
        for result in self.results.values():
            if result.status == 'pass' and unreviewed.intersection(result.pages):
                result.status = 'review'
                result.message += '（所引用材料尚未人工确认，请复核识别结果。）'
        return sorted(self.results.values(), key=lambda r: (list(GROUPS).index(r.rule[0]), r.key))
