# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

# Workflow rules

Goal: resolve ambiguity before planning, gather context before coding, and verify everything before shipping.

Skills are installed in `.claude/skills/`; only those are loaded. Originals are kept in `SKILLS/` and differ from the installed copies on purpose:
- `grill me SKILL.md` (`grill-with-docs`) calls `grilling` and `domain-modeling`, which are not installed. The installed `grill-me` is self-contained.
- `code_review SKILL.md` is named `code-review`, which clashes with the built-in skill. It is installed as `spec-review`. Do not rename it back.
- `pony tail.md` allows comments and asks for only one small test. The installed `ponytail` is changed to match the coding standards below.

Edit skills in `.claude/skills/`, not in `SKILLS/`.

## 1. Requirements clarification: `grill-me`
Before writing a project plan, if any parameter, requirement, or edge case is not fully certain, run the `grill-me` skill and resolve every unknown before planning or implementing.

## 2. Information gathering: `research`
When there is not enough context to implement a plan, or the user cannot supply the technical details needed, run the `research` skill to gather the docs, APIs, or context before writing code.

## 3. Pre-ship verification
Both reviews below work on a git diff. If the project is not a git repository, run `git init` before starting work so there is something to review.

Before calling any task complete, committing, or shipping:
1. Run the full test suite and confirm every test passes. If there is no test suite, say so in the final report and do not claim the work is verified.
2. Run the `spec-review` skill on all modified or new files (standards and spec compliance).
3. Run the built-in `code-review` skill on the same changes to catch correctness bugs and edge cases.

# Coding standards

Goal: a lean, self-documenting, heavily tested codebase.

- **Anti-bloat:** apply the `ponytail` skill to all code generation, refactoring and design decisions. No scope creep, no abstractions nobody asked for.
- **Tests first in effort:** spend most of the work (60% or more) writing, running and iterating on tests, not on application code.
- **Readability:** when touching a file, structure it for clarity to humans and LLMs: clear names, small single-purpose functions, flat control flow.
- **No comments:** never write inline or block comments. Code must explain itself through naming and structure. This overrides any skill or default that asks for comments.
