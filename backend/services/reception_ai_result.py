"""校验模型引用并将意见合并到已有问题，事实值由服务端快照提供。"""
import re
from backend.schemas.reception_ai import AIResult
from backend.services.reception_ai_input import checksum
from backend.services.reception_ai_transport import model_input, selected_refs


def aggregate(payload: dict, response: AIResult) -> tuple[list[dict], str]:
    transport = model_input(payload)
    allowed = {code for rule in transport['rules'] for code in rule['ids']}
    sent_findings = {f['id'] for f in transport['existing_findings']}
    sent_refs = selected_refs(payload)
    existing = {f['id']: f for f in payload['existing_findings']}
    mapping = {}
    findings = []
    for identity, f in existing.items():
        key = f['key'] if f['kind'] == 'ai' else 'SRC:' + checksum(identity)[:24]
        mapping[identity] = key
        missing = f.get('requires_correction', False) or f['status'] == 'incomplete' or (f['status'] == 'review' and not f.get('limitation')
            and (f['rule'] in ('C06', 'C07', 'C08', 'C12') or bool(re.search(r'缺失|缺少|不完整|信息不足|未填写|无对应品种|缺售价|缺容量|须明确|\bNone\b', f['message']))))
        kind_name = {'application': '业务招待申请单', 'invoice': '发票', 'menu': '菜单', 'alcohol': '酒水领用单', 'ai': '历史AI复审'}[f['kind']]
        findings.append({k: v for k, v in {**f, 'key': key, 'requires_correction': missing,
            'source': f['source'] if f['kind'] == 'ai' else f"{kind_name} · {f['rule']} · {f['source']}"}.items() if k not in ('id', 'kind')})
    index = {f['key']: f for f in findings}
    count = 0
    seen = set()
    for item in response.findings:
        if item.type == 'explanation_gap':
            raise ValueError('explanation_not_in_review_scope')
        if not set(item.rule_ids) <= allowed:
            raise ValueError('unknown_rule')
        if any(identity not in sent_findings for identity in item.related_finding_ids):
            raise ValueError('unknown_finding')
        if item.type != 'new_concern' and not item.related_finding_ids:
            raise ValueError('missing_related_finding')
        refs = []
        for e in item.evidence:
            actual = sent_refs.get(e.ref_id)
            if actual is None or e.value != actual['value']:
                raise ValueError('invalid_evidence')
            refs.append(e.ref_id)
        pages = sorted({payload['refs'][r]['page_id'] for r in refs if payload['refs'][r]['page_id'] is not None})
        fingerprint = checksum({'rules': sorted(item.rule_ids), 'refs': sorted(refs)})
        if fingerprint in seen: continue
        seen.add(fingerprint)
        targets = list(item.related_finding_ids)
        if not targets:
            # 同规则同材料问题只补充，不能靠模型改写标题逃避去重。
            targets = [identity for identity, f in existing.items() if f['status'] not in ('pass', 'na')
                       and f['rule'] in item.rule_ids and set(f['pages']) == set(pages)]
        evidence = '；'.join(f'{payload["refs"][r].get("label", r)}＝{payload["refs"][r]["value"]}' for r in refs)
        subject = item.subject or '、'.join(dict.fromkeys(payload['refs'][r].get('label', r).split('·')[0] for r in refs))
        text = (f'AI复审\n问题名称：{item.title}\n涉及材料／项目：{subject}\n具体事实：{evidence}'
                f'\n疑点原因：{item.reason}\n建议核实事项：{item.suggestion}')
        if targets:
            for target in targets:
                f = index[mapping[target]]
                f['message'] += '\n' + text
                f['ai_type'] = 'existing_supplement'
                if item.type == 'explanation_gap':
                    # 说明不足必须重新处理，保留已有结论而增加独立待处理项。
                    key = 'AI:' + fingerprint[:24]
                    if key not in index:
                        new = dict(key=key, rule=item.rule_ids[0], title='人工说明待补充：' + item.title,
                            status='review', ai_type='explanation_gap', message=text, source='AI复审辅助意见', suggestion=item.suggestion,
                            pages=pages, related_claims=[], attention=False, limitation=False, requires_correction=False)
                        findings.append(new); index[key] = new; count += 1
        else:
            new = dict(key='AI:' + fingerprint[:24], rule=item.rule_ids[0], title=item.title, status='review', ai_type='new_concern',
                       message=text, source='AI复审辅助意见', suggestion=item.suggestion, pages=pages,
                       related_claims=[], attention=False, limitation=False,
                       requires_correction=any(payload['refs'][r]['value'] == 'null' for r in refs))
            findings.append(new); index[new['key']] = new; count += 1
    # 摘要由后端生成，避免模型摘要声称通过或夸大覆盖。
    summary = f'AI复审：新增待核实事项 {count} 项；已有单项结果已汇总。' if response.findings else '本次AI复审未发现新增疑点；已有单项问题继续保留。'
    if response.limitations: summary += '\n复审未完整覆盖：' + '；'.join(response.limitations)
    return findings, summary
