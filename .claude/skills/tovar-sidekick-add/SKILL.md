---
name: tovar-sidekick-add
description: Use when the user asks for a new bar in tovar-sidekick or a new mod in this marketplace, for example "make a Zelda bar", "a Star Wars bar like smash-bros" or "a mod that shows a clock above the prompt". Adds a new bar to tovar-sidekick from tools/bar-template, or lists another plugin in the marketplace.
---

# New bar

The `tovar-sidekick` plugin holds the engine and every character bar. A bar is
only data: `plugins/tovar-sidekick/bars/<bar>/roster.ts` plus one profile per character in
`plugins/tovar-sidekick/bars/<bar>/characters/`. The user picks the active bar with the
Bar setting in `/config`. Any other kind of mod is its own plugin folder under
`plugins/`, listed in `.claude-plugin/marketplace.json`.

Ask every question with AskUserQuestion: put your suggestion first, marked
"(Recommended)", give each option its tradeoff, and leave room for the user's
own answer. Skip a question the request already answers.

## 1. Which kind of change

If the user also wants a set (spinner verbs and more) on the same subject, use the `tovar-pack-add`
skill instead: it builds both and keeps them from repeating each other.

- **Character bar** (like smash-bros), added to `tovar-sidekick`: the character's name above
  the prompt, then a line in their own words. One random character serves each
  session: they greet, say what they are doing while Claude works, tell each
  turn in their own voice and color, and leave with a goodbye line. Subagents
  get other characters. `/tovar-sidekick:narrate` recaps the session. Silent
  characters make their sounds, then think the summary on the next line. Use
  the template: section 2.
- **Anything else** (a side panel, a status line entry, a tool-call guard, a
  slash command): load the `plugin-authoring` skill and follow it, but write
  the mod as a new plugin folder under `plugins/` here, not into its default
  folder. Give it a short name (`clock`). Give
  `plugin.json` an `"author": {"name": "Jose Tovar"}` so the checker shows no
  warning. Then list it:

  ```
  python3 tools/bars.py register <name> "<one-line description>"
  ```

  and go to section 4, plugin branch.

## 2. Character bar: plan the roster

1. **Subject and short name.** Take both from the request. The short name is
   lowercase letters, digits and hyphens (`zelda`).
2. **Groups.** The roster has three fixed groups, `calm`, `working` and
   `burning`. They only sort characters by temper: any of them can serve a
   session. Offer splits that fit the subject, for example:

   | Group | smash-bros used |
   |---|---|
   | `calm` | neutral characters |
   | `working` | heroes |
   | `burning` | villains |

3. **Roster.** 3 to 10 characters per state, recognisable to most fans. One
   character is picked from any state for the whole session, and subagents get
   others, so more characters means more variety. Fictional
   characters or mascots only. A show character who shares a real person's name
   (Larry David on Curb Your Enthusiasm) counts as fictional.

## 3. Character bar: build it

1. **Scaffold** (it copies `tools/bar-template` into
   `plugins/tovar-sidekick/bars/<short-name>/` and adds the bar to the Bar setting):

   ```
   python3 tools/bars.py new <short-name>
   ```

2. **Roster** in `plugins/tovar-sidekick/bars/<short-name>/roster.ts`: replace the examples and
   delete the `TODO(tovar-sidekick-add)` line. Give each character `thinks`: 2 things they
   would do while waiting, 30 characters or fewer ("brooding on a cliff").
   The bar shows it as "I'm brooding on a cliff ...", so write it to read well
   after "I'm", with "my", never "his", "her" or "their".
   These must not repeat the active set's spinner verbs.

3. **Profiles.** Delete the three example files in
   `plugins/tovar-sidekick/bars/<short-name>/characters/`. Write one
   file per character, named after the name in lowercase with every run of
   other characters turned into one hyphen (`King K. Rool` →
   `king-k-rool.md`). Keep the template's layout:

   | Line or section | Rule |
   |---|---|
   | `- **Emoji:**` | One emoji that reads as the character. |
   | `- **Color:**` | `#rrggbb` from the character's palette, with a short note (`#2e9e44 (Hero of Time green)`). Mid-tones only: it must read on dark and light terminals, so no near-black or near-white. |
   | `- **Series:**`, `- **Nature:**` | Where they come from; which state they fill. |
   | `- **Speaks:**` | `yes`, or `NO. Out loud, sounds only, never real words. Their thoughts go on the next line, in plain words.` |
   | Voice, On success, On errors | How they talk and react. |
   | Signature lines and sounds | Catchphrases; for a silent character, only the sounds they make out loud (the narrator writes their thoughts on the next line). |
   | Goodbye | One line, said when the session ends. For a silent character, sounds with the meaning in brackets. |
   | Famous quotes | Real, well-known lines only. If unsure a quote is real, leave it out. |

4. **Check** until it prints OK:

   ```
   python3 tools/bars.py check <short-name>
   ```

   It checks the roster against the profiles and that the bar is listed, then
   runs the plugin checker and the tests of `tovar-sidekick`.

## 4. Finish

1. Add a row for the bar (or the plugin) to the matching table in
   `README.md`: what it shows and when, in one sentence.
2. Tell the user how to turn it on.
   - **Bar branch:** no install of its own. With Bar on `auto`, a bar named
     like the active set shows after a restart, so name pack bars like their
     set. For a bar with no set, open `/config`, pick it with the Bar setting,
     then run `/reload-plugins`. Only one bar is active at a time, so say which
     bar was on before. If they installed `tovar-sidekick` earlier, run
     `claude plugin marketplace update tovar` and
     `claude plugin update tovar-sidekick@tovar` first.
   - **Plugin branch** (the "anything else" path):

     ```
     claude plugin marketplace update tovar
     claude plugin install <plugin>@tovar
     ```

     then `/reload-plugins`. Stop here: the next step is only for bars.
3. Bar branch only: offer a matching set on the same subject. If the user says yes,
   build it with the `tovar-customize:all` skill, then run
   `python3 tools/bars.py overlap <short-name> <set>` and fix what it prints
   until it says OK.
