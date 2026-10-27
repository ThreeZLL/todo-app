import asyncio
import pytest
from backend.services import wildlife_ai
from backend.schemas.wildlife_ai import AnimalResponse


TERMS = [dict(id='deer', name='鹿', aliases=['鹿肉'], keywords=[], enabled=True, category='protected')]


def pages(*names):
    return [dict(active=True, kind='menu', data={'items': [{'name': n} for n in names]})]


@pytest.mark.parametrize('verdict,status', [('ingredient', 'review'), ('uncertain', 'review'), ('non_animal', 'pass')])
def test_decision_and_dedup(monkeypatch, verdict, status):
    calls = []
    async def request(payload):
        calls.append(payload)
        return AnimalResponse(decisions=[dict(candidate_id='deer', verdict=verdict, evidence='鹿', reason='语义依据')])
    monkeypatch.setattr(wildlife_ai, 'request_decisions', request)
    result = asyncio.run(wildlife_ai.review_names(pages('鹿肉', '鹿肉', '炒青菜'), TERMS))
    assert len(calls) == 1
    assert result['鹿肉']['status'] == status
    assert result['鹿肉']['fallback'] is None
    assert '炒青菜' not in result


@pytest.mark.parametrize('mode', ['failure', 'extra', 'missing', 'duplicate', 'evidence'])
def test_invalid_result_keeps_review(monkeypatch, mode):
    async def request(payload):
        if mode == 'failure':
            raise ValueError('invalid')
        decision = dict(candidate_id='deer', verdict='non_animal', evidence='鹿', reason='修辞')
        if mode == 'extra': decision['candidate_id'] = 'invented'
        if mode == 'evidence': decision['evidence'] = '不存在文字'
        decisions = [] if mode == 'missing' else [decision, decision] if mode == 'duplicate' else [decision]
        return AnimalResponse(decisions=decisions)
    monkeypatch.setattr(wildlife_ai, 'request_decisions', request)
    result = asyncio.run(wildlife_ai.review_names(pages('鹿肉'), TERMS))['鹿肉']
    assert result['status'] == 'review'
    assert result['fallback']
    assert not result['decisions']


def test_exclusion_only_masks_its_span(monkeypatch):
    seen = []
    async def request(payload):
        seen.append(payload)
        raise ValueError('offline')
    monkeypatch.setattr(wildlife_ai, 'request_decisions', request)
    terms = TERMS + [dict(id='ex', name='小鹿蛋糕', aliases=[], keywords=[], enabled=True, category='exclusion')]
    result = asyncio.run(wildlife_ai.review_names(pages('小鹿蛋糕', '小鹿蛋糕配鹿肉'), terms))
    assert list(result) == ['小鹿蛋糕配鹿肉']
    assert seen[0]['excluded_fragments'] == ['小鹿蛋糕']
