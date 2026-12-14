# Project Utopia · 理想国

一款正在探索中的 AI 主持在线桌面角色扮演游戏。玩家用自然语言描述行动，主持人理解意图、扮演角色、讲述结果。游戏核心负责检查权限、执行规则和记录世界变化。

**V0.3 · M0 工程验证**　目前可以离线运行一个很小的原创场景。多人房间、存档和 AI 主持仍在规划中。规则版本、最终技术栈和第三方引擎尚未选定。

[第一次开发记录](docs/notes/001-echo-hall.md) · [实验协议与测试](experiments/v0.3/README.md) · [开发路线](docs/roadmap.md)

## 回声馆的潮汐音筒

林芦想借走馆员迟墨保管的潮汐音筒。馆员答应借给能听出潮汐暗号的人，每次来访只有一次机会。听辨检定掷一颗二十面骰，加 2 后达到 12 即可借走。

假设点数是 10，林芦刚好通过。此时网络断开，原请求被发了第二遍。**第二次应该再掷一次，还是拿回第一次的结果？**

用 Python 3.12 运行，无需安装第三方包或配置模型。

```bash
git clone https://github.com/q-l233/Project-Utopia.git
cd Project-Utopia/experiments/v0.3
python3 -B demo.py --face 10
python3 -B demo.py --face 9
python3 -B -m unittest discover -s tests -v
```

Windows 可把 `python3` 换成 `py -3.12`。本次验证环境为 Linux、CPython 3.12.3。省略 `--face` 使用随机骰面。每次启动都从一次新的来访开始。

| 在输出中找到 | 应该看到什么 |
|---|---|
| `illegal` | 试图替馆员行动，返回 `forbidden`，状态仍为版本 0 |
| `committed` | 10 点借到，9 点未借到。两种结果都只消耗一次机会 |
| `retry` | 同一请求返回原事件，`replayed` 为 `true` |
| `after` | 世界版本为 1，只有一条事件 |

## 下一步

先讨论游戏核心的边界、规则兼容与行动协议，再决定正式 M1 的范围。当前代码用于检验这些取舍。欢迎在 [Issues](https://github.com/q-l233/Project-Utopia/issues) 提交能复现的问题，附上实验版本、输入和预期结果即可，请使用虚构数据。

本仓库仅收录公开开发记录、原创实验和相应测试。暂未选择开源许可证。
