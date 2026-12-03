#!/usr/bin/env bash
# fleet-heartbeat: 常驻秘书的心跳投递 loop——目标动态解析，不写死 tXXX。
#
# 为什么换代：旧 loop `hc send t2md "heartbeat: ..."` 把秘书地址硬编进 tmux 命令，
# 秘书换届（reap/重 spawn 换地址）心跳就投空气，没人发现。
# 这版每跳用 `fleet-boss --name secretary .` 现场解析；解析不到只记日志不误投。
#
# 起：tmux new-session -d -s fleet-heartbeat "exec bash ~/fleet-orch/fleet-heartbeat.sh"
# 停：tmux kill-session -t fleet-heartbeat
# env：FLEET_HEARTBEAT_SEC（默认 1200）、FLEET_DIR（默认 ~/fleet-orch，日志落 status.log）
#      SECRETARY_CARD（默认 ~/fleet-orch/cards/secretary.md，写进消息让秘书按卡巡检）
set -u
FLEET=${FLEET_DIR:-/home/liz/fleet-orch}
LOG=$FLEET/status.log
SEC=${FLEET_HEARTBEAT_SEC:-1200}
CARD=${SECRETARY_CARD:-/home/liz/fleet-orch/cards/secretary.md}
HERE=$(cd "$(dirname "$0")" && pwd)

exec 9>"$FLEET/.heartbeat.lock"
flock -n 9 || { echo "fleet-heartbeat: 已有实例在跑" >&2; exit 1; }

log(){ echo "$(date '+%m-%d %H:%M:%S') HEARTBEAT $*" >> "$LOG" 2>/dev/null || true; }
log "start interval=${SEC}s card=$CARD"
while true; do
  sleep "$SEC"
  addr=$("$HERE/fleet-boss" --name secretary . 2>/dev/null || true)
  if [ -z "$addr" ]; then
    log "SKIP 无 standing secretary（fleet-boss --name secretary 解析为空）"
    continue
  fi
  if hc send "$addr" "heartbeat: 按 $CARD 执行全局巡检（hc ls、资源体检、枯蚁收割、queue.md 维护）；随后盘点 hc 全局各域总包工头/foreman：若 done/idle 但 TODO/GOAL/queue/HANDOFF 仍有可推进项，就提醒它重读这些文件并继续找活干；确实无可推进项则督促补齐 handoff/summary，不许无声停摆（同类催办两轮内不重复）。真完工/卡死/越线/可推进待办→fleet-report --boss 对应域，否则静默。" >/dev/null 2>&1; then
    log "sent -> $addr"
  else
    log "SEND-FAIL $addr（地址失效？下轮重解析）"
  fi
done
