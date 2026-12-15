# job-hunt v6.1.3 完整包

升级日期：2026-12-15 · 生产真源版本：**v6.1.3**

## 版本线

| 版本 | 内容 |
|---|---|
| v5.0.0 | 限流模型纠偏 + 公共库去重 + probe 状态诊断 + apply 成功判定诚实化 |
| v5.0.1–v5.1.3 | References 分组 + `ensure_amap_timeout.py` + 稳态 2.0s + 实测证据附录 + 首投指引 |
| v6.0.0 | 定位重构为端到端 AI 求职工作流（多渠道挖掘 → MX 预检 → `gws` 防风控直投 → 收件箱回执/退信分流）；高德地理围栏与猎聘 MCP 降级为可选子模块；新增 `verify_targets_mx.py`、`gws_dispatch.py`、`triage_inbox.py` 与单元测试套件 |
| **v6.1.0** | **升级为「海纳百川」可插拔 I/O 架构 + 渐进式披露重构**：明确猎聘不再是锚点，输入开放覆盖中/海外公开渠道 + X/即刻读图 + 官网直查；补齐轻量化单源 AI 简历 PDF + NDA 正负向校验步骤；输出解绑 `gws` 强制依赖，顶部新增三档执行路由（Tier 1 零 CLI 个人 Agent + Gmail 连接器 / Tier 2 终端 CLI 脚本含异步退信探针 / Tier 3 人工兜底与可选模块），把大段平台表、CLI 参数与高德/猎聘细节拆入 `skill/references/`，让较弱或轻量级 Agent 也能顺畅执行 |
| **v6.1.1** | **连接器事实纠偏 + 附件路径补齐**：实测核对 ChatGPT / Claude / Grok Bot / WorkBuddy / 豆包工作 / QQ Agent Mail 的邮箱与附件能力（ChatGPT 与 Claude 原生 Gmail 连接器不能直接加发新 PDF；Grok Bot、WorkBuddy QQ 邮箱、QQ Agent Mail 可带附件；豆包工作有 QQ 邮箱连接器但无 Gmail）；新增 `references/connectors-mailboxes.md` 能力矩阵与 Gmail vs Fastmail JMAP vs QQ 邮箱对比；简历步骤强制同时托管公开 HTTPS 链接，避免“画完 PDF 却没附上” |
| **v6.1.2** | **按需路由收紧**：YAML description 写清触发/不触发边界；顶部新增最小条件检查与分支入口（已有目标 + 简历 + 邮箱直接只开 Step 4；只缺核查开 Step 2；只做分流开 Step 5），明确目标是拿到真实对话而非机械跑完 Steps 1→5，避免对已满足条件的用户重复走全流程 |
| **v6.1.3** | **去冗余精简**：删除口号式标题与重复的连接器叙述；`SKILL.md` 压缩为约 115 行纯操作路线（按需读取分支、三档执行、Step 1–5、按需引用表）；连接器能力矩阵、附件路径与 Gmail/Fastmail JMAP 对比统一指向 `references/connectors-mailboxes.md`；版本号同步至 6.1.3 |

## 包结构

```
job-hunt/
├── README-PACK.md                 ← 本文件
├── skill/                         ← 生产真源 v6.1.3（可直接部署）
│   ├── SKILL.md                   精简主入口（按需读取分支 + 三档执行表 + Step 1–5 + 按需引用表）
│   ├── README.md                  三档门槛说明、安装、依赖、安全红线与冒烟指引
│   ├── .gitignore                 部署后 git init 用
│   ├── references/                渐进式披露按需参考（单层直链）
│   │   ├── sourcing-channels.md    中/海外多源渠道、中文平台 curl 友好度实测表、X/即刻读图与镜像站避坑
│   │   ├── connectors-mailboxes.md Tier 1 连接器能力矩阵（附件限制/托管简历链接/Gmail vs Fastmail JMAP vs QQ 邮箱）
│   │   ├── cli-gws-dispatch.md     Tier 2 CLI 完整手册（MX 预检 / gws_dispatch 7 道防线含异步探针 / 分流 / 脚本清单）
│   │   └── optional-geo-liepin.md  可选高德区县地理围栏 + 猎聘 MCP 配置、限流契约与官方链接
│   ├── scripts/                   9 个脚本（全部纯 Python stdlib）
│   │   ├── verify_targets_mx.py   [Tier 2 · 预检] 提取 md/csv/json 邮箱并并行查 Google DoH MX
│   │   ├── gws_dispatch.py        [Tier 2 · 发信] dry-run 默认/NDA 门禁/MX 过滤/in:sent 去重/异步退信探针/5.7.1 熔断/回执落盘
│   │   ├── triage_inbox.py        [Tier 2 · 分流] gws 收件箱拉取与分流（真人回复/自动确认/分类硬退信）
│   │   ├── geo_job_hunt.py        [可选] 高德半径圈公司 ↔ 猎聘在招
│   │   ├── liepin_common.py       [可选] 猎聘公共库（稳态 2.0s / 回落 0.97 / 限流识别）
│   │   ├── apply_batch.py         [可选] 猎聘批量投递（OK_UNVERIFIED）
│   │   ├── apply_tracker.py       [可选] 本地投递清单追踪
│   │   ├── probe_limit.py         [可选] 猎聘限流静默看门狗
│   │   └── ensure_amap_timeout.py [可选] 幂等补齐 Hermes config.yaml 的 amap.timeout:120
│   └── tests/
│       └── test_v6_scripts.py     v6 脚本单元测试与 CLI 冒烟测试（纯 stdlib/mock，含异步退信熔断）
└── audit/                         ← v5 历史审计与变更记录存档
```

## 部署（新机器）

- **Tier 1（零 CLI 个人 Agent：ChatGPT / Claude / Grok Bot / WorkBuddy / 豆包工作 / QQ Agent Mail）**：直接加载 `skill/SKILL.md` 即可，无需 `gws` CLI、无需 Python；按 `references/connectors-mailboxes.md` 先确认邮箱与附件路径（ChatGPT / Claude 原生 Gmail 连接器不能加发新 PDF，需公开简历链接或草稿手动附件）。
- **Tier 2（终端 CLI 自动化）**：
  1. `cp -a skill/ ~/.agents/skills/job-hunt/`
  2. 确认 Python ≥ 3.10 与 `gws` CLI 已可用（直投主线不依赖 Node / 高德 / 猎聘）
  3. 跑测试与冒烟：`python3 -m unittest discover -s ~/.agents/skills/job-hunt/tests -v`
- **Tier 3（可选「区县地理围栏 & 猎聘通道」）**：按 `skill/README.md` §3–§6 与 `skill/references/optional-geo-liepin.md` 配置密钥、MCP 与 cron 副本。
