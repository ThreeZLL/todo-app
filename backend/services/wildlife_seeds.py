"""官方全量名录及可维护的菜名别名、笼统称呼和误报排除词。"""
from backend.services.wildlife_catalog import extend_defaults
from backend.services.wildlife_reference import reference_defaults
PROTECTED = ('国家重点保护野生动物名录（2021）', 'https://yyj.moa.gov.cn/gzdt/202102/P020210205564727206658.pdf')
PROHIBITED = ('国家林草局关于规范禁食野生动物分类管理范围的通知', 'https://zrzyhghj.xuchang.gov.cn/zcfg/005003/20201016/f59726e8-e517-4ed6-b855-7d13c02794c0.html')


def defaults() -> list[dict]:
    """纯函数返回新对象，数据库覆盖项优先，停用不删除。"""
    result = []
    groups = {
        'protected': [
            ('pangolin', '穿山甲', '穿山甲'), ('bear', '熊类', '黑熊 棕熊 熊掌 熊肉'),
            ('otter', '水獭', '水獭'), ('bunting', '黄胸鹀', '黄胸鹀 禾花雀'),
            ('monkey', '猕猴', '猕猴 猴肉 猴脑'), ('musk', '麝类', '林麝 原麝 马麝 麝肉'),
            ('swan', '天鹅', '大天鹅 小天鹅 天鹅肉 烤天鹅'),
            ('owl', '猛禽', '猫头鹰 鹰肉'), ('sea-turtle', '海龟', '海龟 玳瑁'),
            ('sturgeon', '中华鲟、长江鲟', '中华鲟 长江鲟'), ('yuan', '鼋', '鼋'),
        ],
        'prohibited': [
            ('bamboo-rat', '竹鼠', '竹鼠'), ('civet', '果子狸', '果子狸'), ('porcupine', '豪猪', '豪猪'),
            ('muntjac', '麂类', '赤麂 小麂 麂子 麂肉'), ('roe', '狍', '狍子 狍肉'),
            ('hare', '野兔', '草兔 东北兔 蒙古兔 野兔'), ('dove', '斑鸠', '山斑鸠 灰斑鸠 斑鸠'),
            ('bamboo-partridge', '竹鸡', '灰胸竹鸡 竹鸡'), ('goose', '野生雁类', '鸿雁 豆雁 灰雁'),
            ('snake', '蛇类', '王锦蛇 赤链蛇 金环蛇 蛇肉 蛇羹 椒盐蛇'),
        ],
        'conditional': [
            ('deer', '鹿类', '鹿肉 梅花鹿 马鹿'), ('pheasant', '雉鸡类', '野鸡 山鸡 雉鸡'),
            ('duck', '鸭、雁类', '野鸭 大雁 雁肉'), ('farmed-sturgeon', '鲟鱼', '鲟鱼 鲟龙鱼'),
            ('salamander', '大鲵', '娃娃鱼 大鲵'), ('turtle', '龟类', '龟肉 龟汤'),
            ('crocodile', '鳄鱼', '鳄鱼'), ('wild-game', '不明确的野味', '野味'),
        ],
    }
    for category, rows in groups.items():
        for key, name, words in rows:
            source = PROTECTED if category == 'protected' else PROHIBITED
            condition = '核实实际食材及具体物种；关键词命中不直接认定违规。'
            if category == 'conditional':
                source = ('人工维护的笼统动物称呼（待核实具体物种，非禁食认定依据）', '')
                condition = '核实具体物种、家养或野生来源及适用管理规定，不直接认定禁止食用。'
            if category == 'exclusion':
                source = ('人工维护的误报排除词（非法律许可清单）', '')
                condition = '仅屏蔽命中的这段文字，菜名中其他风险词仍继续检查。'
            result.append(dict(id=key, name=name, category=category, aliases=[], keywords=words.split(),
                               exclusions=[], condition=condition, source=source[0], source_url=source[1],
                               enabled=True, version=0, updated_at='2026-10-18'))
    return extend_defaults(result) + [r for r in reference_defaults() if r['category'] == 'exclusion']
