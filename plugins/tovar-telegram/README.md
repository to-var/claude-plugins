# tovar-telegram

Telegram bots for any project and any language: make one, keep it healthy, and manage it.

## Install

```
claude plugin marketplace add to-var/claude-plugins
claude plugin install tovar-telegram@tovar
```

Then restart Claude Code. The helper script needs `python3`. The bots do not.

## Commands

| Command | What it does |
|---|---|
| `/tovar-telegram:tailor` | Fit a new bot into the project: purpose, users, screens and buttons, polling or webhook, commands, files, tests. Also adds features to a bot. |
| `/tovar-telegram:maintain` | Check and fix a bot: health, errors 401, 403, 409 and 429, webhook trouble, Bot API changes, a leaked token. |
| `/tovar-telegram:manage` | Name, description, commands menu (also per language and per user), menu button, allowed users, webhook, deployment, logs, several bots. |

You can also just ask, for example "my bot stopped answering".

## How it keeps you safe

- The token is a password. You put it in an env file yourself. Claude does not ask for it or show it.
- A new bot answers only the user ids you list, in private chats, unless you want a public one.
- Messages and files are treated as data, with limits on size and type.
- Sending to others, webhook changes, dropping messages, replacing a token and deploying wait for your yes.

This is guidance for Claude, not a guard. Normal Claude Code permissions still apply.

## The helper

```
python3 plugins/tovar-telegram/scripts/tg.py health --env-file .env --expect polling
python3 plugins/tovar-telegram/scripts/tg.py show --env-file .env
python3 plugins/tovar-telegram/scripts/tg.py apply bot-settings.json --env-file .env
python3 plugins/tovar-telegram/scripts/tg.py webhook-set https://example.com/telegram --env-file .env
python3 plugins/tovar-telegram/scripts/tg.py webhook-delete --env-file .env
```

It uses the standard library only, hides the token in everything it prints, and previews each change until you add `--yes`.

## What is inside

| Place | What is there |
|---|---|
| `references/` | Safety checklist, building, interface guide (which control for which job, with links to the official pages), Telegram's own best practices, troubleshooting, deploying, and Bot API facts with links and the date they were checked. |
| `examples/` | A small bot core with long polling, menus on top of it (settings, pages, confirmations, streaming), and tests against a fake Telegram. |

The plugin saves no data of its own.

## Develop

Run from the repository root. No test uses the real Telegram.

```
python3 -m unittest discover -s tests
claude plugin validate plugins/tovar-telegram
```

## License

MIT
