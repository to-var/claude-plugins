# Design talk

Discuss decisions with the user until they understand them. No code changes.

## Topics

1. List the decisions this task needs (stack, libraries, patterns, trade-offs), each with a reason.
2. Ask which topics to talk about. The user can add or drop any.
3. Take them one at a time.

## One topic

1. Start `architect-mode:teacher` in the background. Give it: the topic, the related file paths, the memory entry for this topic (or "new"), and the library sources you already know.
2. Tell the user: "Teacher is ready. Type `/tasks`, open **Earlier in this session** (or the running row), select the teacher and press Enter. Type `ok I got it` when done." Then end your turn.
3. Each time a teacher turn ends you are woken. Until the topic closes, answer with one line at most. Do not repeat the lesson.
4. The topic is closed when a message or the teacher's final reply starts with `user understood the concept` or `user skipped the concept`. Either one counts, so a failed send changes nothing.
5. The user can also close it in the main chat ("got it" or "skip"). Close it the same way.
6. Record the decision and the gap (memory file), tell the user the topic is closed, and start the next one.

If the user prefers to talk here, or the teacher cannot start, teach in this chat with the same rules: short replies, a table of options, close on "ok I got it".

## After the last topic

Show a table of topic and decision. These decisions go into the plan. If only this job was picked, stop here.
