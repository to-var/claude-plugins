"""Check a Telegram bot and change its settings without showing its token.

Standard library only. Every change is a preview until --yes is added.

  tg.py health  [--expect polling|webhook] [--max-pending N]
  tg.py show                                  current settings as JSON
  tg.py apply <settings.json> [--yes]         send only the settings that differ
  tg.py webhook-set <https url> [--yes]       needs a secret in TELEGRAM_WEBHOOK_SECRET
  tg.py webhook-delete [--yes]

Every command takes --token-env NAME (default TELEGRAM_BOT_TOKEN) and --env-file PATH.
Exit codes: 0 fine, 1 health found a problem, 2 the command could not run.
"""
import argparse
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

OFFICIAL = "https://api.telegram.org"
PORTS = (443, 80, 88, 8443)
RECENT = 3600  # seconds: an older webhook error is a note, not a problem
TOKEN = re.compile(r"[0-9]+:[A-Za-z0-9_-]+")
SECRET = re.compile(r"[A-Za-z0-9_-]{1,256}")
COMMAND = re.compile(r"[a-z0-9_]{1,32}")
# setting -> (get method, set method, longest text)
TEXTS = {
    "name": ("getMyName", "setMyName", 64),
    "description": ("getMyDescription", "setMyDescription", 512),
    "short_description": ("getMyShortDescription", "setMyShortDescription", 120),
}


class Problem(Exception):
    """A message for the user. It never holds a secret."""


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def read_env_file(path):
    values = {}
    try:
        text = Path(path).read_text(encoding="utf-8-sig")
    except (OSError, UnicodeDecodeError):
        raise Problem(f"cannot read the env file {path}") from None
    for line in text.splitlines():
        line = line.strip()
        if line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        value = value.strip()
        if value[:1] in ("'", '"') and value.find(value[0], 1) > 0:
            value = value[1:value.find(value[0], 1)]
        else:
            value = re.split(r"\s+#", value)[0]
        values[key.removeprefix("export ").strip()] = value
    return values


class Api:
    def __init__(self, token, base):
        self.token, self.base = token, base
        self.secrets = [token]
        self.opener = urllib.request.build_opener(NoRedirect)

    def redact(self, text):
        for secret in self.secrets:
            text = text.replace(secret, "<hidden>").replace(urllib.parse.quote(secret, safe=""), "<hidden>")
        return text

    def call(self, method, params=None):
        request = urllib.request.Request(f"{self.base}/bot{self.token}/{method}",
                                         data=json.dumps(params or {}).encode(),
                                         headers={"content-type": "application/json"})
        try:
            with self.opener.open(request, timeout=20) as answer:
                body, status = answer.read(), answer.status
        except urllib.error.HTTPError as error:
            body, status = error.read(), error.code
        except OSError as error:
            raise Problem(f"{method}: no connection ({self.redact(str(getattr(error, 'reason', error)))})") from None
        try:
            data = json.loads(body)
        except ValueError:
            data = {}
        data = data if isinstance(data, dict) else {}
        if data.get("ok") is True:
            return data["result"]
        wait = (data.get("parameters") or {}).get("retry_after")
        raise Problem(f"{method}: error {data.get('error_code', status)}, "
                      f"{self.redact(str(data.get('description', 'the answer was not from the Bot API')))}"
                      + (f". Wait {wait} seconds before trying again" if wait else ""))


def connect(args):
    env = {**os.environ, **(read_env_file(args.env_file) if args.env_file else {})}
    token = env.get(args.token_env, "").strip()
    if not token:
        raise Problem(f"{args.token_env} is empty. Put the token there yourself, never in the chat")
    if not TOKEN.fullmatch(token):
        raise Problem(f"{args.token_env} does not look like a bot token (digits, a colon, then letters)")
    base = env.get("TELEGRAM_API_BASE", OFFICIAL).rstrip("/")
    url = urllib.parse.urlsplit(base)
    if url.scheme != "https" and not (url.scheme == "http" and url.hostname in ("127.0.0.1", "localhost", "::1")):
        raise Problem("TELEGRAM_API_BASE must use https, or http on this machine only")
    return Api(token, base), env


def where(url):
    """Scheme and host only: people put secrets in webhook paths."""
    parts = urllib.parse.urlsplit(url)
    port = f":{parts.port}" if parts.port else ""
    return f"{parts.scheme}://{parts.hostname}{port}" + ("/<path hidden>" if parts.path.strip("/") or parts.query else "")


def health(api, args, env):
    me, hook = api.call("getMe"), api.call("getWebhookInfo")
    problems, notes = [], []
    mode = "webhook" if hook.get("url") else "polling"
    pending = hook.get("pending_update_count", 0)
    print(f"Bot: @{me.get('username')} (id {me.get('id')})")
    print(f"Mode: {'webhook at ' + where(hook['url']) if mode == 'webhook' else 'no webhook, so it must poll'}")
    print(f"Waiting updates: {pending}")
    print(f"Update types: {', '.join(hook.get('allowed_updates') or ['default'])}")
    if args.expect and args.expect != mode:
        problems.append(f"expected {args.expect}, but the bot is set for {mode}")
    if pending > args.max_pending:
        problems.append(f"{pending} updates are waiting: the bot is stopped, stuck or slow")
    elif pending:
        notes.append("a few updates are waiting. Check again in a minute, the number should fall")
    for key, what in (("last_error_date", "webhook delivery error"), ("last_synchronization_error_date", "sync error")):
        if hook.get(key):
            age = max(0, int(time.time()) - hook[key])
            text = f"{what} {age // 60} minutes ago"
            if key == "last_error_date":
                text += f": {api.redact(hook.get('last_error_message', 'no message'))}"
            (problems if age < RECENT else notes).append(text)
    if me.get("can_join_groups"):
        notes.append("anyone can add this bot to a group. Turn that off if it is for private chats only")
    if me.get("can_read_all_group_messages"):
        notes.append("group privacy mode is off: the bot sees every message in its groups")
    for label, lines in (("PROBLEM", problems), ("note", notes)):
        for line in lines:
            print(f"{label}: {line}")
    print("This checks Telegram's side only. Check the bot's process and its log too.")
    return 1 if problems else 0


def current(api):
    now = {key: api.call(get)[key] for key, (get, _, _) in TEXTS.items()}
    now["commands"] = {c["command"]: c["description"] for c in api.call("getMyCommands")}
    return now


def show(api, args, env):
    print(json.dumps(current(api), indent=2, ensure_ascii=False))
    return 0


def read_settings(path):
    try:
        wanted = json.loads(Path(path).read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        raise Problem(f"{path} is missing or is not valid JSON") from None
    if not isinstance(wanted, dict) or not wanted:
        raise Problem("the settings must be a JSON object with at least one setting")
    errors = [f"unknown setting '{key}'" for key in wanted if key not in TEXTS and key != "commands"]
    for key, (_, _, longest) in TEXTS.items():
        if key in wanted and (not isinstance(wanted[key], str) or len(wanted[key]) > longest):
            errors.append(f"{key} must be text of at most {longest} characters")
    commands = wanted.get("commands", {"ok": "ok"})
    if not isinstance(commands, dict) or not 1 <= len(commands) <= 100:
        errors.append("commands must be an object with 1 to 100 entries, command to description")
    else:
        for name, text in commands.items():
            if not COMMAND.fullmatch(name):
                errors.append(f"command '{name}' may hold 1 to 32 lowercase letters, digits and underscores, no slash")
            if not isinstance(text, str) or not 1 <= len(text) <= 256:
                errors.append(f"the description of '{name}' must be 1 to 256 characters")
    if errors:
        raise Problem("; ".join(errors))
    return wanted


def finish(args, done):
    print(done if args.yes else "Preview only, nothing was changed. Add --yes to do it.")
    return 0


def apply(api, args, env):
    wanted, now = read_settings(args.file), current(api)
    # Commands compare as lists too: their order is the order of the menu.
    changes = [k for k in wanted if wanted[k] != now[k] or (k == "commands" and list(wanted[k]) != list(now[k]))]
    if not changes:
        print("Nothing to change.")
        return 0
    for key in changes:
        print(f"{key}:\n  now: {json.dumps(now[key], ensure_ascii=False)}\n  new: {json.dumps(wanted[key], ensure_ascii=False)}")
    if args.yes:
        for key in changes:
            if key == "commands":
                api.call("setMyCommands", {"commands": [{"command": c, "description": d} for c, d in wanted[key].items()]})
            else:
                api.call(TEXTS[key][1], {key: wanted[key]})
            print(f"Changed {key}.")
    return finish(args, "Done.")


def before_webhook_change(api, args):
    hook = api.call("getWebhookInfo")
    print(f"Now: {'webhook at ' + where(hook['url']) if hook.get('url') else 'no webhook'}, "
          f"{hook.get('pending_update_count', 0)} updates waiting")
    if args.drop_pending:
        print("The waiting updates will be DELETED. This cannot be undone.")


def webhook_set(api, args, env):
    secret = env.get(args.secret_env, "").strip()
    if not SECRET.fullmatch(secret):
        raise Problem(f"{args.secret_env} must hold 1 to 256 letters, digits, _ or - "
                      "(use a long random value), so the bot can tell Telegram from others")
    api.secrets.append(secret)
    try:
        url = urllib.parse.urlsplit(args.url)
        port = url.port or 443
    except ValueError:
        raise Problem("the webhook URL is not valid") from None
    if url.scheme != "https" or not url.hostname:
        raise Problem("the webhook URL must start with https://")
    plain = urllib.parse.unquote(args.url)
    if api.token in plain or secret in plain:
        raise Problem("the webhook URL holds the token or the secret. URLs end up in logs, use a plain path")
    if api.base == OFFICIAL and port not in PORTS:
        raise Problem(f"Telegram only calls ports {', '.join(map(str, PORTS))}")
    types = [t.strip() for t in args.allowed_updates.split(",") if t.strip()]
    if not types:
        raise Problem("--allowed-updates needs at least one update type")
    before_webhook_change(api, args)
    print(f"New: webhook at {where(args.url)}, update types {', '.join(types)}, with a secret token")
    print("A bot that polls with this token stops getting updates.")
    if args.yes:
        api.call("setWebhook", {"url": args.url, "secret_token": secret, "allowed_updates": types,
                                "drop_pending_updates": args.drop_pending})
    return finish(args, "Webhook set. Send the bot a message, then run health.")


def webhook_delete(api, args, env):
    before_webhook_change(api, args)
    print("New: no webhook. The bot must poll to get updates.")
    if args.yes:
        api.call("deleteWebhook", {"drop_pending_updates": args.drop_pending})
    return finish(args, "Webhook deleted.")


def parse(argv):
    shared = argparse.ArgumentParser(add_help=False)
    shared.add_argument("--token-env", default="TELEGRAM_BOT_TOKEN", help="the variable that holds the token")
    shared.add_argument("--env-file", help="read variables from this file too")
    change = argparse.ArgumentParser(add_help=False)
    change.add_argument("--yes", action="store_true", help="make the change (without it: preview)")
    drop = argparse.ArgumentParser(add_help=False)
    drop.add_argument("--drop-pending", action="store_true", help="delete the updates that are waiting")
    parser = argparse.ArgumentParser(description="Check a Telegram bot and change its settings.")
    commands = parser.add_subparsers(dest="action", required=True)
    one = commands.add_parser("health", parents=[shared])
    one.add_argument("--expect", choices=("polling", "webhook"))
    one.add_argument("--max-pending", type=int, default=10)
    one.set_defaults(run=health)
    commands.add_parser("show", parents=[shared]).set_defaults(run=show)
    one = commands.add_parser("apply", parents=[shared, change])
    one.add_argument("file")
    one.set_defaults(run=apply)
    one = commands.add_parser("webhook-set", parents=[shared, change, drop])
    one.add_argument("url")
    one.add_argument("--secret-env", default="TELEGRAM_WEBHOOK_SECRET")
    one.add_argument("--allowed-updates", default="message,callback_query")
    one.set_defaults(run=webhook_set)
    commands.add_parser("webhook-delete", parents=[shared, change, drop]).set_defaults(run=webhook_delete)
    return parser.parse_args(argv)


def main(argv=None):
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="replace")
    args = parse(argv)
    try:
        api, env = connect(args)
        return args.run(api, args, env)
    except Problem as error:
        print(f"Error: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
