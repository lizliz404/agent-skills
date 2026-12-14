# job-hunt v6.0.0 完整包

升级日期：2026-12-14 · 生产真源版本：**v6.0.0**

## 版本线

| 版本 | 内容 |
|---|---|
| v5.0.0 | 限流模型纠偏 + 公共库去重 + probe 状态诊断 + apply 成功判定诚实化 |
| v5.0.1–v5.1.3 | References 分组 + `ensure_amap_timeout.py` + 稳态 2.0s + 实测证据附录 + 首投指引 |
| **v6.0.0** | **定位重构为端到端 AI 求职工作流**（多渠道挖掘 → MX 预检 → `gws` 人类视角防风控直投 → 收件箱回执/退信分流）；高德地理围栏与猎聘 MCP 完整保留并降级为可选子模块；新增 `verify_targets_mx.py`、`gws_dispatch.py`、`triage_inbox.py` 与单元测试套件 |

## 包结构

```
job-hunt/
├── README-PACK.md           ← 本文件
├── skill/                   ← 生产真源 v6.0.0（可直接部署）
│   ├── SKILL.md             skill 本体（端到端主线 + 可选地理围栏/猎聘 + References）
│   ├── README.md            安装、依赖、安全红线与冒烟指引
│   ├── .gitignore           部署后 git init 用
│   ├── scripts/             9 个脚本（全部纯 Python stdlib）
│   │   ├── verify_targets_mx.py   [v6 主线] 提取 md/csv/json 邮箱并并行查 Google DoH MX
│   │   ├── gws_dispatch.py        [v6 主线] gws 发信（dry-run 默认/NDA 门禁/MX 过滤/in:sent 去重/5.7.1 熔断/回执落盘）
│   │   ├── triage_inbox.py        [v6 主线] gws 收件箱拉取与分流（真人回复/自动确认/分类硬退信）
│   │   ├── geo_job_hunt.py        [可选] 高德半径圈公司 ↔ 猎聘在招
│   │   ├── liepin_common.py       [可选] 猎聘公共库（稳态 2.0s / 回落 0.97 / 限流识别）
│   │   ├── apply_batch.py         [可选] 猎聘批量投递（OK_UNVERIFIED）
│   │   ├── apply_tracker.py       [可选] 本地投递清单追踪
│   │   ├── probe_limit.py         [可选] 猎聘限流静默看门狗
│   │   └── ensure_amap_timeout.py [可选] 幂等补齐 Hermes config.yaml 的 amap.timeout:120
│   └── tests/
│       └── test_v6_scripts.py     v6 新增脚本单元测试与 CLI 冒烟测试（纯 stdlib/mock）
└── audit/                   ← v5 历史审计与变更记录存档
```

## 部署（新机器）

1. `cp -a skill/ ~/.agents/skills/job-hunt/`
2. 确认 Python ≥ 3.10 与 `gws` CLI 已可用（直投主线不依赖 Node / 高德 / 猎聘）
3. 跑测试与冒烟：`python3 -m unittest discover -s ~/.agents/skills/job-hunt/tests -v`
4. 如需启用可选「区县地理围栏 & 猎聘通道」，再按 `skill/README.md` §3–§6 配置密钥、MCP 与 cron 副本。
