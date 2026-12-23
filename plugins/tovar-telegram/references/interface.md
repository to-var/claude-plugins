# Interface

How to make a bot that feels like an app, not a command line. Checked on 2026-12-23 against the official pages, with Bot API 10.5 as the newest version. The interface changes often: **open the linked section before you use a control**, and prefer it over this file when they differ.

Overview: [bots](https://core.telegram.org/bots), [features](https://core.telegram.org/bots/features). What Telegram recommends is in `best-practices.md`, the rules below are the plugin's own. Working code: `examples/menus.py`, tested in `examples/test_menus.py`.

## Pick the control by the job

| Job | Use | Official section |
|---|---|---|
| Start, help, the main actions | Commands and the menu button | [commands](https://core.telegram.org/bots/features#commands) |
| Choose, switch a setting, move through pages | Inline buttons, and edit the same message | [inline keyboards](https://core.telegram.org/bots/features#inline-keyboards) |
| Answer a question with a few usual replies | Reply keyboard, `one_time_keyboard` | [keyboards](https://core.telegram.org/bots/features#keyboards) |
| Give a contact, a location, a user or a chat | Reply keyboard with `request_contact`, `request_location`, `request_users` or `request_chat` | [KeyboardButton](https://core.telegram.org/bots/api#keyboardbutton) |
| Copy a code or an address | Inline button with `copy_text` (up to 256 characters) | [CopyTextButton](https://core.telegram.org/bots/api#copytextbutton) |
| Confirm a small change | The `text` of `answerCallbackQuery` (up to 200 characters), no new message | [answerCallbackQuery](https://core.telegram.org/bots/api#answercallbackquery) |
| Show text while it is made | `sendMessageDraft`, then `sendMessage` | [streaming replies](https://core.telegram.org/bots/features#streaming-replies) |
| A report with headings or a table | `sendRichMessage` | [rich messages](https://core.telegram.org/bots/api#rich-messages) |
| Open the bot with a value from a link or QR code | `t.me/<bot>?start=<value>` (up to 64 characters) | [deep linking](https://core.telegram.org/bots/features#deep-linking) |
| Answer one person inside a group | Ephemeral message | [ephemeral messages](https://core.telegram.org/bots/features#ephemeral-messages) |
| Use the bot from any chat | Inline mode | [inline requests](https://core.telegram.org/bots/features#inline-requests) |
| Separate long conversations | Topics in private chats | [topics](https://core.telegram.org/bots/features#topics-in-private-chats) |
| A form with many fields, a map, a chart, a cart | Mini App | [Mini Apps](https://core.telegram.org/bots/webapps) |

Take the first one that does the job. A Mini App is a separate web app with hosting, login checks and its own tests: suggest it only when buttons cannot do it.

## Plan the screens first

Before code, show the user a small map: each screen, its text, its buttons, and where each button goes. For example:

```
/list -> Your items [Item 1] [Item 2] [‹ Back | 1 of 3 | Next ›]
  Item 1 -> [Delete] [‹ Back to the list]
    Delete -> Delete Item 1? [Yes, delete] [Keep it]
```

## Rules for a smooth feel

1. **Edit, do not send.** A press changes the message it belongs to. A new message is for new information only.
2. **Answer every press**, also when nothing changed. The button shows progress until then. If the work is slow, answer first and show the progress in the message.
3. **Every screen has a way back.** No dead ends.
4. **Ask before anything that cannot be undone**, with the name of the thing in the question.
5. **Buttons hold still.** Keep the row in place between pages and use `"disabled": {}` where there is no next page.
6. **Say what happens.** "Delete", not "OK". One or two words, 1 to 3 buttons in a row.
7. **Color has a meaning.** `style` is `danger`, `success` or `primary`. At most one colored button on a screen, and `danger` only for deleting.
8. **Never ask for typing when a tap will do.** When typing is needed, set `input_field_placeholder` to an example.
9. **An empty list says what to do next**, not only "empty".
10. **Old buttons stay in the chat for months.** Check the data each time. Say what happened, and show the current screen.

## Button data

- Shape it as `action:id:page`, up to 64 bytes. Longer data stays in the project's storage.
- Send the new value (`set:notify:off`), not "switch". An update can come twice, and the second must change nothing.
- It can be old or made up. Check the action, the id and the page number, and that the presser may do it.
- An edit without a change gives error 400. That is a second press, not a failure.

## Reply keyboard

It replaces the user's keyboard, and its text arrives as a normal message. So the bot must know which question is open, and typed text must work too.

```json
{
  "keyboard": [["Small", "Large"], [{ "text": "Send my location", "request_location": true }]],
  "resize_keyboard": true,
  "one_time_keyboard": true,
  "input_field_placeholder": "Pick a size"
}
```

- Set `resize_keyboard`, or two buttons fill half the screen.
- Send `{"remove_keyboard": true}` when the question is answered. It stays until then.
- The request buttons work in private chats only. The answer comes as `contact`, `location`, `users_shared` or `chat_shared`.
- Check that `contact.user_id` is the sender: people can send someone else's contact.

## Streaming

- Private chats only. An empty text shows "Thinking…". The same `draft_id` (not 0) animates the changes.
- A draft lasts 30 seconds, so update it before that, and send the final text with `sendMessage`.
- Update about once a second. Every draft is a request.
- `can_stop` shows a Stop button. Its update is `stopped_message_generation`: add it to `allowed_updates`, and do the work outside the update loop, or the press is read only when the work is done.
- If a draft fails, go on and send the answer.

## Rich messages

`sendRichMessage` takes `rich_message` with exactly one of `markdown`, `html` or `blocks`. It has headings, tables, collapsible parts and buttons inside the text. Up to 32768 characters, 500 blocks and 20 columns. Escape what did not come from your code. Use a normal message for short text.

## Commands menu and language

- 3 to 7 commands, the most used first. Each description says what the user gets.
- The menu can differ per language and per user: `/tovar-telegram:manage` sets it from a file. The first list that is set wins, in [this order](https://core.telegram.org/bots/api#determining-list-of-commands).
- `from.language_code` is the user's app language. It can be missing: fall back to the last known one, then to English. Offer a language in `/settings` when the bot has more than one.
- `/start` says in two lines what the bot does, and shows buttons for the first actions.

## Check it on a phone

Tests cannot see the screen. With the user's yes, use a test bot and have them look at it on a phone: labels are not cut, one tap gives one change, back works from each screen, and nothing jumps.
