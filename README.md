# FailSlice · 构建日志摘录器

编译失败时，真正有用的几行有时埋在大段构建进度和清理输出里。FailSlice 读取本地文本日志，在指定的 UTF-8 字节上限内优先保留错误、堆栈和邻近上下文，并标注原日志行号与重复次数。可在开发者排查时使用，也可把生成的摘录交给 AI 编程助手。

## 先试一下

需要 Python 3.9 或更新版本。解压后，在本目录打开终端。

```powershell
python demo.py
python failslice.py build.log --budget 2048 --context 3
python failslice.py build.log --encoding gb18030 --budget 2048
python failslice.py build.log --match 'dropped [0-9]+ events' --context 3
python -m unittest -v
```

`python demo.py --raw` 输出完整的合成示例。可以使用 `-` 让 `failslice.py` 从标准输入读入日志。输出统一使用 UTF-8。字节上限包括标题和行号，默认是 4096 字节。

## 摘录规则

1. 去掉 ANSI 颜色控制码，保留原始行号。
2. 优先选择不同的错误和常见堆栈行，再补邻近上下文、警告和日志两端。
3. 相同错误和警告文字会合并。开头的 ISO 风格时间戳变化不会影响匹配。摘要显示第一次出现的内容、次数及最后一次出现的行号。重复堆栈帧保留各自的行号。
4. 摘录按原始顺序输出，每行最多保留 480 字节内容。超长行保留首尾，省略部分用 `...` 标记。

规则覆盖带等级标记的日志、Python 和 TypeScript 报错、Rust 编译错误、常见链接错误，以及 Go、pytest 和 TAP 的测试失败格式。可重复传入 `--match REGEX`，为项目日志补充忽略大小写的规则。预算紧张时会给多条错误预留位置，缩短较长的诊断文本。错误太多时仍可能省略部分内容。工具通过规则选行，根因需要结合原日志判断。演示数据专门包含容易被尾部截断漏掉的错误，结果只代表该案例。

程序使用 Python 标准库，在本地处理文本，生成的日志摘录仍保留原文中的内容。
