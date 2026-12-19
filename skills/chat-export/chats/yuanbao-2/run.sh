#!/usr/bin/env bash
# 重跑元宝第二个账号。脚本在 ../yuanbao/。
# 正文、附件、cookie、索引都写到笔记仓的 yuanbao-2。
set -euo pipefail
cd "$(dirname "$0")/../yuanbao"
export YUANBAO_OUT="${HOME}/thinkerdoerprompter/chats/yuanbao-2"
unset YUANBAO_META
python3 export.py   # 拉会话 → raw/，索引 → 同一目录的 index.json
python3 render.py   # 渲染 → md/；Markdown 写好后删掉对应 JSON
python3 media.py    # 下附件 → files/；media.json 写在同一目录
python3 audit.py    # 自检
