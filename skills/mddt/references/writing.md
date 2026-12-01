# Writing and restructuring

This procedure applies the [document model](model.md) when creating a document, adding, moving, or removing content in one, or restructuring a tree.
It covers placing a document in the tree, choosing forms, and rules for new writing.
It also covers growing and shrinking structure, restructuring an existing tree, and checking the result.
The model holds the rules, and this document adds only the steps and the rules that apply only when writing.

## Placing a document

In an existing collection, use the request, contributor guidance, and the affected documents to decide whether and where to apply the model.
A repository may use mddt for its handbook while another set of documents follows its own template.
Outside the model's scope, follow the document's established conventions when making the requested change.

For content the model covers, decide where it sits in the tree.
When adding to an existing document, place only the added content.
Change the structure around it only where the addition requires it, as [growing and shrinking](#growing-and-shrinking) describes.
When a task creates several documents, identify the tree each one joins and place them from each entry down.
The placement takes these steps:

1. State in one or two sentences what the content is and what it covers.
   This statement starts both the overview and the parent's summary.
   If it does not fit in two or three sentences, the content probably holds several topics or kinds.
1. For a document that needs a parent, find that parent and plan the summary and link it will carry.
   The parent carries the planned summary until the child settles, and then the summary is rewritten as [rules for new writing](#rules-for-new-writing) describe.
   For a new entry, identify how readers will find it, and introduce it from the collection overview when its readers need it.
1. Decide whether the content is a part of an existing topic, a new topic in an existing file, or a file of its own.
   Short topics that the same reader needs for the same task stay together in one file, as parts or as topic H2s.
   A topic gets its own file when it serves another reader or task, outgrows its siblings, or needs more than two heading levels.
   A new file goes into its parent's folder, or into the parent's companion folder when the parent is not an index file.
   In agent instructions and skills, that parent defaults to the entry itself, as [their depth rule](uses.md#agent-instructions-and-skills) describes.
1. Decide each new topic's kind with [document kinds](kinds.md#document-kinds), using the vocabulary in [common uses](uses.md).
1. For a new topic set or a large file, sketch the [topic-by-type review](kinds.md#topic-by-type-review) to see which blocks each subject needs.

## Choosing forms

Start from each block's information type and its [default form](kinds.md#default-forms).
Then adjust with the criteria in [sections, lists, and tables](model.md#sections-lists-and-tables).
When a choice stays unclear, compare with the [examples](examples.md).

For existing content, compare the facts and conditions before and after changing its form.
A decision table must expose every case, including cases the source leaves unresolved.
Do not turn a missing case into a policy.
Ask for the missing decision, and mark its outcome as unspecified only when no decision is available.

The same content can be a topic with sections or a list with names.
A short set of parallel options reads best as a list:

```markdown
## Output formats

- **Text**: Groups findings by code and prints fix guidance once per code.
- **JSON**: Lists each finding with its file, lines, code, severity, and message.
```

When each option needs several paragraphs, other documents link to it, or it must appear in the table of contents, it becomes a section:

```markdown
## Output formats

The checker writes text by default and JSON on request.

### Text output

Findings are grouped by code, ...

### JSON output

Each finding is an object with ...
```

## Rules for new writing

Some rules apply only when writing, not when judging existing text:

- **Bold names**: Write names in list items in bold, even though the model accepts other forms.
  Link text is the exception, because its wording follows its target.
- **Named references**: Refer to other content by linking to its heading, not by position words such as "above" or "below".
  Use the target's title as the link text where the link introduces it, such as a parent's link to a child.
  Where the sentence already says what the reader will find, a shorter text that still identifies the target is enough.
- **Overviews and summaries last**: When the content settles, rewrite the H1 overview and each topic overview to match it.
  Then rewrite the parent's summary of each document whose H1 overview the task wrote or changed, condensing the settled overview, not the planned summary.
  Work up from the deepest changed documents, because a parent's own overview can change once its summaries do.
  A MADR record's title stands in for its overview, as [project records](uses.md#project-records) describe.
  When that title changes, rewrite each parent link whose text is the old title, since that text serves as the link's summary.

## Growing and shrinking

Structure changes as content grows or shrinks, and the promotion ladder in [headings and promotion](model.md#headings-and-promotion) governs both directions.

- **When a list item needs named children**: Promote its name to the heading level the content needs, or remove the names.
- **When a section needs H4**: Move the topic to its own file, placed as [placing a document](#placing-a-document) describes, and leave a summary and link behind.
- **When a topic shrinks to one subsection**: Remove the subsection heading so that the topic becomes a part.
- **When one sibling outgrows the others**: Promote it and leave a summary and a link in its place.
  Alternatively, move only the excess detail to a topic at that level.
- **When a block of another kind or level grows**: Move it to a topic of its own, as [blocks of another kind or level](kinds.md#blocks-of-another-kind-or-level) describes.
- **When a change alters what a part or topic answers**: Rewrite that part or topic as a unit from the question it now answers.
  Appending to its end or patching single sentences leaves its old order and form in place.
  Keep its facts, and leave the parts and topics around it as they are.

Moving content does not rewrite it.
Keep the wording of moved content unless the move itself requires a change, such as replacing a position word with a link.
Otherwise a move rewrites only a part or topic whose question it changed.
A requested restructuring also makes a forms pass over the content it does not rewrite, as [restructuring an existing tree](#restructuring-an-existing-tree) describes.
A requested content change, such as adding, removing, correcting, or condensing facts, may rewrite a part or topic as far as it reaches.

GitHub derives a heading's ID from its text and adds `-1`, `-2`, and so on to IDs already used earlier in the file.
A heading that changes level but keeps its text and position therefore keeps its ID.
Adding, removing, or reordering a heading whose ID repeats another's in the file can shift the IDs of the later repeats.
For example, swapping two sections named `Examples` exchanges which content `#examples` and `#examples-1` identify.
The checker cannot see this, so after such a change or a rename, compare old and new IDs and repoint links to their former content.

Moving a heading to another file also changes its path.
Update links to the old path as [links resolve](model.md#links-between-documents) describes.

## Restructuring an existing tree

A requested restructuring, such as bringing a repository's documents to the model for the first time, places existing content again rather than adding new content.
It applies the other steps of this procedure in this order, so that moves, the forms pass, rewrites, and checks do not undo one another:

1. Read the tree from its entry document, as [choosing files](reading.md#choosing-files) describes, and run the checker on the whole collection, adding `--review` only for that tree.
   Keep the findings as a baseline to compare the result with, not as a list of work to clear.
   Keep the original documents as well, such as a base revision or a copy outside the collection, because later comparisons rely on them.
1. Note the question, kind, and reader of each file and topic.
   Also note links into the tree from outside the collection, such as other repositories or instructions, which the checker cannot see.
1. Design the target tree from the entry document down before moving anything, placing each topic as [placing a document](#placing-a-document) describes.
   Also decide which records of a past state, such as decided decision records and dated history entries, the project keeps as written.
   When the request and the project's guidance leave that choice, the target tree, or the scope open, show the design to the requester first.
   When no one can answer, follow the design and report it with the result.
1. Move files first and headings within files second, updating the links to each moved target.
   Keep the wording of moved content, as [growing and shrinking](#growing-and-shrinking) describes.
   Then compare the content before and after the moves, so that none was dropped or duplicated.
   While the wording is kept, comparing sorted lines other than headings and blank lines, with duplicates kept, can show this.
   The differences left should be only the changes that the moves required, such as updated links.
1. Make a forms pass over each block outside the parts and topics whose question the new structure changed, whether it moved or not.
   Change each block whose form departs from its [default form](kinds.md#default-forms) without a reason in [sections, lists, and tables](model.md#sections-lists-and-tables) or in a [recognized convention](conventions.md).
   Rules or steps written as prose are common cases.
   Split sentences and paragraphs over the [length limits](model.md#paragraphs-and-sentences) where each condition stays with what it qualifies, and keep them whole where it would not.
   Compare each block's facts before and after, including which item each condition qualifies, as [choosing forms](#choosing-forms) describes.
   - The pass leaves the records that step 3 keeps as written.
1. Rewrite the parts and topics whose question the new structure changed.
   Then rewrite overviews and parent summaries from the deepest changed documents up, as [rules for new writing](#rules-for-new-writing) describe.
1. Check the result as [checking](#checking) describes for a requested restructuring, running the checker on the whole collection.
   Compare the facts of each rewritten part and topic with the originals, since earlier steps compared the moves and the forms pass.

The writer can miss what the result says differently from the originals and where a reader cannot follow it.
Before reporting completion, offer the requester a review by readers who did not do it, such as another person, a fresh session, or another agent.
Give the reviewers the documents and the readers noted in step 2, but not the writer's conclusions.
The requester chooses either or both of these reviews:

- **Source review**: Compares the result with the original documents for lost or added facts, conditions that moved to another item, and changed dates.
- **Reading review**: Follows the tree from its entry through its readers' tasks, as [reading a document tree](reading.md) describes, and reports where a task fails.

Fix the findings that the restructuring caused, check the result again, and report those that the originals already had.
When no one can answer the offer, or the requester declines it, the report says that no review was made.

Keep moves, the forms pass, and rewrites in separate steps that a reviewer can follow, such as separate commits.
Report outside links whose targets changed, since updating them lies outside the collection.

A large tree can be restructured one subtree at a time, from the entry document down.
A writer who can delegate can offer, before the forms pass, to run it and the source review in parallel batches of files.
A reading review splits by reader task instead, since it follows the tree from its entry.
Each batch gets the same brief and reports the passages it is unsure of.
The writer checks each batch's changes against the originals, reading the reported passages, before accepting it.

## Checking

Checking combines a reread against the model's judgment rules with the checker, which reports what a parser can decide or flag.
Check the result as follows:

1. Once the content has settled, reread each part or topic you changed as a whole.
   Judge whether the changes fit its question, order, and forms, and compare with the [examples](examples.md) where a rule's application is unclear.
   - **Alongside other work**: When the documents change with other work, such as code, the content settles when that work does.
   - **Unchanged rendering**: A part or topic whose changes all leave the rendered document as it was needs no reread.
     Such changes include one-sentence line splits and link target updates after a move, but not a blank line, which splits a paragraph.
   - **Requested content changes**: A part or topic that received a content change the task requested is reread, even when the task otherwise only restructures.
1. Run the checker on the files within the model's scope that you created or changed.
   Check the whole collection when such a change adds, removes, moves, or renames a file, or removes, moves, or renames a heading.
   After adding child documents, add `--review` to see links that lack summaries.
   Information findings rest on approximate detection, so judge each one before acting on it.
   - **Reading the output**: Read the text output whole, since each code's fix guidance says how to apply its findings.
     A filter that keeps only finding lines hides that guidance and the `reread:` line, so a script that processes findings reads `--format json` instead.
1. Fix structural findings before sentence-level ones, because structural fixes move sentences.
   Before applying a fix, judge the structure it will produce against the model, including the rules whose warnings it may raise.
   After fixing, reread each fixed part or topic whole.
1. Run the checker again, fix only errors that the fixes introduced, then run it a last time and report what remains.
   Judge a fix by the structure it produces, not by the number of findings.
   Keep a fix that serves the reader better even when it raises another warning, and judge that warning like any other.
   Do not undo a fix only because it raised a warning, or choose one only because it raises none.
   A warning that remains after judgment is a valid outcome, and the goal is not zero warnings.

Findings apply to what the current task created or made worse.
For example, adding items that push a list past seven makes that warning part of the task.
Findings the task did not cause, and requests to restructure, are handled as follows:

- **Existing warnings**: Leave them, or reconsider them while giving the existing structure priority.
- **Existing errors**: Fix them inside the section you are editing, and report the rest without fixing them.
- **Requested restructuring**: When the user asks for the structure to be reorganized, as in [restructuring an existing tree](#restructuring-an-existing-tree), apply all structural findings.
  Apply sentence-level findings as well where the fix leaves the rendered document as it was, such as splitting lines for `line-sentences`.
  Other sentence-level findings need rewriting, which the procedure's rewrites and forms pass take up.
  A finding kept because its fix would separate a condition from what it qualifies is a valid outcome, like other warnings that remain after judgment.
  So is one in a block whose form a recognized convention fixes, or in a record kept as written.

When a structural finding is unclear, read the outline the checker prints for that file.
It shows how each H2 was classified, the deepest list nesting in each section, and how many items carry names in each form.
