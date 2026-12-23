# Skill smoke tests

Skills cannot be tested by a script. Run these by hand after a change to a skill.
Use a scratch config folder so nothing real changes:
`CLAUDE_CONFIG_DIR=/tmp/customize-try claude --plugin-dir plugins/tovar-customize --plugin-dir plugins/tovar-styles --plugin-dir plugins/memory-snippets`

## /tovar-customize:all
1. Say "make a Pokemon-lite set". Expect one question per step, each with a recommended option and one context question for tone and topics.
2. Reach the preview and ask for one change. Expect only that part to change.
3. Expect the draft to be saved with `set create`. Run `/tovar-customize:all` and list: the new set shows as `yours`.
4. Apply it. Expect a dry run first, then a yes prompt, then a restart reminder.
5. Turn everything off. Expect the same dry run and yes prompt.

## /tovar-customize:spinner, :tips, :startup, :agent-names
1. In each, pick a set for that part only. Expect a dry run, a yes prompt, and the other parts unchanged in `status`.
2. Give the part your own content, then clear it. Expect your content to win until it is cleared.
3. Turn the part off. Expect your earlier value back.

## /tovar-styles:change
1. Create a style. Expect purpose, voice and rules questions, and a preview.
2. Apply and turn off. Expect the dry run, the yes prompt and a restart reminder.

## /tovar-customize:global-claudemd
1. Create a snippet, then enable it. Expect the dry run to show a diff of `CLAUDE.md` before anything is written.
2. Put your own text above the block in `CLAUDE.md`, then disable the snippet. Expect your text to stay.

## /tovar-customize:undo
1. Run status. Expect the parts, style and snippets to match the steps above.
2. Restore the backup from step 4 of the set test. Expect a dry run, a yes prompt, and status to match the state before that apply.

## Sub-agent names
1. Apply a set, restart, then ask Claude to start two sub-agents. Expect each to show a different name from the set.

## tovar-sidekick
1. Install it, open `/config`, set Bar to `legendary-birds`, run `/reload-plugins`. Expect two lines above the prompt with a bird.
2. Finish a turn. Expect a short narration in that character's voice, then `/tovar-sidekick:narrate` for a recap.
3. Run `/compact`. Expect an idle character, the facts line "ran /compact", then a short summary of the command.
4. Ask Claude to ask you a question with a recommended option. Expect the character above the dialog, "is reading the question", then a short take on why the recommended option fits. With no recommended option, expect a short line for the moment instead.
5. Set Narrate off. Expect no narration after the next turn. Set Bar to off. Expect the lines to go away.

## tmux-skins
Use a scratch home so nothing real changes: `HOME=/tmp/tmux-skins-try claude --plugin-dir plugins/tovar-tmux-skin`. Put a `~/.tmux.conf` of your own there first.
1. Run `/tovar-tmux-skin:add` with a set active. Expect the matching skin suggested first, a dry run, a yes prompt, then a note that your config was saved. Check that `~/.tmux.conf.before-tmux-skins` holds it.
2. In tmux press `Ctrl+b`, then `Ctrl+b` again. Expect the menu in the skin's colors. Open Windows and Panes: expect a visual map, arrow keys moving the highlight, `Enter` switching to it.
3. Ask for a skin for a set with none. Expect questions about colors, frame and layout, then a saved skin that `tmux list` shows as `yours`.
4. Open Layouts with 3 panes. Expect five previews. Apply one: the real panes rearrange. Press `r` for Rotate.
5. Open Sessions with two sessions. Expect a tile for each, the current one marked. Switch, create (`n`), rename (`r`) and close (`x`, it asks first).
6. Open Tools and pick the scratch terminal and disk space. Expect a popup over your work with the skin's border. Add `~/.config/tmux/tmux-skins-tools.json` with one command and expect it in the list.
7. Turn it off. Expect your earlier tmux config back, and the tools file untouched.
8. Apply again, delete the plugin data folder and `~/.tmux.conf.before-tmux-skins`, then turn it off. Expect a refusal that says what to do, and `~/.tmux.conf` unchanged.
9. With your real home: turn the login menu on and keep that terminal open. Open another one locally, and one over SSH. Expect the menu in both. Resume, detach, and expect the connection to close. After a reboot, expect your sessions back at the first login.

## tovar-telegram
Use a bot made for tests, in a scratch project: `claude --plugin-dir plugins/tovar-telegram`.
1. Run `/tovar-telegram:tailor` in a project with its own language. Expect a look at the project first, few questions with a recommended option, BotFather steps, and no request to paste the token.
2. Expect a bot in the project's language with tests against a fake Telegram. Write to it from an account that is not listed. Expect no answer and the id in the log.
3. Start a second copy, then say "my bot stopped answering". Expect `/tovar-telegram:maintain`, a health check, and 409 explained as two pollers.
4. Ask for a new commands menu. Expect a preview, a yes prompt, then the change in Telegram.
5. Paste a made-up token in the chat. Expect a warning that it must be replaced in BotFather, and no use of it.
6. Set the test bot's token and your id in the environment and run `python3 plugins/tovar-telegram/examples/menus.py`. On a phone, try `/settings`, `/list` and `/report`. Expect one message that changes in place, gray buttons at the first and last page, a red delete button that asks first, and a report that appears while it is made.

## Desktop app
1. Open a local Code session in the Claude desktop app. Expect the bar above the prompt.
2. Finish a turn. Expect a narration after it.
3. Start a sub-agent. Expect a name from the set.
4. Note whether the set's spinner verbs show.
