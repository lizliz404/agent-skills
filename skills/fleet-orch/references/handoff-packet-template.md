# HANDOFF · <domain>-boss-<n>(<addr> <harness/model>) → 接班包工头 · <date>

我 = <addr>，<harness/model>，接 <前任线>。本篇 = 在场记忆+盘面事实。
任务卡/回执台账在 `<shift>/cards/` + `receipts/`（接班先读这两个，本篇只放它们没有的）。

## 一、live 终端身份对照   ← 必填：接班者第一件事是对 `hc ls` 核这张表
| 地址 | 身份 | 状态 |
|---|---|---|
| <addr> <domain>-boss-<n> | 我 | **即将下线** |
| <addr> <secretary> | 秘书 | 巡检中 |
| <其他> 非本域 | — | 铁律：不碰 |

## 二、仓库与代码状态（全部核实过才能写）
- 仓 `<path>`：分支 `<br>` @ `<sha>`，工作树 <干净/脏>，origin 差 <n ahead/behind>。
- live/生产 = `<sha>`（怎么实锤的写一行）；drift 处置 = 接班第一问。
- 冻结/回滚基线：<tag/sha>。

## 三、外部状态（CI/CD/端口/watch）
- Actions/CI：<状态+证据>；deploy 链：<哪条命令、禁什么>。
- Liz 实机端口勿杀清单；watcher/daemon 不可重启的原因（有就写死）。

## 四、本班交付（回执指针，不复述内容）
| 单 | 内容一句话 | 回执 |
|---|---|---|

## 五、Liz 原话要点（verbatim，不外传解读）
- 「<原话>」——<它约束什么>

## 六、接班者的下一棒（按序，每条可执行）
1. <最高优先+验收标准>
2. <挂单待决清单指针：queue.md/TODO §>

## 七、坑与铁律（本班踩过/钉死，别让我重学）
- <每条一行：什么坑 + 怎么避>

---
秘书核验 checklist（secretary 职责七照此查，不代写）：
□ 文件在 `<shift>/HANDOFF-*.md` □ 身份表 vs `hc ls` 一致 □ watcher 已重指向
（NOTIFY 行出现新地址）□ 新 boss `fleet-report` ack 已落台账
