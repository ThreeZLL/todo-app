"""Original Python learning course content inspired by a beginner-to-practice path."""

from __future__ import annotations

from typing import Any


def _choice(prompt: str, options: list[str], answer: str, explanation: str, code: str | None = None) -> dict[str, Any]:
    return {"type": "choice", "prompt": prompt, "options": options, "answer": answer, "explanation": explanation, "code": code}


def _output(prompt: str, code: str, answer: str, explanation: str) -> dict[str, Any]:
    return {"type": "output", "prompt": prompt, "code": code, "answer": answer, "explanation": explanation}


def _fill(prompt: str, code: str, answer: str, explanation: str) -> dict[str, Any]:
    return {"type": "fill_blank", "prompt": prompt, "code": code, "answer": answer, "explanation": explanation}


def _order(prompt: str, options: list[str], answer: list[str], explanation: str) -> dict[str, Any]:
    return {"type": "order", "prompt": prompt, "options": options, "answer": answer, "explanation": explanation}


def _debug(prompt: str, code: str, options: list[str], answer: str, explanation: str) -> dict[str, Any]:
    return {"type": "debug", "prompt": prompt, "code": code, "options": options, "answer": answer, "explanation": explanation}


def _function(prompt: str, code: str, answer: str, explanation: str, test_cases: list[str]) -> dict[str, Any]:
    return {"type": "function", "prompt": prompt, "code": code, "answer": answer, "explanation": explanation, "test_cases": test_cases}


def _level(
    chapter: int,
    order: int,
    slug: str,
    title: str,
    summary: str,
    concept: str,
    code: str,
    output: str,
    keyword: str,
    pitfall: str,
) -> dict[str, Any]:
    level_id = f"pcc3-ch{chapter:02d}-{slug}-{order:02d}"
    qtype = (chapter + order) % 6
    if qtype == 0:
        question = _choice(
            "这个示例最适合用来解决哪类问题？",
            [summary, "直接跳过需求分析", "把所有代码都写进一行", "用随机猜测代替验证"],
            summary,
            f"本关关注的是：{summary}。先识别问题类型，再选择合适的语法工具。",
            code,
        )
    elif qtype == 1:
        question = _output("下面代码会输出什么？", code, output, f"逐行跟踪变量变化即可得到输出：{output}。")
    elif qtype == 2:
        question = _fill(
            f"补全代码中的关键片段，让它体现“{keyword}”。",
            f"# 在空白处填写关键语法或方法\nanswer = '___'\nprint(answer)",
            keyword,
            f"这一关的关键词是 {keyword}，它是完成该类任务时最值得先记住的入口。",
        )
    elif qtype == 3:
        lines = [line for line in code.splitlines() if line.strip()]
        question = _order("按正确顺序排列代码片段。", list(reversed(lines)), lines, "先准备数据，再执行处理，最后输出结果。")
    elif qtype == 4:
        question = _debug(
            "下面这类代码最常见的隐患是什么？",
            code,
            [pitfall, "Python 不能运行文本文件", "变量名必须全部大写", "print() 只能输出数字"],
            pitfall,
            f"排查这类问题时先看：{pitfall}",
        )
    else:
        question = _function(
            f"写出一行或几行核心代码，完成“{summary}”。",
            "# 不需要完整程序，写出核心语句即可\n# 目标见题目描述",
            keyword,
            f"本题按关键片段判定，答案中需要体现 {keyword}。",
            [f"应包含关键片段：{keyword}", f"避免问题：{pitfall}"],
        )

    return {
        "id": level_id,
        "title": title,
        "summary": summary,
        "objectives": [
            f"说清楚{title}的使用场景",
            f"读懂并改写一个包含 {keyword} 的小例子",
            "完成一次浏览器内判题练习",
        ],
        "tutorial": (
            f"{concept}\n\n"
            "学习时先关注“数据是什么、下一步要得到什么”。不要急着背语法，先把输入、处理、输出三件事说清楚。"
            "当你能用自己的话解释这段代码为什么这样写，再去做练习，记忆会稳很多。"
        ),
        "examples": [
            {
                "title": f"{title}示例",
                "code": code,
                "explanation": f"这个例子围绕“{summary}”展开。运行后你应该能观察到：{output}。",
            }
        ],
        "pitfalls": [
            pitfall,
            "只看最终答案不看中间状态，容易在真实代码里定位不到错误。",
        ],
        "xp": 20 + chapter * 3 + order,
        "question": question,
    }


CHAPTER_SPECS: list[dict[str, Any]] = [
    {
        "id": "chapter-1",
        "title": "第 1 章：起步",
        "week": 1,
        "description": "搭建环境、运行第一个文件、理解编辑器、终端和报错反馈。",
        "topics": [
            ("env", "认识 Python 运行环境", "确认解释器负责执行 Python 代码", "Python 程序需要由解释器执行。编辑器负责写文件，解释器负责读代码并给出结果。", "tool = 'Python'\nprint(tool)", "Python", "python", "把编辑器当成解释器，导致只保存文件却没有真正运行。"),
            ("version", "确认 Python 版本", "用版本信息判断环境是否可用", "开发前先确认终端里的 Python 命令指向正确版本，这能减少安装和路径问题。", "version = '3.x'\nprint(f'Python {version}')", "Python 3.x", "--version", "系统里有多个 Python 时，命令可能指向旧版本。"),
            ("snippet", "运行代码片段", "用最小代码验证反馈循环", "先运行一两行代码，确认环境可以给出可见反馈，再逐步扩大程序。", "print('ready')", "ready", "print", "没有先跑最小例子，后续错误会混在一起。"),
            ("vscode", "编辑器与扩展", "理解编辑器帮助你写代码但不替你思考", "VS Code 一类编辑器能提供高亮、补全和终端，但代码含义仍要由你判断。", "file_name = 'hello_world.py'\nprint(file_name)", "hello_world.py", ".py", "文件后缀或保存位置不对，会让终端找不到脚本。"),
            ("terminal", "从终端运行程序", "在项目目录执行 Python 文件", "真实开发经常在终端运行脚本。先进入文件所在目录，再执行 Python 命令。", "command = 'python hello_world.py'\nprint(command)", "python hello_world.py", "python hello_world.py", "终端当前目录不对，会提示找不到文件。"),
            ("traceback", "读懂第一条报错", "从错误类型、文件名和行号定位问题", "报错是调试入口。先看最后一行错误类型，再回到对应文件和行号检查拼写、括号、引号。", "error_type = 'NameError'\nprint(error_type)", "NameError", "NameError", "只看红色报错却不读行号，会浪费大量排查时间。"),
        ],
    },
    {
        "id": "chapter-2",
        "title": "第 2 章：变量和简单数据类型",
        "week": 2,
        "description": "变量、字符串、数字、注释、常量和表达式基础。",
        "topics": [
            ("hello", "运行 hello_world.py", "观察字符串如何被输出", "第一个脚本的重点是建立“写入、运行、观察”的循环。字符串放在引号中，print() 负责显示。", "message = 'Hello Python'\nprint(message)", "Hello Python", "print(message)", "引号不成对会触发语法错误。"),
            ("variable", "变量的命名和使用", "用名字保存会变化的数据", "变量把名字绑定到值。好名字能说明数据含义，让后续代码更容易读。", "user_name = 'ada'\nprint(user_name.title())", "Ada", "user_name", "变量名拼写前后不一致会导致 NameError。"),
            ("naming", "避免变量命名错误", "写出合法且清晰的变量名", "变量名可以包含字母、数字和下划线，但不能以数字开头，也不要使用关键字。", "order_count = 3\nprint(order_count)", "3", "order_count", "使用 class、for 这类关键字做变量名会失败。"),
            ("string-case", "修改字符串大小写", "用方法得到新的字符串结果", "字符串方法返回新值，不会偷偷改掉原字符串。title()、upper()、lower() 常用于显示和比较。", "name = 'ada lovelace'\nprint(name.title())", "Ada Lovelace", "title", "忘记括号会得到方法对象，而不是调用结果。"),
            ("string-vars", "在字符串中使用变量", "用 f-string 组织可读输出", "f-string 让变量嵌入文本，适合生成面向用户的提示和日志。", "name = 'Ada'\nprint(f'Hello, {name}!')", "Hello, Ada!", "f-string", "忘记字符串前的 f，会直接输出花括号内容。"),
            ("whitespace", "处理空白字符", "清理输入两侧的多余空白", "用户输入常带空格或换行。strip()、lstrip()、rstrip() 能把展示和比较变稳定。", "raw = '  python  '\nprint(raw.strip())", "python", "strip", "只清理显示值却继续保存脏数据，会让后续比较失败。"),
            ("number", "整数和浮点数", "区分计数和带小数的计算", "整数适合计数，浮点数适合近似的小数计算。写业务代码时要注意单位和精度。", "price = 19.5\ncount = 2\nprint(price * count)", "39.0", "float", "把数字写成字符串后再相加，会变成拼接。"),
            ("assignment", "同时给多个变量赋值", "让相关初始值写得更紧凑", "多变量赋值适合初始化一组短小、相关的值，但不要牺牲可读性。", "x, y = 10, 20\nprint(x + y)", "30", "x, y", "左右数量不一致会导致解包错误。"),
            ("comments", "注释和常量", "解释意图而不是复述代码", "注释应该说明为什么这样做。常量用大写命名表达“约定不修改”。", "MAX_RETRY = 3\nprint(MAX_RETRY)", "3", "MAX_RETRY", "注释长期不更新会比没有注释更误导。"),
        ],
    },
    {
        "id": "chapter-3",
        "title": "第 3 章：列表简介",
        "week": 3,
        "description": "列表、索引、增删改查、排序和索引错误。",
        "topics": [
            ("list", "列表是什么", "用有序集合保存一批同类数据", "列表适合保存多个相关元素，例如用户名、任务、订单编号。元素顺序会被保留。", "languages = ['python', 'go', 'java']\nprint(languages[0])", "python", "list", "把多个值塞进一个字符串，会让后续遍历和修改变困难。"),
            ("index", "访问列表元素", "理解索引从 0 开始", "第一个元素索引是 0，最后一个元素也可以用 -1 访问。", "users = ['ada', 'eric', 'linus']\nprint(users[-1])", "linus", "[-1]", "把第一个元素当成索引 1，会读到第二个元素。"),
            ("use-values", "使用列表中的值", "把元素取出后参与表达式", "列表元素可以像普通变量一样使用，取出后能拼接、格式化或参与计算。", "tasks = ['read', 'code']\nprint(f'Next: {tasks[0]}')", "Next: read", "tasks[0]", "没有确认列表是否为空就直接取值，可能越界。"),
            ("modify", "修改列表元素", "用索引替换已有位置的值", "列表是可变对象。通过索引赋值能更新指定位置。", "items = ['draft', 'review']\nitems[0] = 'write'\nprint(items[0])", "write", "items[0] =", "索引写错会改掉不该改的元素。"),
            ("append", "添加列表元素", "用 append() 追加新数据", "append() 把元素放到列表末尾，适合不断收集结果。", "tasks = []\ntasks.append('learn')\nprint(tasks)", "['learn']", "append", "append() 会修改原列表，不会返回新列表。"),
            ("delete", "删除列表元素", "区分 del、pop() 和 remove()", "删除元素前先确认你是按位置删除，还是按值删除，是否还需要被删除的值。", "queue = ['a', 'b', 'c']\nitem = queue.pop(0)\nprint(item)", "a", "pop", "遍历列表时直接删除元素，容易跳过数据。"),
            ("sort", "组织列表", "区分永久排序和临时排序", "sort() 改变原列表，sorted() 返回新列表。选择取决于是否要保留原顺序。", "names = ['linus', 'ada']\nprint(sorted(names))", "['ada', 'linus']", "sorted", "误用 sort() 会让原始顺序丢失。"),
            ("index-error", "避免索引错误", "访问前确认列表长度", "IndexError 通常说明索引超出了列表范围。先检查 len() 或使用循环处理。", "items = ['a']\nprint(len(items))", "1", "len", "空列表没有索引 0。"),
        ],
    },
    {
        "id": "chapter-4",
        "title": "第 4 章：操作列表",
        "week": 4,
        "description": "for 循环、缩进、range、统计、列表推导式、切片、元组和格式。",
        "topics": [
            ("for", "遍历整个列表", "对每个元素执行同一段逻辑", "for 循环会逐个取出元素并执行缩进代码块。", "names = ['ada', 'eric']\nfor name in names:\n    print(name.title())", "Ada Eric", "for", "循环变量名含糊会降低代码可读性。"),
            ("loop-more", "在 for 循环中做更多操作", "把多行相关逻辑放进循环体", "缩进范围内的多行代码都会对每个元素执行。", "tasks = ['read', 'ship']\nfor task in tasks:\n    print(task)\n    print('done')", "read done ship done", "缩进", "本该循环的语句少缩进，只会执行一次。"),
            ("after-loop", "循环结束后的代码", "区分循环体内外的执行次数", "取消缩进表示循环结束。循环后的汇总逻辑通常放在外面。", "items = ['a', 'b']\nfor item in items:\n    print(item)\nprint('end')", "a b end", "print('end')", "把汇总语句误缩进到循环内，会重复输出。"),
            ("indent-errors", "避免缩进错误", "用一致缩进表达代码块", "Python 用缩进表示层级。混用空格和制表符会制造隐蔽问题。", "ready = True\nif ready:\n    print('go')", "go", "    ", "缩进不一致会触发 IndentationError。"),
            ("range", "使用 range()", "生成一段整数序列", "range(start, stop) 包含 start，不包含 stop。", "numbers = list(range(1, 4))\nprint(numbers)", "[1, 2, 3]", "range", "忘记结束值不包含在结果中，容易少算或多算。"),
            ("stats", "简单统计计算", "用 min、max、sum 处理数字列表", "内置统计函数能快速检查数字列表的范围和总量。", "scores = [80, 90, 70]\nprint(sum(scores))", "240", "sum", "对非数字列表调用 sum() 会失败。"),
            ("comprehension", "列表推导式", "用紧凑表达式创建新列表", "列表推导式适合简单转换，复杂逻辑仍应使用普通循环。", "squares = [n * n for n in range(1, 4)]\nprint(squares)", "[1, 4, 9]", "列表推导式", "为了炫技写过长推导式，会降低可读性。"),
            ("slice", "使用列表的一部分", "用切片读取子列表", "切片返回新列表，包含起始索引，不包含结束索引。", "items = ['a', 'b', 'c', 'd']\nprint(items[1:3])", "['b', 'c']", "slice", "结束索引不包含在结果中。"),
            ("copy", "复制列表", "区分引用和浅拷贝", "items[:] 或 list(items) 可以创建一个新的列表对象。", "a = ['x']\nb = a[:]\nb.append('y')\nprint(a)", "['x']", "[:]", "直接 b = a 会让两个名字指向同一个列表。"),
            ("tuple", "元组和格式", "用不可变序列表达固定数据", "元组适合坐标、尺寸等不希望被改动的值。", "point = (10, 20)\nprint(point[0])", "10", "tuple", "元组元素不能通过索引重新赋值。"),
        ],
    },
    {
        "id": "chapter-5",
        "title": "第 5 章：if 语句",
        "week": 5,
        "description": "条件测试、布尔表达式、分支结构和列表条件处理。",
        "topics": [
            ("simple-if", "一个简单的 if 示例", "条件成立时执行代码块", "if 根据布尔结果决定是否执行缩进代码。", "age = 20\nif age >= 18:\n    print('adult')", "adult", "if", "把赋值 = 写成比较，会改变变量而不是判断。"),
            ("equality", "检查是否相等", "用 == 比较两个值", "== 用于比较，= 用于赋值。字符串比较要注意大小写。", "role = 'Admin'\nprint(role.lower() == 'admin')", "True", "==", "大小写不统一会让看似相同的字符串比较失败。"),
            ("not-equal", "检查是否不等", "用 != 排除某个值", "!= 常用于过滤无效状态或跳过特定元素。", "status = 'draft'\nprint(status != 'done')", "True", "!=", "把“不等”条件写反会让分支完全相反。"),
            ("number-compare", "数值比较", "用大小关系表达业务规则", "数值比较常见于年龄、分数、库存、价格等判断。", "score = 86\nprint(score >= 60)", "True", ">=", "把数字保存成字符串后再比较，会出现意外顺序。"),
            ("multi-condition", "检查多个条件", "用 and 与 or 组合判断", "and 要求两边都为真，or 只要一边为真。", "age = 20\nvip = True\nprint(age >= 18 and vip)", "True", "and", "组合条件没有加括号时，阅读成本会变高。"),
            ("membership", "检查特定值是否在列表中", "用 in 做成员检测", "in 让代码表达“某值是否属于集合”。", "roles = ['admin', 'editor']\nprint('admin' in roles)", "True", "in", "拼写或大小写不同会导致成员检测失败。"),
            ("elif", "if-elif-else 链", "按优先级选择一个分支", "elif 链只会执行第一个满足条件的分支。顺序要从高优先级到低优先级。", "score = 75\nif score >= 90:\n    print('A')\nelif score >= 60:\n    print('pass')\nelse:\n    print('fail')", "pass", "elif", "把范围宽的条件放前面，会挡住后面的精确条件。"),
            ("list-if", "使用 if 处理列表", "判断空列表和特殊元素", "if items 可判断列表是否非空，循环里也能针对特殊元素分支。", "users = []\nif users:\n    print('has users')\nelse:\n    print('empty')", "empty", "if users", "直接访问空列表元素会报错。"),
        ],
    },
    {
        "id": "chapter-6",
        "title": "第 6 章：字典",
        "week": 6,
        "description": "键值对、增删改查、get、遍历、排序和嵌套结构。",
        "topics": [
            ("simple-dict", "一个简单的字典", "用键值对描述一条记录", "字典适合保存结构化信息，键表达字段名，值表达字段内容。", "user = {'name': 'Ada', 'role': 'admin'}\nprint(user['name'])", "Ada", "dict", "键名拼写不一致会导致 KeyError。"),
            ("access", "访问字典中的值", "通过键读取字段", "使用方括号访问必需字段，使用 get() 访问可选字段。", "profile = {'city': 'Beijing'}\nprint(profile['city'])", "Beijing", "['city']", "直接读取不存在的键会报错。"),
            ("add", "添加键值对", "给字典增加新字段", "给新键赋值即可添加字段，给已有键赋值则是修改。", "user = {'name': 'Ada'}\nuser['active'] = True\nprint(user['active'])", "True", "user['active']", "同名键会覆盖旧值。"),
            ("modify", "修改字典中的值", "更新已有字段状态", "字典常用来保存会变化的对象状态。", "task = {'done': False}\ntask['done'] = True\nprint(task['done'])", "True", "task['done'] =", "不清楚字段含义就修改，会破坏数据约定。"),
            ("delete", "删除键值对", "移除不再需要的字段", "del 删除指定键，pop() 删除并返回指定键的值。", "data = {'temp': 1, 'keep': 2}\ndel data['temp']\nprint(data)", "{'keep': 2}", "del", "删除不存在的键会报错。"),
            ("get", "使用 get() 访问值", "为缺失字段提供默认值", "get(key, default) 能让读取可选字段更稳定。", "user = {'name': 'Ada'}\nprint(user.get('email', 'none'))", "none", "get", "默认值类型要和后续代码预期一致。"),
            ("loop-dict", "遍历字典", "遍历键、值或键值对", "items() 适合同时使用键和值，keys() 和 values() 更专注。", "user = {'name': 'Ada'}\nfor key, value in user.items():\n    print(key, value)", "name Ada", "items", "遍历顺序不应承载核心业务含义。"),
            ("nesting", "嵌套", "组合列表和字典表达复杂数据", "列表中放字典可以表示多条记录，字典中放列表可以表示一条记录的多值字段。", "users = [{'name': 'Ada'}, {'name': 'Eric'}]\nprint(users[1]['name'])", "Eric", "users[1]['name']", "嵌套太深会让代码难读，应考虑拆分结构。"),
        ],
    },
    {
        "id": "chapter-7",
        "title": "第 7 章：用户输入和 while 循环",
        "week": 7,
        "description": "input、类型转换、求模、while、标志、break、continue 和循环处理数据。",
        "topics": [
            ("input", "input() 的工作原理", "读取用户输入字符串", "input() 会暂停程序并返回用户输入的字符串。", "raw = 'Ada'\nprint(raw)", "Ada", "input", "input() 得到的是字符串，不是自动识别的数字。"),
            ("prompt", "编写清晰的提示", "让用户知道应该输入什么", "好的提示会说明格式、单位或可选命令。", "prompt = 'Enter your age: '\nprint(prompt)", "Enter your age:", "prompt", "提示不清楚会导致用户输入不可用数据。"),
            ("int", "用 int() 获取数值输入", "把数字字符串转成整数", "要做数学比较，必须先把输入转换成数字类型。", "raw_age = '18'\nage = int(raw_age)\nprint(age >= 18)", "True", "int", "非数字字符串传给 int() 会抛出 ValueError。"),
            ("modulo", "求模运算符", "判断余数和整除关系", "% 返回除法余数，常用于判断奇偶、轮询和周期。", "number = 7\nprint(number % 2)", "1", "%", "把求模和百分比概念混淆。"),
            ("while", "while 循环简介", "在条件成立时持续执行", "while 适合停止条件比次数更重要的场景。", "count = 3\nwhile count > 0:\n    print(count)\n    count -= 1", "3 2 1", "while", "循环体不改变条件会造成无限循环。"),
            ("quit", "让用户选择何时退出", "用哨兵值结束循环", "命令循环常用 quit、exit 一类输入作为停止信号。", "command = 'quit'\nif command == 'quit':\n    print('bye')", "bye", "quit", "退出条件写错会让用户无法结束程序。"),
            ("flag", "使用标志", "用布尔变量控制循环", "标志变量能把复杂停止条件集中成一个可读状态。", "active = True\nif active:\n    print('running')", "running", "active", "标志变量太多会让状态难以追踪。"),
            ("break-continue", "break 和 continue", "提前退出或跳过本轮循环", "break 结束循环，continue 进入下一轮。", "for n in [1, 2, 3]:\n    if n == 2:\n        continue\n    print(n)", "1 3", "continue", "误用 continue 会跳过必要处理。"),
            ("move-items", "用 while 处理列表和字典", "循环移动或清理数据", "while 适合在处理过程中不断消耗列表元素。", "pending = ['a', 'b']\ndone = []\nwhile pending:\n    done.append(pending.pop())\nprint(done)", "['b', 'a']", "while pending", "一边 for 遍历一边删除列表元素容易漏处理。"),
        ],
    },
    {
        "id": "chapter-8",
        "title": "第 8 章：函数",
        "week": 8,
        "description": "定义函数、参数、返回值、列表参数、任意参数、模块和函数风格。",
        "topics": [
            ("define", "定义函数", "把可复用步骤命名", "函数用 def 定义，函数名应表达动作。", "def greet(name):\n    print(f'Hi, {name}')\ngreet('Ada')", "Hi, Ada", "def", "函数只定义不调用，不会执行函数体。"),
            ("argument", "向函数传递信息", "用参数接收外部输入", "形参是函数定义里的名字，实参是调用时传入的值。", "def show_task(task):\n    print(task)\nshow_task('learn')", "learn", "参数", "实参数量和形参数量不匹配会报错。"),
            ("positional", "位置实参", "按顺序匹配参数", "位置实参简单直接，但参数多时可读性会下降。", "def full_name(first, last):\n    print(f'{first} {last}')\nfull_name('Ada', 'Lovelace')", "Ada Lovelace", "位置实参", "顺序写反会得到错误含义。"),
            ("keyword", "关键字实参", "按参数名传值", "关键字实参能让调用处更清楚，也能避免顺序问题。", "def connect(host, port):\n    print(f'{host}:{port}')\nconnect(port=8000, host='localhost')", "localhost:8000", "host=", "关键字名称必须和形参一致。"),
            ("default", "默认值", "让参数在常见场景下可选", "默认值适合稳定的常见情况，但可变对象不适合作为默认值。", "def greet(name, prefix='Hi'):\n    print(f'{prefix}, {name}')\ngreet('Ada')", "Hi, Ada", "默认值", "不要把列表或字典直接作为默认参数。"),
            ("return", "返回简单的值", "用 return 把结果交给调用方", "return 让函数可以组合，而不是只能打印。", "def double(n):\n    return n * 2\nprint(double(3))", "6", "return", "把 print() 当成返回值会导致调用方拿到 None。"),
            ("optional", "让实参变成可选的", "结合默认值和条件返回结果", "可选参数通常要处理空值，避免输出多余空格或无意义文本。", "def format_name(first, last=''):\n    return f'{first} {last}'.strip()\nprint(format_name('Ada'))", "Ada", "strip", "可选值为空时没有清理格式，会留下多余空格。"),
            ("list-param", "传递列表", "让函数处理一批数据", "函数可以接收列表并遍历处理。是否修改原列表要提前说清楚。", "def first_item(items):\n    return items[0]\nprint(first_item(['a', 'b']))", "a", "items[0]", "函数内部修改传入列表会影响调用方。"),
            ("arbitrary", "传递任意数量的实参", "用 *args 或 **kwargs 接收可变输入", "*args 收集多余位置实参，**kwargs 收集多余关键字实参。", "def total(*numbers):\n    print(sum(numbers))\ntotal(1, 2, 3)", "6", "*numbers", "滥用可变参数会让函数接口不清楚。"),
            ("module", "将函数存储在模块中", "按职责拆分和导入函数", "模块让函数可以复用。主程序应该表达流程，细节放进函数模块。", "from math import sqrt\nprint(int(sqrt(9)))", "3", "import", "循环导入会让模块初始化失败。"),
        ],
    },
    {
        "id": "chapter-9",
        "title": "第 9 章：类",
        "week": 9,
        "description": "类、实例、属性、方法、继承、导入类和面向对象风格。",
        "topics": [
            ("create", "创建和使用类", "用模板描述对象", "类把数据和行为组织在一起，适合描述有状态的业务对象。", "class User:\n    pass\nuser = User()\nprint(type(user).__name__)", "User", "class", "类名通常使用 PascalCase。"),
            ("init", "__init__() 方法", "初始化实例属性", "__init__ 在创建实例时运行，self 指向当前实例。", "class User:\n    def __init__(self, name):\n        self.name = name\nuser = User('Ada')\nprint(user.name)", "Ada", "__init__", "忘记 self 会导致属性没有绑定到实例。"),
            ("instance", "根据类创建实例", "为每个对象保存独立状态", "同一个类可以创建多个实例，每个实例有自己的属性。", "class Counter:\n    def __init__(self):\n        self.value = 0\nc = Counter()\nprint(c.value)", "0", "实例", "把实例属性误写成局部变量，外部访问不到。"),
            ("method", "给类定义方法", "把行为放进对象内部", "方法是类里的函数，第一个参数通常是 self。", "class Counter:\n    def __init__(self):\n        self.value = 0\n    def inc(self):\n        self.value += 1\nc = Counter(); c.inc(); print(c.value)", "1", "self", "调用实例方法时不要手动传 self。"),
            ("default-attr", "给属性指定默认值", "为新对象设置初始状态", "默认属性能让对象一创建就处于可用状态。", "class Task:\n    def __init__(self):\n        self.done = False\nprint(Task().done)", "False", "self.done", "默认状态和业务规则不一致会制造隐性 bug。"),
            ("inherit", "继承", "让子类复用父类能力", "继承表达“是一种”的关系。子类可以复用、扩展或覆盖父类行为。", "class User:\n    def login(self):\n        return 'login'\nclass Admin(User):\n    pass\nprint(Admin().login())", "login", "Admin(User)", "不合适的继承会让类关系变得牵强。"),
            ("import-class", "导入类", "把类拆分到模块中复用", "类多起来后，应按领域拆分模块，再在需要的地方导入。", "from pathlib import Path\npath = Path('app.py')\nprint(path.suffix)", ".py", "from pathlib import Path", "模块名和类名混淆会导致导入失败。"),
            ("style", "类的编程风格", "保持职责清晰和命名一致", "类应围绕一个清晰概念组织，不要把无关函数都塞进去。", "class TaskList:\n    def __init__(self):\n        self.tasks = []\nprint(TaskList().tasks)", "[]", "TaskList", "类太大时应拆分职责，而不是继续堆方法。"),
        ],
    },
    {
        "id": "chapter-10",
        "title": "第 10 章：文件和异常",
        "week": 10,
        "description": "读取文件、路径、写入、异常、文本分析、JSON 和重构。",
        "topics": [
            ("read", "读取文件的全部内容", "用路径对象定位文本文件", "pathlib.Path 让路径表达更清楚，读取文本时建议显式 encoding。", "from pathlib import Path\npath = Path('notes.txt')\nprint(path.name)", "notes.txt", "Path", "相对路径依赖当前工作目录。"),
            ("path", "相对路径和绝对路径", "理解程序从哪里找文件", "相对路径从当前工作目录开始解析，绝对路径从磁盘根位置开始。", "from pathlib import Path\npath = Path('data') / 'users.txt'\nprint(path.as_posix())", "data/users.txt", "Path('data')", "把 Windows 反斜杠硬编码进字符串会降低可移植性。"),
            ("lines", "访问文件中的各行", "把文本拆成行处理", "按行处理适合日志、配置、列表类文本。", "text = 'a\\nb'\nfor line in text.splitlines():\n    print(line)", "a b", "splitlines", "忘记去掉换行符会影响比较和展示。"),
            ("write", "写入文件", "把程序结果保存下来", "写文件前先确认是覆盖还是追加。写入文本时也应指定编码。", "content = 'result'\nprint(content)", "result", "write_text", "覆盖写入会清空旧内容。"),
            ("zero", "处理 ZeroDivisionError", "为可预期失败提供分支", "try-except 应捕获具体异常，而不是吞掉所有问题。", "try:\n    print(10 / 0)\nexcept ZeroDivisionError:\n    print('bad divisor')", "bad divisor", "ZeroDivisionError", "捕获过宽会隐藏真正的 bug。"),
            ("file-not-found", "处理 FileNotFoundError", "文件缺失时给出友好反馈", "文件来自外部环境，缺失是常见情况，应该明确处理。", "missing = True\nif missing:\n    print('file missing')", "file missing", "FileNotFoundError", "错误提示不说明文件名，会让排查困难。"),
            ("analyze", "分析文本", "统计文本中的简单信息", "文本分析通常先读取，再清理，再统计。每一步都可以单独验证。", "text = 'python python code'\nprint(text.count('python'))", "2", "count", "大小写和标点会影响统计结果。"),
            ("json", "存储数据", "用 JSON 保存简单结构", "JSON 适合保存列表、字典等简单数据。写入和读取要成对设计。", "import json\ndata = {'theme': 'dark'}\nprint(json.dumps(data, ensure_ascii=False))", "{\"theme\": \"dark\"}", "json.dumps", "JSON 只能保存可序列化的数据结构。"),
        ],
    },
    {
        "id": "chapter-11",
        "title": "第 11 章：测试代码",
        "week": 11,
        "description": "pytest、测试函数、测试类、断言、夹具和失败反馈。",
        "topics": [
            ("pytest", "安装和运行 pytest", "理解测试发现规则", "pytest 会发现 test_ 开头的文件和函数。测试把预期行为固定下来。", "def test_add():\n    assert 2 + 3 == 5\nprint('pytest')", "pytest", "pytest", "测试文件命名不符合规则时不会被发现。"),
            ("function", "测试函数", "用断言验证输入输出", "测试函数应覆盖典型输入和边界输入。", "def double(n):\n    return n * 2\nprint(double(3))", "6", "assert", "只测一个快乐路径，容易漏掉边界问题。"),
            ("pass", "可通过的测试", "让预期和实现保持一致", "通过测试说明当前行为符合这一条预期，但不代表程序没有任何问题。", "expected = 6\nactual = 6\nprint(expected == actual)", "True", "expected", "把实现细节写进测试会让重构变困难。"),
            ("fail", "未通过的测试", "把失败当成定位线索", "失败测试会告诉你实际值和期望值哪里不同。先读失败信息，再改代码。", "expected = 5\nactual = 4\nprint(actual == expected)", "False", "失败信息", "看到失败就盲改代码，可能修错方向。"),
            ("class-test", "测试类", "创建实例后验证状态和方法", "测试类时通常先创建对象，再调用方法，最后断言属性或返回值。", "class Counter:\n    def __init__(self): self.value = 0\nc = Counter()\nprint(c.value)", "0", "实例", "没有隔离测试对象，会让测试互相影响。"),
            ("fixture", "使用夹具", "复用测试准备步骤", "fixture 适合创建多个测试都需要的对象或数据，减少重复准备代码。", "sample_user = {'name': 'Ada'}\nprint(sample_user['name'])", "Ada", "fixture", "夹具做太多事情会让测试意图变模糊。"),
        ],
    },
]


COURSE_CHAPTERS: list[dict[str, Any]] = [
    {
        "id": chapter["id"],
        "title": chapter["title"],
        "week": chapter["week"],
        "description": chapter["description"],
        "levels": [
            _level(chapter["week"], index, *topic)
            for index, topic in enumerate(chapter["topics"], start=1)
        ],
    }
    for chapter in CHAPTER_SPECS
]

LEVELS = [level for chapter in COURSE_CHAPTERS for level in chapter["levels"]]
LEVEL_BY_ID = {level["id"]: level for level in LEVELS}
LEVEL_IDS = [level["id"] for level in LEVELS]
FIRST_LEVEL_ID = LEVEL_IDS[0]
