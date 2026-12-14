# job-hunt · 安装与快速开始（v6.0.0）

端到端 AI 求职工作流（多渠道目标挖掘 → DNS MX 预检 → `gws` 防风控直投 → 收件箱回执/退信分流），并保留区县地理围栏与猎聘 MCP 作为可选子模块。生产真源约定：`~/.agents/skills/job-hunt/`。

完整方法论、平台抓取友好度表、文案规范与防 `5.7.1` 策略见 `SKILL.md`（v6.0.0）。

## 1. 依赖

- **主线必需**：
  - Python 3.10+（全部 9 个脚本仅依赖标准库，无需 `pip install`）
  - `gws` CLI（Google Workspace CLI，已完成 Gmail OAuth 登录，用于 `gws_dispatch.py` 与 `triage_inbox.py`）
- **仅启用可选模块（地理围栏 / 猎聘通道）时需要**：
  - Node.js ≥ 22（`npx @amap/amap-maps-mcp-server`）
  - Hermes Agent（若使用 MCP 工具而非仅 CLI 脚本）

## 2. 放置 skill

```bash
mkdir -p ~/.agents/skills
cp -a /path/to/job-hunt ~/.agents/skills/job-hunt

# 可选：Hermes 挂载（两处 symlink 指向同一真源）
ln -sfn ~/.agents/skills/job-hunt ~/.hermes/skills/job-hunt
ln -sfn ~/.agents/skills/job-hunt \
  ~/.hermes/profiles/writing/skills/productivity/job-hunt
```

## 3. 认证与可选密钥

- **主线（Gmail 直投 & 分流）**：确保 `gws auth status` / `gws gmail +triage --dry-run` 可正常执行。
- **可选模块（仅地理围栏/猎聘需要）**：在 `~/.hermes/.env` 或 `~/.hermes/profiles/<name>/.env`（权限 600）中写入：

```
AMAP_MAPS_API_KEY=...
MCP_LIEPIN_API_KEY=...
```

- 高德 Key：https://lbs.amap.com/api/mcp-server/create-project-and-key
- 猎聘 token：https://www.liepin.com/mcp/auth#config （90 天有效；限流见 https://www.liepin.com/mcp/server）

## 4. 可选 MCP（Hermes）

仅在启用地理围栏或猎聘 MCP 时，在对应 profile 的 `config.yaml` 与 `~/.hermes/config.yaml` 的 `mcp_servers` 中配置：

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

## 5. 冒烟与单元测试（零实际发信）

```bash
cd ~/.agents/skills/job-hunt

# 1. 全量单元测试（mock DoH 与 gws，绝不发信）
python3 -m unittest discover -s tests -v

# 2. 主线脚本 --help 校验
python3 scripts/verify_targets_mx.py --help
python3 scripts/gws_dispatch.py --help
python3 scripts/triage_inbox.py --help

# 3. 可选模块冒烟（勿在已知猎聘限流窗口高频打实网）
python3 scripts/geo_job_hunt.py forward --help
python3 scripts/apply_batch.py --help
python3 scripts/apply_tracker.py list
```

## 6. 猎聘限流探测 cron（可选）

Hermes cron 不能指向 symlink 脚本。若使用猎聘通道，把实体副本复制到 profile scripts：

```bash
SRC=~/.agents/skills/job-hunt/scripts
DST=~/.hermes/profiles/writing/scripts
cp "$SRC/probe_limit.py" "$SRC/liepin_common.py" "$DST/"
md5sum "$SRC/probe_limit.py" "$DST/probe_limit.py"
```

## 7. 安全红线（不要做的事）

- 不要跳过 `verify_targets_mx.py` 直接往第三方镜像站抓来的邮箱发信
- 不要用消费级 Gmail 无间隔群发同附件邮件（单批 ≤8 封、随机间隔 15–30s、遇 `5.7.1` 立刻熔断）
- 不要把 NDA 敏感词、个人手机号、真实邮箱或简历 PDF 写进开源 skill 仓库
- 不要把高德改回 HTTP URL transport，或每几分钟高频探测猎聘限流
