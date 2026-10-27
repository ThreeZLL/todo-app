"""商户名称比较：仅清理印章用途，行政区划漏字只能提示核实。"""
import re
import unicodedata


def merchant_name(value: str | None) -> str:
    text = unicodedata.normalize('NFKC', value or '')
    text = ''.join(ch for ch in text if not ch.isspace() and not unicodedata.category(ch).startswith('P'))
    for suffix in ('发票专用章', '财务专用章', '合同专用章', '公章'):
        if text.endswith(suffix):
            text = text[:-len(suffix)]
            break
    return text


def compare_merchant_names(left: str | None, right: str | None) -> str:
    """不模糊匹配店名/分店；行政区划前缀单字缺失且店名完全相同时待核实。"""
    a, b = merchant_name(left), merchant_name(right)
    if not a or not b:
        return 'review'
    if a == b:
        return 'pass'
    # 行政区划结束标记必须位于名称开头，避免把菜名/门店中的任意差字当成漏字。
    pa, pb = re.match(r'^(.{1,8}?[区县市])(.+)$', a), re.match(r'^(.{1,8}?[区县市])(.+)$', b)
    if pa and pb and pa[2] == pb[2] and len(pa[2]) >= 3:
        shorter, longer = sorted((pa[1], pb[1]), key=len)
        if len(longer) == len(shorter) + 1 and any(longer[:i] + longer[i+1:] == shorter for i in range(len(longer))):
            return 'review'
    return 'issue'
