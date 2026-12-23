"""A small Telegram bot core with long polling. Copy it, or port it to the project's language.

Standard library only. Set TELEGRAM_BOT_TOKEN and TELEGRAM_ALLOWED_USERS (numeric ids, comma separated).
Put the project's own work in reply_to_text, reply_to_file and reply_to_button.
menus.py builds on it: settings, pages, confirmations and streamed answers.
"""
import io
import json
import os
import signal
import sys
import threading
import urllib.error
import urllib.request
import zipfile

API = "https://api.telegram.org"
MAX_DOWNLOAD = 20 * 1024 * 1024  # the cloud Bot API serves files up to 20 MB
MAX_TEXT = 4096
HELP = "Send me a PDF.\n/help - what I can do"


class TelegramError(Exception):
    def __init__(self, message, code=0, retry_after=0):
        super().__init__(message)
        self.code, self.retry_after = code, retry_after


class StopPolling(BaseException):
    """Raised by the stop signal to leave a long poll at once."""


def http(url, payload=None, timeout=70, limit=MAX_DOWNLOAD):
    """The only function that touches the network, so tests can pass a fake one."""
    data = None if payload is None else json.dumps(payload).encode()
    request = urllib.request.Request(url, data=data, headers={"content-type": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as answer:
            return answer.status, answer.read(limit + 1)
    except urllib.error.HTTPError as error:
        return error.code, error.read(limit + 1)


def unzip(data, max_files=20, max_total=50 * 1024 * 1024):
    """Contents of a ZIP, in memory. Counts real bytes, because the sizes in a ZIP can lie."""
    files, total = [], 0
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        members = [m for m in archive.infolist() if not m.is_dir()]
        if len(members) > max_files:
            raise ValueError(f"more than {max_files} files in the ZIP")
        for member in members:
            with archive.open(member) as source:
                content = source.read(max_total - total + 1)
            total += len(content)
            if total > max_total:
                raise ValueError("the ZIP is too big when opened")
            files.append(content)  # the name inside the ZIP is never used as a path
    return files


class Bot:
    def __init__(self, token, allowed, http=http, log=print):
        if not token:
            raise ValueError("TELEGRAM_BOT_TOKEN is not set")
        self.token, self.allowed, self.http = token, set(allowed), http
        self.log = lambda text: log(self.redact(text))
        self.stop = threading.Event()
        self.polling = False
        self.offset = 0

    def redact(self, text):
        # The token is part of every URL, so any error text can hold it.
        return str(text).replace(self.token, "<token>")

    def call(self, method, _timeout=30, **params):
        for attempt in (1, 2):
            status, body = self.http(f"{API}/bot{self.token}/{method}", params, _timeout)
            try:
                data = json.loads(body)
            except ValueError:
                data = {}
            if data.get("ok"):
                return data["result"]
            wait = (data.get("parameters") or {}).get("retry_after", 0)
            if attempt == 1 and 0 < wait <= 30 and method != "getUpdates" and not self.stop.wait(wait):
                continue  # told to wait a short time: wait, then try once more
            raise TelegramError(f"{method}: {data.get('description', status)}", data.get("error_code", status), wait)

    def say(self, chat, text, **extra):
        text = self.redact(text)
        for start in range(0, len(text), MAX_TEXT):
            self.call("sendMessage", chat_id=chat, text=text[start:start + MAX_TEXT], **extra)

    def show(self, chat, text, rows=(), message_id=None):
        """One screen: text with inline buttons. With a message_id it replaces that screen in place."""
        screen = {"chat_id": chat, "text": self.redact(text)[:MAX_TEXT], "reply_markup": {"inline_keyboard": list(rows)}}
        if not message_id:
            return self.call("sendMessage", **screen)
        try:
            return self.call("editMessageText", message_id=message_id, **screen)
        except TelegramError as error:
            if error.code != 400:
                raise
            self.log(f"screen not changed: {error}")  # usual cause: a second press, so it shows this already

    def download(self, file_id):
        path = self.call("getFile", file_id=file_id)["file_path"]
        status, data = self.http(f"{API}/file/bot{self.token}/{path}", None, 120)
        if status != 200:
            raise TelegramError(f"download failed: {status}", status)
        if len(data) > MAX_DOWNLOAD:
            raise ValueError("the file is too big")
        return data

    # The loop

    def run(self):
        wait, name = 1, None
        try:
            while not self.stop.is_set():
                try:
                    if not name:
                        name = self.call("getMe")["username"]
                        self.log(f"@{name} is running for {len(self.allowed)} user(s)")
                    self.poll_once(50)
                    wait = 1
                except (TelegramError, OSError) as error:
                    code = getattr(error, "code", 0)
                    if code in (401, 404):
                        raise SystemExit("Telegram refused the token. Check TELEGRAM_BOT_TOKEN.")
                    if code == 409:
                        raise SystemExit(self.redact(f"Another poller or a webhook uses this token: {error}"))
                    self.log(f"connection problem: {error}")
                    self.stop.wait(getattr(error, "retry_after", 0) or wait)
                    wait = min(wait * 2, 60)
        except StopPolling:
            pass
        self.confirm()

    def poll_once(self, timeout=0):
        self.polling = True
        try:
            updates = self.call("getUpdates", timeout + 15, offset=self.offset, timeout=timeout,
                                allowed_updates=["message", "callback_query"])
        finally:
            self.polling = False
        for update in updates:
            if self.stop.is_set():
                return
            try:
                self.handle(update)
            except Exception as error:  # one bad message must not stop the bot
                self.log(f"update {update['update_id']} failed: {type(error).__name__}: {error}")
                self.apologize(update)
            # Only now is it done. A crash before this line means Telegram sends it again.
            self.offset = update["update_id"] + 1

    def confirm(self):
        """Tell Telegram what is done, so a restart does not repeat the last message."""
        if self.offset:
            try:
                self.call("getUpdates", 10, offset=self.offset, timeout=0, limit=1)
            except (TelegramError, OSError) as error:
                self.log(f"could not confirm the last update: {error}")

    def on_signal(self, *_):
        self.stop.set()
        if self.polling:
            raise StopPolling  # safe: unconfirmed updates come again

    # One update

    def is_allowed(self, sender, chat):
        return sender.get("id") in self.allowed and chat.get("type") == "private"

    def handle(self, update):
        button = update.get("callback_query")
        message = (button or {}).get("message") or update.get("message") or {}
        sender, chat = (button or message).get("from", {}), message.get("chat", {})
        if not self.is_allowed(sender, chat):
            self.log(f"ignored user id {sender.get('id')}")  # no answer, no download
            return
        if button:
            # date 0 marks a message the bot can no longer reach, so the answer needs a new one
            message_id = None if message.get("date") == 0 else message.get("message_id")
            notice = "Something went wrong. The details are in the log."
            try:
                notice = self.reply_to_button(chat["id"], message_id, button.get("data", "")) or ""
            finally:  # always, because this ends the button's progress bar
                self.call("answerCallbackQuery", callback_query_id=button["id"], text=notice)
        elif "document" in message:
            self.reply_to_file(chat["id"], message["document"])
        else:
            self.reply_to_text(chat["id"], message.get("text", ""))

    def apologize(self, update):
        message = update.get("message")
        if message:  # handle() raised, so this sender passed the allow list
            try:
                self.say(message["chat"]["id"], "Something went wrong. The details are in the log.")
            except (TelegramError, OSError) as error:
                self.log(f"could not answer: {error}")

    # The project's part

    def reply_to_text(self, chat, text):
        command = text.split()[0].split("@")[0].lower() if text.strip() else ""
        if command == "/ask":
            buttons = [[{"text": "Yes", "callback_data": "ask:yes"}, {"text": "No", "callback_data": "ask:no"}]]
            return self.show(chat, "Go on?", buttons)
        return self.say(chat, HELP)

    def reply_to_button(self, chat, message_id, data):
        """Returns a short notice (up to 200 characters) that shows over the chat, or nothing."""
        answers = {"ask:yes": "Going on.", "ask:no": "Stopped."}
        if data not in answers:
            return "This button no longer works."
        self.show(chat, answers[data], message_id=message_id)  # no rows: the buttons go away

    def reply_to_file(self, chat, document):
        if document.get("file_size", 0) > MAX_DOWNLOAD:
            return self.say(chat, "That file is over 20 MB, the limit for bots.")
        data = self.download(document["file_id"])
        if not data.startswith(b"%PDF-"):  # the content decides, not the name
            return self.say(chat, "That is not a PDF.")
        return self.say(chat, f"Got it, {len(data)} bytes.")


def main(kind=Bot):
    allowed = {int(part) for part in os.environ.get("TELEGRAM_ALLOWED_USERS", "").split(",") if part.strip()}
    bot = kind(os.environ.get("TELEGRAM_BOT_TOKEN", ""), allowed, log=lambda text: print(text, flush=True))
    signal.signal(signal.SIGTERM, bot.on_signal)
    signal.signal(signal.SIGINT, bot.on_signal)
    bot.run()


if __name__ == "__main__":
    sys.exit(main())
