<!-- markdownlint-disable MD024 -->

# Changelog of MDDT

This file records the changes in each version of the mddt skill, newest first.
The [contributing guide](CONTRIBUTING.md#versions) says what each number of a version means.

## 2.2 &mdash; 2026-12-15

This version keeps the minor number although errors change in one case.
An entry without an index name that cannot be examined no longer hides its folder's index file.
Where examining such an entry raises, as on Python 3.11 to 3.13, the folder's documents were given another parent and could get `doc-unlinked`.

### Changed

- **Index lookup**: The checker lists each folder once per run and checks only the entries named like an index file.
  Runs whose links reach folders of many entries are therefore faster, most of all with `--review`.
- **Review scope**: The writing procedure also runs `--review` on the parents of added documents, where links that lack summaries are reported.
  Outside a Git repository, that run takes the collection root with `--root`.

## 2.1 &mdash; 2026-12-01

### Added

- **Restructuring reference**: [Restructuring an existing tree](skills/mddt/references/restructuring.md) is now a reference of its own.
  `SKILL.md` asks agents to read it when a request asks to restructure existing documents, and the writing procedure keeps a summary and a link.
- **Independent review**: Before reporting completion, the writer offers a source review, a reading review, or both, by readers who did not do the work.
- **Delegation**: A writer who can delegate can offer to run the forms pass and a source review in parallel batches of files.

### Changed

- **Forms pass**: A requested restructuring now makes a forms pass over every block that it does not rewrite, whether the block moved or not.
  The pass changes forms that depart from their defaults without a reason, splits overlong sentences and paragraphs, and compares each block's facts.
- **Design**: The design says which records stay as written.
  Such a record still takes link updates and the fixes of its errors, and one that must stay untouched goes in a `.mddtignore` instead.
  The writer shows the design first when the request and project guidance leave that choice, the target tree, or the scope open.
- **Comparisons**: The content is compared right after the moves, where sorted lines show dropped or duplicated content.
  The final check then compares only rewritten or fixed parts.
- **Several trees**: A restructuring designs all trees in scope together and can then take the later steps one tree at a time.
- **Structural findings**: A restructuring treats every structural finding as its own, so its warnings are judged as in any task rather than cleared.
- **Adoption**: The `.mddtignore` and contributor guidance can join the first restructuring, and changelogs and MADR records need no `.mddtignore` line.

## 2.0 &mdash; 2026-11-26

This version changes errors in two ways:

- **MADR decision records**: Files recognized as MADR records no longer get `h1-overview`.
  Inside the template's sections, they no longer get `topic-overview` or `list-single` either.
  A list or table directly under the H1 or a template topic H2 gets `list-intro` or `table-intro` there instead.
- **Badges**: Where a convention waives overviews but still requires an introduction, a paragraph of badges no longer introduces a list or table.
  A changelog table after one, directly under the H1 or a heading with subheadings, therefore gets `table-intro`.

### Added

- **MADR decision records**: The checker recognizes [MADR](https://adr.github.io/madr/) records, drafts included.
  Their H2s include "Context and Problem Statement" with "Considered Options" or "Decision Outcome".
  Inside the H2 sections of the MADR templates from 2.1 to 4.0, the checker allows the template's heading order and single-item lists.
  Sections a writer adds keep the ordinary rules.
  A parent link can use the record's title as its summary, including when the title contains a formula.
- **Recognized conventions**: The [conventions reference](skills/mddt/references/conventions.md) describes how the checker recognizes changelogs and MADR records and which findings it omits.
  The reading procedure points to the alternatives in an open draft and the choice and rationale in a decided record.
  The writing procedure explains when to update a parent link after a record's title changes.
- **Outline**: The outline of a recognized file names its convention.

### Changed

- **Checker reference**: It points to the recognized conventions instead of listing the changelog's omitted findings itself.

## 1.3 &mdash; 2026-11-25

### Changed

- **Editing existing documents**: The writing procedure now asks which documents use the model before editing begins.
  Writers follow established conventions outside that scope and run the checker on new or changed documents the model covers.
- **Preparing a release**: The contributor guide clarifies when a set of changes entering `main` takes a version.
  A contribution keeps the current version while the set is open, even when its major or minor impact is known.

## 1.2 &mdash; 2026-11-24

### Added

- **Checker output**: The hook's new `output` behavior denies shell pipelines that pass the checker's text output through a filter such as `grep`, `head`, or `tail`.
  JSON output, help text, unfiltered runs, and output written to a file pass.
- **Behavior selection**: The hook's arguments name the behaviors a registration runs, `reads`, `headings`, and `output`, and all of them run without arguments.

### Changed

- **Ignored documents**: The hook adds no heading context to documents that a `.mddtignore` leaves out, reading the ignore files as the checker does.
- **Reading the output**: The checking procedure and `SKILL.md` ask agents to read the checker's text output whole, and point scripts that process findings to `--format json`.

## 1.1 &mdash; 2026-11-23

### Added

- **Hook**: `scripts/mddt_hook.py` is an optional `PreToolUse` hook for Claude Code and Codex.
  It denies partial reads of READMEs, agent entries, and contributor guides.
  When an edit adds a heading, it points the agent to the skill and its writing procedure.
  `references/hooks.md` describes its behaviors, its registration, and its limits.

## 1.0 &mdash; 2026-11-19

The first version that the skill declares builds on commit [`8d5a104`](https://github.com/mirinae3145/mddt/commit/8d5a104c0d23a86992d2afc8098edea6f2fb7503), the last state without a version.
The entries below are changes from that baseline, whose existing features its documents describe and this file does not list.

### Added

- **Locked dependencies**: `scripts/mddt.py.lock` fixes the versions of all the checker's dependencies, so that a version of the skill keeps its errors over time.
- **Version**: `SKILL.md` declares the skill's version in the `metadata.version` field of its front matter.
- **Output contract**: The checker reference states which parts of the JSON output and exit statuses change only with a new first number.
- **Pinned versions**: The adoption guide pins a version tag instead of a revision, and default-branch jobs print the version they used.
