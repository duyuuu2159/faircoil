> **维护地址已变更。** [查看新版源码和文档](https://github.com/duyuuu2159/opensource-lab/blob/main/kits/faircoil/README.zh-CN.md) · 本仓库保留原有版本与提交记录。

# FairCoil · 多轮分桌与个人路线卡

[English](README.md) · [算法与指标](docs/ALGORITHM.md) · [输入示例](examples/book-club.json)

把名单、不能同桌的组合、以前同桌的次数写进一份 JSON，生成每轮桌号表、可剪下的个人路线卡和可复核的分组报告。适合读书会、课堂讨论和桌游社团。Python 3.10+，运行时零依赖，离线可用。

![海风读书会第一轮桌号表](docs/preview.png)

[示例](docs/plan.json)安排了 14 人、4 轮、每轮 4 桌、每桌 3 人、另有 2 人轮空。实际结果：48 次两人同桌均为新组合，没人轮空两次，禁止同桌的两对成员从未同桌。这是该样例的结果，不代表所有输入都能做到。

## 四种输出和一次独立核验

用 `faircoil verify examples/book-club.json docs/plan.json --lang zh` 快速核对新相遇数、重复次数和轮空差距。中文摘要写入标准错误流，标准输出仍是 JSON。生成方案时也可加 `--lang zh`：退出 3 表示已确认无解，应检查桌位或回避条件；退出 4 只表示搜索达到上限，可增大 `node_limit` 或更换 `--seed`。

在仓库根目录直接运行，或安装本地 wheel：

```console
python -m faircoil plan examples/book-club.json -o schedule.json
python -m faircoil plan examples/book-club.json -o schedule.md
python -m faircoil verify examples/book-club.json schedule.json
python -m faircoil plan examples/book-club.json -o tables.html
python -m faircoil plan examples/book-club.json -o seats.csv
```

- [HTML](docs/print.html)：单文件，无脚本、无外部资源。用浏览器打印每轮桌号表，再沿虚线剪下个人路线卡。R01 表示第一轮，下方数字是桌号，休表示轮空。长名单可能跨页；重名者会额外显示 ID。
- [CSV](docs/assignments.csv)：每人每轮一行，文件使用带 BOM 的 UTF-8。疑似电子表格公式的 ID 和姓名会加前导单引号。原始值请用 JSON。
- JSON：保留分组、轮空、逐人覆盖率和整体指标。`verify` 不依赖原求解器的分数，将重新计算所有指标、校验名单和硬约束。它不能证明文件来源或全局最优。
- `-o` 只会新建文件，拒绝覆盖。格式默认按扩展名识别，也可用 `--format json|csv|html|markdown` 指定；`.md` 和 `.markdown` 都可用。省略 `-o` 默认输出 JSON 到标准输出。用 `-` 替代一个输入文件可从标准输入读取。
- Markdown 会生成便于粘贴到聊天或 Issue 的逐轮桌号表，并附上随机种子和组合质量计数。重名者会附带 ID；标题和姓名会转义，避免破坏表格。报告仍包含个人信息，分享前请检查。
- JSON 是无损交换格式；[CSV](docs/assignments.csv) 按每人每轮输出一行，磁盘文件使用带 BOM 的 UTF-8。疑似电子表格公式的 ID 和姓名会加前导单引号。HTML 是转义后的单文件文档，不含脚本；它与其他格式一样会包含个人信息，但不会写入原始禁止名单或历史权重。

## 修改名单

```json
{
  "participants": [{"id":"p01","name":"林夏"}, "Mina", "阿岚", "禾子", "小周"],
  "group_size": 2,
  "rounds": 3,
  "byes": 1,
  "seed": 42,
  "avoid": [["p01","阿岚"]],
  "history": [["小周","Mina",3]]
}
```

- `participants`：1–120 人。字符串会同时作为 ID 和显示名；遇到重名请显式给出不同 ID。文本长度 1–100，不能有首尾空白或控制字符。
- `group_size` 是每桌人数上限，`groups` 是桌数，必须二选一。10 人上限 4 人时排成 4、3、3，桌间人数最多差一。允许单人桌；要让奇数人数两两配对时，请设置 `byes: 1`。
- `rounds`：1–100 轮，默认 1。`byes`：每轮轮空人数，默认 0，至少保留一人入座。
- `avoid`：绝对不同桌的 ID 对。两人同时轮空不算同桌。`history`：两人 ID 和既往次数（或等效权重，0–1,000,000）。单个列表内同一对不可反向重复录入。
- 固定名单顺序、事件配置、种子、Python 和 FairCoil 版本以复现。`seed` 默认 0，可用有符号 32 位整数覆盖；若用 `--seed`，核验时也需指定同一值。`attempts` 默认 8，范围 1–100，增加候选次数会延长耗时。
- 首次回溯节点预算 `node_limit` 默认 25,000，范围 1–500,000。这不是秒数限制。

## 结果能保证什么？

每桌两人、没有禁止组合、历史权重全零且轮空不超过一人时，用[轮转法](examples/round-robin.json)保证完整周期内人人恰好相遇一次。其他情形采用启发式方法，候选之间依次比轮空集中度、同桌重复成本和小桌集中度，**不承诺全局最优**。硬约束可能迫使某些人频繁轮空，建议查看 `quality.by_person`。

退出码 0 表示成功；2 表示输入、核验或文件错误；3 表示有依据证明无解，例如[三人互斥但只有两桌](examples/impossible.json)；4 表示预算耗尽、**尚不清楚是否有解**，可提高 `node_limit` 或换个种子再试。

开发测试：`python -m unittest discover -s tests -v`。使用 [MIT 许可证](LICENSE)。
