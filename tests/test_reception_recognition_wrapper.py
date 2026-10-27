import pytest
from pydantic import ValidationError
from backend.schemas.reception import Invoice
from backend.services.reception_documents import unwrap_document_data, parse_recognition_result


def test_invoice_wrapper_and_plain_data():
    invoice = dict(number='123456', issued_on='2026-10-16', buyer='购买方', seller='销售方', total='100', net='99', tax='1')
    for data in (invoice, {'invoice': invoice}, {'raw_text': '识别原文', 'invoice': invoice}):
        result = Invoice.model_validate(unwrap_document_data(data, 'invoice'))
        assert result.number == '123456' and str(result.total) == '100'
    assert 'invoice' not in unwrap_document_data({'invoice': invoice}, 'invoice')


@pytest.mark.parametrize('data', [[], {'invoice': []}, {'total': '100', 'invoice': {'total': '200'}}])
def test_wrapper_conflicts_not_overwritten(data):
    with pytest.raises(ValueError): unwrap_document_data(data, 'invoice')


def test_extra_fields_still_rejected():
    with pytest.raises(ValidationError):
        Invoice.model_validate(unwrap_document_data({'invoice': {'unsupported': 'value'}}, 'invoice'))
    with pytest.raises(ValidationError):
        Invoice.model_validate(unwrap_document_data({'menu': {'total': '100'}}, 'invoice'))


def test_json_code_block_and_invalid_data():
    import json
    value = '{"kind":"invoice","data":{"total":"100"}}'
    assert parse_recognition_result(value) == parse_recognition_result('```json\n' + value + '\n```')
    with pytest.raises(json.JSONDecodeError): parse_recognition_result('部分内容' + value)
    with pytest.raises(json.JSONDecodeError): parse_recognition_result('{"kind":')
    with pytest.raises(ValueError): parse_recognition_result('[]')
