from backend.services.reception_approval_times import recover_approval_times


def test_recover_missing_time_from_matching_record():
    data = dict(raw_text='【张三 2026-06-22 14:37:50】请领导批示。\n【李四 2026-06-22 14:41:30】拟同意',
                approvals=[dict(person='张三', opinion='请领导批示。', at=None),
                           dict(person='李四', opinion='拟同意', at=None)])
    result = recover_approval_times(data)
    assert [r['at'] for r in result['approvals']] == ['2026-06-22T14:37:50', '2026-06-22T14:41:30']


def test_no_guessing_or_overwriting():
    data = dict(raw_text='【张三 2026-06-22 14:37:50】同意\n【张三 2026-06-23 14:37:50】同意\n【李四 2026-99-22 14:37:50】同意',
                approvals=[dict(person='张三', opinion='同意', at=None),
                           dict(person='李四', opinion='同意', at=None),
                           dict(person='张三', opinion='其他意见', at=None),
                           dict(person='张三', opinion='同意', at='2026-06-21T10:00:00')])
    result = recover_approval_times(data)
    assert [r['at'] for r in result['approvals']] == [None, None, None, '2026-06-21T10:00:00']


def test_filing_record_and_unknown_time():
    data = dict(raw_text='[张三 2026-06-22 14:37]已统计\n张三 打印日期2026-06-23',
                filing_records=[dict(person='张三', opinion='已统计', at=None),
                                dict(person='张三', opinion='', at=None)])
    assert recover_approval_times(data)['filing_records'][0]['at'] == '2026-06-22T14:37:00'
    assert data['filing_records'][1]['at'] is None
