#!/usr/bin/env bash
# fleet-clean: 资源守卫的 0 风险自动清理层（secretary 心跳触发，也可手跑）。
#
# 设计：阈值过线才清；只动白名单（本卡钉死的安全项），其余一律不碰、只上报。
# 白名单 = secretary.md 资源体检段已列的 0 风险项；加新项须改这张清单并说明理由。
#
# 用法：fleet-clean.sh [--dry-run]     审计/手跑用 --dry-run
# 阈值：HOME_FREE_GB_WARN=15 HOME_FREE_GB_CRIT=8 TMP_PCT_WARN=80 TMP_PCT_CRIT=90 MEM_FREE_MB_WARN=2048
# 日志：$FLEET_DIR/status.log 落 CLEAN 行（清了什么/剩多少）；越线但白名单无能清项→记 GUARD-ESC
set -u
HERE=$(cd "$(dirname "$0")" && pwd)
FLEET=${FLEET_DIR:-/home/liz/fleet-orch}
LOG=$FLEET/status.log
STATE_DIR=${FLEET_STATE_DIR:-$HERE/.fleet-state}
ALERT_STATE=$STATE_DIR/clean-guard-esc.last
DRY=0; [ "${1:-}" = "--dry-run" ] && DRY=1
log(){ echo "$(date '+%m-%d %H:%M:%S') ${1}" >> "$LOG" 2>/dev/null || true; }

home_free_gb=$(df -BG /home | awk 'NR==2{gsub(/G/,"",$4);print $4}')
tmp_pct=$(df /tmp | awk 'NR==2{gsub(/%/,"",$5);print $5}')
mem_free_mb=$(free -m | awk '/^Mem:/{print $7}')

# --- 白名单（0 风险，过期即垃圾；新增项必须附「为什么是0风险」）
# 1) /tmp/devin-overflows-* >1天（截断回执临时件，原内容已在 agent store）
# 2) /tmp/.fleet-*-old / 其他明确 fleet 临时锁 >7天
# 3) journal --user vacuum 到 200M（日志轮转，系统自带工具）
WHITELIST_TMP=(/tmp/devin-overflows-*)
triggered=""
[ "${home_free_gb:-999}" -lt "${HOME_FREE_GB_WARN:-15}" ] && triggered="${triggered}home_low(${home_free_gb}G) "
[ "${tmp_pct:-0}" -ge "${TMP_PCT_WARN:-80}" ] && triggered="${triggered}tmp_full(${tmp_pct}%) "
[ "${mem_free_mb:-9999}" -lt "${MEM_FREE_MB_WARN:-2048}" ] && triggered="${triggered}mem_low(${mem_free_mb}M) "

if [ -z "$triggered" ]; then
  log "CLEAN skip below-threshold home=${home_free_gb}G tmp=${tmp_pct}% mem=${mem_free_mb}M"
  exit 0
fi
log "CLEAN trigger ${triggered}dry=${DRY}"

cleaned=""
for pat in "${WHITELIST_TMP[@]}"; do
  for f in $pat; do
    [ -e "$f" ] || continue
    # 双闸：必须在 /tmp 下且 age>1天，绝不跟随 symlink 出域
    case "$f" in /tmp/*) ;; *) continue;; esac
    find "$f" -maxdepth 0 -mtime +1 >/dev/null 2>&1 || continue
    if [ "$(find "$f" -maxdepth 0 -mtime +1 | wc -l)" = "1" ]; then
      if [ "$DRY" = "1" ]; then cleaned="${cleaned}${f}(dry) "; else rm -rf -- "$f" && cleaned="${cleaned}${f} "; fi
    fi
  done
done
# user journal vacuum（只动自己的 journal，不用 sudo）
if [ "${home_free_gb:-999}" -lt "${HOME_FREE_GB_CRIT:-8}" ]; then
  if [ "$DRY" = "1" ]; then cleaned="${cleaned}journal-vacuum(dry) "
  else journalctl --user --vacuum-size=200M >/dev/null 2>&1 && cleaned="${cleaned}journal-vacuum "; fi
fi

home_after=$(df -BG /home | awk 'NR==2{gsub(/G/,"",$4);print $4}')
if [ -n "$cleaned" ]; then
  log "CLEAN done ${cleaned}home: ${home_free_gb}G->${home_after}G"
else
  key=$(printf '%s' "$triggered" | sed -E 's/\([^)]*\)//g; s/ +/ /g')
  now=$(date +%s)
  last=0
  [ -f "$ALERT_STATE" ] && last=$(awk 'NR==1{print $1}' "$ALERT_STATE" 2>/dev/null || echo 0)
  if [ $((now - last)) -ge "${GUARD_ESC_COOLDOWN_SEC:-21600}" ]; then
    # 越线但白名单没东西可清 → 升给秘书/Liz 判断（有风险的项永远走这里，不自动删）
    if [ "$DRY" = "1" ]; then log "GUARD-ESC-DRY ${triggered}白名单无可清项——dry-run 不投递"; else log "GUARD-ESC ${triggered}白名单无可清项——要人工/秘书判断"; fi
    if [ "$DRY" != "1" ]; then
      mkdir -p "$STATE_DIR" 2>/dev/null || true
      printf '%s %s\n' "$now" "$key" > "$ALERT_STATE" 2>/dev/null || true
      addr=$("$HERE/fleet-boss" --name secretary . 2>/dev/null || true)
      [ -n "$addr" ] && hc send "$addr" "resource-guard: ${triggered}白名单无可清项，请按 secretary.md 资源体检人工判断" >/dev/null 2>&1 || true
    fi
  fi
fi
exit 0
