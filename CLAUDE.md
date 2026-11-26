# Twin Dating 原型：给 Claude Code 的说明

这是一个约会 App 的可运行原型，所有 AI 都在本地运行（Ollama 上的 Llama 3.2 3B）。每个用户有一个数字分身，分身先替用户和别人的分身进行"第一次聊天"，平台据此给出匹配度，每天只推荐 1–2 个人，并附上一个低压力的见面建议。
产品目标是让两个人舒服地开始，不追求速度。产品说明和页面列表见 `README.md`。

## 运行

```bash
./start.sh          # 需要时启动 Ollama，再启动网站 http://127.0.0.1:8765
```

- 打开网站后点 **Try the demo as Alex**。Demo 工具在 Me 页：Re-run today's chats、Simulate next day、Reset demo data。
- 只依赖 macOS 自带的 Python 3（标准库）。Ollama 命令行放在 `tools/ollama/`。模型 `llama3.2:3b` 和微调过的 `llama3.2-twin` 存在 Ollama 自己的目录（~/.ollama）里，不在这个文件夹。
- 改了 Python 要重启 `start.sh`；改了 `app/static/` 只要刷新页面。
- 模型没开时网站照样能用，所有 AI 环节都有脚本回退。

## 代码结构

| 文件 | 内容 |
|---|---|
| `app/server.py` | 标准库 HTTP 服务，`/api/*` 路由 |
| `app/engine.py` | 全部业务逻辑：onboarding、分身聊天（`CHAT_PLAN`、`twin_prompt`、`check_twin`、`_twin_line`）、打分（`subscores`、`total`）、值得聊的（`talking_points`）、见面计划、双向确认（`decision_state`）、My AI |
| `app/llm.py` | Ollama 客户端；`task="twin"` 时用 `TWIN_MODEL` |
| `app/world.py` | 虚构城市（街区、场所）、20 个 demo 用户、主角 Alex；`SKIPPED` 是 demo 用户跳过的问题 |
| `app/store.py` | JSON 文件存储（`app/data/db.json`） |
| `app/static/` | 纯 JS 单页应用（hash 路由，无框架）、iOS 风格 CSS |
| `eval/run_eval.py` | 评测：parse、prefs、twins 三组 |
| `train/` | 微调流程：人设、起草、humanizer 改写、生成数据集、MLX LoRA、导入 Ollama |

## 改代码前必须知道的约定

1. **`twin_prompt()` 线上和训练共用。** 改它就等于改了微调模型看到的输入格式，改完要重新评测，必要时重新训练。
2. **`check_twin()` 是分身消息的校验器。**
   - `HARD` 里的问题：先带反馈重写一次，还不行就换成模板句（`_twin_fallback`）。
   - 软问题（`short`、`long`、`repeat`、`name`）：只重写一次，不会触发模板句。
   - 新增规则后要用 `train/data/humanized_batch*.json` 里的 810 条人工改写消息检查误报，目标是 0。可以照 `train/build_dataset.py` 的方式逐条调用 `check_twin`。
   - 隐私相关的硬性规则：`private`（联系方式、身份、公司名、本人没分享的职业）、`promise`（替本人答应）、`looks`（外貌）、`sensitive`（健康、钱、前任）、`others`（其他约会对象）。
   - 每条规则都在 `tests/test_checker.py` 里有正例和反例；新规则也要加进去。
3. **不知道就是不知道。** 用户没回答的问题（`onboarding.answered`，判断用 `Engine._known`）不能当成事实：
   - 分身不说出来（`twin_facts`）；
   - 打分时按中性分 `NEUTRAL` 算，不拿默认值算（`subscores`）；
   - 这一项会变成"值得聊的"问题（`talking_points`）。
4. **隐私与诚实。**
   - 见面后的反馈（`checkin`、`learned`）是私密的，永远不进 `twin_facts`，也就不会被分身说给别人。
   - 分享开关（`agent.share`）：pace、lifestyle、interests、looking_for、neighborhood、job、story。缺省按分享处理（`sh.get(k, True)`）。关掉 story 时，对方看到"有个故事想当面讲"。
   - 卡片和分身都不能把没回答的项当成事实（`person_card` 也要检查 `_known`）。
   - 用户可以导出（`export_user`）和删除（`delete_user`）自己的数据。导出里永远不能有别人的决定、反馈或针对自己的举报；删除时只保留安全举报。
   - 分身从不替本人答应见面（`CHAT_PLAN` 第 9、10 条由 `_ending` 决定）；资料一般又有真实差异时，以"先聊聊再说"结尾（`not_yet`）。
   - 没分享过的话题说"想当面聊"（`IN_PERSON`），之后出现在本人的 Today 上（`twin_questions`），可以回答或留到见面（`in_person`）。
5. **不拒绝、不难堪。** 这是产品的核心原则：
   - 永远不显示对方说了不。说 yes 之后是 `sent`，当天结束后变成 `closed`；对方说不和对方没回应看起来完全一样。
   - Twins 页先只展示聊得好的人（`GOOD_FIT`）。
   - 没聊成的原因用中性措辞（`SOFT_REASONS`）。
   - 匹配信号里不用红色。
   - 屏蔽（`block`）对双方都显示为 `closed`，和其他结束方式一样。
6. **界面规则：**
   - 界面文字用英文。
   - 每页最多 3 个大功能，顶部状态栏说明这一页在做什么，主页永远可达。
   - 苹果系统字体；粉色只用于主操作，绿 / 橙用于匹配信号。
7. **数据库升级**：提高 `DB_VERSION`（现在是 5），然后在 `Engine._upgrade()` 里加一步迁移。测试时可以用 `DB_PATH=副本 PORT=8799 python3 app/server.py`，不动真实数据。
8. **安全**：`.env`（Kimi API key，由 `set_kimi_key.sh` 写入）永远不读、不打印。

## Agent 工具

- **验证**：改了 `app/` 之后，用 `.claude/skills/verify-twin-dating/` 证明改动有效。它会在 8799 端口、用全新的数据库、模型离线的情况下启动应用，通过 API 和 Chrome 操作，证据存在 `.verify/<run>/artifacts/`。功能地图在 `features/`，应用改了要同步更新。
- **pstack**（项目插件，版本固定在 `.claude/settings.json` 的 `ref`）：用 `/pstack:poteto-mode <目标>` 处理任务；被纠正后用 `/pstack:correct` 把这类错误改成检查。模型预算在 `~/.claude/rules/pstack-models.md`。

## 评测

```bash
python3 eval/run_eval.py --tag base                              # 原版模型
python3 eval/run_eval.py --tag tuned --twin-model llama3.2-twin  # 微调模型
python3 eval/run_eval.py --compare eval/reports/base.json eval/reports/tuned.json
python3 eval/meet_metrics.py                                    # 北极星：见面后双方都还想了解的比例
python3 -m unittest discover tests                             # 校验器语料 0 误报 + 隐私底线和不拒绝原则（离线，约 1 秒）
```

- 每次大约 3 分钟，建议后台运行。报告在 `eval/reports/`，旧报告在它下面的子目录里。
- 有 Kimi key 时可以加 `--judge`，或者对已有报告用 `--rejudge <report>` 让 Kimi 打分。
- 注意：校验器同时也用来筛选训练数据，所以"通过校验"这一类指标有一部分是循环的。

## 微调（`train/`，需要 `.venv` 里的 MLX）

步骤：`curated.py`（20 个训练人设，和 demo 人设不重叠）→ `draft_local.py`（`--v2` 只起草含新人设的组合）→ 按 `HUMANIZER.md` 改写，用 `save_humanized.py` 存成 `data/humanized_batch*.json` → `build_dataset.py` → `finetune.sh` → `export.sh`。改了产品规则时，旧数据要像 `revise_v1.py` 那样按新规则修订（原文留在 `data/v1/`）。

`train/out/` 存放模型权重，大约 6.4 GB：
- `adapters/` 是当前这一轮的 LoRA checkpoint，`v1/` 保存上一轮的 adapter、融合权重和训练日志；
- `fused/` 是融合后的完整权重，可以用 `export.sh` 重新生成。

## 已知问题

- 资料不完整时，微调版的"话题按计划推进"降到 88.9%：没回答的话题它会含糊带过，`TOPIC_RX` 认不出来。
- 分身聊天仍然是固定的 10 步剧本（`CHAT_PLAN`）。结尾已经诚实了（不替本人答应，合不来就"先聊聊再说"），但话题顺序是固定的。
- v2 微调只训练到第 150 步（续训时因为没预热，验证损失反而上升，已停掉）；还没导出成模型，也还没评测。
- 还没有身份验证和登录：API 只认 `uid`，知道别人 uid 就能读到对方数据，接入真实用户前必须先做。匹配权重是手定的；见面时间没有参考双方的真实日程。
