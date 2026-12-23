# Best practices from Telegram

What Telegram itself asks for or recommends, for a new bot and for a review. Checked on 2026-12-23. The plugin's own advice on look and feel is in `interface.md`, on security in `safety.md`.

## Commands and texts

- [ ] `/start` and `/help` work, and `/settings` if there is something to set. [global commands](https://core.telegram.org/bots/features#global-commands)
- [ ] Commands are specific: `/newlocation`, not `/new` that then asks what. Lowercase. [commands](https://core.telegram.org/bots/features#commands)
- [ ] The handler checks each command and who may use it. The menu does not protect anything: any command can arrive. [commands](https://core.telegram.org/bots/features#commands)
- [ ] The description is brief, to the point and on topic. The picture is easy to find in a chat list. [features](https://core.telegram.org/bots/features)
- [ ] Texts follow `language_code`. When it is missing, a public bot uses the last known one, then English. [language support](https://core.telegram.org/bots/features#language-support)

## Interaction

- [ ] Suggested answers instead of free typing, where the answers are known. [keyboards](https://core.telegram.org/bots/features#keyboards)
- [ ] A setting or a page change edits the keyboard. Telegram calls this "both faster and smoother" than a new message. [inline keyboards](https://core.telegram.org/bots/features#inline-keyboards)
- [ ] Every message, button press and inline query gets an answer. @BotFather warns the owner of a popular bot that does not. [status alerts](https://core.telegram.org/bots/features#status-alerts)
- [ ] Streamed answers end with a sent message: a draft disappears. [streaming replies](https://core.telegram.org/bots/features#streaming-replies)
- [ ] Normal messages for short text, rich messages for reports. [regular messages](https://core.telegram.org/bots/features#regular-messages)

## Groups and sending

- [ ] Privacy mode stays on, unless the bot cannot work without every message. A forced reply is usually enough. [privacy mode](https://core.telegram.org/bots/features#privacy-mode)
- [ ] At most one message a second in one chat. Large broadcasts are spread over 8 to 12 hours. [limits](https://core.telegram.org/bots/faq#my-bot-is-hitting-limits-how-do-i-avoid-this)
- [ ] Errors are retried with a wait, and no limit is hardcoded as a certainty. [testing](https://core.telegram.org/bots/features#testing-your-bot)
- [ ] No messages people did not ask for. [developer terms](https://telegram.org/tos/bot-developers)

## User data

These come from the [developer terms](https://telegram.org/tos/bot-developers), which bind every bot. This is a summary, not legal advice: have the user read the page before a public launch.

- [ ] User data is encrypted at rest, and the key is stored somewhere else.
- [ ] Only the data the bot needs is kept. It is deleted when it is not needed, or when the person asks.
- [ ] People can easily find a privacy policy. Telegram's standard one applies when the bot has none. If it does not fit what the bot does, the bot needs its own, set in @BotFather.
- [ ] Bot data is not collected to build datasets or train models without each person's explicit consent.
- [ ] The bot does not look like Telegram or like a company it does not belong to.

## Mini Apps

- [ ] Built for the phone first, with controls that look like Telegram's, labels on inputs and images, the theme colors from the API, and room for the safe areas. Less animation on slow Android phones. [design guidelines](https://core.telegram.org/bots/webapps#design-guidelines)
- [ ] The server validates `initData` before it trusts it, and checks `auth_date`. `initDataUnsafe` is never trusted. [Mini Apps](https://core.telegram.org/bots/webapps)

## Where this plugin differs on purpose

| Telegram says | The plugin does | Why |
|---|---|---|
| Answer every message | A private bot ignores people who are not on its list | A stranger must not learn that it works. A public bot does answer everyone. |
| The FAQ suggests the token in the webhook path | `secret_token` in the header | URLs end up in logs. |
