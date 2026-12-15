# Sourcing Channels Reference ("海纳百川" Multi-Source Input)

> Read this reference when selecting job sources, scraping CN/global boards, verifying mirror-site emails, or hunting X / Jike founder posts.

## Table of Contents

1. [CN Job Platforms: Agent Crawlability Benchmark](#1-cn-job-platforms-agent-crawlability-benchmark)
2. [Global / Overseas Open Channels](#2-global--overseas-open-channels)
3. [Two-Step High-Leverage Sourcing (Never Guess Emails)](#3-two-step-high-leverage-sourcing-never-guess-emails)
4. [X / Social Visual Blind-Spot Playbook](#4-x--social-visual-blind-spot-playbook)

---

## 1. CN Job Platforms: Agent Crawlability Benchmark

Measured against direct `curl` / HTTP fetch without headless-browser bypass:

| 平台 | `curl` 友好度 | 实测表现与解析要点 | 推荐采集方式 |
|---|---|---|---|
| **实习僧** | 极友好 (`200`) | SSR 返回完整 JD、精确 `YYYY-MM-DD HH:MM:SS` 刷新时间及「当前职位已下线」标识 | `curl` 直读 + 状态/时效过滤 |
| **Bonjour** | 极友好 (`200`) | 200 返回完整标题与正文，社区招聘帖常直出直投邮箱；团队主页动态块需补索引 | `curl` 抓帖 + 搜索索引补团队页 |
| **V2EX** | 极友好 (`200`) | 静态 HTML 极干净；部分邮箱用 Cloudflare `data-cfemail` 或 Base64 混淆，本地可直接解码 | `curl` 直读 + 本地解码 |
| **牛客** | 友好 (`200`) | 详情页 200 可读完整职责及「已结束」状态 | `curl` 直读 |
| **xboss** | 友好 (`200`) | 可直接 200 读取岗位详情与联系方式 | `curl` 直读 |
| **猎聘** | 半友好 (`200`) | 详情页 `curl` 200 可提薪资、更新日及「该职位已暂停招聘」；列表/公司页偶有反爬且缺直投邮箱；猎聘 MCP 服务已下线（2026-12-15 实测 HTTP 404） | `curl` 验活，走网页端/平台队列投递 |
| **观猹 / Wellfound** | 半友好 | 观猹为 Nuxt 重前端（`curl` 有效文本仅约 184 字符）；Wellfound Next.js SSR 可读但国内样本少 | 配合 Exa / 搜索索引 |
| **脉脉** | 不友好 (`418`) | 直接返回 HTTP 418 WAF 拦截页（「您的请求疑似攻击行为」） | 仅走搜索索引或人工 |
| **拉勾** | 不友好 (WAF) | 返回加密 `_waf_` JS 载荷，无法直接 `curl` 解析 | 仅走搜索索引或人工 |
| **电鸭** | 不友好 (验证码) | 直接 `curl` 触发「验证码加载中... 点击验证」 | 仅走搜索索引或人工 |
| **Boss 直聘** | 不友好 (登录墙) | 强登录态与风控校验，无公开直读能力 | 人工端内沟通（或用 AI 生成的干净 PDF 快速转发） |

> **V2EX Cloudflare Email Decode Hint**: `data-cfemail` is hex XOR-encoded where the first byte is the key (`bytes.fromhex(s)`, then `chr(b ^ key)` for remaining bytes). Always decode and verify against the company's real domain.

---

## 2. Global / Overseas Open Channels

Apply the same open-input principle for international, remote, or cross-border roles:

| Channel | Best For | Extraction Strategy |
|---|---|---|
| **Company Careers Pages** (Greenhouse / Lever / Ashby / custom `/careers`) | Direct truth source for active headcount, role title, and official domain | Fetch Careers HTML/JSON directly; extract recruiter/founder email if published, otherwise note ATS link |
| **YC Work at a Startup / HN "Who's Hiring"** | Early-stage global AI/devtool startups with founder emails in thread | Search monthly HN thread or YC company pages; emails are often lightly obfuscated (`name [at] domain`) |
| **Wellfound / RemoteOK / We Work Remotely** | Remote engineering, product, growth, and design roles | Pull active company list, then trace official domain + team/founder contact |
| **X / GitHub / Builder Communities / Substack / Discord** | Unlisted roles posted directly by founders before hitting job boards | Follow founder seed graph + broad intent scan (see §4) |
| **WeChat Official Accounts (公众号) & University Career Sites (高校就业网)** | CN AI startups, research labs, campus/internship openings with direct hiring emails | Search indexed posts (`site:` / web search / Exa) and verify domain on company site |

---

## 3. Two-Step High-Leverage Sourcing (Never Guess Emails)

1. **Pull active supply first**: Scrape or search recent openings from open CN/global sources, keeping only roles that are currently open, recently updated, and above the candidate's salary/location floor.
2. **Trace the official hiring email**: Look up the company's official Careers page, official WeChat/blog post, public corporate filing, or founder's original social post.
   - **Never guess emails**: Do not fabricate `hr@`, `jobs@`, `campus@`, or `founders@` when no public source lists them.
   - **Third-party mirror fake-domain red flag (verified in production)**: Aggregator mirrors such as `upcv.tech` have been observed publishing mistyped or invented domains (`*-tech.com`, `*.ai`) that resolve to `NXDOMAIN`. Every email discovered on a third-party mirror **must** be cross-checked against the company's live official website AND verified via DNS MX before sending.
   - **No verified email?**: Move the company to a **Platform-Only Queue** (apply via ATS link, Liepin, or Boss/WeChat) rather than forcing a guessed address.

---

## 4. X / Social Visual Blind-Spot Playbook

Early-stage AI teams routinely post hiring calls on **X** or **即刻** where **the city, role scope, or hiring email appears only inside an office wall photo, screenshot, or poster image** — never in the tweet text. Pure keyword search (`"城市 + 实习"`) misses 100% of these posts.

1. **Build a Founder / Builder Seed Graph**: Collect active AI founders, indie builders, open-source maintainers, and community organizers in the target city or domain.
2. **Broad-Intent Timeline Scan**: Scan seed timelines and replies/quotes for broad hiring signals (`招人`, `找队友`, `团队扩招`, `looking for`, `hiring`, `join us`, `DM`, `发简历`) instead of narrow `"city + intern"` queries.
3. **Read the Original Images**:
   - **Grok Bot (Tier 1)**: Native X access — scan seed accounts, inspect quoted threads, and read attached images directly inside Grok.
   - **Other Agents (Tier 1/2/3)**: Fetch complete tweet JSON and lossless image URLs via:
     ```text
     https://api.fxtwitter.com/<handle>/status/<id>
     ```
     Pass the returned image URLs to a multimodal vision model to extract city, role, email, and title template requirements.
