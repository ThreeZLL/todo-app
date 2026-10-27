"""模型仅接收确认清单内的事实、四类规则和单项问题；完整快照留在服务端。"""
import json
import re

FIELDS = {
    'application': {'number', 'department', 'organization', 'reason', 'reception_date',
                    'dining_time', 'meal', 'level', 'guests', 'hosts', 'budget',
                    'estimated_meal_amount', 'estimated_total_amount', 'estimated_alcohol_amount',
                    'actual_meal_amount', 'alcohol_details'},
    'invoice': {'number', 'issued_on', 'buyer', 'seller', 'total'},
    'menu': {'restaurant', 'stamp', 'dining_date', 'dining_time', 'diners', 'discount', 'total'},
    'alcohol': {'department', 'reception_reference', 'issued_on'},
}
ITEM_FIELDS = {
    'application': {'alcohol_type', 'brand', 'unit_price', 'quantity', 'remark', 'amount'},
    'menu': {'name', 'unit_price', 'quantity', 'unit', 'amount'},
    'alcohol': {'name', 'specification', 'quantity', 'return_quantity'},
}
PAGE_REF = re.compile(r'^(application|invoice|menu|alcohol)\.page_(\d+)\.(.+)$')
ITEM_REF = re.compile(r'^(items|alcohol_items)\[\d+\]\.(\w+)$')
WINE_REF = re.compile(r'^items\[\d+\]\.matched_wine\.(bottle_price|bottle_ml)$')


def selected_refs(payload: dict) -> dict:
    """字段白名单防止新增表单字段或识别备注隐式进入外部请求。"""
    selected = {}
    for key, row in payload['refs'].items():
        match = PAGE_REF.fullmatch(key)
        if not match:
            continue
        kind, _, field = match.groups()
        item = ITEM_REF.fullmatch(field)
        expected_items = 'alcohol_items' if kind == 'application' else 'items'
        if (field in FIELDS[kind]
                or (item and item[1] == expected_items and item[2] in ITEM_FIELDS.get(kind, set()))
                or (kind == 'alcohol' and WINE_REF.fullmatch(field))):
            selected[key] = row
    return selected


def model_input(payload: dict) -> dict:
    """每个字段值仅发送一次，续页按组关联；不发送通过项及内部上下文。"""
    groups = {}
    for document in payload['documents']:
        key = (document['kind'], document['group'])
        group = groups.setdefault(key, {'kind': key[0], 'group': key[1], 'pages': []})
        group['pages'].append({'id': document['id'], 'page_number': document['page_number']})
    return {
        'documents': list(groups.values()),
        'refs': {key: row['value'] for key, row in selected_refs(payload).items()},
        'rules': [{key: row[key] for key in ('kind', 'ids', 'title', 'text')}
                  for row in payload['rules']['rules'] if row['kind'] in FIELDS],
        'existing_findings': [{key: finding[key] for key in ('id', 'rule', 'title', 'status', 'message', 'pages')}
                              for finding in payload['existing_findings']
                              if finding['kind'] in FIELDS and finding['status'] not in ('pass', 'na')],
    }


def serialize_input(payload: dict) -> str:
    return json.dumps(model_input(payload), ensure_ascii=False, separators=(',', ':'))
