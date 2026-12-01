# Restructuring an existing tree

A requested restructuring places existing content again rather than adding new content, as in the first restructuring when [adopting mddt in a repository](adopting.md).
This document orders the steps of the [writing procedure](writing.md) for a tree, with comparisons against the originals, and covers the independent review and large trees.
Read the writing procedure as well, since the steps apply its parts.

## Steps

When the scope holds several trees, such as a repository's documentation and a skill, take steps 1 to 3 for all of them together.
Content can move between them, and the collection overview introduces their entries.
The later steps can then go one tree at a time.

Take the steps in this order, so that moves, the forms pass, rewrites, and checks do not undo one another:

1. Read the tree from its entry document, as [choosing files](reading.md#choosing-files) describes, and run the checker on the whole collection, adding `--review` only for that tree.
   Keep the findings as a baseline to compare the result with, not as a list of work to clear.
   Keep the original documents as well, such as a base revision or a copy outside the collection, because later comparisons rely on them.
1. Note the question, kind, and reader of each file and topic.
   Also note links into the tree from outside the collection, such as other repositories or instructions, which the checker cannot see.
1. Design the target tree from the entry document down before moving anything, placing each topic as [placing a document](writing.md#placing-a-document) describes.
   Also decide which records of a past state, such as decided decision records and dated history entries, the project keeps as written.
   When the request and the project's guidance leave that choice, the target tree, or the scope open, show the design to the requester first.
   When no one can answer, follow the design and report it with the result.
   - The forms pass and the rewrites leave a kept record, which still takes link updates and the fixes of its errors.
   - List a record that must stay untouched in a `.mddtignore` instead, as the [ignore file](ignore-file.md) describes, so that the checks skip it.
1. Move files first and headings within files second, updating the links to each moved target.
   Keep the wording of moved content, as [growing and shrinking](writing.md#growing-and-shrinking) describes.
   Then compare the content before and after the moves, so that none was dropped or duplicated.
   While the wording is kept, comparing sorted lines other than headings and blank lines, with duplicates kept, can show this.
   The differences left should be only the changes that the moves required, such as updated links.
1. Make a forms pass over each block outside the parts and topics whose question the new structure changed, whether it moved or not.
   Change each block whose form departs from its [default form](kinds.md#default-forms) without a reason in [sections, lists, and tables](model.md#sections-lists-and-tables) or in a [recognized convention](conventions.md).
   Rules or steps written as prose are common cases.
   Split sentences and paragraphs over the [length limits](model.md#paragraphs-and-sentences) where each condition stays with what it qualifies, and keep them whole where it would not.
   Compare each block's facts before and after, including which item each condition qualifies, as [choosing forms](writing.md#choosing-forms) describes.
   - Run the checker on the moved documents first, since the baseline's lines no longer match them.
   - Take up its structural findings in these blocks before the pass, as [checking](writing.md#checking) describes, because structural fixes move sentences.
   - The pass leaves the records that step 3 keeps as written.
1. Rewrite the parts and topics whose question the new structure changed.
   Then rewrite overviews and parent summaries from the deepest changed documents up, as [rules for new writing](writing.md#rules-for-new-writing) describe.
1. Check the result as [checking](writing.md#checking) describes for a requested restructuring, running the checker on the whole collection.
   Compare the facts of each rewritten or fixed part and topic with the originals, since earlier steps compared the moves and the forms pass.

Keep moves, the forms pass, and rewrites in separate steps that a reviewer can follow, such as separate commits.
Report outside links whose targets changed, since updating them lies outside the collection.

## Independent review

The writer can miss what the result says differently from the originals and where a reader cannot follow it.
Before reporting completion, offer the requester a review by readers who did not do the work.
Such a reader can be another person, a fresh session, or another agent.
Give the reviewers the documents and the readers noted in step 2, but not the writer's conclusions.
The requester chooses either or both of these reviews:

- **Source review**: Compares the result with the original documents for lost or added facts, conditions that moved to another item, and changed dates.
- **Reading review**: Follows the tree from its entry through its readers' tasks, as [reading a document tree](reading.md) describes, and reports where a task fails.

Fix the findings that the restructuring caused, check the result again, and report those that the originals already had.
When no one can answer the offer, or the requester declines it, the report says that no review was made.

## Large trees

A large tree can be restructured one subtree at a time, from the entry document down.

A writer who can delegate can offer, before the forms pass, to run it in parallel batches of files.
A source review that the requester chooses can run in batches as well, by agents that did not make the changes they review.
A reading review splits by reader task instead, since it follows the tree from its entry.
Each batch gets the same brief and reports the passages it is unsure of.
The writer checks each forms-pass batch's changes against the originals, reading the reported passages, before accepting it.
