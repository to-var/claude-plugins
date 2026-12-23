# Building the bot

`examples/bot.py` is a working core with long polling, and `examples/test_bot.py` tests it against a fake Telegram. Port the behavior, not the lines. `examples/menus.py` adds settings, pages, confirmations and streaming on top. For how it should look and feel, read `interface.md`.

## Shape

| Part | Does | Knows the project? |
|---|---|---|
| `call(method, params)` | The only code that talks to Telegram. Timeout, errors, `retry_after`, redaction. | No |
| loop, or webhook route | Gets updates, catches errors per update, moves the offset. | No |
| `handle(update)` | Allow list, then picks the handler. | No |
| handlers | Call the project's own functions and turn the result into a short reply. | Yes |

Keep the project's work out of the bot: a handler calls the same function the command line or web page calls. Put the network function in as a parameter, so tests pass a fake.

## Long polling

1. `getUpdates` with `offset`, `timeout` 50 and `allowed_updates`. The HTTP timeout must be longer than the poll timeout.
2. Handle each update in order, in its own try.
3. Only then set `offset = update_id + 1`. Moving it first loses the message in a crash.
4. So a message can come twice. Make the work safe to repeat: key it by the file's hash or the `update_id`, and check before doing.
5. A handler that fails for good must still move the offset, or the same message blocks the bot forever. Log it and tell the user.
6. On a network error or 5xx: wait 1 s, then double up to 60 s. On 429: wait `retry_after`. On 401, 404 or 409: stop with a clear message, trying again does not help.
7. On SIGTERM: leave the poll, finish the current message, call `getUpdates` once with the new offset so that it is not repeated, then exit.

Updates wait at most 24 hours on Telegram's side. Work that takes minutes goes to a queue or a worker, with a reply at the start and at the end.

## Webhook

Same `handle(update)`, other entrance. The route checks the secret header, parses the body, hands it over and answers 200. The rules are in `safety.md`. On serverless hosts a process may stop right after the answer, so do the work first or use the host's queue.

## Commands

- Support `/start` and `/help`, and `/settings` if there are any.
- Take the first word, drop `@botname`, compare in lower case. Anything unknown gets the help text.
- The menu is only a suggestion list: users can type any command, so check the right to use it in the handler.
- `/start abc` carries a value from a `t.me/<bot>?start=abc` link. Anyone can make that link, so treat it as input.

## Replies

- Short, the result first. Plain text by default.
- With `parse_mode`, escape everything that did not come from your code. HTML needs only `<`, `>` and `&` escaped. One unescaped character makes Telegram refuse the message.
- Over 4096 characters: split at line breaks, outside of formatting, or send a file.
- For work over a second or two: `sendChatAction` with `typing`, again about every 5 seconds.
- To edit a progress message, use `editMessageText` rather than many new messages.
- Failures: say what the user can do. Details go to the log.

## Files

In: a document comes as `document`, a picture as `photo` (several sizes, use the largest). Check the size, `getFile`, download in the bot, check the bytes, then use it. `unzip` in the example reads ZIPs within limits.

Out: `multipart/form-data` for a new file, or the `file_id` of one that was sent before.

## Buttons

Use inline buttons for a choice between a few known answers, and before any step that changes something.

- Call `answerCallbackQuery` every time, also when the handler fails, or the button keeps loading.
- `callback_data` has 64 bytes: put an id in it, and look the rest up.
- Check the presser, the value, and that the choice is still open. Then edit the message: show the next screen, or remove the buttons when the choice is done. A second press must do nothing.
- `message` can be missing in a button press. Treat that as not allowed.

## Tests

With the fake: an allowed user gets an answer, a stranger gets nothing (no call other than `getUpdates`), a group gets nothing, a bad message does not stop the next one, the offset moves after the work, the same update twice does the work once, a file that is too big is not downloaded, a wrong type is refused, 429 waits, 401 and 409 stop, and the token is in no log line. For buttons: each press edits the same message, old or made-up data changes nothing, a delete asks first, and a failed press still gets an answer. For a webhook also: a wrong or missing secret gets 401 and runs nothing.

A live check uses a second bot made for tests.
