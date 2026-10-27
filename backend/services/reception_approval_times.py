"""仅从同条原文审批记录补回遗漏时间，不推算或借用其他记录。"""
import re
from datetime import datetime

_RECORD = re.compile(
    r'[【\[]\s*(?P<person>[^【】\[\]\n\d]{1,100}?)\s+'
    r'(?P<at>\d{4}-\d{2}-\d{2}[ T]\d{2}:\d{2}(?::\d{2})?)'
    r'\s*[】\]](?P<opinion>[^\n【\[]*)'
)


def recover_approval_times(data: dict) -> dict:
    """对姓名、完整意见都相同且时间唯一的缺失项补值，保留已有时间。"""
    records = list(_RECORD.finditer(data.get('raw_text') or ''))
    compact = lambda value: re.sub(r'\s+', '', value or '')
    for key in ('approvals', 'filing_records'):
        for row in data.get(key, []):
            if row.get('at') or not row.get('person') or not row.get('opinion'):
                continue
            candidates = set()
            for record in records:
                if (compact(record['person']) != compact(row['person'])
                        or compact(record['opinion']) != compact(row['opinion'])):
                    continue
                try:
                    candidates.add(datetime.fromisoformat(record['at']).isoformat())
                except ValueError:
                    continue
            if len(candidates) == 1:
                row['at'] = candidates.pop()
    return data
