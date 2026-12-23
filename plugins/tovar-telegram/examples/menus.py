"""Menus on top of bot.py: settings, a list with pages, a delete that asks first, and a streamed answer.

Every screen is a function that returns (text, rows). A press edits the same message, so the chat stays clean.
Settings and items live in memory here. Use the project's own storage.
"""
import sys
import time

from bot import MAX_TEXT, Bot, TelegramError, main

PAGE = 5
MAX_DATA = 64  # bytes in callback_data
# setting -> (label, its values). The first value is the default.
SETTINGS = {
    "notify": ("Notifications", {"on": "On", "off": "Off"}),
    "length": ("Answers", {"short": "Short", "long": "Long"}),
}
MENU_HELP = "/list - your items\n/settings - change how I work\n/report - write a report\n/help - what I can do"


def button(text, *data, style=None):
    data = ":".join(str(part) for part in data)
    if len(data.encode()) > MAX_DATA:
        raise ValueError("callback_data is over 64 bytes: send an id and look the rest up")
    return {"text": text, "callback_data": data, **({"style": style} if style else {})}


def settings_screen(values):
    rows = []
    for key, (label, choices) in SETTINGS.items():
        names = list(choices)
        now = values.get(key, names[0])
        following = names[(names.index(now) + 1) % len(names)]
        # The button carries the new value, not "switch": the same press twice gives the same result.
        rows.append([button(f"{label}: {choices[now]}", "set", key, following)])
    return "Settings\nTap one to change it.", rows


def list_screen(items, page=0):
    if not items:
        return "Your list is empty.", []
    pages = (len(items) + PAGE - 1) // PAGE
    page = min(page, pages - 1)  # the last page can go away after a delete
    ids = list(items)[page * PAGE:(page + 1) * PAGE]
    rows = [[button(items[item][:40], "item", item, page)] for item in ids]
    if pages > 1:  # always three buttons, so they do not move under the finger
        off = {"disabled": {}}
        rows.append([button("‹ Back", "list", page - 1) if page else {"text": "‹ Back", **off},
                     {"text": f"{page + 1} of {pages}", **off},
                     button("Next ›", "list", page + 1) if page + 1 < pages else {"text": "Next ›", **off}])
    return f"Your items: {len(items)}", rows


def item_screen(name, item, page):
    return name, [[button("Delete", "drop", item, page, style="danger")], [button("‹ Back to the list", "list", page)]]


def confirm_screen(name, item, page):
    return f"Delete {name}? This cannot be undone.", [
        [button("Yes, delete", "dropped", item, page, style="danger"), button("Keep it", "item", item, page)]]


class MenuBot(Bot):
    def __init__(self, *args, items=None, clock=time.monotonic, **options):
        super().__init__(*args, **options)
        self.items = items if items is not None else {str(n): f"Item {n}" for n in range(1, 13)}
        self.settings, self.clock, self.drafts = {}, clock, 0

    def reply_to_text(self, chat, text):
        command = text.split()[0].split("@")[0].lower() if text.strip() else ""
        if command == "/settings":
            return self.show(chat, *settings_screen(self.settings.get(chat, {})))
        if command == "/list":
            return self.show(chat, *list_screen(self.items))
        if command == "/report":
            return self.stream(chat, (f"{name}: fine\n" for name in self.items.values()))
        return self.say(chat, MENU_HELP)

    def reply_to_button(self, chat, message_id, data):
        action, *rest = data.split(":")
        if action == "set" and len(rest) == 2 and rest[1] in SETTINGS.get(rest[0], ("", {}))[1]:
            self.settings.setdefault(chat, {})[rest[0]] = rest[1]
            self.show(chat, *settings_screen(self.settings[chat]), message_id)
            return "Saved"
        # Old or made-up data can arrive, so every part is checked.
        if not rest or not (rest[-1].isascii() and rest[-1].isdigit()):
            return "This button no longer works."
        page = int(rest[-1])
        if action == "list" and len(rest) == 1:
            self.show(chat, *list_screen(self.items, page), message_id)
            return None
        if action not in ("item", "drop", "dropped") or len(rest) != 2:
            return "This button no longer works."
        item, notice = rest[0], None
        if item not in self.items:
            screen, notice = list_screen(self.items, page), "That item is already gone."
        elif action == "item":
            screen = item_screen(self.items[item], item, page)
        elif action == "drop":
            screen = confirm_screen(self.items[item], item, page)
        else:
            notice = f"Deleted {self.items.pop(item)[:100]}"
            screen = list_screen(self.items, page)
        self.show(chat, *screen, message_id)
        return notice

    def stream(self, chat, parts):
        """Show text while it is made. A draft is only a preview, so the full text is sent at the end."""
        self.drafts += 1  # the same id makes Telegram animate the changes. It must not be 0
        text, shown = "", self.clock()
        drafting = self.draft(chat, "")  # an empty draft shows "Thinking…"
        for part in parts:
            text += part
            if drafting and self.clock() - shown >= 1:
                drafting, shown = self.draft(chat, text), self.clock()
        self.say(chat, text or "There is nothing to report.")

    def draft(self, chat, text):
        try:
            self.call("sendMessageDraft", chat_id=chat, draft_id=self.drafts, text=self.redact(text)[:MAX_TEXT])
            return True
        except (TelegramError, OSError) as error:
            self.log(f"no preview: {error}")  # the answer itself still comes
            return False


if __name__ == "__main__":
    sys.exit(main(MenuBot))
