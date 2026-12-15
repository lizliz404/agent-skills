# Telegram Bot Routing & Secrets Guide

**Do not commit full bot tokens or private chat IDs into git or paste them into issues/chats.**
Read live values from your shell environment or secret store (e.g. `~/.agents/secrets/telegram.env`, mode `600`). This file documents the routing pattern.

## Example Profile Layout

| Profile | Example Bot Role | How to resolve token |
|---|---|---|
| `default` | `feedback-bot` | Shell env `TELEGRAM_BOT_TOKEN` or `~/.agents/secrets/telegram.env` |
| `content` | `content-bot` | Separate bot token env var for editorial alerts (optional) |
| `ops` | `ops-bot` | Separate bot token env var for infrastructure alerts (optional) |

## Resolving Your Chat IDs

Keep your own personal DM and group chat IDs in local env/config rather than in the skill repo:

| Env Var / Role | Example Value | Type |
|---|---|---|
| `TELEGRAM_ADMIN_CHAT_ID` | `<YOUR_DM_CHAT_ID>` | DM |
| `TELEGRAM_CHAT_ID` | `<FEEDBACK_GROUP_CHAT_ID>` (e.g. `-1001234567890`) | Feedback Group |

## API Quick Reference

```text
# Send message to group
POST https://api.telegram.org/bot${TELEGRAM_BOT_TOKEN}/sendMessage
Body: {"chat_id": "<FEEDBACK_GROUP_CHAT_ID>", "text": "Hello", "disable_web_page_preview": true}

# Get updates (recent messages — use to discover a new group's chat ID)
GET https://api.telegram.org/bot${TELEGRAM_BOT_TOKEN}/getUpdates?limit=10

# Resolve new invite: add bot to group, send one message, then inspect getUpdates for chat.id
```

## Feedback Pipeline Defaults

| Key | Default / Source |
|---|---|
| `TELEGRAM_BOT_TOKEN` | Feedback bot token — load from env / CF Pages secrets, never hardcode in app |
| `TELEGRAM_CHAT_ID` | Target feedback group chat ID — set per project or shared org feedback group |
| `GITHUB_REPO` | **Per project** (`owner/repo`) — never hardcode in skill |
| `GITHUB_TOKEN` | GitHub PAT with `Issues: write` — load from env / CF Pages secrets |

Override `TELEGRAM_CHAT_ID` whenever a project should notify a dedicated group.
