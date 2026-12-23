"""Tests for menus.py with the fake Telegram from test_bot.py."""
import unittest

from menus import PAGE, MenuBot, button, list_screen
from test_bot import OWNER, STRANGER, TOKEN, FakeTelegram, fail, message, press


def buttons(payload):
    return [b for row in payload["reply_markup"]["inline_keyboard"] for b in row]


class MenuTest(unittest.TestCase):
    def bot(self, *updates, items=None, **options):
        self.log, self.now, self.fake = [], 0, FakeTelegram(updates, **options)
        return MenuBot(TOKEN, {OWNER}, http=self.fake, log=self.log.append, items=items, clock=lambda: self.now)

    def notices(self):
        return [p["text"] for p in self.fake.of("answerCallbackQuery")]

    def screens(self):
        return self.fake.of("editMessageText")

    def test_a_setting_changes_in_the_same_message(self):
        bot = self.bot(message(1, text="/settings"), press(2, OWNER, "set:notify:off"))
        bot.poll_once()
        self.assertEqual(buttons(self.fake.of("sendMessage")[0])[0],
                         {"text": "Notifications: On", "callback_data": "set:notify:off"})
        self.assertEqual(buttons(self.screens()[0])[0], {"text": "Notifications: Off", "callback_data": "set:notify:on"})
        self.assertEqual((self.notices(), len(self.fake.sent())), (["Saved"], 1))

    def test_the_same_press_twice_gives_the_same_setting(self):
        bot = self.bot(press(1, OWNER, "set:notify:off"), press(2, OWNER, "set:notify:off"))
        bot.poll_once()
        self.assertEqual(bot.settings[OWNER], {"notify": "off"})

    def test_pages_cover_every_item_once_and_stop_at_the_ends(self):
        items = {str(n): f"Item {n}" for n in range(PAGE * 2 + 1)}
        seen = []
        for page in range(3):
            rows = list_screen(items, page)[1]
            seen += [row[0]["callback_data"].split(":")[1] for row in rows[:-1]]
            back, count, forward = rows[-1]
            self.assertEqual(count["text"], f"{page + 1} of 3")
            self.assertEqual(("disabled" in back, "disabled" in forward), (page == 0, page == 2))
        self.assertEqual(seen, list(items))
        self.assertEqual(list_screen(items, 99), list_screen(items, 2))

    def test_one_page_has_no_page_buttons_and_an_empty_list_says_so(self):
        self.assertEqual(len(list_screen({"1": "One"})[1]), 1)
        self.assertEqual(list_screen({}), ("Your list is empty.", []))

    def test_delete_asks_first_then_shows_the_list(self):
        bot = self.bot(press(1, OWNER, "drop:1:0"), items={"1": "One", "2": "Two"})
        bot.poll_once()
        self.assertIn("1", bot.items)
        yes, keep = buttons(self.screens()[0])
        self.assertEqual((yes["style"], keep["callback_data"]), ("danger", "item:1:0"))
        self.fake.updates = [press(2, OWNER, yes["callback_data"]), press(3, OWNER, yes["callback_data"])]
        bot.poll_once()
        self.assertEqual(bot.items, {"2": "Two"})
        self.assertEqual(self.notices(), ["", "Deleted One", "That item is already gone."])
        self.assertEqual(self.screens()[-1]["text"], "Your items: 1")

    def test_a_stranger_cannot_press(self):
        bot = self.bot(press(1, STRANGER, "dropped:1:0"))
        bot.poll_once()
        self.assertIn("1", bot.items)
        self.assertEqual([method for method, _ in self.fake.calls], ["getUpdates"])

    def test_old_or_made_up_data_changes_nothing(self):
        bad = ["", "set", "set:notify:maybe", "set:x:on", "list", "list:-1", "list:x", "list:²", "drop:1", "dropped:0", "x:1:0", "list:1:0"]
        bot = self.bot(*[press(n, OWNER, data) for n, data in enumerate(bad, 1)])
        before = dict(bot.items)
        bot.poll_once()
        self.assertEqual(self.notices(), ["This button no longer works."] * len(bad))
        self.assertEqual((bot.items, bot.settings, self.screens()), (before, {}, []))

    def test_button_data_over_the_limit_is_refused(self):
        self.assertEqual(button("a", "x" * 64)["callback_data"], "x" * 64)
        self.assertRaises(ValueError, button, "a", "é" * 33)

    def test_an_answer_streams_then_is_sent_in_full(self):
        bot = self.bot()

        def parts():
            for part in ("a", "b", "c"):
                self.now += 0.6
                yield part
        bot.stream(OWNER, parts())
        drafts = self.fake.of("sendMessageDraft")
        self.assertEqual([d["text"] for d in drafts], ["", "ab"])  # at most one a second
        self.assertEqual({d["draft_id"] for d in drafts}, {1})
        self.assertEqual(self.fake.sent(), ["abc"])

    def test_a_refused_preview_does_not_lose_the_answer(self):
        bot = self.bot(answers={"sendMessageDraft": [fail(400)]})
        bot.stream(OWNER, ["a", "b"])
        self.assertEqual((len(self.fake.of("sendMessageDraft")), self.fake.sent()), (1, ["ab"]))
        self.assertNotIn(TOKEN, "\n".join(self.log))


if __name__ == "__main__":
    unittest.main()
