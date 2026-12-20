# Deploying

Follow the project's own way first. Show files and commands, get a yes, then run them. `<...>` is for you to fill in.

## Always

- One running copy per token when polling: one replica, and stop the old one before the new one starts.
- Start again after a crash, with a pause. Do not restart forever on a wrong token.
- The token reaches the process as an environment variable from a file or the host's secret store, put there by the user.
- Its own user, without root, and write access to its data folder only.
- A home server that polls needs no open port, only outgoing HTTPS.

## systemd

```ini
[Unit]
Description=<bot> Telegram bot
Wants=network-online.target
After=network-online.target
StartLimitIntervalSec=300
StartLimitBurst=5

[Service]
User=<bot-user>
WorkingDirectory=<app folder>
EnvironmentFile=/etc/<bot>/env
ExecStart=<command that starts the bot>
Restart=on-failure
RestartSec=10
TimeoutStopSec=60
NoNewPrivileges=true
ProtectSystem=strict
ProtectHome=true
PrivateTmp=true
StateDirectory=<bot>

[Install]
WantedBy=multi-user.target
```

The env file belongs to root with mode 600: systemd reads it before it changes user. `ProtectHome` hides `/home`, so keep the app elsewhere or drop that line. `StateDirectory` makes `/var/lib/<bot>`, the writable folder. `TimeoutStopSec` must be longer than the slowest message.

Check with `systemd-analyze verify <file>`, then `systemctl enable --now <bot>`. Look at `systemctl status <bot>` and `journalctl -u <bot> -n 50`.

## Container

- Pass the token with an env file or a secret when it runs. Never `ENV` or `ARG` in the image, and put the env file in `.dockerignore`.
- Run as a normal user, mount a volume for data, set a restart policy.
- Start the program directly (`CMD ["program", "arg"]`), so that it gets SIGTERM. A shell in between can swallow it.
- One replica. Use the "recreate" strategy, not a rolling one.
- `docker inspect` and `docker compose config` print environment values. Do not run them where the output is shared or comes into the chat.

## Webhook host

1. Deploy the route with the secret check. A request without the secret must get 401.
2. The user sets `TELEGRAM_BOT_TOKEN`, `TELEGRAM_WEBHOOK_SECRET` and the allow list in the host's secret store.
3. Stop any poller on this token.
4. `tg.py webhook-set`, preview, yes, `--yes`.
5. The user sends a message, then run `tg.py health --expect webhook`.

Preview deployments must not set the webhook of the live bot. To go back: `webhook-delete`, then start the poller.

## Logs

Log per update: the `update_id`, the user id, the command or file type, the result and the time it took. No message text, no token, no file URL. Limit the size or age (journald does, for Docker set `max-size` and `max-file`).

When you read logs, take the last lines you need, and pass them through a filter first:

```
journalctl -u <bot> -n 100 --no-pager | sed -E 's/[0-9]{6,}:[A-Za-z0-9_-]{30,}/<token>/g'
```

If the filter hits something, the redaction in the bot is broken and the token is burned.

## Watching

`tg.py health` ends with 1 on a problem, so cron or a timer can run it and alert. Send the alert some other way than through the same bot. A poller that hangs shows up as waiting updates that rise.

## Several bots

| Keep apart | How |
|---|---|
| Tokens | One env file per bot, or names such as `PRINTER_BOT_TOKEN`. Never the same token in two projects. |
| Live and test | Two bots. Development never uses the live token. |
| Processes | One service per bot, named after it. |
| Settings | One `bot-settings.json` in each project. |

If the user wants an overview, keep a list of bot username, project, host, mode and the name of the variable. No tokens in it.
