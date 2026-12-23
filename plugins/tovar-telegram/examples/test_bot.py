"""Tests for bot.py with a fake Telegram. Nothing here uses the network or a real token."""
import io
import json
import unittest
import zipfile

from bot import Bot, StopPolling, unzip

TOKEN = "1:fake"
OWNER, STRANGER = 10, 99


class FakeTelegram:
    def __init__(self, updates=(), files=None, answers=None):
        self.updates, self.files, self.calls = list(updates), files or {}, []
        self.answers = answers or {}  # method -> list of ready answers, used first

    def __call__(self, url, payload=None, timeout=0, limit=0):
        last = url.rsplit("/", 1)[1]
        if "/file/" in url:
            self.calls.append(("download", last))
            return 200, self.files[last]
        self.calls.append((last, payload))
        if self.answers.get(last):
            answer = self.answers[last].pop(0)
            if isinstance(answer, BaseException):
                raise answer
            return answer.get("error_code", 200), json.dumps(answer).encode()
        result = {"getUpdates": [u for u in self.updates if u["update_id"] >= payload.get("offset", 0)],
                  "getMe": {"username": "fake_bot"},
                  "getFile": {"file_path": payload.get("file_id")}}.get(last, True)
        return 200, json.dumps({"ok": True, "result": result}).encode()

    def of(self, method):
        return [payload for name, payload in self.calls if name == method]

    def sent(self):
        return [payload["text"] for payload in self.of("sendMessage")]


def message(number, user=OWNER, chat="private", **content):
    return {"update_id": number, "message": {"message_id": number, "from": {"id": user},
                                             "chat": {"id": user, "type": chat}, **content}}


def press(number, user, data):
    chat = {"id": user, "type": "private"}
    return {"update_id": number, "callback_query": {"id": "q", "from": {"id": user}, "data": data,
                                                    "message": {"message_id": 1, "chat": chat}}}


def fail(code, **parameters):
    return {"ok": False, "error_code": code, "description": f"bad {TOKEN}", "parameters": parameters}


class BotTest(unittest.TestCase):
    def bot(self, *updates, **options):
        self.log, self.waits, self.fake = [], [], FakeTelegram(updates, **options)
        bot = Bot(TOKEN, {OWNER}, http=self.fake, log=self.log.append)
        bot.stop.wait = lambda seconds: self.waits.append(seconds)  # no real waiting
        return bot

    def test_answers_an_allowed_user(self):
        self.bot(message(5, text="/help@fake_bot")).poll_once()
        self.assertIn("Send me a PDF", self.fake.sent()[0])

    def test_strangers_groups_and_senderless_messages_get_nothing(self):
        no_sender = message(3, text="hi")
        del no_sender["message"]["from"]
        bot = self.bot(message(1, user=STRANGER, document={"file_id": "a"}), message(2, chat="group", text="hi"), no_sender)
        bot.poll_once()
        self.assertEqual([method for method, _ in self.fake.calls], ["getUpdates"])
        self.assertEqual(bot.offset, 4)

    def test_buttons_check_the_presser_and_unknown_data(self):
        self.bot(press(1, STRANGER, "ask:yes"), press(2, OWNER, "ask:yes"), press(3, OWNER, "other")).poll_once()
        self.assertEqual(self.fake.of("editMessageText"), [
            {"chat_id": OWNER, "message_id": 1, "text": "Going on.", "reply_markup": {"inline_keyboard": []}}])
        self.assertEqual([p["text"] for p in self.fake.of("answerCallbackQuery")], ["", "This button no longer works."])

    def test_a_failed_press_still_ends_the_progress_bar_and_says_so(self):
        bot = self.bot(press(1, OWNER, "ask:yes"))
        bot.reply_to_button = lambda *_: 1 / 0
        bot.poll_once()
        self.assertIn("went wrong", self.fake.of("answerCallbackQuery")[0]["text"])
        self.assertEqual(bot.offset, 2)

    def test_a_second_press_that_changes_nothing_is_fine(self):
        self.bot(press(1, OWNER, "ask:yes"), answers={"editMessageText": [fail(400)]}).poll_once()
        self.assertEqual(self.fake.of("answerCallbackQuery")[0]["text"], "")
        self.assertEqual(self.fake.sent(), [])

    def test_a_press_on_an_unreachable_message_gets_a_new_one(self):
        old = press(1, OWNER, "ask:yes")
        old["callback_query"]["message"]["date"] = 0
        self.bot(old).poll_once()
        self.assertEqual((self.fake.sent(), self.fake.of("editMessageText")), (["Going on."], []))

    def test_one_bad_message_does_not_stop_the_rest(self):
        bot = self.bot(message(1, text="boom"), message(2, text="/help"))
        real = bot.reply_to_text
        bot.reply_to_text = lambda chat, text: 1 / 0 if text == "boom" else real(chat, text)
        bot.poll_once()
        self.assertEqual(len(self.fake.sent()), 2)
        self.assertEqual(bot.offset, 3)

    def test_the_offset_moves_only_after_the_work(self):
        bot = self.bot(message(7, text="hi"))
        seen = []
        bot.reply_to_text = lambda chat, text: seen.append(bot.offset)
        bot.poll_once()
        self.assertEqual((seen, bot.offset), ([0], 8))

    def test_files_are_checked_by_size_and_content(self):
        self.bot(message(1, document={"file_id": "big", "file_size": 21 * 1024 * 1024}),
                 message(2, document={"file_id": "fake", "file_name": "a.pdf"}),
                 message(3, document={"file_id": "real"}), files={"fake": b"MZ", "real": b"%PDF-1.7"}).poll_once()
        self.assertEqual(self.fake.sent(),
                         ["That file is over 20 MB, the limit for bots.", "That is not a PDF.", "Got it, 8 bytes."])
        self.assertNotIn(("download", "big"), self.fake.calls)

    def test_a_long_answer_is_split(self):
        self.bot().say(OWNER, "x" * 5000)
        self.assertEqual([len(text) for text in self.fake.sent()], [4096, 904])

    def test_a_send_waits_as_told_then_tries_once_more(self):
        self.bot(answers={"sendMessage": [fail(429, retry_after=3)]}).say(OWNER, "hi")
        self.assertEqual((self.waits, self.fake.sent()), ([3], ["hi", "hi"]))

    def test_the_loop_backs_off_then_stops_and_confirms(self):
        bot = self.bot(answers={"getUpdates": [OSError(f"cannot open /bot{TOKEN}/"), fail(502), fail(429, retry_after=7),
                                               {"ok": True, "result": [message(4, text="/help")]}, StopPolling()]})
        bot.run()
        self.assertEqual(self.waits, [1, 2, 7])
        self.assertEqual(self.fake.calls[-1][1]["offset"], 5)
        self.assertNotIn(TOKEN, "\n".join(self.log))

    def test_no_network_at_the_start_is_waited_out(self):
        self.bot(answers={"getMe": [OSError("no network")], "getUpdates": [StopPolling()]}).run()
        self.assertEqual(self.waits, [1])
        self.assertIn("@fake_bot is running", self.log[-1])

    def test_a_bad_token_or_a_second_poller_ends_the_bot(self):
        for code in (401, 409):
            with self.assertRaises(SystemExit) as stopped:
                self.bot(answers={"getMe" if code == 401 else "getUpdates": [fail(code)]}).run()
            self.assertNotIn(TOKEN, str(stopped.exception))

    def test_the_stop_signal_leaves_a_poll_but_not_a_handler(self):
        bot = self.bot()
        bot.on_signal()
        self.assertTrue(bot.stop.is_set())
        bot.polling = True
        self.assertRaises(StopPolling, bot.on_signal)

    def test_a_zip_is_read_within_limits(self):
        def packed(*contents):
            target = io.BytesIO()
            with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as archive:
                for number, content in enumerate(contents):
                    archive.writestr(f"../../{number}", content)
            return target.getvalue()
        self.assertEqual(unzip(packed(b"a", b"b")), [b"a", b"b"])
        self.assertRaises(ValueError, unzip, packed(b"0" * 5000), max_total=1000)
        self.assertRaises(ValueError, unzip, packed(b"a", b"b", b"c"), max_files=2)


if __name__ == "__main__":
    unittest.main()
