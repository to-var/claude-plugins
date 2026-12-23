# Bot API facts

Checked on 2026-12-20 against the official pages. The newest version then was **Bot API 10.5** (November 22, 2026). Limits change: for anything that matters, open the page again.

Pages: [api](https://core.telegram.org/bots/api), [faq](https://core.telegram.org/bots/faq), [features](https://core.telegram.org/bots/features), [webhooks](https://core.telegram.org/bots/webhooks), [changelog](https://core.telegram.org/bots/api-changelog).

## Limits

| What | Limit | Page |
|---|---|---|
| Message text | 1 to 4096 characters, after formatting is parsed | [api](https://core.telegram.org/bots/api#sendmessage) |
| Caption | up to 1024 characters | [api](https://core.telegram.org/bots/api#senddocument) |
| File a bot can download | 20 MB. The link works for at least 1 hour | [api](https://core.telegram.org/bots/api#getfile) |
| File a bot can send | 50 MB, photos 10 MB | [api](https://core.telegram.org/bots/api#sending-files) |
| Button `callback_data` | 1 to 64 bytes | [api](https://core.telegram.org/bots/api#inlinekeyboardbutton) |
| Commands | 100, each 1 to 32 lowercase letters, digits or `_`, description up to 256 | [api](https://core.telegram.org/bots/api#botcommand) |
| Name, description, short description | 64, 512, 120 characters | [api](https://core.telegram.org/bots/api#setmyname) |
| Username | 5 to 32 characters, ends in `bot`, cannot be changed | [features](https://core.telegram.org/bots/features#creating-a-new-bot) |
| Sending, one chat | avoid more than 1 message per second | [faq](https://core.telegram.org/bots/faq#my-bot-is-hitting-limits-how-do-i-avoid-this) |
| Sending, one group | 20 messages per minute | [faq](https://core.telegram.org/bots/faq#my-bot-is-hitting-limits-how-do-i-avoid-this) |
| Sending, many chats | about 30 messages per second, unless paid broadcasts are on | [faq](https://core.telegram.org/bots/faq#my-bot-is-hitting-limits-how-do-i-avoid-this) |
| Deleting a message | only if sent less than 48 hours ago. In private chats a bot can delete the user's messages too | [api](https://core.telegram.org/bots/api#deletemessage) |
| Waiting updates | kept at most 24 hours, so a longer stop loses messages | [api](https://core.telegram.org/bots/api#getting-updates) |

## Getting updates

- Polling and webhook exclude each other: `getUpdates` does not work while a webhook is set. [api](https://core.telegram.org/bots/api#getupdates)
- An update counts as done when `getUpdates` is called with an `offset` above its `update_id`. One call gives up to 100. [api](https://core.telegram.org/bots/api#getupdates)
- A `timeout` above 0 makes it long polling. 0 is for tests only. [api](https://core.telegram.org/bots/api#getupdates)
- `allowed_updates` left out keeps the earlier setting. An empty list means all types except `chat_member`, `message_reaction` and `message_reaction_count`. [api](https://core.telegram.org/bots/api#getupdates)

## Webhooks

- HTTPS with TLS 1.2 or newer, on port 443, 80, 88 or 8443, over IPv4. Redirects are not followed, and the certificate name must match the domain. [webhooks](https://core.telegram.org/bots/webhooks), [faq](https://core.telegram.org/bots/faq)
- `secret_token`: 1 to 256 characters of `A-Z a-z 0-9 _ -`. It arrives in the header `X-Telegram-Bot-Api-Secret-Token`. [api](https://core.telegram.org/bots/api#setwebhook)
- An answer outside 2xx is sent again, then dropped "after a reasonable number of attempts". [api](https://core.telegram.org/bots/api#setwebhook)
- Requests come from 149.154.160.0/20 and 91.108.4.0/22. Use it as an extra filter, not in place of the secret. [webhooks](https://core.telegram.org/bots/webhooks)
- The FAQ still suggests the bot token in the URL path. Do not: URLs end up in logs. Use `secret_token`.

## Ids, groups and errors

- User and chat ids can be larger than 32 bits and have at most 52 significant bits. Store them as 64-bit integers. [api](https://core.telegram.org/bots/api#user)
- In groups, privacy mode is on by default: the bot sees commands meant for it and replies to it, not every message. Admin bots see all. [features](https://core.telegram.org/bots/features#privacy-mode)
- Errors have `ok: false`, `description`, `error_code`, and sometimes `parameters` with `retry_after` (seconds) or `migrate_to_chat_id` (a group that became a supergroup). The page says `error_code` may change its contents, so never depend on `description` text. [api](https://core.telegram.org/bots/api#making-requests)
- After a button press the app shows a progress bar until `answerCallbackQuery` is called. [api](https://core.telegram.org/bots/api#callbackquery)
- Secret chats are end-to-end encrypted. Other private chats are cloud chats: encrypted between the app and the server, and stored by Telegram. [telegram.org/faq](https://telegram.org/faq)

## Newer things worth knowing

- 10.5 added `setMySettings`: groups, privacy mode and inline mode can be changed through the API, not only in @BotFather. It also has a mode where button presses arrive with `inline_message_id` and no `message`, so do not assume `message` is there. [changelog](https://core.telegram.org/bots/api-changelog)
- A [local Bot API server](https://core.telegram.org/bots/api#using-a-local-bot-api-server) lifts the download limit, sends up to 2000 MB and takes plain HTTP webhooks. It is one more thing to run: suggest it only for big files.

## Not on the official pages

Seen in practice, not documented there. Check before you rely on it:

- how older Telegram apps show the newest controls, such as disabled buttons, colors and drafts
- which error codes mean what (the table in `troubleshoot.md`)
- limits on how often the name or description can be changed
- the `/revoke` command in @BotFather. The official page names `/token` for a leaked token
