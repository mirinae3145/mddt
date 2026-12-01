# Adopting mddt in a repository

This guide is for maintainers and agents who make mddt part of a repository's writing conventions.
It covers choosing documents and their entries, what the contributor guidance states, the first restructuring, and an optional CI check.
Take the steps in this order, because each one relies on the one before it.

## Documents in scope

Decide which Markdown files follow the model before changing any of them.
Documentation that people or agents read follows it, including README, contributor guidance, guides, and agent instructions and skills.
Identify the entry of each independent tree in scope, and introduce from the repository README those that its readers need, with summaries.

Leave out documents that are not meant to follow it, such as user-provided originals, generated material, templates, and fixtures.
List them in a `.mddtignore`, as the [ignore file](ignore-file.md) describes, so that every check skips them.

Changelogs and MADR decision records need no line in `.mddtignore`, because the checker already applies their [conventions](conventions.md).
The repository's Markdown linter keeps its formatting rules, which mddt does not cover.

## Contributor guidance

The repository's contributor guidance makes the skill's procedures a requirement for changing and reading its Markdown.
A link to the document model alone is not enough.
Some requirements live only in the procedures, such as placing content first and rereading changed topics whole.
The guidance states the following:

- **Procedures**: Contributors follow the [writing procedure](writing.md) before and after editing Markdown.
  The guidance names both ends of it: placing content before writing, and rereading changed topics whole once the content settles.
  Sentence-only corrections and formatting changes that leave the structure as it was need no placement plan.
  To find or verify information in the documents, contributors follow the [reading procedure](reading.md).
- **Getting the skill**: Contributors use an installed copy of the skill or a checkout of the mddt repository.
  Either one gives them the reference documents and the checker.
- **Entry**: Contributors start from the skill's entry, `SKILL.md`, which says which reference documents each task needs.
  A link straight to one procedure can stand in for the skill, so that the model and the other procedure go unread.
- **Repository placement**: The guidance adds only what is specific to the repository.
  Examples are what the README holds, where canonical contracts live, and which index introduces the guides.
  Link to the procedures for their full steps rather than restating them, so that the guidance does not fall behind mddt.
  A summary that keeps only the checker's part, such as running it and judging its findings, invites skipping the rest.
- **Requirements, not request handling**: The guidance states what a change must satisfy and where the knowledge it relies on lives.
  Handling a kind of request, such as one to restructure existing documents, belongs to the skill, which agents read from its entry.
  Guidance that maps requests to parts of the skill becomes a repository-wide skill rather than contributor guidance.
- **Role of the checker**: Writers and reviewers judge placement, kinds, and summaries, which the checker does not decide.
  A run without errors is the minimum, not evidence that a document conforms.
- **Reports**: A change that keeps a warning after judgment can say why where reviewers will see it, such as in the change description.
  Require more, such as the skill version or the files checked, only when the repository already records validation that way.

The guidance can open with sentences like the following, which name the skill's entry and its procedures before the model or the checker:

```markdown
For Markdown changes, start from the mddt skill's entry, `SKILL.md`, and follow its writing procedure.
Place content in the document tree before writing it, and reread each changed topic whole once it settles.
The checker then covers only the requirements a parser can decide.
To find or verify information in these documents, follow the skill's reading procedure.
```

Point to this guidance from the contributing guide, where contributors look before a change.
Add it before the first restructuring, or in the same change, so that reviewers judge the restructuring against it.

## First restructuring

Existing documents rarely follow the model, so adoption usually starts with a restructuring of the whole collection.
Carry it out as [restructuring an existing tree](writing.md#restructuring-an-existing-tree) describes, as a change of its own rather than alongside other work.
The `.mddtignore` and [contributor guidance](#contributor-guidance) that adoption adds can still join that change.
Its baseline of findings shows where the documents started, and it is not a target to drive to zero.
Warnings that remain after judgment are a valid outcome, as [checking](writing.md#checking) describes.

## Continuous integration

A CI job can run the checker as an automated minimum check, but it is optional and does not replace review.
A job that fits the checker's design has these properties:

- **Errors on the whole repository**: Errors fail the job in every file.
  A moved or renamed file can break links in files that a change did not edit.
  A missing anchor is only a warning, because the checker approximates heading IDs, so this check does not catch renamed headings.
- **Warnings on changed files**: Warnings call for a writer's judgment, so the job reports them only in changed files and does not fail on them.

The skill's version is `metadata.version` in the front matter of `SKILL.md`.
Its first number rises whenever the same documents can get different errors or exit status, as the [checker reference](checker.md#exit-status-and-versions) describes.
Every change to the skill on the mddt repository's default branch carries a new version, so the version identifies the rules a run used.

The job either pins a version or follows the default branch.
Both are valid, and each asks for its own upkeep:

| Approach | Findings | Upkeep |
| --- | --- | --- |
| Pinned version | Change only when the pin changes, so a run can be reproduced | Pin a version tag, such as `v1.0`, and update it in a change of its own, since a new first number can report errors in untouched documents; contributors whose local skill differs tell the two sets of findings apart |
| Default branch | Follow the latest version without a change to the repository | Print the version each run used, since a new first number can fail the job without a change to the repository |

The [checker reference](checker.md) describes the output formats and exit statuses that a CI script reads.
