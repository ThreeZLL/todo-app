"""Import the government HTML transcription; repair its missing level from official PDF p27.

Usage: python scripts/import_wildlife_catalog.py path/to/shanghai.html
No network or database writes. Output is a versioned, reviewable JSON catalog.
"""
import hashlib
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path


class TableParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.rows, self.row, self.cell = [], None, None

    def handle_starttag(self, tag, attrs):
        if tag == 'tr':
            self.row = []
        if tag in ('td', 'th'):
            self.cell = []

    def handle_data(self, data):
        if self.cell is not None:
            self.cell.append(data)

    def handle_endtag(self, tag):
        if tag in ('td', 'th') and self.cell is not None:
            if self.row is not None:
                self.row.append(''.join(self.cell).strip())
            self.cell = None
        if tag == 'tr' and self.row is not None:
            self.rows.append(self.row)
            self.row = None


def main() -> None:
    raw = Path(sys.argv[1]).read_bytes()
    parser = TableParser()
    parser.feed(raw.decode('utf-8'))
    records = []
    for row in parser.rows:
        if len(row) == 5 and row[1].lstrip('*＊') == '海南瑶螈' and not row[-1]:
            row[-1] = 'Ⅱ级'  # Official PDF p27; HTML lost this level cell.
        if len(row) != 5 or row[-1] not in ('Ⅰ级', 'Ⅱ级'):
            continue
        original = re.sub(r'\s+', '', row[1]).lstrip('*＊')
        name = re.split('[（(]', original)[0]
        notes = original[len(name):].strip('()（）')
        aliases = re.findall(r'(?:原名|又名)[“"]([^”"）)]+)', notes)
        if name == '西藏马鹿':
            aliases.append('白臀鹿')
        records.append(dict(name=name, latin=row[2], taxonomy=row[3],
                            level=1 if row[-1] == 'Ⅰ级' else 2, notes=notes,
                            aliases=aliases, group='所有种' in name))
    assert len(records) == 988 and len({r['name'] for r in records}) == 988
    assert sum(r['group'] for r in records) == 8
    assert sum(r['level'] == 1 for r in records) == 235
    first = '竹鼠 果子狸 豪猪 王锦蛇 草兔 东北兔 蒙古兔 豆雁 灰雁 石鸡 蓝胸鹑 山斑鸠 灰斑鸠 斑头雁 鸿雁 斑嘴鸭 赤麂 小麂 狍 苍鹭 夜鹭 赤麻鸭 翘鼻麻鸭 针尾鸭 绿翅鸭 花脸鸭 罗纹鸭 赤膀鸭 赤颈鸭 白眉鸭 赤嘴潜鸭 红头潜鸭 白眼潜鸭 斑背潜鸭 灰胸竹鸡 黑水鸡 白骨顶 寒露林蛙 赤链蛇 赤峰锦蛇 双斑锦蛇 金环蛇 短尾蝮 竹叶青蛇 白腹巨鼠'.split()
    second = '刺猬 猪獾 狗獾 豚鼠 海狸鼠 蓝孔雀 中华蟾蜍 黑眶蟾蜍 齿缘龟 锯缘摄龟 缅甸陆龟 黑眉锦蛇 眼镜王蛇 乌梢蛇 银环蛇 尖吻蝮 灰鼠蛇 滑鼠蛇 眼镜蛇'.split()
    assert len(first) == 45 and len(second) == 19
    payload = dict(version='2021-2020.v1', retrieved_at='2026-10-18',
                   protected_source='https://yyj.moa.gov.cn/gzdt/202102/P020210205564727206658.pdf',
                   transcription_source='https://lhsr.sh.gov.cn/gjzdbhysdwml/index.html',
                   transcription_sha256=hashlib.sha256(raw).hexdigest(),
                   correction='依据官方PDF第27页补全海南瑶螈缺失的二级单元格；保留名称括注、种群限制及8类所有种条目。',
                   protected=records, prohibited_stop_breeding=first, prohibited_nonfood_only=second,
                   prohibited_source='https://zrzyhghj.xuchang.gov.cn/zcfg/005003/20201016/f59726e8-e517-4ed6-b855-7d13c02794c0.html')
    target = Path(__file__).resolve().parents[1] / 'backend/data/wildlife_catalog.json'
    target.parent.mkdir(exist_ok=True)
    target.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(f'Imported {len(records)} protected entries and {len(first) + len(second)} notice entries')


if __name__ == '__main__':
    main()
