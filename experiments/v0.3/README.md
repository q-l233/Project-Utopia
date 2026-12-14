# 回声馆 · 一次来访

V0.3 / M0 实验。依赖 Python 3.12 标准库。进入本目录执行。

```bash
python3 -B demo.py --face 10
python3 -B -m unittest discover -s tests -v
python3 -B demo.py --stream --face 9
```

第三条命令逐行处理 JSON。每行按回车即可看到回复，终端结束输入后退出。按顺序粘贴下面五行，观察为何第 3 行不再掷骰。

```jsonl
{"query":"view"}
{"world_id":"archive","request_id":"r1","expected_version":0,"actor_id":"lin","action":"borrow","item_id":"cylinder-7"}
{"world_id":"archive","request_id":"r1","expected_version":0,"actor_id":"lin","action":"borrow","item_id":"cylinder-7"}
{"world_id":"archive","request_id":"r2","expected_version":1,"actor_id":"lin","action":"borrow","item_id":"cylinder-7"}
{"query":"view"}
```

预期依次为版本 0、`loan_declined`、原事件重放、`visit_closed`、版本 1。馆员仍持有音筒。用 `--face 10` 开一个新进程，比较两次的 `owner` 与 `events`。

## 命令和回执

- 身份由演示程序固定为 `reader`，只能控制 `lin`。发给 `mo` 的命令会被拒绝。此处没有账号系统。
- 命令严格要求示例中的六个字段。版本必须是非负安全整数，编号采用小写 ASCII 字母开头，后续允许小写字母、数字、下划线或短横线，最长 48 字符。JSON 单行正文最多 4096 字符，重复键无效。
- 请求不含身份、骰面、难度或结果。固定骰面只能由本地实验启动参数提供。查询返回副本，不消耗机会。
- 有效检定无论成败都提交一条事件。同一请求号和同样内容可取回原回执。同号异内容得到 `request_conflict`，新号旧版本得到 `version_conflict`。被拒绝的命令不会登记收据。
- `rejected` 是命令被拒绝，`error` 表示此处的骰源异常，`committed` 表示有可追溯的结果。`committed` 本身不表示借取成功。

从 [demo.py](demo.py) 的 `handle` 进入 [core.py](core.py) 的 `Room.submit`，再读 [domain.py](domain.py) 的 `settle` 与 `check`。测试按 [CLI](tests/test_cli.py)、[房间](tests/test_room.py)、[领域](tests/test_domain.py) 分组。

每个 Room 只处理一次来访。锁只在同一实例内有效，进程结束后状态清空。请勿用于真实玩家会话。
