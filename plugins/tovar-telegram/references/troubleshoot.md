# Troubleshooting

Start with `tg.py health`, the process list and the last log lines.

## By error

Telegram does not publish a list of codes. These are the usual meanings: read the `description` in the answer too.

| Error | Usual cause | Do |
|---|---|---|
| 401 Unauthorized | Wrong or replaced token, quotes or spaces in the variable, the process still has the old value | Check which variable the process really gets. Restart after a change. |
| 404 Not Found | Broken token or a wrong method name in the URL (`/bot<token>/method`) | Same as 401, then the method name. |
| 400 Bad Request | Wrong chat id, text empty or too long, broken formatting, an edit without a change (a second press, harmless) | The description says which. Escape or drop `parse_mode`. |
| 403 Forbidden | The user blocked the bot or never started it, or it was removed from the group | Stop sending to that chat. A user must press Start first. |
| 409 Conflict | Two pollers on one token, or polling while a webhook is set | See below. |
| 429 Too Many Requests | Sending too fast | Wait `retry_after` seconds, then slow down with one queue for all sends. Never retry at once. |
| 5xx or no connection | Telegram or the network | Back off and go on. |

## 409: who else is there?

1. `health` says "webhook": something set one. Decide which mode is wanted. To poll, delete the webhook (needs a yes).
2. No webhook: look for a second copy. An old process, a dev machine, two containers, a rolling deploy that overlaps, a reloader that starts the app twice, the same token in another project.
3. Cannot find it: replacing the token cuts the other one off, and tells you who it was when it breaks.

Fix the cause: one replica, stop the old one before the new one starts, and a separate bot for development.

## By symptom

| Symptom | Look at |
|---|---|
| No answer at all | Is the process running? Is the sender's id in the allow list (the log shows ignored ids)? Waiting updates rising means nobody reads them. |
| Waiting updates are 0, still no answer | Something reads them: a second copy, a handler that fails, or the allow list. |
| Answers some update types only | `allowed_updates` keeps its earlier value when it is left out. Set it every time. |
| No messages in a group | Privacy mode. Change it only if the bot needs every message, then add the bot to the group again. |
| The same message again and again | The offset does not move: a handler fails before it, or the offset is lost at restart. With a webhook: the route answers too late or not 2xx. |
| Messages lost after a stop | The offset moved before the work, waiting updates were dropped at start, or the stop was longer than 24 hours. |
| The button keeps loading | `answerCallbackQuery` is missing. |
| File download fails | Over 20 MB, or the link is older than an hour: call `getFile` again. |
| Stops after hours | No HTTP timeout, or an error outside the try. |

## Webhook gets nothing

`health` shows the last delivery error. Then, in this order:

1. The address answers from outside, over IPv4, on port 443, 80, 88 or 8443.
2. The certificate is valid, matches the name and sends its full chain.
3. No redirect (http to https, or a missing slash at the end).
4. A firewall, proxy or bot protection does not block Telegram.
5. The route answers 2xx fast. 401 from your own code: the secret on the host and the one in `setWebhook` differ. Set the webhook again with the right one.

An old error stays in the answer after the fix. Look at its time and at whether the waiting updates fall.
