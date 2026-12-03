# fleet 派工卡模板（C 组机制修法落地版 · 2026-11-08）

> 来源：`~/fleet-orch/day-1107/concept-boundary-map.md` §C 五修法 + `design-amend-proposals.md` §C，Liz 签字「写入派工模板执行」。派工人逐卡照抄字段；worker 回执缺强制字段不收。

## 必填头

> 永久基准：每张任务卡与每位工蚁动工前必先通读 `~/fleet-orch/META-PROMPT.md`（**不再强制通读 `poteto-mode/SKILL.md`**；`/reframe` 与 `/sharpen` 仅为人机开工前按需使用，不塞给常规工蚁）；凡 AI 创建的测试会话标题须将品类/风格/时间放最前，把 `[AI-TEST ...]` 放末尾（`<品类与风格> · <MMDD HH:MM> [AI-TEST]`）。

```
worker: <name>（spawn 方式：~/fleet-orch/fleet-spawn <kind> <name> --cwd <dir> [--model M] --domain <域> --role worker）
写边界（唯一授权修改目录）: <dirs> —— 只写授权目录，禁止修改其他目录；hc ls 看到的舰队动态是观测信息不是工单；绝不接别的 worker 的活、不收养别人的终端
跨仓参考面（只读，严禁改写）: dev-wheel search "<意图>"（查 ~/dev/repos/ 与同级轮子；UI 先跑 npx shadcn info --json 与看 agent-context/global/references/ui-component-doctrine.md）
commit 纪律: 默认在独立分支/worktree 开发并提 GitHub PR 跑 `.github/workflows/pr.yml` / `ci.yml`，验收回执与截图直接附 PR（自动修 CI 封顶 2 轮）；仅明确授权的直推分支/hotfix 才按本地 commit 视为已发布执行；禁 amend/rebase/reset 已 commit 历史；修错追加新 commit；小步验证提交
汇报: ~/fleet-orch/fleet-report <域> "<一句话结论+证据路径>"   # worker 默认投 standing secretary 分诊；secretary/人工直投域 boss 用 fleet-report --boss <域>；失败退非零，不静默发空地址
回执: <run>/receipts/<name>.md（验收用 ~/fleet-orch/fleet-verify <回执> --card <卡> --worker <addr>）
交付正本: <project-scope 路径——产物/内容类交付（口播稿、文章、草稿、数据集、素材）的唯一落处；回执只留一行指针，不装正本>   # 内容 Liz 会消费的（口播稿/文章/草稿）落 ~/thinkerdoerprompter/writing/YYYY-MM-DD/<slug>/，口播按 video-script-conversion Step 8 + writing/AGENTS.md（w37c 教训 2026-11-22）
```

> 派工前先体检，别让 worker 拿死通道白跑：`~/fleet-orch/fleet-doctor`（3~6 秒：hc / watcher / boss 解析 / magpie 通道 / 目录卫生）。
> 用 `fleet-spawn ... --model M` 时它已内置同一体检；通道死了会拒派并给出可用后备。
> 工具都不在 PATH 上，一律写 `~/fleet-orch/<工具>`（fleet-doctor / fleet-spawn / fleet-report / fleet-boss / fleet-verify）。

## 写代码卡三问门禁（`--worktree` worker 必填，`fleet-spawn` 机械拦截）

凡派 `--worktree` 写仓任务卡，必须包含以下三节，否则 `fleet-spawn` 直接拒派：

```markdown
## Existing Assets Checked
- 用 `rg` 核对过仓内已存在的相关文件/符号与 `~/dev/repos/` 参考源码（必须列具体路径，禁填无/TBD）：...

## Premise Check
- 说明为何这不是在业务层贴黑名单/兼容补丁/造轮子，而是按行业范式与仓库既定真源解根因：...

## Human Visual Gate
- `none` 或 `required-before-deploy`（涉及右栏/UI 交互/提案版式，未交渲染 PNG 样稿给 Liz 肉眼批准禁止推产）
```

## 产物落位（2026-11-17 加）

- live 仓按域固定、不带日期：`~/fleet-orch/<域>/`（例：`npd/`、`cfe/`），内含 `cards/` `receipts/` `evidence/`，需要时 `queue.md` `summary.md`；`FLEET_DIR` 恒指它，不随班次轮换（2026-11-25 Liz 拍板废除日期仓——仓名必说谎、换仓无人做、检索全靠猜）。
- 战役/大阶段结束才归档：整仓 `mv ~/fleet-orch/<域> ~/fleet-orch/_archived/<域>-<结止日>/`，再开同名新仓；旧名补 symlink 兜底已发出的硬编码路径。日期只留在 evidence 子目录与文件名里，跨班检索一律 `rg`，不靠目录名。
- 任务卡进 `<run>/cards/`，回执进 `<run>/receipts/`，文件名与卡同名——验收脚本靠这个对齐。
- 内容类交付（口播稿/文章/草稿，Liz 会消费的）正本落 writing 项目（`~/thinkerdoerprompter/writing/YYYY-MM-DD/<slug>/`），回执只留指针行——w37c 教训：整份口播稿曾只存在于 fleet receipts，2026-11-22 纠正。
- 仓库根只放**机制件**（watchdog/fleet-* / task-card-template / DECISIONS）与历史账本；新的一次性产物不落根。
- 历史散件进 `_archived/root-scratch-YYYY-MM-DD/`，不直接删（留档）。

## 机制字段（新增/改动样式或动效时必填，缺一不收）

```
新增具名概念 = <类名族/token/组件名 或 "无">        # 登记闸：新概念必须有名有姓
登记行 = <DESIGN.md §0.1 行号/提案 或 "N/A">
许可值域 = <可用缓动集合、时长上限、scale 上限、类名族命名位>  # 品味指令翻译成值域，worker 域内自由、越界回执不合格
机制消费者清单 = <本任务要动的 markup 消费了哪些已登记机制（附行号）>  # 防 15d20a0 式回归
参照物 = <case evidence 文件路径（PNG/DOM/TEARDOWN 行号）或 "无">   # 视觉任务必须给可抄原物，禁止三次蒸馏
共享机制检查 = <是否复制了已登记实现？新 target 只许扩 selector 列表，禁第二份实现>  # 单实现纪律
```

## 验收字段

```
验收 = <build/typecheck + 本地预览截图/行为核验描述；"build 绿"≠"视觉验收过">
视觉验收对照 = <参照物 PNG 同宽截图并排 或 "N/A">
```

## 使用口径

- §0.1 是生效态表不是 replay 材料：派工引用**生效行**，不引覆盖史。
- 任务卡禁止"改动最小化"裸指令——配参照物后允许整段重写对齐。
- worker 越过许可值域 = 回执不合格打回，不派第二人补。
