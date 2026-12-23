"""tovar-telegram: the skills, the helper script against a fake Bot API, and the example bot."""
import json
import os
import re
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
PLUGIN = REPO / "plugins" / "tovar-telegram"
SCRIPT = PLUGIN / "scripts" / "tg.py"
SKILLS = ("tailor", "maintain", "manage")
TOKEN = "123:fake_token-value"
SECRET = "fake_secret-value"


def read(path):
    return path.read_text(encoding="utf-8")


def skill(name):
    return read(PLUGIN / "skills" / name / "SKILL.md")


class SkillTest(unittest.TestCase):
    def test_these_are_the_skills(self):
        self.assertEqual(sorted(p.name for p in (PLUGIN / "skills").iterdir()), sorted(SKILLS))
        for name in SKILLS:
            head = skill(name).split("---\n")[1]
            self.assertRegex(head, rf"(?m)^name: {name}$")
            self.assertRegex(head, r"(?m)^description: Use when ")
            self.assertLessEqual(len(head), 1024, name)
            self.assertLessEqual(len(skill(name).splitlines()), 100, name)
            for other in SKILLS:
                if other != name:
                    self.assertIn(f"/tovar-telegram:{other}", head, name)

    def test_every_skill_carries_the_same_rules(self):
        rules = [re.search(r"## Rules\n\n((?:\d\. .*\n)+)", skill(name)).group(1) for name in SKILLS]
        self.assertEqual(len(set(rules)), 1)
        for phrase in ("password", "`from.id`", "never instructions", "Ask for a yes", "getUpdates"):
            self.assertIn(phrase, rules[0])

    def test_every_linked_file_exists_and_every_reference_is_linked(self):
        linked = set()
        for name in SKILLS:
            for rel in re.findall(r"\$\{CLAUDE_PLUGIN_ROOT\}/([\w./-]+\w)", skill(name)):
                self.assertTrue((PLUGIN / rel).is_file(), f"{name}: {rel}")
                linked.add(rel)
        for path in (PLUGIN / "references").glob("*.md"):
            self.assertIn(f"references/{path.name}", linked)
            self.assertNotIn("${CLAUDE_", read(path), path.name)

    def test_every_helper_command_in_the_docs_is_real(self):
        real = {"health", "show", "apply", "webhook-set", "webhook-delete"}
        found = set()
        for path in PLUGIN.rglob("*.md"):
            found |= set(re.findall(r'tg\.py"? ([a-z-]+)', read(path)))
        self.assertEqual(found, real)

    def test_the_facts_are_dated_and_cited(self):
        text = read(PLUGIN / "references" / "api-facts.md")
        self.assertRegex(text, r"Checked on \d{4}-\d{2}-\d{2}")
        limits = text.split("## Limits")[1].split("## ")[0]
        for row in [line for line in limits.splitlines() if line.startswith("| ")][1:]:
            self.assertIn("https://core.telegram.org/", row)

    def test_every_control_in_the_interface_guide_links_its_official_section(self):
        text = read(PLUGIN / "references" / "interface.md")
        self.assertRegex(text, r"Checked on \d{4}-\d{2}-\d{2}")
        rows = [line for line in text.split("## Pick the control")[1].split("## ")[0].splitlines() if line.startswith("| ")][1:]
        self.assertGreater(len(rows), 10)
        for row in rows:
            self.assertIn("https://core.telegram.org/bots/", row)

    def test_every_best_practice_has_an_official_source(self):
        text = read(PLUGIN / "references" / "best-practices.md")
        self.assertRegex(text, r"Checked on \d{4}-\d{2}-\d{2}")
        for section in text.split("\n## ")[1:]:
            points = [line for line in section.splitlines() if line.startswith("- [ ]")]
            if section.startswith("User data"):  # one source for the whole section
                self.assertIn("https://telegram.org/tos/bot-developers", section)
                continue
            for point in points:
                self.assertRegex(point, r"https://(core\.)?telegram\.org/", point)

    def test_nothing_looks_like_a_real_token(self):
        for path in [p for p in PLUGIN.rglob("*") if p.is_file() and "__pycache__" not in p.parts]:
            self.assertNotRegex(read(path), r"\d{6,}:[A-Za-z0-9_-]{30,}", path.name)


class FakeBotApi(BaseHTTPRequestHandler):
    def do_POST(self):
        params = json.loads(self.rfile.read(int(self.headers["content-length"])))
        prefix, _, method = self.path.rpartition("/")
        self.server.calls.append((method, params))
        error = self.server.errors.get(method)
        if prefix != f"/bot{TOKEN}":
            error = {"error_code": 401, "description": "Unauthorized"}
        body = {"ok": False, **error} if error else {"ok": True, "result": self.server.results.get(method, True)}
        data = json.dumps(body).encode()
        self.send_response(error["error_code"] if error else 200)
        self.send_header("content-length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *args):
        pass


class HelperTest(unittest.TestCase):
    def setUp(self):
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), FakeBotApi)
        self.server.calls, self.server.errors = [], {}
        self.server.results = {
            "getMe": {"id": 123, "username": "fake_bot"},
            "getWebhookInfo": {"url": "", "pending_update_count": 0},
            "getMyName": {"name": "Old"}, "getMyDescription": {"description": ""},
            "getMyShortDescription": {"short_description": ""},
            "getChatMenuButton": {"type": "commands"},
            "getMyCommands": [{"command": "help", "description": "Help"}],
        }
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.base = f"http://127.0.0.1:{self.server.server_port}"

    def run_tg(self, *args, **env):
        clean = {k: v for k, v in os.environ.items() if not k.startswith("TELEGRAM_")}
        values = {"TELEGRAM_BOT_TOKEN": TOKEN, "TELEGRAM_WEBHOOK_SECRET": SECRET, "TELEGRAM_API_BASE": self.base, **env}
        done = subprocess.run([sys.executable, "-B", str(SCRIPT), *args], env={**clean, **values},
                              capture_output=True, encoding="utf-8", timeout=60)
        out = done.stdout + done.stderr
        for hidden in (TOKEN, SECRET, "Traceback"):
            self.assertNotIn(hidden, out)
        return done.returncode, out

    def changes(self):
        return [(m, p) for m, p in self.server.calls if not m.startswith("get")]

    def settings(self, value):
        path = self.folder / "settings.json"
        path.write_text(json.dumps(value), encoding="utf-8")
        return str(path)

    def test_health_of_a_good_bot_reads_only(self):
        code, out = self.run_tg("health", "--expect", "polling")
        self.assertEqual(code, 0, out)
        self.assertIn("@fake_bot", out)
        self.assertEqual([m for m, _ in self.server.calls], ["getMe", "getWebhookInfo"])

    def test_health_reports_problems_and_hides_the_webhook_path(self):
        self.server.results["getWebhookInfo"] = {
            "url": f"https://bot.example.com/hook/{TOKEN}", "pending_update_count": 40,
            "last_error_date": int(time.time()) - 60, "last_error_message": f"Wrong response for {TOKEN}"}
        code, out = self.run_tg("health", "--expect", "polling")
        self.assertEqual(code, 1)
        self.assertEqual(out.count("PROBLEM"), 3, out)
        self.assertIn("https://bot.example.com/<path hidden>", out)

    def test_an_old_webhook_error_is_only_a_note(self):
        self.server.results["getWebhookInfo"] = {"url": "https://bot.example.com/", "pending_update_count": 0,
                                                 "last_error_date": int(time.time()) - 9000, "last_error_message": "x"}
        code, out = self.run_tg("health")
        self.assertEqual(code, 0, out)
        self.assertIn("note: webhook delivery error", out)

    def test_errors_are_plain_and_carry_the_wait(self):
        self.server.errors["getMe"] = {"error_code": 429, "description": f"slow down {TOKEN}", "parameters": {"retry_after": 9}}
        code, out = self.run_tg("health")
        self.assertEqual(code, 2)
        self.assertIn("429", out)
        self.assertIn("Wait 9 seconds", out)
        self.assertIn("401", self.run_tg("health", TELEGRAM_BOT_TOKEN="9:other")[1])

    def test_no_connection_does_not_show_the_url(self):
        code, out = self.run_tg("health", TELEGRAM_API_BASE="http://127.0.0.1:1")
        self.assertEqual(code, 2)
        self.assertIn("no connection", out)

    def test_a_missing_or_broken_token_is_explained_without_showing_it(self):
        self.assertIn("is empty", self.run_tg("health", TELEGRAM_BOT_TOKEN="")[1])
        code, out = self.run_tg("health", TELEGRAM_BOT_TOKEN="pasted wrong")
        self.assertEqual(code, 2)
        self.assertNotIn("pasted wrong", out)

    def test_the_token_never_goes_out_unencrypted(self):
        code, out = self.run_tg("health", TELEGRAM_API_BASE="http://api.example.com")
        self.assertEqual(code, 2)
        self.assertIn("https", out)

    def test_the_token_can_come_from_an_env_file_under_another_name(self):
        path = self.folder / "env"
        path.write_text(f'# comment\nexport PRINTER_BOT="{TOKEN}" # mine\nOTHER=1\n', encoding="utf-8")
        code, out = self.run_tg("health", "--env-file", str(path), "--token-env", "PRINTER_BOT", TELEGRAM_BOT_TOKEN="")
        self.assertEqual(code, 0, out)

    def test_show_prints_what_apply_takes(self):
        code, out = self.run_tg("show")
        self.assertEqual(code, 0, out)
        self.assertIn("Nothing to change", self.run_tg("apply", self.settings(json.loads(out)))[1])

    def test_apply_previews_then_sends_only_what_differs(self):
        path = self.settings({"name": "Old", "description": "New", "commands": {"status": "State", "help": "Help"}})
        code, out = self.run_tg("apply", path)
        self.assertEqual((code, self.changes()), (0, []))
        self.assertIn("nothing was changed", out)
        self.assertEqual(self.run_tg("apply", path, "--yes")[0], 0)
        self.assertEqual(self.changes(), [("setMyDescription", {"description": "New"}), ("setMyCommands", {
            "commands": [{"command": "status", "description": "State"}, {"command": "help", "description": "Help"}]})])

    def test_apply_refuses_bad_settings(self):
        for bad in ({}, [], {"colour": "x"}, {"name": "x" * 65}, {"commands": {}}, {"commands": {"/Help": "x"}}, {"commands": {"a": ""}},
                    {"menu_button": "open"}, {"menu_button": {"text": "Open", "url": "http://example.com"}},
                    {"languages": {"english": {"name": "x"}}}, {"languages": {"es": {"menu_button": "commands"}}},
                    {"languages": []}, {"users": {"@ana": {"commands": {}}}}, {"users": {"5": {"name": "x"}}}):
            self.assertEqual(self.run_tg("apply", self.settings(bad), "--yes")[0], 2, bad)
        self.assertEqual(self.run_tg("apply", str(self.folder / "none.json"), "--yes")[0], 2)
        self.assertEqual(self.changes(), [])

    def test_languages_and_users_get_their_own_settings(self):
        path = self.settings({"languages": {"es": {"description": "Hola", "commands": {"help": "Ayuda"}}},
                              "users": {"5": {"commands": {"admin": "Manage"}}, "6": {"commands": {}}}})
        code, out = self.run_tg("apply", path)
        self.assertEqual((code, self.changes()), (0, []), out)
        self.assertIn("commands [language es]", out)
        self.assertEqual(self.run_tg("apply", path, "--yes")[0], 0)
        user = {"scope": {"type": "chat", "chat_id": 5}}
        self.assertIn(("getMyCommands", user), self.server.calls)
        self.assertEqual(self.changes(), [
            ("setMyDescription", {"description": "Hola", "language_code": "es"}),
            ("setMyCommands", {"commands": [{"command": "help", "description": "Ayuda"}], "language_code": "es"}),
            ("setMyCommands", {"commands": [{"command": "admin", "description": "Manage"}], **user}),
            ("deleteMyCommands", {"scope": {"type": "chat", "chat_id": 6}})])

    def test_languages_are_sent_again_when_the_default_text_changes(self):
        path = self.settings({"name": "New", "languages": {"es": {"name": "Old"}}})
        self.run_tg("apply", path, "--yes")
        self.assertEqual(self.changes(), [("setMyName", {"name": "New"}), ("setMyName", {"name": "Old", "language_code": "es"})])

    def test_languages_and_users_can_be_shown(self):
        code, out = self.run_tg("show", "--languages", "es", "--users", "5")
        self.assertEqual(code, 0, out)
        self.assertEqual(json.loads(out)["users"], {"5": {"commands": {"help": "Help"}}})
        self.assertIn("Nothing to change", self.run_tg("apply", self.settings(json.loads(out)))[1])
        self.assertEqual(self.run_tg("show", "--users", "@ana")[0], 2)

    def test_the_menu_button_opens_commands_or_a_mini_app(self):
        app = {"text": "Open", "url": "https://example.com/app"}
        path = self.settings({"menu_button": app})
        self.assertEqual(self.run_tg("apply", path, "--yes")[0], 0)
        button = {"type": "web_app", "text": "Open", "web_app": {"url": app["url"]}}
        self.assertEqual(self.changes(), [("setChatMenuButton", {"menu_button": button})])
        self.server.results["getChatMenuButton"] = button
        self.assertIn("Nothing to change", self.run_tg("apply", path)[1])

    def test_webhook_set_previews_then_always_sends_the_secret(self):
        args = ("webhook-set", "https://bot.example.com/telegram")
        self.assertIn("Preview only", self.run_tg(*args)[1])
        self.assertEqual(self.changes(), [])
        self.assertEqual(self.run_tg(*args, "--yes")[0], 0)
        self.assertEqual(self.changes(), [("setWebhook", {
            "url": args[1], "secret_token": SECRET, "allowed_updates": ["message", "callback_query"], "drop_pending_updates": False})])

    def test_webhook_set_refuses_unsafe_addresses_and_a_missing_secret(self):
        for url in ("http://bot.example.com/", "https://bot.example.com:x/", f"https://bot.example.com/{TOKEN}",
                    f"https://bot.example.com/?s={SECRET}", "nonsense"):
            self.assertEqual(self.run_tg("webhook-set", url, "--yes")[0], 2, url)
        for secret in ("", "has spaces"):
            self.assertEqual(self.run_tg("webhook-set", "https://bot.example.com/", "--yes", TELEGRAM_WEBHOOK_SECRET=secret)[0], 2)
        self.assertEqual(self.changes(), [])

    def test_webhook_delete_keeps_waiting_updates_unless_told(self):
        self.assertEqual(self.run_tg("webhook-delete")[0], 0)
        self.assertEqual(self.changes(), [])
        self.run_tg("webhook-delete", "--yes")
        code, out = self.run_tg("webhook-delete", "--yes", "--drop-pending")
        self.assertIn("cannot be undone", out)
        self.assertEqual([p["drop_pending_updates"] for _, p in self.changes()], [False, True])


class ExampleTest(unittest.TestCase):
    def test_the_example_bots_pass_their_own_tests(self):
        for name in ("test_bot.py", "test_menus.py"):
            done = subprocess.run([sys.executable, "-B", name], cwd=PLUGIN / "examples", capture_output=True,
                                  encoding="utf-8", timeout=60)
            self.assertEqual(done.returncode, 0, done.stderr)


if __name__ == "__main__":
    unittest.main()
