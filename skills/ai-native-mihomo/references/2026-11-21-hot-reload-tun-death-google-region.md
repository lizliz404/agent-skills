# 热载打死 TUN 致真实 IP 泄漏（Google 锁区排障全案）

- 日期：2026-11-21
- 机型：liz-dev（Omarchy/Hyprland，mihomo rootless systemd + TUN gvisor + auto-route）
- 结论级别：已在本机复现并修复；教训适用于所有「TUN + API 热载」装机

## 事故

Google 账号验证弹窗显示「Device: Linux, Location: 江北区, 宁波, 浙江」——PC 出口本应全程代理，却暴露了真实家宽 IP 的区县级定位。

排查链（全部有实锤）：

1. `ip link` 只有 lo/wlp0s20f3/tailscale0——**TUN 接口 `Meta` 不存在**，但 `config.yaml` 里 `tun.enable: true`、binary 有 `cap_net_admin`、进程 CapEff 含 net_admin。
2. journal 实锤：`12:33:35 [TUN] default interface changed by monitor, => wlp0s20f3` 紧接着 `level=error msg="Start TUN listening error: configure tun interface: device or resource busy"`。
3. 时间线对齐：12:33 一次 `PATCH /configs`（给代理组加节点）触发热载 → TUN 重建撞上旧接口未释放 → EBUSY → **mihomo 静默降级为纯端口代理，不重试**。此后不走 `127.0.0.1:7890` 的流量全部直连出真 IP。
4. `systemctl --user restart mihomo` → `Meta` 接口恢复 → journal 出现 `[TCP] 198.18.0.1 → accounts.google.com:443 using AI专线[美国 凤凰城 01]`，直连 `curl ipinfo.io` 出口=Phoenix——全量捕获恢复。

## 核心教训（本 skill 原有 gotcha 的补强）

**任何改配置的热载（PATCH /configs、PUT /configs?force=true）都可能把 TUN 打死且不自愈。** SKILL.md 已记「热载 device busy 多半是老 TUN 未释放」——但当时缺了后半句：它可能就此**永久缺席**，直到下次重启。在此窗口里系统是「半代理」状态：7890 端口代理照常工作（curl -x 测试全绿），但依赖 TUN 的全局捕获已死，直连流量裸奔真 IP。

**改配置后的必做验尸**（比 `mihomo -t` 和 `curl -x` 更硬）：

```bash
ip link show | grep -c Meta            # 期望 1；0 = TUN 死了，restart
journalctl --user -u mihomo -n 20 | grep -i "Start TUN"
curl -s ipinfo.io | grep country       # 不带 -x：看捕获面出口，不只端口面
```

## 本案其余可复用结论

- **GeoIP「送中」试纸**：`curl -sI https://www.google.com | head -3`——200 = 节点被 Google 判 US/正常；302 到 `google.com.hk`/`google.com.cn` = 该节点 IP 段被 Google 标 CN 区。连通性健康检查（`generate_204`）测不出这个，机场节点会**按出口 IP/按时刻浮动**（同一节点名，早上送中下午飘绿实测存在）。
- **区县级定位精度**（如「江北区」）只能来自 GPS/WiFi 实地定位或 Google 自建的高精度 GeoIP 用户数据——不是公共 MaxMind 级。出现区县级 = 设备定位信号或家宽真实 IP，二选一。
- **验证弹窗的 Location 标的是发起端**：`Device: Linux` + 宁波 = Google 认为请求方在宁波——即 PC 请求漏了真 IP，与批准端（手机）位置无关。
- **手机侧差别对待收口**：`appops set --uid <pkg> <op> ignore` 掐 gms/Google/Play Store 的 `FINE_LOCATION`/`COARSE_LOCATION`/`MONITOR*`/`READ_PHONE_STATE`/`READ_PHONE_NUMBERS`——国产 app 定位不受影响；`READ_PRIVILEGED_PHONE_STATE`（SIM MCC）与系统时区属特权/系统层，runtime 收不掉，认账。
- **账号侧最终解法**：付款资料只留 US → `policies.google.com/country-association-form` 申诉改区 → 验证全程 PC 端 TOTP（不点手机「Yes, continue」）→ 等 Google 翻账。2026-11-21 实测全链路走通：Antigravity/Gemini CLI 授权成功。
