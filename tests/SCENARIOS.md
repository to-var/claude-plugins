# Test scenarios

One row per thing a user does, what must happen, and the tests that prove it.
"(added)" marks a row that was a gap before this map and now has a test.
"Not testable here" rows say why; the hand checks for them live in
`tests/SMOKE_TESTS.md`.

How to run everything:

```
python3 -m unittest discover -s tests
claude plugin test plugins/customize
claude plugin test plugins/sidekick-summary
claude plugin test plugins/status-bar
claude plugin validate .
python3 tools/bars.py check
```

Python test names are `file > Class.test_name`. Plugin test names are
`file > test title`; in `plugins/sidekick-summary/tests/bar.test.tsx` every per-bar title
runs once for each bar (`legendary-birds: ...`, `smash-bros: ...`), and every
drawing test mounts on both the `terminal` and `desktop` surfaces.

## customize engine: sets

| User does | Must happen | Tests |
|---|---|---|
| `set list` | Yours and examples listed, sorted, yours hides an example of the same name, sets in use marked | test_set_actions > ReadShowCheckExportTest.test_list_marks_yours_and_examples; test_sets > PlacesTest.test_your_set_hides_an_example_and_delete_brings_it_back; test_items > AreaTest.test_yours_hides_the_example_with_the_same_name, AreaTest.test_entries_are_sorted_by_name, HelpersTest.test_list_result_marks_active_items; test_cli > CliTest.test_json_output_is_machine_readable |
| `set show <name>` | Display name, source, label and a sample of each list | test_set_actions > ReadShowCheckExportTest.test_show_summarises; test_cli > CliTest.test_accents_print_without_crashing |
| `set check [names]` | Every rule broken is listed, exit 1 on failure; no names checks yours and examples | test_set_actions > RulesTest.test_problems_lists_every_broken_rule, ReadShowCheckExportTest.test_check_passes_and_fails; test_sets > FormatTest.test_each_part_is_checked_with_todays_limits, FormatTest.test_check_reports_a_broken_set; test_cli > CliTest.test_failed_check_exits_one_and_still_prints; test_scenarios > SetLifecycleTest.test_check_with_no_names_checks_yours_and_examples |
| Shipped example sets | Six sets with 15 facts each, every one passes check and applies | test_sets > ShippedExamplesTest.test_the_six_examples_are_sets_with_fifteen_facts_each; test_scenarios > SetLifecycleTest.test_shipped_example_sets_pass_check_and_apply |
| `set read <source>` (import preview) | Set folder, old folder, settings file or draft printed as JSON, nothing written; bad source explained | test_set_actions > ReadShowCheckExportTest.test_read_prints_any_source_as_json_and_writes_nothing, ReadShowCheckExportTest.test_read_of_a_bad_source_explains; test_sets > ImportExportTest.test_an_old_folder_and_its_settings_file_can_be_imported |
| `set create --file` | One `set.json` saved, plugin tips added on read; problems save nothing | test_set_actions > CreateTest.test_create_saves_one_set_file_and_reading_adds_plugin_tips, CreateTest.test_create_takes_a_theme_folder_a_settings_file_and_a_theme_json, CreateTest.test_create_with_problems_saves_nothing_and_lists_them, CreateTest.test_a_settings_file_without_names_is_reported_not_half_saved, CreateTest.test_create_dry_run_writes_nothing; test_sets > FormatTest.test_create_writes_one_set_file_without_the_plugin_tips |
| `set create --from <name>` | The copy becomes yours | test_set_actions > CreateTest.test_create_from_an_example_copies_it |
| `set create` with no source or both | Clear error | test_set_actions > CreateTest.test_create_needs_a_source_and_refuses_two |
| `set update` | Yours replaced and backed up; a set in use is told to be used again; changes reach settings only then | test_set_actions > ChangeTest.test_update_replaces_your_theme_and_backs_up, ChangeTest.test_update_of_a_set_in_use_says_to_use_it_again; test_scenarios > SetLifecycleTest.test_an_updated_set_in_use_reaches_settings_only_after_apply |
| `set update` of an example | Refused | test_set_actions > ChangeTest.test_update_refuses_examples |
| `set delete` | Yours removed with a backup; a set in use and examples refused | test_set_actions > ChangeTest.test_delete_removes_yours_and_refuses_examples, ChangeTest.test_delete_of_a_set_in_use_is_refused, ChangeTest.test_delete_of_a_set_behind_custom_content_is_refused; test_items > AreaTest.test_delete_backs_up_so_restore_brings_it_back |
| `set export --to` | Portable folder written and importable; non-empty target and missing `--to` refused; dry run writes nothing | test_set_actions > ReadShowCheckExportTest.test_export_writes_a_portable_folder_and_refuses_a_full_one; test_sets > ImportExportTest.test_an_export_can_be_imported_again_from_the_folder_or_the_file; test_scenarios > SetLifecycleTest.test_export_dry_run_writes_nothing |
| A set of a newer version | Listed, never read or overwritten | test_sets > FormatTest.test_a_newer_set_is_listed_but_never_read_or_overwritten |
| Plugin tips | Five fresh tips first, every earlier wording recognised, display name follows | test_parts_apply > ApplyTest.test_the_five_plugin_tips, ApplyTest.test_the_plugin_tips_of_earlier_versions_are_still_recognised; test_set_actions > RulesTest.test_normalize_swaps_old_plugin_tips_for_fresh_ones; test_parts > MixTest.test_the_plugin_tips_name_the_agent_names_set_else_the_tips_set |
| Accented text | Survives create, read, export and printing | test_set_actions > CreateTest.test_accents_survive_create_read_and_export; test_cli > CliTest.test_accents_print_without_crashing |

## customize engine: parts

| User does | Must happen | Tests |
|---|---|---|
| `all apply <set> --dry-run` | Diff shown, nothing written | test_parts_apply > ApplyTest.test_apply_dry_run_changes_nothing; test_scenarios > SetLifecycleTest.test_apply_dry_run_shows_the_settings_diff |
| `all apply <set>` | All four parts written under one lock with one backup, customs cleared, restart reminder | test_parts > AllTest.test_apply_writes_all_four_parts_with_one_backup_and_clears_customs, AllTest.test_the_lock_is_taken_once_per_command; test_parts_apply > ApplyTest.test_apply_writes_the_three_keys_the_tips_and_names |
| Apply on missing, empty or other settings | Created or kept; other keys and their order untouched; undo brings the file back | test_parts_apply > ApplyTest.test_apply_creates_the_settings_file_when_missing, ApplyTest.test_apply_keeps_other_settings_and_key_order; test_scenarios > SetSettingsFileTest (all six tests) |
| Apply twice, switch set, unknown set | No change the second time; values replaced; clear error | test_parts_apply > ApplyTest.test_apply_twice_changes_nothing_the_second_time, ApplyTest.test_switching_sets_replaces_the_values, ApplyTest.test_apply_an_unknown_set_is_a_clear_error |
| `<part> use <set>` | Only that part changes, parts from different sets mix, only the used part is checked | test_parts > MixTest (all tests) |
| `<part> custom --file` and `clear` | Custom content wins over the set until cleared; rules checked | test_custom > CustomTest, CustomRulesTest (all tests) |
| `<part> off`, `all off` | Your earlier values come back; a part never turned on is left alone | test_parts > BaselineTest (all tests), AllTest.test_off_turns_all_four_off_and_removes_the_active_files; test_parts_apply > ApplyTest.test_off_leaves_values_that_customize_did_not_write |
| `agent-names active` | The set and names as JSON; none is an error; junk dropped | test_parts > ActiveNamesTest (all tests) |
| A file edited outside customize | Reported with a diff, written again, the backup keeps the edit, status lists it per part | test_drift > PartDriftTest (all tests) |
| A set applied by an earlier version | Keeps working: names, off, in use, undo | test_parts > OldThemeUserTest (all tests) |
| A master written by a newer version | Every write refused | test_parts > NewerMasterTest.test_a_newer_master_stops_every_write |

## customize engine: styles

Run by the `answer-styles` plugin (`answer_styles.py`).

| User does | Must happen | Tests |
|---|---|---|
| Uses the shipped command | The ELI5 example is read from the plugin's own folder and applies | test_style > ShippedStyleTest.test_the_command_reads_the_examples_of_its_own_plugin |
| `style create --file / --from` | Saved when frontmatter name, description and body exist; bad drafts refused | test_style > StyleTest.test_create_saves_the_file_and_refuses_bad_ones, StyleTest.test_create_from_an_example, RulesTest.test_frontmatter_parses, RulesTest.test_problems |
| `style update` and `delete` | Yours replaced or removed; the active one told to apply again or refused; examples refused | test_style > StyleTest.test_update_and_delete_rules, StyleTest.test_examples_cannot_be_updated_or_deleted |
| `style apply` | `customize-<name>.md` written and `outputStyle` set; dry run and broken settings change nothing; switching removes the old file | test_style > StyleTest.test_apply_writes_the_style_file_and_the_setting, StyleTest.test_apply_dry_run_and_invalid_settings_change_nothing, StyleTest.test_apply_twice_changes_nothing_and_switching_removes_the_old_file; test_scenarios > StyleScenarioTest.test_apply_on_an_empty_settings_file |
| `style off` | File and setting removed only when customize owns them; your own files left alone | test_style > StyleTest.test_off_removes_the_file_and_the_setting_only_if_tovar_owns_it, StyleTest.test_off_leaves_a_style_the_user_picked_later; test_scenarios > StyleScenarioTest.test_off_never_touches_the_users_own_style_files, StyleScenarioTest.test_off_dry_run_changes_nothing, StyleScenarioTest.test_off_leaves_a_broken_settings_file_untouched |
| Active detection and undo | A managed file whose name equals `outputStyle`; follows restores; later settings edits stay | test_scenarios > StyleScenarioTest.test_active_needs_a_managed_prefix_and_a_matching_frontmatter_name; test_style > StyleTest.test_active_name_follows_a_restore, StyleTest.test_undo_keeps_later_settings_edits |
| A style file of an earlier version | Read, replaced under the new name, restorable | test_style > StyleTest.test_a_style_file_of_an_earlier_version_is_active_and_off_removes_it, StyleTest.test_apply_replaces_the_file_of_an_earlier_version_and_undo_brings_it_back |
| A style edited outside customize | Reported and written again | test_drift > StyleDriftTest (all tests) |
| `style show / check / list` | Text shown, check fails on a broken file | test_style > StyleTest.test_show_check_list |

## customize engine: memory

Run by the `memory-snippets` plugin (`memory_snippets.py`).

| User does | Must happen | Tests |
|---|---|---|
| Uses the shipped command | The plain-writing example is read from the plugin's own folder, and its text is copied into the block | test_memory > ShippedSnippetTest.test_the_command_reads_the_examples_of_its_own_plugin_and_copies_the_text |
| `memory create --file / --from` | Saved; empty, marker-holding and marker-named snippets refused | test_memory > MemoryTest.test_create_from_example_show_check_list, MemoryTest.test_snippets_named_like_a_marker_are_refused, MemoryTest.test_snippets_with_tovar_markers_or_no_text_are_refused |
| `memory enable` | Block and `memory.md` written, your text kept, missing CLAUDE.md created, twice changes nothing | test_memory > MemoryTest.test_enable_writes_the_block_and_keeps_your_text, MemoryTest.test_enable_creates_a_missing_claude_md, MemoryTest.test_enable_twice_and_disable_when_off_change_nothing; test_scenarios > MemoryScenarioTest.test_enable_of_an_unknown_snippet_is_a_clear_error |
| `memory disable` and `order` | Removed or reordered, text around kept; order lists exactly the enabled ones | test_memory > MemoryTest.test_enable_in_order_disable_and_reorder, MemoryTest.test_order_must_list_exactly_the_enabled_snippets, MergeTest.test_removing_keeps_the_text_around_it |
| `memory apply` | Writes edited snippets; nothing enabled leaves CLAUDE.md alone; missing snippet a clear error | test_memory > MemoryTest.test_update_of_an_enabled_snippet_needs_apply_to_reach_claude_md, MemoryTest.test_a_missing_enabled_snippet_is_a_clear_error; test_scenarios > MemoryScenarioTest.test_apply_with_nothing_enabled_leaves_claude_md_alone |
| Text outside the block, CRLF | Kept byte for byte; a CRLF file stays CRLF | test_memory > MergeTest.test_windows_line_endings_are_kept; test_scenarios > MemoryScenarioTest.test_text_outside_the_block_is_kept_byte_for_byte, MemoryScenarioTest.test_a_crlf_claude_md_stays_crlf_through_enable_and_disable |
| A block of an earlier version | Read, replaced where it is; undo puts it back | test_memory > MemoryTest.test_an_earlier_block_is_read_and_the_next_write_uses_the_new_markers, MemoryTest.test_undo_puts_the_earlier_block_back_in_place_and_keeps_later_edits, MergeTest.test_a_block_of_an_earlier_version_is_replaced_where_it_is |
| Broken or doubled block | Every write refused, file untouched | test_memory > MergeTest.test_half_or_repeated_or_reversed_markers_stop_the_write, MergeTest.test_both_blocks_or_mixed_markers_are_a_broken_block, MemoryTest.test_two_blocks_stop_every_write; test_scenarios > MemoryScenarioTest.test_a_broken_block_stops_disable_order_and_apply_too |
| A block edited outside customize | Reported and written again | test_drift > MemoryDriftTest (all tests) |
| Dry run, delete, enabled after restore | Diff only; enabled refused; list follows the files | test_memory > MemoryTest.test_dry_run_shows_a_diff_and_writes_nothing, MemoryTest.test_delete_of_an_enabled_snippet_is_refused, MemoryTest.test_enabled_follows_the_real_file_after_a_restore |

## customize engine: undo and status

| User does | Must happen | Tests |
|---|---|---|
| `status` | Each part, style, memory and both folders shown; "none" when nothing is on | test_cli > CliTest.test_create_apply_status_off_through_the_command_line; test_scenarios > UndoTest.test_status_shows_parts_style_and_memory, UndoTest.test_status_with_nothing_applied |
| `status` without the style and snippet examples | Style and memory reported from their real files, edits flagged, no crash | test_scenarios > CommandLineErrorTest.test_status_works_when_no_examples_of_styles_or_snippets_are_there; test_upgrade > FirstCommandUpgradeTest.test_status_reports_style_and_memory_from_their_files_without_their_examples |
| `restore` after another plugin wrote | `customize.py restore` undoes style and snippet changes | test_upgrade > FirstCommandUpgradeTest.test_restore_from_customize_undoes_what_the_other_plugins_wrote |
| `restore` (list) | Backups newest first; "(no backups yet)" when none | test_cli > CliTest.test_restore_lists_and_restores; test_scenarios > UndoTest.test_backups_are_listed_newest_first, UndoTest.test_restore_with_no_backups_says_so |
| `restore <name> --dry-run` | Whole diff, a warning only for whole files, nothing written | test_engine > ApplyChangesTest.test_restore_dry_run_shows_the_whole_diff; test_backups > CliWarningTest (both tests); test_scenarios > UndoTest.test_restore_dry_run_writes_nothing |
| `restore <name>` | Only what the change wrote comes back, later edits stay, current files backed up first | test_backups > KeysSliceTest, BlockSliceTest, RestoreTest (all tests); test_parts > UndoTest (all tests) |
| Restore of files a change created | They are deleted | test_engine > ApplyChangesTest.test_restore_deletes_files_the_change_created; test_scenarios > UndoTest.test_restore_after_apply_on_no_settings_deletes_the_created_file |
| Restore of a bad, unknown or newer backup, or over a newer master | Clear error, nothing written | test_backups > NewerAndBrokenManifestTest, NewerMasterRestoreTest (all tests); test_scenarios > UndoTest.test_restore_of_an_unknown_backup_fails_cleanly |

## customize engine: files of earlier versions

| User does | Must happen | Tests |
|---|---|---|
| First command after the update | Sets, styles, snippets and backups copied, the master built, applied files renamed in one backup, old folder untouched | test_migrate > OldUserTest (all tests); test_upgrade (all tests) |
| First command from any of the three plugins | The same move runs | test_upgrade > FirstCommandUpgradeTest.test_every_plugin_command_can_run_the_move |
| First command from `answer-styles` or `memory-snippets` with an example set applied | The tips wait, and the next `customize` command moves them with the set's own display name | test_upgrade > FirstCommandUpgradeTest.test_an_example_set_is_named_right_whichever_plugin_moves_first |
| New user | Only the marker is written | test_migrate > FreshUserTest (all tests) |
| A broken old item | The rest moves, it is reported and tried again | test_migrate > BrokenItemTest, MissingContentTest (all tests) |
| Interrupted or concurrent first run | Ends like one clean run | test_migrate > InterruptionTest.test_a_run_after_an_interruption_ends_like_a_clean_one, CommandLineTest.test_processes_started_at_once_move_everything_once |

## customize engine: errors

| User does | Must happen | Tests |
|---|---|---|
| Bad item names | Refused in every area, nothing written | test_items > AreaTest.test_new_names_are_checked; test_set_actions > CreateTest.test_create_refuses_a_taken_name_and_bad_names; test_scenarios > NameRulesTest.test_every_area_refuses_bad_names |
| Missing draft file | Clear error | test_scenarios > NameRulesTest.test_a_missing_draft_file_is_a_clear_error |
| Unreadable JSON settings | Commands stop and leave the file untouched | test_parts_apply > ApplyTest.test_apply_with_invalid_settings_stops_and_changes_nothing; test_style > StyleTest.test_apply_dry_run_and_invalid_settings_change_nothing; test_scenarios > SetSettingsFileTest.test_off_and_status_leave_a_broken_settings_file_untouched |
| Unknown area, action or missing name | Clear error (parser error for an unknown area) | test_cli > CliTest.test_unknown_action_and_missing_name_are_clear_errors; test_scenarios > CommandLineErrorTest (all tests) |
| An area of another plugin | Each command runs only its own areas, and hints name the command that owns the area | test_cli > CliTest.test_each_plugin_command_runs_only_its_own_areas, CliTest.test_hints_of_a_style_and_a_snippet_name_their_own_command, CliTest.test_a_copy_of_an_example_is_hinted_with_the_owning_command |
| Another command is running | Waits, then a clear error | test_parts > AllTest.test_a_command_waits_for_the_lock; test_lock > LockTest (all tests) |
| A file write fails | Reported on stderr, exit 1, no traceback | test_cli > CliTest.test_a_file_error_is_reported_not_a_traceback, CliTest.test_errors_go_to_stderr_with_exit_code_one |
| Safe writes | Changed files backed up, unchanged skipped, accents and line endings kept | test_engine > ApplyChangesTest (all tests) |

## customize skills

| User does | Must happen | Tests |
|---|---|---|
| Runs any `/customize:*` or `manage` skill | Each has a name and description, every command is a real action of its own plugin's script, every action is taught, changes are previewed, it never says to edit files by hand | test_skills > SkillsTest (all tests) |
| Runs a part skill | Shows what is on, uses a set, custom, clear, off, only its own part | test_skills > PartSkillTest (all tests) |
| Runs `/customize:all` | One set, one preview, one apply and one undo; tmux only suggested | test_skills > AllSkillTest (all tests) |
| Talks a set, style or snippet into shape | One question per step, preview, dry run, yes prompt | Not testable here: a skill is a conversation with the model. Hand check in SMOKE_TESTS.md |
| Restarts Claude Code after apply | Spinner verbs, tips, announcements and output style show | Not testable here: needs a real Claude Code restart reading the settings file. Hand check in SMOKE_TESTS.md |

## customize sub-agent names

| User does | Must happen | Tests |
|---|---|---|
| Starts a session | The engine is asked once with `agent-names active --json`; no command is registered | hooks.test.ts > a session start asks the engine for the active names and registers no command |
| Spawns sub-agents with names on | Each gets an unused name | hooks.test.ts > each sub-agent gets a different name from the set |
| Spawns more sub-agents than names | Names repeat only after every name was used | hooks.test.ts > names repeat only after every name was used; party.test.ts |
| Spawns a sub-agent with no names | The description is left alone | hooks.test.ts > with no names, the description is left alone; with no active names, the description is left alone |
| Engine answer is broken | Treated as no names | names-data.test.ts |

## sidekick-summary

| User does | Must happen | Tests |
|---|---|---|
| Bar setting `legendary-birds` or `smash-bros` | That bar's characters show, looks read from its own profile files | bar.test.tsx > (per bar) an idle character thinks before the first prompt; the look comes from the bar's own profile files |
| Bar setting `off` | Nothing drawn, no model call, `/sidekick-summary:narrate` says how to turn a bar on | bar.test.tsx > off draws nothing and never calls the model |
| Bar setting with an unknown value | Read as the default bar, never "undefined" | bar.test.tsx > an unknown Bar value no-such-bar reads as the default bar; an unknown Bar value toString reads as the default bar; flight.test.ts > only a bar the list really holds is on |
| Session starts | `/sidekick-summary:narrate` registered, a random idle character on screen | bar.test.tsx > (per bar) a session start registers /sidekick-summary:narrate (added); a new session starts on a random character |
| Looks above the prompt | The character sits in its own box | bar.test.tsx > the character sits in its own box |
| Prompt sent | Working character and "N tool calls so far" | bar.test.tsx > (per bar) a working character shows while a turn runs |
| Tool call fails | Burning character with the failure count | bar.test.tsx > (per bar) a failed tool call brings on a burning character |
| Tool call denied | Counted as a call ("1 tool calls"), not a failure | bar.test.tsx > (per bar) a denied tool call counts as a call, not a failure (added) |
| Turn ends with Narrate on | Idle character narrates in their color, prompt carries the exchange and profile | bar.test.tsx > (per bar) the character narrates the turn on a second line; the character thinking is the one who gives the summary |
| Narrate setting off | No model call after a turn | bar.test.tsx > (per bar) narration stays off when the setting is off |
| Silent and speaking characters | Silent: sounds then thoughts; speaking: one quoted paragraph | bar.test.tsx > (per bar) silent characters make sounds, then think the summary on the next line; a speaking character always gets one quoted paragraph; narration.test.ts > a silent shape keeps sounds on the first line and thoughts on the second (added) |
| Model gives no answer, fails outright, or answers empty | Facts line stays, no "undefined", no crash, turn result untouched | bar.test.tsx > (per bar) a model that gives no answer keeps the facts line; a model call that fails outright keeps the facts line and the turn; an empty or quotes-only answer keeps the facts line (added) |
| Profile file missing | Default emoji and the mood's color, prompt still sent | bar.test.tsx > (per bar) a missing profile file falls back to the default emoji and mood color (added); narration.test.ts > a profile without emoji or color uses the defaults (added) |
| Model sends very long text | Clipped with an ellipsis | bar.test.tsx > (per bar) a very long narration is clipped (added); narration.test.ts > tidy clips long text to the limit with an ellipsis (added) |
| Model sends markdown or wrapping quotes | Line-start marks, paired emphasis, paired code ticks and wrapping quotes tidied away; lone stars, ticks and underscores (2*3=6, footnote*, __init__, snake_case) kept | bar.test.tsx > (per bar) markdown and wrapping quotes from the model are tidied away (added, was a bug); narration.test.ts > tidy drops markdown and wrapping quotes but keeps snake_case words; tidy keeps lone stars, ticks and underscores, which are facts; tidy drops paired emphasis and a list mark around sounds (added) |
| `/sidekick-summary:narrate` | Recap in the character voice; empty session has nothing to say; silent character gets sounds then thoughts; model failure says the voice was lost; works with Narrate off | bar.test.tsx > (per bar) /sidekick-summary:narrate recaps the whole session in the character voice; /sidekick-summary:narrate with an empty session has nothing to say; /sidekick-summary:narrate gives a silent character sounds, then thoughts; /sidekick-summary:narrate says so when the model gives no answer; /sidekick-summary:narrate says so when the model call fails outright (was a bug); /sidekick-summary:narrate still recaps when Narrate is off (added) |
| Helper agent finishes | Nothing changes on the bar | bar.test.tsx > (per bar) a helper agent finishing changes nothing on the bar |
| Next prompt before a narration lands | Late narration dropped | bar.test.tsx > (per bar) a late narration never lands under a newer character |
| Survey shows above the prompt | Bar steps aside | bar.test.tsx > (per bar) the bar steps aside while a survey shows (added) |
| Old or other-bar saved state | Filled in, never "undefined", never leaks | bar.test.tsx > (per bar) state saved by an older version never shows "undefined"; state saved by another bar never leaks in; switching bars mid-session opens on a random character of the new bar; flight.test.ts > state from another bar starts fresh; state with missing fields fills in, never undefined; narration.test.ts > the caption never shows undefined for any mood (added) |
| Many state changes | Shuffled rounds, never the same character twice in a row | bar.test.tsx > (per bar) each state change shows the next character of a shuffled round; flight.test.ts > a round shows every character once, never twice in a row; indexes past the end of a shorter roster are dropped |
| Profile file names | Built from the character name as the script expects | narration.test.ts > slug matches the profile file names (added) |
| `/sidekick-summary:narrate` on a long session | Newest text kept, tools named | narration.test.ts > the transcript keeps the newest text and names the tools (added) |
| Changes Bar in `/config` then `/reload-plugins` | New bar shows | Not testable here: the test kit sets options per test and cannot reload a plugin mid-test. Covered per bar by the option tests; hand check in SMOKE_TESTS.md |
| Real Haiku narration quality | Voice fits the profile | Not testable here: needs a live model. Hand check in SMOKE_TESTS.md |

## tmux-skins

| User does | Must happen | Tests |
|---|---|---|
| `tmux list / status / show / create` | Skins listed with the applied one and the set match; drafts checked; the tools file in use named | test_tmux_skins > ListStatusCreateTest (all tests), SkinFilesTest (all tests) |
| `tmux apply` | Config, menu and skin written; the skin follows the active set; a dry run writes nothing | test_tmux_skins > ApplyTest (all tests), ActiveSetTest (all tests) |
| Apply over your own config, then `tmux off` | Saved twice, never overwritten by a managed file, restored byte for byte | test_tmux_skins > BackupAndOffTest (all tests) |
| `tmux off` with copies or the record lost or broken | Restored from what is left, else refused with nothing changed | test_tmux_skins > LostOriginalTest (all tests) |
| A setup of `tovar-shell` | Data copied once, old header managed, old folder kept until `off`, tools file read | test_tmux_skins > EarlierInstallTest, ToolsFileTest (all tests); test_upgrade > TmuxUpgradeTest (all tests) |
| Opens the menu | Layout sketches fit the window; the popup gets the client | test_tmux_skins > MenuTest (all tests; three need curses) |
| Runs `/tmux-skins:tmux` | Every command is a real action; the refusal is explained; current names only | test_tmux_skins > SkillTest (all tests) |
| Uses a real tmux | The config loads and the menu works | test_tmux_skins > ApplyTest.test_every_skin_renders_a_config_tmux_accepts (needs tmux). Hand check in SMOKE_TESTS.md |

## shared master file

| Rule | Tests |
|---|---|
| A master of format 1 stays readable by the engine and by tmux-skins; unknown keys are ignored and kept | test_master_contract > MasterContractTest.test_the_engine_reads_every_value, MasterContractTest.test_the_engine_ignores_unknown_keys_and_keeps_them_when_it_writes, MasterContractTest.test_tmux_skins_follows_the_spinner_set |
| A higher format is never written, and tmux-skins uses the default skin | test_master_contract > MasterContractTest.test_the_engine_never_writes_a_higher_format, MasterContractTest.test_tmux_skins_uses_the_default_skin_for_a_higher_format |

## upgrade from the earlier names

| User does | Must happen | Tests |
|---|---|---|
| Has `tovar-mods`, `tovar-core` or `tovar-shell` | Each old name leads to a listed plugin; the list of renames only grows | test_renames > RenamesTest (all tests) |
| Updates the marketplace and installs the new names | The old data folders are still there for the first run | Not testable here: needs a real install. Hand check in SMOKE_TESTS.md |

## tools/bars.py

| User does | Must happen | Tests |
|---|---|---|
| `new <bar> [display]` | Template copied, bar listed in the bar list file and the Bar setting, marketplace untouched, manifest style kept, safe identifiers | test_bars > NewBarTest (all seven tests) |
| `new` with `off`, a bad or a taken name | Refused | test_bars > NewBarTest.test_new_refuses_off_a_bad_name_or_an_existing_bar |
| `check [bars]` | Template leftovers, missing or stray profiles, missing Color, Emoji or Speaks, empty moods, repeated characters, TODO lines and unlisted bars flagged; no names checks every bar; unknown bar fails | test_bars > CheckBarTest (all nine tests); CheckMoreTest.test_check_flags_a_character_in_two_moods, CheckMoreTest.test_check_flags_a_profile_still_holding_the_todo_line (added) |
| `check` with no bars, or without `claude` on the path | Says so and fails | test_bars > ScriptUsageTest.test_check_with_no_bars_says_so, CheckMoreTest.test_check_without_claude_on_the_path_says_the_plugin_checks_did_not_run (added) |
| `check` runs the plugin checker and tests | Their failures fail the check | Covered by running `python3 tools/bars.py check` on the real repo (see the commands at the top) |
| `register <plugin> <description>` | Listed once; name starting with `tovar-` and folder without a manifest refused | test_bars > RegisterPluginTest (all three tests) |
| `overlap <bar> <set>` | Verbs equal to a thinking action (own or generic) or naming a character flagged; unknown bar or set fails; quoted brackets parsed; no data folder argument | test_bars > OverlapTest (all tests), RosterParsingTest.test_a_bracket_inside_a_quoted_thinking_action_does_not_cut_the_list |
| No command, unknown command, wrong arguments | Usage printed, non-zero exit | test_bars > ScriptUsageTest.test_no_command_or_an_unknown_one_prints_the_usage, ScriptUsageTest.test_each_command_explains_wrong_arguments (added) |

## architect-mode

| User does | Must happen | Tests |
|---|---|---|
| Installs it | No lock, pane, popup or settings | test_architect_mode > PluginTest.test_it_is_not_a_gate |
| Starts a run | Picks jobs and checklists; the skill loads small files only when needed | test_architect_mode > PluginTest.test_skill_is_small_and_links_every_file, PluginTest.test_skill_picks_jobs_and_checklists |
| Reaches a decision | A pros and cons table, then a question | test_architect_mode > PluginTest.test_every_decision_shows_a_table_then_asks |
| Picks a design talk | One teacher per topic, closed by the user | test_architect_mode > PluginTest.test_design_talk_uses_one_teacher_per_topic, PluginTest.test_teacher_closes_with_the_notification, PluginTest.test_teacher_is_the_only_agent_and_cannot_write |
| Says go | Nothing changes before it; drift is recorded and reported | test_architect_mode > PluginTest.test_run_waits_records_drift_and_reports |
| Audits or refactors | Backlog kept, tests and proof required | test_architect_mode > PluginTest.test_audit_and_refactor_keep_their_safety |
| Learns something | Saved as general data in the memory folder | test_architect_mode > PluginTest.test_memory_is_general_data |
| Needs a library | Official MCP, plugin and docs first, nothing installed without a yes | test_architect_mode > PluginTest.test_libraries_prefer_official_sources |

## status-bar

| User does | Must happen | Tests |
|---|---|---|
| Opens a project | Model, folder, branch and the tools it uses, in the old colors | bar.test.tsx > python and node show only when the project uses them; an active venv shows python with its name; a folder without git shows the model and folder; the project row has the old colors |
| Has two rows | The project and usage rows stay | bar.test.tsx > two rows keep the project and usage rows |
| Finishes a turn | Usage, codegraph and token rows are drawn, with no progress bars | bar.test.tsx > three rows after a turn; there are no progress bars |
| Reads the bar | Labels bold and plain, figures in traffic light colors, no backgrounds | bar.test.tsx > labels are bold and plain, figures take their level color; lib.test.ts > figures take traffic light colors, each with its own thresholds |
| Works on a branch | Commits ahead and behind, changed lines and the open pull request | bar.test.tsx > commits, changed lines and the pull request show; lib.test.ts > commits ahead and behind; changed lines; only an open pull request shows |
| Reads the cache figure | The share of input from cache, empty after /clear | bar.test.tsx > the cache share adds up over main turns and clears; lib.test.ts > the share of input read from cache |
| Has a narrow terminal | Reset times are left out | bar.test.tsx > a narrow terminal leaves the reset times out |
| Is ahead of pace | Only that figure is marked | bar.test.tsx > only a figure ahead of pace is marked |
| Runs a subagent | Its tokens are listed apart and add up | bar.test.tsx > subagent tokens are listed apart from main; the token row folds agents inside the width |
| Interrupts a turn | Nothing is added | bar.test.tsx > a turn without usage adds nothing |
| Runs /clear | The token list is empty | bar.test.tsx > clear empties the token list |
| Uses Windows | codegraph is started through cmd | bar.test.tsx > codegraph falls back to cmd |
| Has no codegraph or git | A plain message, no error | bar.test.tsx > no codegraph says not installed; failed git leaves not indexed out |
| Has no limits or little room | Missing parts and rows are left out | bar.test.tsx > no rate limits leaves usage and weekly out; one row draws only the usage row |
| Types or scrolls | Drawing starts no process | bar.test.tsx > drawing runs no process |

## Repo rules

| Rule | Tests |
|---|---|
| No em or en dashes in any tracked file | test_names > NamesTest.test_no_long_dashes; test_skills > SkillsTest.test_no_em_or_en_dashes |
| No leftover old plugin name in text or paths | test_names > NamesTest.test_no_old_name_in_text, NamesTest.test_no_old_name_in_paths |
| No plugin or project skill name starts with `tovar-` | test_names > NamesTest.test_no_plugin_name_starts_with_the_old_prefix, NamesTest.test_project_skills_do_not_start_with_prefix |
| Every version has its CHANGELOG entry and every plugin folder a README | test_release > ReleaseTest |
| One engine source, copies in step | test_engine_sync |
| Manifests and marketplace valid | `claude plugin validate .` |
