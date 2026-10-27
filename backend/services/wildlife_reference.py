"""Separate domestic-reference and literal dish-exclusion seeds."""
DOMESTIC_SOURCE = '国家畜禽遗传资源目录（农业农村部第303号公告）'
DOMESTIC_URL = 'https://fgs.moa.gov.cn/flfg/202005/t20200529_6345518.htm'


def reference_defaults() -> list[dict]:
    """Domestic entries never independently trigger or clear a wildlife finding."""
    traditional = '猪 普通牛 瘤牛 水牛 牦牛 大额牛 绵羊 山羊 马 驴 骆驼 兔 鸡 鸭 鹅 鸽 鹌鹑'.split()
    special = '梅花鹿 马鹿 驯鹿 羊驼 火鸡 珍珠鸡 雉鸡 鹧鸪 番鸭 绿头鸭 鸵鸟 鸸鹋 水貂 银狐 北极狐 貉'.split()
    result = []
    for index, name in enumerate(traditional + special):
        scope = '传统畜禽' if name in traditional else '特种畜禽'
        nonfood = '；目录明确标注非食用，不能据此放行食用' if name in ('水貂', '银狐', '北极狐', '貉') else ''
        result.append(dict(id=f'domestic-{index + 1}', name=name, category='domestic', keywords=[name],
                           aliases=[], exclusions=[], condition=f'{scope}；仅指家养畜禽及其杂交后代，不涵盖同名野生种群{nonfood}。不能仅凭菜名确认来源。',
                           source=DOMESTIC_SOURCE, source_url=DOMESTIC_URL, enabled=True, version=0, updated_at='2026-10-18'))
    for index, (name, reason) in enumerate([
        ('狮子头', '菜名修辞'), ('蚂蚁上树', '菜名修辞'), ('虎皮青椒', '烹饪菜名'),
        ('虎皮凤爪', '烹饪菜名'), ('狼牙土豆', '菜名修辞'), ('松鼠鳜鱼', '菜名修辞'),
        ('松鼠桂鱼', '菜名修辞'), ('猴头菇', '食用菌名称'),
    ]):
        result.append(dict(id='figurative' if index == 0 else f'exclusion-dish-{index + 1}', name=name,
                           category='exclusion', keywords=[name], aliases=[], exclusions=[],
                           condition=f'{reason}；仅屏蔽“{name}”这一片段，其他文字继续检查。',
                           source='人工维护的误报排除词（非法律许可清单）', source_url='', enabled=True, version=0, updated_at='2026-10-18'))
    return result
