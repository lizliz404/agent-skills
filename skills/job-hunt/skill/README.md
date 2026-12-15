# job-hunt · 安装与快速开始（v6.1.3）

**一份轻量的「探路图谱 + 避坑 Guidelines」，而不是一套死板的 CLI 脚手架**：多源挖掘（中文 + 海外公开渠道 + X/即刻读图 + 普通 Web Search）→ 轻量化 AI 简历 PDF（HTML/TOML 或云电脑直接画）+ 公开简历链接与 NDA 门禁 → 投前域名核验 → **优先走 Connectors / Connected Apps（Gmail / QQ 邮箱，附件能力按客户端区别处理），可选本地 `gws` CLI**，并保留高德区县地理围栏与猎聘 MCP 作为可选模块。

完整执行路由、文案规范与防 `5.7.1` 护栏见 `SKILL.md`（v6.1.3）；按需加载的参考文档在 `references/`（连接器与邮箱选型见 `references/connectors-mailboxes.md`）。最小路径：已有目标 + 简历 + 邮箱就只开 Step 4，只缺邮箱核查就只开 Step 3，只做分流就只开 Step 5，不必从头跑完 Steps 1→5。

---

## 1. 先选执行档位（按你的 Agent 能力，不强制装 `gws`）

| 档位 | 适用环境 | 所需依赖 |
|---|---|---|
| **Tier 1 · Connectors / Connected Apps（默认 · 零 CLI）** | **ChatGPT**（Web Search + 云电脑画 PDF + Gmail/Outlook 连接器；**不能直接加发件附件**）、**Grok Bot**（原生 X + Gmail/Outlook，可带附件）、**Claude**（Gmail 连接器；读信/发信）、**WorkBuddy**（QQ 邮箱连接器；海外版 Gmail/Outlook）、**豆包工作**（QQ 邮箱/网易邮箱连接器）、**QQ Agent Mail**（`agent.qq.com` 独立 Agent 邮箱） | **无需 Python、无需 `gws`、无需 Google Cloud 配置**；连上邮箱和联网搜索，按 `SKILL.md` guidelines 执行；先确认所选客户端的附件路径，见 `references/connectors-mailboxes.md` |
| **Tier 2 · 可选本地终端 CLI 自动化** | Claude Code / Codex / Hermes / Pi / Devin / OpenCode | Python 3.10+（全部 9 个脚本仅依赖标准库，零 `pip install`）+ 已完成 Gmail OAuth 的 `gws` CLI |
| **Tier 3 · 人工兜底 / 可选地理围栏与猎聘** | 暂未连接任何邮箱插件，或需要严格卡区县半径 / 猎聘补投 | 纯文本输出即可人工一键发信；启用高德/猎聘可选模块时需 Node.js ≥ 22 + 对应 API Key |

---

## 2. 放置 skill（Tier 2 / 本地 Agent）

生产真源约定：`~/.agents/skills/job-hunt/`。

```bash
mkdir -p ~/.agents/skills
cp -a /path/to/job-hunt/skill ~/.agents/skills/job-hunt

# 可选：Hermes 挂载（两处 symlink 指向同一真源）
ln -sfn ~/.agents/skills/job-hunt ~/.hermes/skills/job-hunt
ln -sfn ~/.agents/skills/job-hunt \
  ~/.hermes/profiles/writing/skills/productivity/job-hunt
```

---

## 3. 认证与可选密钥

- **Tier 1（Connectors / Connected Apps）**：按所选客户端连接对应邮箱即可，跳过下方所有 CLI 与密钥配置。注意能力并不互通：ChatGPT 支持 Gmail/Outlook 但不支持加发件附件；Grok Bot 支持 Gmail/Outlook 且可带附件；豆包工作 / WorkBuddy 支持 QQ 邮箱（WorkBuddy 海外版才有 Gmail/Outlook）；不连 Gmail 的国内用户可直接用 QQ 邮箱连接器或 QQ Agent Mail。
- **Tier 1 简历投递**：ChatGPT / Claude 原生 Gmail 连接器发不了新 PDF 附件——把简历 PDF 挂到公开 HTTPS 链接写进正文，或存草稿后在 Gmail 里手动加附件；要一条龙带附件就走 Grok Bot、WorkBuddy QQ 邮箱、QQ Agent Mail 或 `gws` CLI。
- **Tier 2（`gws` CLI）**：确保 `gws auth status` / `gws gmail +triage --dry-run` 可正常执行。
- **可选模块（仅区县地理围栏 / 猎聘需要）**：在 `~/.hermes/.env` 或 `~/.hermes/profiles/<name>/.env`（权限 600）中写入：

```
AMAP_MAPS_API_KEY=...
MCP_LIEPIN_API_KEY=...
```

- 高德 Key：https://lbs.amap.com/api/mcp-server/create-project-and-key
- 猎聘 token：https://www.liepin.com/mcp/auth#config （90 天有效；限流见 https://www.liepin.com/mcp/server）

---

## 4. 可选 MCP（Hermes，仅启用地理围栏/猎聘时需要）

在对应 profile 的 `config.yaml` 与 `~/.hermes/config.yaml` 的 `mcp_servers` 中配置（完整限流契约见 `references/optional-geo-liepin.md`）：

```yaml
amap:
  command: npx
  args: ["-y", "@amap/amap-maps-mcp-server"]
  env:
    AMAP_MAPS_API_KEY: ${AMAP_MAPS_API_KEY}
  connect_timeout: 90
  timeout: 120          # 缺省时跑 python3 scripts/ensure_amap_timeout.py
  enabled: true
liepin:
  url: https://open-agent.liepin.com/mcp/user
  headers:
    x-user-token: ${MCP_LIEPIN_API_KEY}
  timeout: 120
  connect_timeout: 60
  enabled: true
```

---

## 5. 冒烟与单元测试（零实际发信）

```bash
cd ~/.agents/skills/job-hunt

# 1. 全量单元测试（mock DoH 与 gws，含异步退信熔断测试，绝不发信）
python3 -m unittest discover -s tests -v

# 2. Tier 2 主线脚本 --help 校验
python3 scripts/verify_targets_mx.py --help
python3 scripts/gws_dispatch.py --help
python3 scripts/triage_inbox.py --help

# 3. 可选模块冒烟（勿在已知猎聘限流窗口高频打实网）
python3 scripts/geo_job_hunt.py forward --help
python3 scripts/apply_batch.py --help
python3 scripts/apply_tracker.py list
```

---

## 6. 猎聘限流探测 cron（可选）

Hermes cron 不能指向 symlink 脚本。若使用猎聘通道，把实体副本复制到 profile scripts：

```bash
SRC=~/.agents/skills/job-hunt/scripts
DST=~/.hermes/profiles/writing/scripts
cp "$SRC/probe_limit.py" "$SRC/liepin_common.py" "$DST/"
md5sum "$SRC/probe_limit.py" "$DST/probe_limit.py"
```

---

## 7. 安全红线（所有档位通用）

- 不要猜邮箱（`hr@`、`jobs@`、`campus@`），不要未经官网复核/MX 校验直接给第三方镜像站（如 `upcv.tech`）抓来的邮箱发信
- 不要用消费级 Gmail 无间隔群发同附件邮件（单批 ≤8 封、间隔 15–30s、查重 `in:sent`、遇 `5.7.1` / `mailer-daemon` 立刻熔断）
- 不要跳过简历与正文的 NDA 负向检查，也不要把个人手机号、真实邮箱、目标公司清单或简历 PDF 写进开源 skill 仓库
- 不要把「PDF 已附」写进用 ChatGPT / Claude 原生 Gmail 连接器发出的邮件——它们不会带上刚生成的 PDF 附件；用公开简历链接或草稿手动加附件
- 不要假设所有客户端都连所有邮箱：ChatGPT 没有 QQ 邮箱连接器；豆包工作没有 Gmail 连接器；WorkBuddy 国内版以 QQ 邮箱为主，Gmail/Outlook 是海外版；Grok Bot 支持 Gmail/Outlook
- 不要强迫已有 Gmail 连接器的零 CLI 用户去折腾 Google Cloud Console / `gws` OAuth
- 可选模块：不要把高德改回 HTTP URL transport，不要每几分钟高频探测猎聘限流
