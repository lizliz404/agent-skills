# job-hunt · AI 求职与直投工作流（v7.0.0）

**给普通求职者的两步上手方式（零命令行、零代码）：**

1. **连接邮箱**：在 **ChatGPT / Claude / Grok Bot / WorkBuddy / 豆包工作** 中连接你的 Gmail 或 QQ 邮箱（还没有连接器也可以让 AI 直接输出每家公司的邮件草稿，人工复制发送）。
2. **把本仓库链接发给 AI，说出你想找的岗位**：例如「按这个 skill 帮我找杭州/远程的 AI 产品实习，这是我的简历」——AI 会先问清方向和工具，再帮你找岗位、核验官方邮箱、写简短不油腻的自荐信、分批投递并跟踪回复。

> **提前避坑一句**：ChatGPT 和 Claude 的原生 Gmail 连接器目前**不能直接附带新生成的 PDF 简历**——把简历放到一个公开可打开的 HTTPS 链接写进正文，或让 AI 先存草稿再手动补附件；想要一条龙带 PDF 附件直发，优先用 Grok Bot、WorkBuddy（QQ 邮箱）、QQ Agent Mail 或下方本地 CLI。

---

## 这个 Skill 会帮你做什么（按需跳过已有环节）

1. **多源找岗位**：扫描实习僧、Bonjour、V2EX、牛客、xboss、公司官网 Careers 页、海外招聘板以及 X / 即刻老板发帖（含图片里的招聘信息），过滤已关闭或低质量岗位。
2. **简历与保密自检**：生成干净的简历 PDF + 公开访问链接，发信前自动检查有没有不小心带上保密客户名、内部代号或私密信息。
3. **投前核验邮箱**：不猜邮箱、不盲信第三方镜像站，确认收件域名有效且尚未投递过再准备发信。
4. **人类口吻直投 + 防封控**：3–4 句简短自荐信，先让你确认名单再发送；每批最多 8 封、间隔 15–30 秒，遇到限流退信立刻暂停。
5. **回复与退信分流**：把收件箱分成「真人回复（优先跟进）」「自动回复」「退信（按原因处理）」三类。

> 已有目标清单就只跑核验与投递，只查回复就只跑收件箱分流，不必每次从头来过。完整执行规则见 [SKILL.md](SKILL.md)。

---

## 客户端与邮箱怎么选（速查）

| 客户端 | 支持邮箱 | 能否直接附新 PDF | 建议用法 |
|---|---|---|---|
| **Grok Bot** | Gmail / Outlook | 可以 | 零命令行 Gmail 一条龙首选（同时支持原生看 X 招聘贴图片） |
| **ChatGPT / Claude** | Gmail（ChatGPT 亦支持 Outlook） | **不支持** | 正文放公开简历链接，或存草稿后手动加 PDF 附件 |
| **WorkBuddy** | QQ 邮箱（海外版加 Gmail/Outlook） | QQ 邮箱支持 | 国内用户 QQ 邮箱直投首选 |
| **豆包工作**（桌面端） | QQ 邮箱 / 网易邮箱 | 视连接器版本，未确认时先草稿/链接 | 国内非 Gmail 用户可选（无 Gmail 连接器） |
| **QQ Agent Mail** | 独立 `xxx@agent.qq.com` | 可以（20 MB / 50 附件） | 与个人 QQ 邮箱隔离，适合干净发信 |

详细对比（含 Gmail vs Fastmail JMAP vs QQ 邮箱）见 [references/connectors-mailboxes.md](references/connectors-mailboxes.md)；中文/海外渠道抓取细节见 [references/sourcing-channels.md](references/sourcing-channels.md)。

---

## 必须守住的四条安全底线

- **不猜邮箱**：绝不自己拼 `hr@` / `jobs@` / `campus@`，也不盲信镜像站（如 `upcv.tech`）未核实的域名。
- **不狂发 Gmail**：消费级 Gmail 连续群发加多次硬退信会触发 `550 5.7.1` 限流拦截——单批 ≤ 8 封、每封间隔 15–30 秒、先查 `in:sent` 去重、见退信限流立刻停手冷却。
- **不漏保密自检**：发信前核查简历、文件名、主题、正文与公开链接中不包含保密客户名、内部项目代号或未公开数据；也不要把个人手机号、真实邮箱或简历提交到公开仓库。
- **不虚标附件**：如果所选客户端不会真正带上 PDF 附件，正文里绝不写「PDF 已附」。

---

## 进阶：本地命令行模式（可选）

如果你使用的是本地终端 Agent（Claude Code / Codex / OpenCode / Pi / Devin），具备 Python 3.10+ 和已完成 Gmail OAuth 的 `gws` CLI，可以把本目录放到通用技能目录并直接调用 3 个纯标准库脚本（零 `pip install`）：

```bash
mkdir -p ~/.agents/skills
cp -a /path/to/agent-skills/skills/job-hunt ~/.agents/skills/job-hunt
```

### 3 个核心脚本

| 脚本 | 作用 |
|---|---|
| `scripts/verify_targets_mx.py` | 从 md/csv/json 提取邮箱，并发查询 Google DoH MX 记录，拦截不存在的假域名 |
| `scripts/gws_dispatch.py` | 默认 `--dry-run` 演练；内置 NDA 禁词拦截、MX 跳过、`in:sent` 去重、每批 ≤ 8 封随机延时、发后异步退信探针与回执日志 |
| `scripts/triage_inbox.py` | 拉取近期非已发邮件，按真人回复 / 自动回复 / 分类退信生成 Markdown 报表 |

详细参数与 `tasks.json` 格式见 [references/cli-gws-dispatch.md](references/cli-gws-dispatch.md)。

### 单元测试与冒烟检查（纯 mock，绝不实际发信）

```bash
cd ~/.agents/skills/job-hunt

# 1. 运行全量单元测试（mock DoH 与 gws，含异步退信熔断与文档完整性检查）
python3 -m unittest discover -s tests -v

# 2. 检查 3 个脚本 CLI 参数
python3 scripts/verify_targets_mx.py --help
python3 scripts/gws_dispatch.py --help
python3 scripts/triage_inbox.py --help
```
