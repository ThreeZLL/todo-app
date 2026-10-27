"""Versioned official catalog, merged with existing editable keyword IDs."""
import hashlib
import json
import re
from functools import lru_cache
from pathlib import Path


@lru_cache(maxsize=1)
def catalog() -> dict:
    return json.loads((Path(__file__).resolve().parents[1] / 'data/wildlife_catalog.json').read_text(encoding='utf-8'))


def extend_defaults(seeds: list[dict]) -> list[dict]:
    """Preserve legacy IDs and their overrides while adding every official entry."""
    data = catalog()
    result = {row['name']: row for row in seeds}

    def add(name: str, category: str, keywords: list[str], aliases: list[str], condition: str, source: str, url: str) -> None:
        existing = result.get(name)
        key = existing['id'] if existing else 'official-' + hashlib.sha256(name.encode()).hexdigest()[:24]
        result[name] = dict(id=key, name=name, category=category,
                            keywords=list(dict.fromkeys((existing['keywords'] if existing else []) + keywords)),
                            aliases=list(dict.fromkeys((existing['aliases'] if existing else []) + aliases)),
                            exclusions=existing['exclusions'] if existing else [], condition=condition,
                            source=source, source_url=url, enabled=True, version=0, updated_at='2026-10-18')

    for row in data['protected']:
        name = row['name']
        keyword = re.sub(r'[属科目]所有种$', '', name)
        note = row['notes']
        condition = f'国家{row["level"]}级保护；{note + "；" if note else ""}核实实际食材、物种和来源，名称命中不直接认定违规。'
        add(name, 'protected', [keyword], row['aliases'], condition,
            f'国家重点保护野生动物名录（2021）；{row["latin"]}；{row["taxonomy"]}', data['protected_source'])
    for field, scope in [('prohibited_stop_breeding', '禁止以食用为目的的养殖活动，除适量保留种源等特殊情形外，引导养殖户停止养殖。'),
                         ('prohibited_nonfood_only', '禁止以食用为目的的养殖活动，允许用于药用、展示、科研等非食用性目的的养殖。')]:
        for name in data[field]:
            # One species can belong to both sources; keep both legal bases.
            previous = result.get(name)
            protected = previous and previous['source_url'] == data['protected_source']
            condition = (previous['condition'] + ' ' if protected else '') + scope + '核实物种和来源，不直接认定违规。'
            source = '国家林草局关于规范禁食野生动物分类管理范围的通知（林护发〔2020〕90号）'
            if protected:
                source += '；同时列入国家重点保护野生动物名录（2021）'
            add(name, 'prohibited', [name], [], condition, source, data['prohibited_source'])
    return list(result.values())
