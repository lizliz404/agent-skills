---
name: job-hunt
description: "End-to-end AI job-hunt workflow: multi-channel sourcing, DNS MX preflight, human-style gws outreach with anti-5.7.1 pacing, reply/bounce triage; plus optional Amap radius geo-fencing & Liepin MCP."
version: 6.0.0
author: Liz + Hermes
license: MIT
metadata:
  hermes:
    tags: [jobs, internships, job-hunt, outreach, gws, dns-mx, triage, amap, liepin, mcp]
    related_skills: [native-mcp]
disable-model-invocation: true
---

# AI 端到端求职工作流 v6.0 (job-hunt)

> **v6.0.0 定位重构**（原 `geo-job-hunt` 升级更名为 `job-hunt`）：求职者早已明确自己要在哪个城市找工作，地理半径只在「精细卡区县 / 避开特定商圈」时才有用。v6.0 将主线升级为**多渠道目标挖掘 → 投前清洗与 DNS MX 预检 → 人类高打开率直投（`gws` CLI）→ 收件箱回执与退信分流闭环**；原有的高德地理围栏与猎聘 MCP 完整保留，收纳入下方「可选模块」。

## 核心端到端工作流

```
[1. 多渠道目标挖掘]
   高友好聚合站抓在招活跃公司 ──► 反查官网/官方帖真实招聘邮箱（禁猜）
   X/社媒创始人种子图谱 ─────────► 宽意图扫描 + api.fxtwitter.com 读原图
          │
          ▼
[2. 投前清洗与 MX 预检]  scripts/verify_targets_mx.py
   黑名单 / 薪资底线 / 活跃度过滤 ──► Google DoH 并行查 MX ──► 剔除 NXDOMAIN 假域名
          │
          ▼
[3. 人类直投与防风控发信]  scripts/gws_dispatch.py
   NDA 敏感词门禁 + 批内/in:sent 去重 + 默认 --batch-size 8 + 15-30s 抖动 + 5.7.1 熔断
   ──► Gmail Message ID 落盘 Markdown 回执日志
          │
          ▼
[4. 回执与退信分流]  scripts/triage_inbox.py
   真人回复（优先跟进） / 自动确认 / 硬退信（NXDOMAIN · Address not found · 5.7.1）
```

> **简历单事实源与 NDA 校验范式**：推荐用单份结构化配置（如 TOML + `build.py`）生成可打印 PDF 与网页链接，并在构建脚本内做两项硬断言：① 正向命中本人姓名/公开主页；② 负向拦截涉密客户名、内部项目代号与敏感数字。发信前再把同批禁用词传给 `gws_dispatch.py --forbidden`。

---

## 模块一：多渠道供给端与聚合挖掘范式

### 1. 中文招聘平台 Agent 抓取友好度实测表

| 平台 | `curl` 友好度 | 实测表现与解析要点 | 推荐采集方式 |
|---|---|---|---|
| **实习僧** | 极友好 (`200`) | SSR 返回完整 JD、精确 `YYYY-MM-DD HH:MM:SS` 刷新时间及「当前职位已下线」标识 | `curl` 直读 + 状态/时效过滤 |
| **Bonjour** | 极友好 (`200`) | 200 返回完整标题与正文，社区招聘帖常直出直投邮箱；团队主页动态块需补索引 | `curl` 抓帖 + Exa 补团队页 |
| **V2EX** | 极友好 (`200`) | 静态 HTML 极干净；部分邮箱用 Cloudflare `data-cfemail` 或 Base64 混淆，本地可直接解码 | `curl` 直读 + 本地解码 |
| **牛客** | 友好 (`200`) | 详情页 200 可读完整职责及「已结束」状态 | `curl` 直读 |
| **xboss** | 友好 (`200`) | 可直接 200 读取岗位详情与联系方式 | `curl` 直读 |
| **猎聘** | 半友好 (`200`) | 详情页 `curl` 200 可提薪资、更新日及「该职位已暂停招聘」；列表/公司页偶有反爬且缺直投邮箱 | `curl` 验活 / 可选 MCP |
| **观猹 / Wellfound** | 半友好 | 观猹为 Nuxt 重前端（`curl` 有效文本仅约 184 字符）；Wellfound Next.js SSR 可读但国内样本少 | 配合 Exa / 搜索索引 |
| **脉脉** | 不友好 (`418`) | 直接返回 HTTP 418 WAF 拦截页（「您的请求疑似攻击行为」） | 仅走搜索索引或人工 |
| **拉勾** | 不友好 (WAF) | 返回加密 `_waf_` JS 载荷，无法直接 `curl` 解析 | 仅走搜索索引或人工 |
| **电鸭** | 不友好 (验证码) | 直接 `curl` 触发「验证码加载中... 点击验证」 | 仅走搜索索引或人工 |
| **Boss 直聘** | 不友好 (登录墙) | 强登录态与风控校验，无公开直读能力 | 人工端内沟通 |

### 2. 两步高杠杆挖掘法（禁猜邮箱）

1. **先抓活跃供给**：从 `实习僧` / `Bonjour` / `V2EX` / `牛客` / `xboss` / 高校就业网抓取**近期仍在招**的公司与岗位（剔除已招满、暂停、超期或低于薪资底线）。
2. **再反查官网真实邮箱**：通过公司官网 Careers 页、官方公众号推文、企业年报公示或创始人原帖提取公开直投邮箱。
   - **严禁猜测邮箱**（禁止在未见出处时自行拼接 `hr@`、`jobs@`、`campus@`）。
   - **第三方镜像站假域名风险（实测红旗）**：`upcv.tech` 等聚合镜像站会写错甚至编造公司域名（实测连续出现 `NXDOMAIN` 假域名如 `*-tech.com` / `*.ai`）。凡出处为第三方镜像站的邮箱，**必须**二次核验官网真域名并通过 `verify_targets_mx.py` 的 MX 检查。
   - **无直投邮箱的处理**：官网与全网未公开可用邮箱的活跃岗位，移入「仅平台投递」队列，不要强凑假邮箱。

### 3. X / 社媒盲区根治法

早期 AI 团队常在 X / 即刻发招聘贴，但**城市或实习/岗位信息写在办公室墙牌照片、截图或长图里，推文正文只字不提**，纯文本关键词搜索会 100% 漏掉。

1. **建创始人 / Builder 账号种子图谱**：先收集目标城市的活跃 AI 创业者、Builder、开源作者及社区账号。
2. **时间线宽意图扫描**：拉取种子账号及转评互动时间线，扫描宽招聘意图（如「招人」「找队友」「looking for」「join us」「DM/发简历」），不要只死搜 `"城市 + 实习"`。
3. **`api.fxtwitter.com` 拉原图 + 多模态读图**：用 `https://api.fxtwitter.com/<handle>/status/<id>` 获取推文完整 JSON 与无损图片 URL，把海报/办公环境图交给多模态模型读取地点、邮箱与岗位要求。

---

## 模块二：投前清洗与 DNS MX 预检

投前先过业务红线（拉黑名单、薪资底线、岗位是否下线），再用 `scripts/verify_targets_mx.py` 过一遍 DNS MX，避免发信撞上 `NXDOMAIN` 拖垮发件箱信誉。

- **数据源**：Google DoH (`https://dns.google/resolve?name=<domain>&type=MX`)，纯 stdlib 并行查询，按域名去重。
- **状态分类**：
  - `OK_MX`：存在有效 MX 记录（非 RFC 7505 Null MX `0 .`）。
  - `NXDOMAIN`：域名不存在（DNS Status=3），**必须剔除或回官网重查**。
  - `NO_MX`：域名存在但无 MX 记录（或配置了 `0 .` 拒收邮件）。
  - `ERROR`：DNS SERVFAIL 或网络超时。

```bash
# 检查 Markdown 目标表（跳过 ~~已淘汰~~ 行），输出 Markdown 报告并用退出码门禁
python3 scripts/verify_targets_mx.py targets.md --skip-strikethrough

# 支持 CSV / JSON / stdin，输出结构化 JSON
python3 scripts/verify_targets_mx.py targets.json --json

# 仅拦截 NXDOMAIN / ERROR，放行 NO_MX
python3 scripts/verify_targets_mx.py targets.csv --allow-no-mx
```

退出码：`0` = 门禁通过；`1` = 输入/解析错误或未提取到邮箱；`2` = 存在 `NXDOMAIN` / `ERROR`（或未放行的 `NO_MX`）。

---

## 模块三：人类视角直投与防风控 `gws` 发信

### 1. 正常人类直投文案规范

1. **标题给硬信号**：
   - 若对方 JD 明确写了邮件标题格式（例如 `【岗位 + 城市 + 姓名】`、`应聘岗位-姓名-到岗时间`），**100% 严格照写**以通过 HR/ATS 自动筛选规则。
   - 若无模板要求，使用：`姓名｜应聘方向（1-2 个可验证硬信号 · 城市）`。
2. **正文控在 3–4 句**：
   - 第 1 句：我是谁 + 投什么方向/岗位。
   - 第 2 句：1–2 个贴合该团队的具体作品/交付结果（带可点开链接）。
   - 第 3 句：附上线上 PDF 链接 + 干净文件名的 PDF 附件（如 `姓名-简历.pdf`，不带 `v3_final_2026` 噪音）+ 微信联系方式。
3. **三不原则**：
   - **不复读简历**：邮件正文不是把 PDF 再抄一遍。
   - **不塞无关噪音**：不提休学/个人曲折经历/与岗位无关的校园琐事。
   - **不写共识废话与防御型自辩**：删掉「AI 正在重塑行业」「虽然我是在校生但我学习能力很强」这类 AI 味套话。

**脱敏示例（占位符）**：

```text
主题：张三｜AI 产品与增长实习（独立工具站日活 5k · 杭州）

你好，我是张三，想申请贵团队的 AI 产品 / 增长实习生。
我独立上线过两个基于工作流的 Web 小工具（示例：https://example.com/work），覆盖从需求拆解到海外社媒获客的全链路。
在线简历：https://example.com/resume.pdf（同名 PDF 已附），如合适可随时约聊，微信：your-wechat-id。
```

### 2. 消费级 Gmail 防 `5.7.1` 风控实测教训（2026-12-14）

> **踩坑实录**：使用消费级 Gmail 在短时间内连续发出约 20 封带同一 PDF 附件的直投邮件，途中连续撞上 3 次硬退信（假域名 `NXDOMAIN` + 无此邮箱），立即触发 Gmail 外发突发风控 **`550 5.7.1 Message rejected`**（`support.google.com/mail/?p=69585`），导致同批后续几封 MX 完全正常的邮箱也被拦截退信。

因此 `scripts/gws_dispatch.py` 强制内建 6 道防线：

| 防线 | 默认行为 | 说明 |
|---|---|---|
| **安全模式默认** | `--dry-run` | 不传 `--send` 或 `--draft` 绝不触碰实际发信 |
| **NDA / 敏感词门禁** | `--forbidden` / `--forbidden-file` | 扫描 `subject`、`body`、附件文件名；命中任一敏感词立刻全批阻断（exit `2`） |
| **MX 预检跳过** | 默认开启（`--no-check-mx` 可关） | 发前自动跳过 `NXDOMAIN` 域名（`--strict-mx` 连 `NO_MX` 一并跳过） |
| **批内 + `in:sent` 去重** | 批内必去重；`send/draft` 默认查 `in:sent` | 补发前调用 `gws gmail +triage --query "in:sent to:<email>"` 防重复投递 |
| **分批与随机抖动** | `--batch-size 8` · `--min-delay 15` · `--max-delay 30` | 单批上限 8 封（超出自动标 `DEFERRED_BATCH_LIMIT`），每封之间随机停 15–30s |
| **风控熔断与回执落盘** | 遇 `5.7.1` / `Message blocked` 或连错 2 次即停（exit `3`） | 立即中止后续任务，并把每封的 Gmail Message ID 写入 Markdown 回执日志 |

### 3. `gws_dispatch.py` 用法

任务 JSON 文件示例（`tasks.json`，支持顶层数组或 `{"tasks": [...]}`）：

```json
[
  {
    "company": "示例团队",
    "to": "hiring@example.com",
    "subject": "张三｜AI 产品实习（独立作品集 · 杭州）",
    "body": "你好，我是张三...\n在线简历：https://example.com/resume.pdf\n微信：your-wechat-id",
    "attach": "./resume-clean.pdf"
  }
]
```

```bash
# 1. 默认 dry-run 预演（校验字段/附件/NDA词/批内去重/MX，不调发信）
python3 scripts/gws_dispatch.py --tasks tasks.json \
  --forbidden "ConfidentialClientA,InternalProjectX"

# 2. 先写入 Gmail 草稿箱核验
python3 scripts/gws_dispatch.py --tasks tasks.json \
  --forbidden-file ./nda-terms.txt \
  --draft --log-out ./sent-log-draft.md

# 3. 正式分批发送（默认每批最多 8 封，随机间隔 15-30s，自动查 in:sent 并落盘 Message ID）
python3 scripts/gws_dispatch.py --tasks tasks.json \
  --forbidden-file ./nda-terms.txt \
  --send --batch-size 8 --min-delay 15 --max-delay 30 \
  --log-out ./sent-log.md
```

---

## 模块四：回执与退信分流闭环

发完第一波后，用 `scripts/triage_inbox.py` 定期拉取收件箱非已发邮件（默认 `newer_than:7d -in:sent`），把人工回复、自动回执和硬退信拆开：

- **① 真人回复**：匹配 `--sent-log` 反查公司名，优先人工跟进。
- **② 自动确认**：ATS / 客服自动回执，登记等待后续结果（注意：若同一邮箱先发自动回执、随后人工转发，人工回复会单独落入 ①）。
- **③ 硬退信**（自动按根因细分并提取原收件人）：
  - `NXDOMAIN` → 踢出假域名，回官网重查真实招聘邮箱 + 过 `verify_targets_mx.py`。
  - `Address not found`（`550 5.1.1` / `user unknown`）→ 核对官网其他联系箱或转平台投递。
  - `5.7.1 rate-block` → 域名本身有效，仅受 Gmail 突发风控误伤；冷却后单发/小批补投。
  - `Other bounce` → 人工查看诊断信息。

```bash
# 拉取近 7 天非已发邮件并关联已发日志输出 Markdown 摘要
python3 scripts/triage_inbox.py --days 7 --sent-log ./sent-log.md --out ./inbox-triage.md

# 输出 JSON 或仅扫描近 3 天（含其他通知/订阅）
python3 scripts/triage_inbox.py --days 3 --include-other --json
```

---

## 可选模块：区县精细地理围栏 & 猎聘通道

> 仅在以下两种场景启用本模块：**（1）需要严格卡区县/通勤半径**（例如只投某园区 3km 内或避开特定区域）；**（2）针对「仅平台投递」岗位通过猎聘 MCP 补投**。若只需跨全城或远程直投，无需配置高德与猎聘 MCP。

### A. 前置配置（已配好勿重复）

两个 MCP 已配置到 Hermes 的 **`writing` / `lyric` / `trading`** 三个 profile 的 `config.yaml → mcp_servers`，以及根配置 `~/.hermes/config.yaml`：

| server | transport | 说明 | 建议 |
|---|---|---|---|
| `amap` | npx stdio `@amap/amap-maps-mcp-server` | 地理编码/周边/路径/天气 | **禁止**改回 HTTP URL（`mcp.amap.com` POST-only，GET-SSE 会 405/500） |
| `liepin` | HTTP `https://open-agent.liepin.com/mcp/user` | 搜职位/投递/简历，header `x-user-token` | `tools/list` 公开——connect 绿灯≠鉴权成功，必须实调 `search-jobs` |

密钥（只引用路径，勿回显）：`AMAP_MAPS_API_KEY`、`MCP_LIEPIN_API_KEY`。发现顺序：环境变量 → `~/.hermes/.env` → 当前目录 `.env` → 各 profile `.env`（可用 `--env` 显式指定）。猎聘 token 90 天有效；Node 需 ≥ 22。amap 块缺失 `timeout: 120` 时可运行 `python3 scripts/ensure_amap_timeout.py`（默认 dry-run，`--yes` 写入）。

### B. 地理围栏检索与猎聘批量投递

```bash
# 正向（坐标/地址圈公司 → 查猎聘在招）
python3 scripts/geo_job_hunt.py forward \
  --address "目标圆心地址" --radius 3000 --city 杭州 \
  --job "实习|产品|AI|Agent" --max-companies 30 \
  --state-file state.json --diff-only --format json --out /tmp/hunt.json

# 反向（搜岗位 → 验证公司是否在半径内）
python3 scripts/geo_job_hunt.py reverse \
  --job "AI产品实习" --city 杭州 --address "目标圆心地址" --radius 3000

# 猎聘清单导入 + dry-run / 批量投递 + 3 天到期提醒
python3 scripts/apply_tracker.py import-json --input /tmp/hunt.json
python3 scripts/apply_batch.py --hunt /tmp/hunt.json --max 20 --dry-run
python3 scripts/apply_batch.py --hunt /tmp/hunt.json --max 20 --tracker-file apply-list.json
python3 scripts/apply_tracker.py due
```

### C. 猎聘限流与投递契约（实测 2026-08-01）

- **限流特性**：官方宣称 60 次/分钟（搜索/查看/简历/投递共用）；实测 ~1.2s 连续调用会触发 HTTP 200 业务体「请求过于频繁」，恢复窗口疑似小时级，每 4 分钟高频探测会**自我续杯**。
- **脚本默认对策**：稳态间隔 **`≥2.0s`**（勿低于 1.5s）、退避 **90–120s**、成功后缓慢回落（`×0.97`）、**连续限流 ≥2 次停手**（exit `3`）、`scripts/probe_limit.py` 配合 Hermes cron 每 6h 静默探测（Hermes cron 拒绝 symlink，真源更新后须 `cp` 实体副本到 `~/.hermes/profiles/writing/scripts/` 并校验 `md5sum`）。
- **数据流与 `OK_UNVERIFIED`**：`user-apply-job` 仅传 `{jobId, jobKind}`，服务端使用猎聘账号内已有简历，不从本地传 PDF；由于未见过真实投递成功样本，无报错响应保守标为 `OK_UNVERIFIED`。HR 回复走**猎聘 App 消息 + 短信**，MCP 当前无法读取进度，需靠 `apply_tracker.py due`（默认投后第 3 天提醒）补闭环。
- **CLI 参数命名约定（历史兼容）**：`--extra-keywords` 用逗号 `,`；`--job` / `--resume-keywords` 用竖线 `|`；猎聘间隔参数在 `geo_job_hunt.py` 中为 `--liepin-sleep` / `--liepin-backoff`（默认 90s），在 `apply_batch.py` 中为 `--sleep` / `--backoff`（默认 120s）；`salaryFloor`/`salaryCap` 为 string。

---

## 脚本总览（全部仅依赖 Python stdlib）

| 脚本 | 所属阶段 | 作用 |
|---|---|---|
| `scripts/verify_targets_mx.py` | **主线 · 预检** | 提取 md/csv/json 邮箱，并行查 Google DoH MX（`OK_MX`/`NXDOMAIN`/`NO_MX`）并门禁 |
| `scripts/gws_dispatch.py` | **主线 · 发信** | 默认 dry-run；NDA 校验、去重、MX 过滤、`in:sent` 查重、分批防 `5.7.1`、回执落盘 |
| `scripts/triage_inbox.py` | **主线 · 分流** | 拉取近 N 天非已发邮件，分流真人回复 / 自动确认 / 分类硬退信 |
| `scripts/geo_job_hunt.py` | 可选 · 地理围栏 | 高德半径圈公司 ↔ 猎聘在招（forward / reverse / 增量 / md\|json\|html） |
| `scripts/liepin_common.py` | 可选 · 猎聘库 | `.env` 发现、SSE/HTTP、限流识别、自适应 `LiepinClient` |
| `scripts/apply_batch.py` | 可选 · 猎聘投递 | hunt JSON → `user-apply-job`（成功标 `OK_UNVERIFIED`） |
| `scripts/apply_tracker.py` | 可选 · 清单追踪 | 本地投递清单 `add`/`list`/`set`/`due`/`export`/`import-json` |
| `scripts/probe_limit.py` | 可选 · 看门狗 | 猎聘限流静默探测 + `probe_state.json` 状态诊断 |
| `scripts/ensure_amap_timeout.py` | 可选 · 配置校验 | 幂等补齐 Hermes `config.yaml` 的 `amap.timeout: 120` |

---

## 踩过的坑汇总

1. **第三方聚合站域名造假**：`upcv.tech` 等镜像站存在编造/写错域名，发前必须官网复核 + 过 `verify_targets_mx.py`。
2. **消费级 Gmail `5.7.1` 连坐拦截**：短时间连发约 20 封同附件且撞 3 次硬退信会触发 `5.7.1 Message rejected` 误拦正常收件人；必须 MX 先筛 + 控批 `<=8` + 间隔 15–30s + 遇错熔断。
3. **X 社媒图文错位**：创业者常把城市与岗位写在办公室照片里、正文不提；必须创始人种子图谱 + `api.fxtwitter.com` 拉图读图。
4. **`gws` stdout 前置提示**：`gws` 会在 stderr 输出 keyring 提示，脚本解析 JSON 时应兼容前后非 JSON 噪音行。
5. **高德 MCP 协议限制**：`mcp.amap.com` 只支持 POST 流，必须用 `npx @amap/amap-maps-mcp-server` stdio。
6. **猎聘 MCP 限流与状态语义**：`address` 是城市级；HTTP 200 里可能藏「请求过于频繁」；高频探测自我续杯；`apply` 与 `search` 共用配额；Hermes cron 拒绝 symlink。

---

## 参考资料 (References)

### 直投与邮件工具链（v6.0 主线）

| 链接 | 用途（何时查） |
|---|---|
| [https://dns.google/resolve](https://dns.google/resolve) | Google DoH JSON API（`verify_targets_mx.py` 查询 `type=MX`） |
| `gws gmail +send --help` / `+triage --help` / `+read --help` | `gws` CLI 发信、检索 `in:sent` 与读取回执正文的参数契约 |
| [https://support.google.com/mail/?p=69585](https://support.google.com/mail/?p=69585) | Gmail `5.7.1` 外发风控与退信冷却说明 |
| `https://api.fxtwitter.com/<handle>/status/<id>` | 拉取 X 推文完整 JSON 与原图链接用于多模态读图 |

### 猎聘 (Liepin)——可选通道

| 链接 | 用途（何时查） |
|---|---|
| [https://www.liepin.com/mcp/auth#config](https://www.liepin.com/mcp/auth#config) | 生成/续期猎聘 token（90 天），`401` 时重拿 |
| [https://www.liepin.com/mcp/server](https://www.liepin.com/mcp/server) | 官方 FAQ：能力边界、60/min 限流、反馈走 App/短信 |
| [https://open-agent.liepin.com/mcp/user](https://open-agent.liepin.com/mcp/user) | MCP JSON-RPC 端点（`tools/list` 公开 POST，无需 key） |
| [https://github.com/liepin-tech-2026/liepin-job-mcp](https://github.com/liepin-tech-2026/liepin-job-mcp) | 官方仓库 README 交叉验证 |

### 高德 (Amap)——可选地理围栏

| 链接 | 用途（何时查） |
|---|---|
| [https://developer.amap.com/api/mcp-server/gettingstarted](https://developer.amap.com/api/mcp-server/gettingstarted) | 高德 MCP Server npx stdio 快速接入 |
| [https://lbs.amap.com/api/mcp-server/create-project-and-key](https://lbs.amap.com/api/mcp-server/create-project-and-key) | 创建 `AMAP_MAPS_API_KEY` 流程 |
| [https://lbs.amap.com/api/webservice/guide/api/search](https://lbs.amap.com/api/webservice/guide/api/search) | `place/around` 周边搜 REST 参数与返回结构 |
| [https://lbs.amap.com/api/webservice/guide/api/georegeo](https://lbs.amap.com/api/webservice/guide/api/georegeo) | 地理编码 REST 返回结构 |
| [https://registry.npmjs.org/@amap/amap-maps-mcp-server](https://registry.npmjs.org/@amap/amap-maps-mcp-server) | npm 包元数据（页面 curl 403 时用 registry API） |

### 本机 / 部署

| 链接 | 用途（何时查） |
|---|---|
| 同目录 `README.md` | 新机器完整安装步骤（Python / `gws` / 可选 MCP / 冒烟测试） |
| `native-mcp` skill | Hermes `config.yaml → mcp_servers` 写法与 reload 流程 |
