# Contributing

This guide covers design and review priorities, preparation for changes, and maintenance of the skill and checker.
It also covers versions, licensing, and verification, including how the repository applies the skill to itself.
The skill is meant for any agent and repository, so keep it independent of personal instruction sets, machine paths, and particular workflow tools.

## Design and review

mddt succeeds when following its model and procedures produces documents that readers can navigate and understand while preserving their meaning.
Contributions and reviews are judged first by that purpose.
The following concerns guide that judgment:

- **Usefulness**: Rules and procedures should solve identifiable writing or reading problems.
  Weigh their benefit against the complexity, time, and effort they add, including unnecessary fragmentation or repeated reading.
- **Coherence**: Judge how rules work together and whether the procedures make them practical to apply.
  Follow their consequences through a document, including cases where satisfying one rule puts pressure on another.
  The guarantees used by the reading procedure must follow from what the writing procedure and model require.
- **Checker support**: Detection and fix guidance should faithfully support the rules within the parser's limits.
  Judge a suggested fix by the meaning and structure it leaves, including requirements that the checker cannot decide.
  Keep rule text, procedures, examples, implementation, and summaries consistent when their shared meaning changes.
- **Evidence**: Use concrete documents and counterexamples to support judgments about a rule or procedure.
  Tests establish implementation behavior; examples, calibration, and self-conformance support only the claims they actually examine.
  Distinguish demonstrated benefits from assumptions and untested effects, including those recorded in the [README's limits](README.md#limits).

For a change, assess its effect on these concerns through the affected rules and their dependencies.
For a review of the whole project, assess the model, procedures, checker, and supporting evidence together.
Prioritize findings by their effect on the project's purpose, and state which concerns the review leaves unresolved.
Passing checks and finding local implementation defects alone do not establish the quality of the overall design.

## Before a change

What to read before a change depends on which files it touches:

- **Checker code**: A change to `skills/mddt/scripts/mddt.py` or `calibration/measure.py` needs the whole repository.
  The rule text, checker, registry, fix guidance, tests, summaries, and measurement script depend on one another.
  Reading only the touched files can leave them out of step.
  The license texts and the generated `skills/mddt/scripts/mddt.py.lock` can be skipped, as can the calibration inputs and outputs, which record one past round.
- **Skill documents, checker data, and tests**: Another change inside `skills/mddt/` or `tests/` needs `SKILL.md` and the skill's reference documents.
  For each code whose rule text, registry entry, fix guidance, or tests it changes, it also needs what [changing a rule](#changing-a-rule) lists for that code.
  That includes the code's detection in `mddt.py` and its tests, but not the rest of the checker.
  The tests keep codes, rule locations, numeric limits, and options in step across the checker, so the rest can stay unread.
- **Repository documents**: A change to another document, such as README or this guide, needs the skill's reference documents.
  The repository's documents follow the model, as [self-conformance](#self-conformance) describes, and the checker covers only part of it.
  The change also needs the documents that the changed text summarizes or that summarize it.
- **Hook**: A change to `skills/mddt/scripts/mddt_hook.py` needs [hooks](skills/mddt/references/hooks.md) and `tests/test_hook.py`.
  The hook does not import the checker, so the rest of the repository can stay unread.
  It repeats the checker's reading of `.mddtignore`, though, so a change to that reading in either script updates both, and their tests share its pattern cases.
- **Licensing and configuration**: A change to licensing or repository configuration, such as `REUSE.toml`, `LICENSES/`, `.github/`, or the dotfiles at the repository root, needs only this guide.

## Checker layout

The checker keeps each kind of content in one place.

- **Detection**: `skills/mddt/scripts/mddt.py` decides what to report and contains no fix guidance.
- **Registry**: `skills/mddt/scripts/rules.toml` holds each code's severity, output group, summary, and rule location.
- **Fix guidance**: `skills/mddt/scripts/fixes.toml` holds the text printed with each code's findings.
  It is one file so that related codes keep consistent wording and option order.
- **Dependencies**: `skills/mddt/scripts/mddt.py.lock` fixes the versions of the dependencies that `mddt.py` declares, so that one version of the skill keeps its results over time.
  Update it with `uv lock --script skills/mddt/scripts/mddt.py --upgrade` in a change of its own, judging its effect on errors as [versions](#versions) describes.
  CI checks that the lockfile matches the dependencies in the script's metadata.

The rule behind each code is marked in the skill's reference documents with a comment such as `<!-- code: list-intro -->` at the end of the rule's line.
Tests check that the registry, fix guidance, and markers name the same codes, and that each marker lies inside its rule location.
They also check that links between skill documents resolve.

Codes are permanent identifiers.
Change a code's severity or wording in the registry instead of renaming it, and add fix guidance with every new code.

The checker reports only what a parser can decide or flag for judgment.
Choices that depend on meaning, such as whether content belongs in a section, list, or table, stay with the writer.

## Changing a rule

Each rule is stated once for writers and once for the checker, and other documents point to those statements or restate them.
A change to a rule updates these together:

- **Rule text**: the rule in the skill's reference documents, with its code marker, and its entry in `references/terms.md` when the rule defines a term.
- **Checker**: the detection and constants in `mddt.py`, and the code's entries in `rules.toml` and `fixes.toml`.
- **Summaries**: the overview of `model.md`, which `SKILL.md` and README condense, when what the model covers changes.
- **Checker reference**: `references/checker.md`, which README, `SKILL.md`, and `--help` point to, when options, file selection, output, or exit statuses change.
- **Recognized conventions**: `references/conventions.md`, when a convention's recognition or omitted codes change; tests compare its table with the checker.
- **Restatements**: passages that repeat the rule in other words, such as the examples in `references/examples.md`, the guarantees table in `references/reading.md`, and the limit of seven in `references/writing.md`.

Tests also check that the numbers in `model.md` and in `rules.toml` summaries match the checker's constants, and that the checker reference lists every option.
The calibration inputs and outputs record one past round, so they are not updated when a rule changes.
`calibration/measure.py` imports the checker's internals, so a change to the names it uses updates it as well.

## Versions

The skill's version is the `metadata.version` field in the front matter of `skills/mddt/SKILL.md`.
It has two numbers, `MAJOR.MINOR`, so that repositories that adopt mddt can tell which changes can alter the outcome of their checks.
Each number covers these changes:

- **Major**: Changes to the checker's errors for the same files and options, whether a rule changed or a bug was fixed.
  The errors are the error findings, identified by code, file, and location, and the exit status, but not the wording of messages.
  Findings that become errors, stop being errors, or disappear count too, so one major version gives the same files and options the same errors.
  The cause does not matter, since dependencies, file selection, link resolution, and `.mddtignore` matching can change errors as detection does.
- **Minor**: Every other change to the skill folder, such as new warnings, fix guidance, or revised procedures.

Scripts read the checker's JSON output and exit status, so part of the output is a contract as well:

- **Contract**: The names and meanings of JSON keys and fields, and the meanings of exit statuses.
  Changing them needs a major version, and such changes are avoided even then.
- **Outside the contract**: Added keys and fields, the text output, and the wording of messages, which can change in a minor version.

The version is raised as follows:

- **Release scope**: The maintainer groups changes for entry into `main` through a pull request or a direct merge.
  A contribution keeps the current version while that set is open, even when its major or minor impact is already clear.
  Changes confined to files outside `skills/mddt/`, such as tests, CI, or repository documents, leave the version unchanged.
- **Release commit**: Once the set entering `main` is settled, it gets one version increase if it touches `skills/mddt/`.
  A separate final commit sets the version and adds the changelog section for the whole set.
  This lets several contributions share a release without claiming its number on competing branches.
- **Best effort**: Whether a change alters errors is judged without a fixed set of inputs.
  The repository's own documents aim for no findings, so their results cannot show such a change.
- **Changelog and tag**: Each raise adds a section for its version to [the changelog](CHANGELOG.md), where a major version lists its changes to errors first.
  The merged commit gets the tag `vMAJOR.MINOR`, matching the front matter.
  Tests check that the changelog's newest section names the version in the front matter.

## Licenses

Every file is covered by a license entry in `REUSE.toml`.
Code and checker data are MIT, documentation is CC BY 4.0, and configuration such as `.gitignore`, `.mddtignore`, `.rumdl.toml`, and the CI workflow is CC0.
Place a new file under a covered path, or add it to the matching entry.
Running `uvx reuse@6.3.0 lint` from the [REUSE tool](https://reuse.software/) confirms that every file is covered.

## Verification

A change is verified by the tests, and a change to the repository's documents also by checking them against the model and linting them.
The CI workflow in `.github/workflows/ci.yml` runs these checks on pull requests and pushes to `main`.
It runs the tests only under coverage, and its document check is the plain run of the documented command.
Self-conformance aims for no warnings, so the document check fails on mddt warnings as well as errors.

### Self-conformance

The repository applies the skill to itself on a best-effort basis, aiming for these properties:

- **Model conformance**: The repository's documents follow the document model, including the judgment rules that the checker does not decide.
  Apart from the generated calibration material, they also pass the checker without errors or warnings.
- **Formatting**: The same documents pass the Markdown linter configured in `.rumdl.toml`, which covers formatting that the model leaves out.
- **Checker consistency**: Tests keep the checker's codes, rule locations, numeric limits, and options in step with the reference documents.
- **Self-containment**: The skill folder works without files outside it, since it holds the checker's specification and an index of terms.

### Tests

Run the behavioral checks from the repository root:

```bash
python3 -m unittest discover -s tests -v
```

The tests run the checker through `uv run`, so uv must be installed.
Outside the coverage run, the hook's tests run it with the same Python interpreter as the tests, since it uses only the standard library.
Add a test with each new code or behavior change, including a case that must not be reported.

After changing `mddt.py` or `mddt_hook.py`, also run the tests with coverage, which must reach every line and branch of both scripts:

```bash
MDDT_COVERAGE=1 python3 -m unittest discover -s tests
uvx coverage@7.17.2 combine
uvx coverage@7.17.2 report -m --fail-under=100
```

The coverage run builds one environment from the checker's locked dependencies and starts each checker and hook run in it with `python -m coverage`.
It skips uv's script mode and the script's Python requirement, so the plain run remains the check that the documented command works.

Code that the tests do not reach is handled as follows:

- **Specified behavior**: A line that decides a finding, file selection, output, or exit status needs a test, and it is never excluded.
  Specified behavior is what the model, the checker or hook reference, or a comment in either script states.
- **Unspecified conditions**: A guard against another platform, a broken registry, impossible parser output, or a similar unspecified condition is excluded.
  Mark it with `# pragma: no cover`, or `# pragma: no branch` for one side of a branch, followed by the reason on the same line.

Reviewers judge each new exclusion in the diff.
The coverage version is pinned in this guide, the test helper, and the CI workflow, and it is updated in all three together.

### Documents

The repository's own documents follow the model, as [self-conformance](#self-conformance) describes.
Changes to them follow the skill's [writing procedure](skills/mddt/references/writing.md) at both ends.
Before writing, place new content as [placing a document](skills/mddt/references/writing.md#placing-a-document) describes.

Once the content settles, reread each changed part or topic whole against the model's judgment rules.
These include divisions, levels of detail among siblings, and summaries in parent documents.
Where a rule's application is unclear, compare with the [examples](skills/mddt/references/examples.md).

Then run the checker from the repository root, which decides only the rules a parser can see:

```bash
uv run skills/mddt/scripts/mddt.py .
```

The tracked `.mddtignore` leaves out the generated material in `calibration/`.
Self-conformance aims for no warnings, and CI fails on them.
Raise a warning that judgment would keep in the pull request, since keeping it means changing the checker, its rule, or this aim.

Finally, lint the documents with the pinned version of [rumdl](https://github.com/rvben/rumdl):

```bash
uvx rumdl@0.3.2 check .
```

`.rumdl.toml` turns off the line length rule, since each sentence has its own line, and fixes the list and emphasis markers in use.
It also leaves out the generated calibration material.
`uvx rumdl@0.3.2 fmt .` fixes most formatting findings automatically.
Update the pinned version in a change of its own, because new rules can report findings in unchanged documents.
