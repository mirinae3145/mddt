#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Taeha Shin
# SPDX-License-Identifier: MIT
# /// script
# requires-python = ">=3.11"
# dependencies = [
#   "markdown-it-py>=3", "mdit-py-plugins>=0.4", "spacy==3.8.18",
#   "en-core-web-md @ https://github.com/explosion/spacy-models/releases/download/en_core_web_md-3.8.0/en_core_web_md-3.8.0-py3-none-any.whl",
# ]
# ///
"""Check Markdown files against the mddt document-tree model.

The checker reports only the outer boundary of the model: violations a parser
can decide (errors), signals that need a writer's judgment (warnings), and,
with --review, information for a deliberate review of structure.
Choosing between sections, lists, and tables inside that boundary is left to
the writer.

Detection metadata lives in rules.toml and fix guidance in fixes.toml, so that
this file holds only detection logic.
"""
from __future__ import annotations

import argparse
from dataclasses import dataclass, field
import fnmatch
from functools import cache, cached_property, lru_cache
from html import unescape
from html.parser import HTMLParser
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tomllib
import unicodedata
from urllib.parse import unquote

from markdown_it import MarkdownIt
from markdown_it.rules_inline import StateInline, html_inline
from markdown_it.rules_inline.backticks import backtick
from markdown_it.tree import SyntaxTreeNode
from mdit_py_plugins.dollarmath import dollarmath_plugin
from mdit_py_plugins.front_matter import front_matter_plugin

SCRIPT_DIR = Path(__file__).resolve().parent
# Rule locations in the output name the skill folder as the script was run,
# without resolving symbolic links, so that they match the folder the agent
# installed; a script linked on its own falls back to the folder it lives in.
_RUN_SKILL_DIR = Path(os.path.abspath(__file__)).parent.parent
SKILL_DIR = _RUN_SKILL_DIR if (_RUN_SKILL_DIR / 'references').is_dir() else SCRIPT_DIR.parent
FIXES = SCRIPT_DIR / 'fixes.toml'
REGISTRY = SCRIPT_DIR / 'rules.toml'

LIST_TYPES = {'bullet_list', 'ordered_list'}
# Blocks that neither introduce nor interrupt content, such as comments.
TRANSPARENT = {'html_block', 'front_matter'}
GROUP_ORDER = {'structure': 0, 'sentence': 1}
SEVERITY_ORDER = {'error': 0, 'warning': 1, 'info': 2}
MAX_LIST_ITEMS = 7
NAME_MAX_WORDS = 6
# MD036 treats emphasis ending in punctuation as a sentence, not a heading.
HEADING_PUNCTUATION = '.,;:!?。，；：！？'
ISO_DATE = re.compile(r'(?<!\d)\d{4}-\d{2}-\d{2}(?!\d)')
COLON_NAME = re.compile(r'^(?P<name>[^:：\n]{1,40}?)[:：](?:\s|$)')
LINK_NAME_TAIL = re.compile(r'^\s*(?:[:：—–]|-\s)')
CHANGELOG_NAME = re.compile(r'^changelog(\..*)?$', re.IGNORECASE)
# Every MADR template requires the context and either section of the second
# set, compared as README closing titles are. A draft without its outcome
# still lists its options, so either one identifies a record.
MADR_CONTEXT = 'context and problem statement'
MADR_DECISION = {'decision outcome', 'considered options'}
# The H2s of the MADR templates from 2.1 to 4.0, whose structure the template fixes.
MADR_SECTIONS = frozenset({
    'context and problem statement', 'decision drivers', 'considered options', 'decision outcome',
    'validation', 'pros and cons of the options', 'more information', 'links',
})
# Conventional closing notices and pointers, only as a README's final H2 group.
# Exact titles keep substantive sections such as "License configuration" out.
README_CLOSING_TITLES = {
    'license', 'licenses', 'licence', 'licences', 'copyright',
    'acknowledgments', 'acknowledgements', 'credits', 'citation', 'citing',
    'ai disclosure', 'contributing',
}
# Section numbers such as "1.", "2.3", "B)", or "IV." followed by a title.
SECTION_NUMBER = re.compile(r'^(?:(?P<arabic>\d+(?:\.\d+)*)(?P<punct>[.)])?|(?P<alpha>[A-Z])[.)]|(?P<roman>[IVXLC]+)[.)])\s+\S')
ROMAN = {'I': 1, 'V': 5, 'X': 10, 'L': 50, 'C': 100}

# A folder's index file is the parent of the folder's other documents; the
# first name present wins, so a skill's SKILL.md outranks a README beside it.
INDEX_NAMES = ('skill.md', 'readme.md', 'index.md')
# Tools read these files by name, so they need no parent document.
ENTRY_NAMES = {'skill.md', 'agents.md', 'claude.md', 'gemini.md'}
# Findings whose fix moves content into a new file. In the tree of an agent
# file, their detail names the entry and the rule that places such files.
NEW_FILE_CODES = {'h1-multiple', 'heading-depth', 'section-count', 'sibling-imbalance', 'file-size'}
AGENT_DEPTH_RULE = 'uses.md#agent-instructions-and-skills'
URL_SCHEME = re.compile(r'^[a-z][a-z0-9+.-]*:', re.IGNORECASE)
# An origin on GitHub, in HTTPS, SSH, or scp-like form, such as git@github.com:owner/name.git.
GITHUB_REMOTE = re.compile(r'^(?:[a-z+]+://)?(?:[^@/]+@)?github\.com[:/]([^/]+)/([^/]+?)(?:\.git)?/?$',
                           re.IGNORECASE)
# A GitHub page of a file or folder at a ref, such as https://github.com/owner/name/blob/main/docs/a.md.
GITHUB_LINK = re.compile(r'^https://(?:www\.)?github\.com/([^/]+)/([^/]+)/(?:blob|tree)/([^?#]+)', re.IGNORECASE)

# Provisional thresholds for review information, to be calibrated against
# documents written to the model.
SIBLING_RATIO = 3
SIBLING_MIN_LINES = 20
FILE_MAX_LINES = 300

MAX_SENTENCES = 5
MAX_PARAGRAPH_RUN = 3
MAX_WORDS = 25
# Headings deeper than this level, and lists nested deeper than this depth, are
# errors; a list at exactly this depth is a warning.
MAX_HEADING_LEVEL = 3
MAX_LIST_DEPTH = 3
# Prose keeps one sentence per line, so a sentence ends where a line ends with
# sentence punctuation; a colon ends the sentence that introduces a list.
SENTENCE_END = re.compile(r'[.!?。！？:：][\'"”’)\]*_]*$')
UNIT_END = re.compile(r'[.!?。！？][\'"”’)\]*_]*$')
CLAUSE_SEPARATOR = re.compile(r';|(?<!\d)[:—–]|[:—–](?!\d)')
BOUNDARY = re.compile(r'([.!?。！？])([\'"”’)\]*_]*)\s+([\'"“‘(*_]*)(\S)')
ABBREVIATIONS = {'e.g', 'i.e', 'etc', 'vs', 'cf', 'al', 'fig', 'no', 'dr', 'mr', 'mrs', 'ms', 'st', 'approx'}

KIND = {
    'heading': 'a heading',
    'table': 'a table',
    'fence': 'a code block',
    'code_block': 'a code block',
    'bullet_list': 'another list',
    'ordered_list': 'another list',
    'blockquote': 'a block quote',
    'hr': 'a thematic break',
    'paragraph': 'a paragraph',
}


@dataclass
class Diagnostic:
    path: str
    line: int
    end_line: int
    code: str
    detail: str


@dataclass(frozen=True)
class Convention:
    """A document format whose fixed structure the checker recognizes.

    Such a file keeps its format's structure, so the codes in omitted are not
    reported in it, and those in incoming are not reported for links into it.
    The codes in fixed are omitted only inside the H2 sections that the format
    names in sections, since sections a writer adds follow the ordinary rules.
    Every other rule, including the tree and link rules, still applies.
    """
    name: str
    label: str
    omitted: frozenset[str]
    incoming: frozenset[str] = frozenset()
    fixed: frozenset[str] = frozenset()
    sections: frozenset[str] = frozenset()
    # H2s are releases: they scope name forms and have no topic or part roles.
    releases: bool = False


# Release history grows unevenly and keeps its convention's headings.
CHANGELOG = Convention('changelog', 'a changelog', frozenset({
    'h1-overview', 'topic-overview', 'heading-depth', 'heading-number',
    'part-after-topic', 'topic-single-child',
    'list-single', 'list-length', 'section-count', 'sibling-imbalance', 'file-size',
    'list-intro',
}), incoming=frozenset({'anchor-to-part'}), releases=True)
# The title names the problem and its solution, so it stands in for the
# overview, and for the summary beside a link whose text is that title. The
# other codes fire on the template's sections, such as one argument for an
# option or long pros and cons beside short sections.
MADR = Convention('madr', 'a MADR decision record', frozenset({'h1-overview'}),
                  incoming=frozenset({'link-without-summary'}),
                  fixed=frozenset({'topic-overview', 'topic-single-child', 'part-after-topic',
                                   'list-single', 'sibling-imbalance'}),
                  sections=MADR_SECTIONS)


def title_key(text: str) -> str:
    """Compare titles without case or runs of whitespace."""
    return ' '.join(text.casefold().split())


@dataclass
class Heading:
    index: int
    level: int
    text: str
    line: int
    node: SyntaxTreeNode
    region: list[SyntaxTreeNode] = field(default_factory=list)
    is_topic: bool = False
    h3_count: int = 0
    has_children: bool = False


@dataclass
class DocumentLinks:
    title_key: str | None
    outgoing: list[tuple[str, int, bool, str]]


class HTMLAnchors(HTMLParser):
    """Collect every id and name attribute on actual HTML elements."""

    def __init__(self):
        super().__init__()
        self.anchors: set[str] = set()

    def handle_starttag(self, tag, attrs):
        for name, value in attrs:
            if name in ('id', 'name') and value is not None:
                self.anchors.add(value)


def load_registry() -> dict[str, dict]:
    with REGISTRY.open('rb') as f:
        registry = tomllib.load(f)
    for code, entry in registry.items():
        for key in ('severity', 'group', 'summary', 'rule'):
            if key not in entry:  # pragma: no cover - the registry tests reject a missing key
                raise SystemExit(f'mddt: registry entry {code} lacks {key}')
    return registry


def load_fixes() -> dict[str, str]:
    with FIXES.open('rb') as f:
        return tomllib.load(f)


def record_prose_span(rule):
    """Record source spans for code and comments recognized by an inline parser rule."""
    def record(state: StateInline, silent: bool) -> bool:
        start, count = state.pos, len(state.tokens)
        matched = rule(state, silent)
        if not silent and len(state.tokens) > count:
            token = state.tokens[-1]
            if token.type == 'code_inline' or token.content.startswith('<!--'):
                token.meta['prose_span'] = (start, state.pos)
        return matched
    return record


def parser() -> MarkdownIt:
    md = MarkdownIt('commonmark').enable('table').use(front_matter_plugin)
    md.inline.ruler.at('html_inline', record_prose_span(html_inline))
    md.inline.ruler.at('backticks', record_prose_span(backtick))
    return md


def link_parser() -> MarkdownIt:
    """Parse dollar math as GitHub renders it, so formulas such as $[A](z,t)$ hold no links.

    Link labels and the record titles they summarize use this parser. Other
    checks keep the plain parse on which their rules and thresholds were defined.
    """
    return parser().use(dollarmath_plugin, allow_space=False, allow_digits=False)


def start_line(node: SyntaxTreeNode) -> int:
    return node.map[0] + 1 if node.map else 1


def end_line(node: SyntaxTreeNode) -> int:
    return node.map[1] if node.map else start_line(node)


def inline_children(block: SyntaxTreeNode) -> list[SyntaxTreeNode]:
    """Return the inline nodes of a paragraph or heading, without empty text."""
    if not block.children or block.children[0].type != 'inline':  # pragma: no cover - markdown-it gives paragraphs and headings one inline child
        return []
    return [n for n in block.children[0].children
            if not (n.type == 'text' and not n.content)]


def plain_text(node: SyntaxTreeNode) -> str:
    if node.type in ('text', 'code_inline'):
        return node.content
    # Keep math delimiters when comparing a link label with a record title.
    if node.type in ('math_inline', 'math_inline_double'):
        return node.markup + node.content + node.markup
    if node.type == 'softbreak':
        return ' '
    return ''.join(plain_text(c) for c in node.children)


def block_text(block: SyntaxTreeNode) -> str:
    return ''.join(plain_text(n) for n in inline_children(block)).strip()


def is_badge_paragraph(block: SyntaxTreeNode) -> bool:
    """A paragraph of images or image links, such as README badges."""
    nodes = inline_children(block)
    if not nodes:  # pragma: no cover - a parsed paragraph has inline content
        return False
    for n in nodes:
        if n.type == 'image' or n.type == 'softbreak':
            continue
        if n.type == 'text' and not n.content.strip():
            continue
        if n.type == 'link' and n.children and all(c.type == 'image' for c in n.children):
            continue
        return False
    return True


def block_kind(block: SyntaxTreeNode, what: str) -> str:
    """Name a block next to a list or table, marking one of the same kind."""
    if block.type == 'paragraph' and is_badge_paragraph(block):
        return 'a paragraph of badges'
    if block.type == 'table':
        return 'another table' if what == 'table' else 'a table'
    if block.type in LIST_TYPES and what != 'list':
        return 'a list'
    if is_heading_like_emphasis(block):
        return 'an emphasized paragraph'
    return KIND.get(block.type, block.type)


def meaningful(blocks: list[SyntaxTreeNode]) -> list[SyntaxTreeNode]:
    return [b for b in blocks if b.type not in TRANSPARENT]


def overview_problem(heading: Heading) -> str | None:
    """Describe why the heading's region does not open with an overview."""
    for block in meaningful(heading.region):
        if block.type == 'paragraph' and is_badge_paragraph(block):
            continue
        if block.type == 'paragraph':
            return None
        return f'is followed by {KIND.get(block.type, block.type)} instead of an overview paragraph'
    return 'has no overview paragraph before the next heading'


def name_of(item: SyntaxTreeNode) -> tuple[str, str] | None:
    """Return (form, name) when a list item opens with a name.

    A name is whatever calls out what the item is about: a bold term, a short
    phrase followed by a colon, or link text followed by a separator.
    """
    if not item.children or item.children[0].type != 'paragraph':
        return None
    nodes = inline_children(item.children[0])
    if not nodes:  # pragma: no cover - a parsed paragraph has inline content
        return None
    first = nodes[0]
    if first.type == 'strong':
        return 'bold', plain_text(first).strip()
    if first.type == 'link':
        rest = nodes[1] if len(nodes) > 1 else None
        if rest is None or (rest.type == 'text' and LINK_NAME_TAIL.match(rest.content)):
            return 'link', plain_text(first).strip()
        return None
    # A colon inside a code span, as in `C0: note`, belongs to the code and
    # does not end a name, so the match runs on text whose code colons are masked.
    lead, masked, used = '', '', 0
    for n in nodes:
        if n.type not in ('text', 'code_inline'):
            break
        lead += n.content
        masked += re.sub('[:：]', ' ', n.content) if n.type == 'code_inline' else n.content
        used += 1
    match = COLON_NAME.match(masked)
    # A phrase ending in a colon with nothing after it introduces the item's
    # content, such as a code block, rather than naming the item.
    described = bool(lead[match.end():].strip()) or used < len(nodes) if match else False
    if match and described and len(match['name'].split()) <= NAME_MAX_WORDS:
        return 'colon', lead[:match.end('name')].strip()
    return None


def item_key(item: SyntaxTreeNode) -> str:
    named = name_of(item)
    if named:
        return named[1]
    if item.children and item.children[0].type == 'paragraph':
        return block_text(item.children[0])
    return ''


def is_mechanically_ordered(keys: list[str], names: bool = True) -> bool:
    """True when keys are sorted by date, name, or number, in either direction.

    Lists and headings in such an order can be scanned without understanding
    their content, so their length, and for headings the order of parts and
    topics, is not a structural problem.
    When every key holds a year-first date, such as a title ending in
    2026-10-29, the first date in each key decides, and keys of one date may
    come in any order.
    With names false, only date and number order count, for checks where a
    few keys could fall into name order by chance.
    """
    if not all(keys):
        return False
    dates = [ISO_DATE.search(k) for k in keys]
    if all(dates):
        values = [d.group() for d in dates]
    elif all(re.match(r'\d', k) for k in keys):
        values = [tuple(int(x) for x in re.findall(r'\d+', k)) for k in keys]
    elif names:
        values = [k.casefold() for k in keys]
    else:
        return False
    return values == sorted(values) or values == sorted(values, reverse=True)


def is_heading_like_emphasis(block: SyntaxTreeNode) -> bool:
    if block.type != 'paragraph' or end_line(block) - start_line(block) > 0:
        return False
    nodes = [n for n in inline_children(block)
             if not (n.type == 'text' and not n.content.strip())]
    if len(nodes) != 1 or nodes[0].type not in ('strong', 'em'):
        return False
    text = plain_text(nodes[0]).strip()
    return bool(text) and text[-1] not in HEADING_PUNCTUATION


def clean_prose(line: str, placeholder: str = '', *, units: bool = False) -> str:
    """Remove code, link targets, and URLs from lines whose comments are already blanked.

    With a placeholder, code spans become a single token and link text loses its
    sentence punctuation, which keeps sentence boundaries around them detectable.
    """
    # Entities such as &rightarrow; stand for symbols, not words.
    line = re.sub(r'&(?:[A-Za-z][A-Za-z0-9]*|#\d+|#x[0-9A-Fa-f]+);',
                  lambda m: unescape(m.group()) if units and unescape(m.group()) in ';:—–' else ' ', line)
    line = re.sub(r'`[^`]*`', f' {placeholder} ' if placeholder else ' ', line)
    line = re.sub(r'!\[([^\]]*)\]\([^)]*\)', ' ', line)
    # Link text counts as words, but punctuation inside a link never ends a sentence.
    line = re.sub(r'\[([^\]]*)\]\([^)]*\)',
                  lambda m: re.sub(r'[.!?。！？;:—–]' if units else r'[.!?。！？]', '', m.group(1))
                  if placeholder else m.group(1), line)
    line = re.sub(r'<https?://[^>]*>|https?://\S+|<[^>]+>', ' ', line)
    return line


def count_words(text: str) -> int:
    """Count whitespace-separated tokens that contain a letter or digit.

    Languages written without spaces between words are not measured
    meaningfully.
    """
    return sum(1 for token in text.split() if re.search(r'\w', token))


def sentence_breaks(line: str) -> list[int]:
    """Return positions inside a line where a new sentence starts.

    A boundary needs sentence punctuation and whitespace, and one of these:
    Korean text before the punctuation, a full-width stop, or an uppercase
    letter after the whitespace.
    Abbreviations and single-letter initials are not boundaries.
    """
    breaks = []
    for m in BOUNDARY.finditer(line):
        word = re.search(r'(\S+)$', line[:m.start(1)])
        previous = word.group(1) if word else ''
        if not previous or previous.lower().rstrip('.') in ABBREVIATIONS:
            continue
        if re.fullmatch(r'[A-Z]', previous) or re.search(r'\.\w$', previous):
            continue
        if re.fullmatch(r'[\sX.,;:()]*', line[m.start(3):]):
            continue  # Only a code span follows, such as the command a step runs.
        hangul = '\uac00' <= previous[-1] <= '\ud7a3'
        if hangul or m.group(1) in '。！？' or (m.group(4).isupper() and m.group(4).isalpha()):
            breaks.append(m.start(3))
    return breaks


class SentenceAnalysisError(Exception):
    """The required English parser could not be loaded."""


@cache
def english_parser():
    # Pin the runtime and model together in the script metadata. Loading is
    # deferred until a sentence contains a possible clause boundary.
    try:
        import en_core_web_md
        return en_core_web_md.load(exclude=['ner', 'lemmatizer'])
    except (ImportError, OSError) as exc:
        raise SentenceAnalysisError(
            'cannot load the English sentence model; run the checker with uv '
            'to install its declared dependencies') from exc


@lru_cache(maxsize=2048)
def independent_clause(text: str) -> bool:
    """Ask the parser whether a span has a complete main clause.

    Parsing each side separately avoids treating the model's attachment of
    one punctuation-linked clause to another as evidence of subordination.
    Subjects may be omitted in imperative instructions, but not in fragments
    such as "runs locally". A subordinate clause alone is not independent.
    A span that the parser reads as several sentences, such as one holding
    "files! it", is not one clause either.
    """
    doc = english_parser()(re.sub(r'[*_~]', ' ', text).strip())
    roots = [t for t in doc if t.dep_ == 'ROOT']
    if len(roots) != 1:
        return False
    root = roots[0]
    children = list(root.children)
    if root.pos_ not in ('VERB', 'AUX') or any(t.dep_ == 'mark' for t in children):
        return False
    first = next(t for t in doc if not t.is_space and not t.is_punct)
    if first.head == root and (first.pos_ == 'SCONJ' or first.tag_ == 'WRB'):
        return False
    subject = any(t.dep_ in ('nsubj', 'nsubjpass', 'csubj', 'csubjpass', 'expl') for t in children)
    finite = 'Fin' in root.morph.get('VerbForm') or any(
        t.dep_ in ('aux', 'auxpass') and 'Fin' in t.morph.get('VerbForm') for t in children)
    imperative = not subject and root.tag_ == 'VB' and not any(t.tag_ == 'TO' for t in children)
    return subject and finite or imperative


def clause_breaks(text: str) -> list[int]:
    """Extra length boundaries at punctuation joining complete English clauses.

    Conjunctions and commas never create candidates. Bracketed material is
    kept with its enclosing prose, and non-Latin text is not sent to the
    English model. Other Latin-script languages are outside this analysis.
    """
    candidates = list(CLAUSE_SEPARATOR.finditer(text))
    if not candidates or any(c.isalpha() and 'LATIN' not in unicodedata.name(c, '') for c in text):
        return []
    depth, outside = 0, set()
    for i, c in enumerate(text):
        if c in '([{':
            depth += 1
        elif c in ')]}':
            depth = max(0, depth - 1)
        elif depth == 0:
            outside.add(i)
    breaks, start = [], 0
    for match in candidates:
        if match.start() not in outside:
            continue
        left, right = text[start:match.start()], text[match.end():]
        if left.strip() and right.strip() and independent_clause(left) and independent_clause(right):
            breaks.append(match.end())
            start = match.end()
    return breaks


def section_number(text: str, parent: str | None = None) -> list[tuple[str, int]]:
    """Return the possible numbering styles and last numbers of a heading's section number.

    Only forms that cannot be subject numbers count: numbers followed by a
    period or parenthesis, such as "2." and "2.1.", and dotted numbers that
    extend such a number in the parent heading, such as "2.1" under "2. Scope".
    A bare number such as a year, a count, or a version stays with the subject,
    and so does a dotted number under it, such as "1.4.1" under "1.4".
    A single letter that is also a Roman numeral, such as "I." or "V.", has
    both readings, so it continues "H." as well as it precedes "II.".
    """
    m = SECTION_NUMBER.match(text)
    if not m:
        return []
    if m['arabic']:
        head, _, last = m['arabic'].rpartition('.')
        parent_match = SECTION_NUMBER.match(parent or '')
        extends_parent = (bool(head) and parent_match is not None
                          and parent_match['arabic'] == head and parent_match['punct'] is not None)
        if not (m['punct'] or extends_parent):
            return []
        return [(f'arabic{m["arabic"].count(".")}', int(last))]
    found = []
    if m['alpha']:
        found.append(('alpha', ord(m['alpha']) - ord('A') + 1))
    numeral = m['alpha'] if m['alpha'] in ROMAN else m['roman']
    if numeral:
        total, last = 0, 0
        for ch in reversed(numeral):
            value = ROMAN[ch]
            total += -value if value < last else value
            last = max(last, value)
        found.append(('roman', total))
    return found


def github_slug(text: str) -> str:
    """Approximate GitHub's heading ID: lowercase, without punctuation, spaces as hyphens.

    Python's word characters differ from GitHub's, as the github-slugger
    package reproduces them, for some characters: GitHub keeps combining
    marks and removes superscript digits and fractions, so headings with such
    characters may get another ID. Korean text and the middle dot (removed by
    both) agree.
    """
    return re.sub(r'[^\w\- ]', '', text.strip().lower()).replace(' ', '-')


class FileCheck:
    def __init__(self, path: str, text: str):
        self.path = path
        # A byte order mark is not content, and GitHub renders the file without it.
        text = text.removeprefix('﻿')
        self.text = text
        # Lines end only where markdown-it ends them, so that node.map indexes them;
        # str.splitlines() would also split at characters such as U+2028.
        self.lines = re.sub(r'\r\n?', '\n', text).split('\n')
        if self.lines[-1] == '':
            self.lines.pop()
        self.line_count = len(self.lines)
        self.root = SyntaxTreeNode(parser().parse(text))
        self.blocks = list(self.root.children)
        self.diagnostics: list[Diagnostic] = []
        self.headings = self._headings()
        self.convention = self._convention()

    def _convention(self) -> Convention | None:
        """Recognize a changelog by its name and a MADR record by its required H2s."""
        if CHANGELOG_NAME.fullmatch(Path(self.path).name):
            return CHANGELOG
        titles = {title_key(h.text) for h in self.headings if h.level == 2}
        return MADR if MADR_CONTEXT in titles and titles & MADR_DECISION else None

    def omits(self, code: str, line: int | None = None) -> bool:
        """True when the file's convention omits a code, at a line for codes it omits by section."""
        c = self.convention
        if c is None:
            return False
        return code in c.omitted or (code in c.fixed and line is not None and self.in_fixed_section(line))

    def in_fixed_section(self, line: int) -> bool:
        """True when the H2 that holds a line is one of the sections the convention fixes."""
        owner = None
        for h in self.headings:
            if h.line > line:
                break
            if h.level <= 2:
                owner = h
        return owner is not None and owner.level == 2 and title_key(owner.text) in self.convention.sections

    @property
    def releases(self) -> bool:
        return self.convention is not None and self.convention.releases

    def report(self, code: str, node_or_line, detail: str) -> None:
        if isinstance(node_or_line, int):
            line = last = node_or_line
        else:
            line, last = start_line(node_or_line), end_line(node_or_line)
        if self.omits(code, line):
            return
        self.diagnostics.append(Diagnostic(self.path, line, max(line, last), code, detail))

    def _headings(self) -> list[Heading]:
        headings = [Heading(i, int(b.tag[1]), block_text(b), start_line(b), b)
                    for i, b in enumerate(self.blocks) if b.type == 'heading']
        for k, h in enumerate(headings):
            following = headings[k + 1] if k + 1 < len(headings) else None
            stop = following.index if following else len(self.blocks)
            h.region = self.blocks[h.index + 1:stop]
            h.has_children = following is not None and following.level > h.level
        for k, h in enumerate(headings):
            if h.level != 2:
                continue
            for later in headings[k + 1:]:
                if later.level <= 2:
                    break
                if later.level == 3:
                    h.h3_count += 1
            h.is_topic = h.h3_count > 0
        return headings

    def scope_of(self, index: int) -> str:
        """Name-form scope: a topic or release H2, or the parent's own parts."""
        owner = None
        for h in self.headings:
            if h.index > index:
                break
            if h.level <= 2:
                owner = h
        if owner and owner.level == 2 and (owner.is_topic or self.releases):
            role = 'release' if self.releases else 'topic'
            return f'{role} "{owner.text}"'
        return 'the parent topic'

    def run(self) -> list[Diagnostic]:
        self.check_headings()
        self.check_regions()
        self.check_lists()
        self.check_prose()
        self.check_sizes()
        return self.diagnostics

    def sibling_groups(self) -> dict[tuple[int, int], list[int]]:
        """Heading indexes grouped by (owner heading index or -1, level)."""
        groups: dict[tuple[int, int], list[int]] = {}
        for k, h in enumerate(self.headings):
            owner = next((j for j in range(k - 1, -1, -1) if self.headings[j].level < h.level), -1)
            groups.setdefault((owner, h.level), []).append(k)
        return groups

    def check_sizes(self) -> None:
        # A changelog omits every finding of this pass, whose comparisons grow with its releases.
        if all(self.omits(code) for code in ('file-size', 'heading-number', 'section-count', 'sibling-imbalance')):
            return
        if self.line_count > FILE_MAX_LINES:
            self.report('file-size', 1, f'file has {self.line_count} lines')
        for (owner, level), siblings in self.sibling_groups().items():
            keys = [self.headings[k].text for k in siblings]
            self.check_section_numbers([self.headings[k] for k in siblings],
                                       self.headings[owner] if owner >= 0 else None)
            if level > 1 and len(siblings) > MAX_LIST_ITEMS and not is_mechanically_ordered(keys):
                where = f'"{self.headings[owner].text}"' if owner >= 0 else 'the file'
                self.report('section-count', self.headings[siblings[MAX_LIST_ITEMS]].node,
                            f'{where} has {len(siblings)} H{level} sections without mechanical order')
            # With two siblings the other's size is the whole comparison, which
            # makes a main section next to a short note look unbalanced.
            if len(siblings) < 3:
                continue
            sizes = {k: self.section_lines(k) for k in siblings}
            for k, size in sizes.items():
                others = sorted(v for j, v in sizes.items() if j != k)
                median = others[len(others) // 2]
                if size >= SIBLING_MIN_LINES and size >= SIBLING_RATIO * max(median, 1):
                    h = self.headings[k]
                    self.report('sibling-imbalance', h.node,
                                f'"{h.text}" has {size} lines; its siblings have a median of {median}')

    def check_section_numbers(self, siblings: list[Heading], parent: Heading | None) -> None:
        """Report sibling headings numbered in sequence, such as "1." then "2.".

        A single number, numbers that do not run in sequence, and numbers that
        may belong to the subject, as section_number decides, are left alone.
        """
        numbers = [section_number(h.text, parent.text if parent else None) for h in siblings]
        for (a, b) in zip(numbers, numbers[1:]):
            if any(x[0] == y[0] and y[1] == x[1] + 1 for x in a for y in b):
                first = next(h for h, n in zip(siblings, numbers) if n)
                count = sum(1 for n in numbers if n)
                self.report('heading-number', first.node,
                            f'"{first.text}" and {count - 1} more sibling heading(s) carry section numbers')
                return

    def paragraph_lines(self, paragraph: SyntaxTreeNode) -> dict[int, str]:
        """Return a paragraph's lines by source index, with code and comments masked.

        Inline source keeps line breaks but omits list and quote prefixes.
        Recorded spans distinguish HTML from literal delimiters in code or
        escaped text. Code becomes a single placeholder even across lines,
        so later line-based cleaning cannot mistake it for HTML or prose.
        """
        inline = paragraph.children[0]
        text = inline.content
        # Image-alt children have offsets in a separate source string, so use the flat tokens.
        for token in reversed(inline.token.children):
            if span := token.meta.get('prose_span'):
                start, stop = span
                blank = re.sub(r'[^\n]', ' ', text[start:stop])
                replacement = '`X`' + blank if token.type == 'code_inline' else blank
                text = text[:start] + replacement + text[stop:]
        return dict(enumerate(text.split('\n'), paragraph.map[0]))

    def sentences(self, paragraph: SyntaxTreeNode, *, units: bool = False) -> list[tuple[int, int]]:
        """Return (first line, word count) for each sentence of a paragraph.

        With units, split punctuation-linked independent clauses for length
        checks. Without it, preserve the sentence count for list item names.
        Wrapping at a colon alone does not create a length boundary.
        """
        found, pending = [], []

        def finish():
            if not pending:  # pragma: no cover - every call follows an append
                return
            text = '\n'.join(part for _, part in pending)
            boundaries = [0, *(clause_breaks(text) if units else []), len(text)]
            for a, b in zip(boundaries, boundaries[1:]):
                piece = text[a:b]
                words = count_words(piece.replace(' X ', ' '))
                if words:
                    leading = next(i for i, line in enumerate(piece.split('\n'))
                                   if count_words(line.replace(' X ', ' ')))
                    line = pending[0][0] + text[:a].count('\n') + leading
                    found.append((line, words))
            pending.clear()

        first, last = paragraph.map
        item = paragraph.parent
        named = name_of(item) if (units and item.type == 'list_item' and item.children[0] is paragraph) else None
        for no, raw in self.paragraph_lines(paragraph).items():
            text = clean_prose(raw, placeholder='X', units=units)
            if no == first and named:
                # A label can itself be a complete clause ("Parts come
                # first:"). Its delimiter names the item, not another unit.
                pattern = (r'^\s*(?:\*\*.*?\*\*|__.*?__)\s*[:—–]?' if named[0] == 'bold'
                           else r'^.*?[:—–]' if named[0] == 'link' else r'^[^:]*:')
                label = re.match(pattern, text)
                if label:
                    text = re.sub(r'[;:—–]', ',', text[:label.end()]) + text[label.end():]
            # Sentences that end inside a line, as in hard-wrapped text, also end here.
            pieces = [text[a:b] for a, b in zip([0] + sentence_breaks(text),
                                                sentence_breaks(text) + [len(text)])]
            for k, piece in enumerate(pieces):
                if k:
                    finish()
                pending.append((no + 1, piece))
            ending = UNIT_END if units else SENTENCE_END
            if ending.search(raw.rstrip()) or no == last - 1:
                finish()
        return found

    def check_prose(self) -> None:
        for node in self.root.walk():
            if node.type != 'paragraph' or not node.map or is_badge_paragraph(node):
                continue
            for no, line in self.paragraph_lines(node).items():
                text = clean_prose(line, placeholder='X')
                if sentence_breaks(text):
                    self.report('line-sentences', no + 1, 'line holds more than one sentence')
            found = self.sentences(node, units=True)
            if len(found) > MAX_SENTENCES:
                self.report('paragraph-length', node, f'paragraph has {len(found)} sentence units')
            for line, words in found:
                if words > MAX_WORDS:
                    self.report('sentence-length', line, f'sentence unit has {words} words')
        run: list[SyntaxTreeNode] = []
        for block in self.blocks + [None]:
            if block is not None and block.type in TRANSPARENT:
                continue
            if block is not None and block.type == 'paragraph':
                run.append(block)
                continue
            if len(run) > MAX_PARAGRAPH_RUN:
                self.report('paragraph-run', run[0], f'{len(run)} paragraphs in a row')
            run = []

    @cached_property
    def link_data(self) -> DocumentLinks:
        """Read the title and outgoing links with the same math and reference rules.

        Each outgoing link gives (target, line, alone, text). A link is alone
        when only punctuation surrounds it in its paragraph, list item, or table cell.
        The line is the link's own line, counted through line breaks in its block.
        """
        root = SyntaxTreeNode(link_parser().parse(self.text))
        title = next((title_key(block_text(b)) for b in root.children
                      if b.type == 'heading' and b.tag == 'h1'), None)
        found = []
        line = 1
        for node in root.walk():
            if not node.is_root and node.map:
                line = start_line(node)
            if node.type != 'inline':
                continue
            parts = [n for n in node.children if n.type != 'softbreak']
            offset = 0
            for n in node.walk():
                if n.type in ('softbreak', 'hardbreak'):
                    offset += 1
                elif n.type == 'link':
                    alone = all(o is n or (o.type == 'text' and not re.search(r'\w', o.content))
                                for o in parts)
                    found.append((n.attrs.get('href', ''), line + offset, alone, plain_text(n).strip()))
        return DocumentLinks(title, found)

    def links(self) -> list[tuple[str, int, bool, str]]:
        return self.link_data.outgoing

    def anchors(self) -> dict[str, Heading]:
        """Map GitHub-style heading anchors, with suffixes for duplicates, to headings."""
        found: dict[str, Heading] = {}
        counts: dict[str, int] = {}
        for h in self.headings:
            base = slug = github_slug(h.text)
            # A generated suffix can collide with a literal title or an earlier suffix.
            while slug in found:
                counts[base] = counts.get(base, 0) + 1
                slug = f'{base}-{counts[base]}'
            found[slug] = h
        return found

    def html_anchors(self) -> set[str]:
        """Return the id and name attributes of HTML elements, which links can also target."""
        parsed = HTMLAnchors()
        for node in self.root.walk():
            if node.type in ('html_block', 'html_inline'):
                parsed.feed(node.content)
        parsed.close()
        return parsed.anchors

    def readme_closing_sections(self) -> set[int]:
        """Indexes of the final consecutive H2 group with recognized closing titles.

        Closing sections retain their topic or part roles and all other checks.
        An unrecognized H2 or a new H1 ends the group, so an earlier notice
        cannot exempt intervening substantive content.
        """
        closing: set[int] = set()
        if Path(self.path).name.casefold() != 'readme.md':
            return closing
        for h in reversed(self.headings):
            if h.level > 2:
                continue
            if h.level == 1 or ' '.join(h.text.casefold().split()) not in README_CLOSING_TITLES:
                break
            closing.add(h.index)
        return closing

    def check_headings(self) -> None:
        h1s = [h for h in self.headings if h.level == 1]
        if not h1s:
            self.report('h1-missing', 1, 'no level-1 heading')
        for extra in h1s[1:]:
            self.report('h1-multiple', extra.node, f'another level-1 heading "{extra.text}"')
        previous = None
        for h in self.headings:
            if previous and h.level > previous.level + 1:
                self.report('heading-skip', h.node,
                            f'H{previous.level} is followed by H{h.level} "{h.text}"')
            previous = h
        for h in h1s:
            problem = overview_problem(h)
            if problem:
                self.report('h1-overview', h.node, f'"{h.text}" {problem}')
        seen_topic = None
        # Parts after a topic share one cause, so they are reported once per run.
        late_parts: list[Heading] = []
        closing = self.readme_closing_sections()
        # Readers find H2s in date or number order, such as dated history
        # entries, by their keys, so parts there may follow topics.  The order
        # is judged over the H2 siblings under one owner from the first topic
        # on, since parts before it break no rule.  H3s cannot be topics, so
        # only H2 sibling sets need the exemption.  Any two keys sort one way
        # or the other, and a few titles fall into name order by chance, so
        # the run needs three or more H2s and name order does not count.
        ordered: set[int] = set()
        for (_, level), siblings in self.sibling_groups().items():
            if level != 2:
                continue
            first = next((n for n, k in enumerate(siblings) if self.headings[k].is_topic), len(siblings))
            run = [k for k in siblings[first:] if self.headings[k].index not in closing]
            if len(run) > 2 and is_mechanically_ordered([self.headings[k].text for k in run], names=False):
                ordered.update(self.headings[k].index for k in run)
        for h in self.headings:
            if h.level > MAX_HEADING_LEVEL:
                self.report('heading-depth', h.node, f'H{h.level} "{h.text}"')
            if h.level == 1 or (h.level == 2 and h.is_topic):
                self.report_late_parts(late_parts, seen_topic, ordered)
                late_parts = []
            if h.level == 1:
                seen_topic = None
            if h.level == 2:
                if h.is_topic:
                    seen_topic = h
                    problem = overview_problem(h)
                    if problem:
                        self.report('topic-overview', h.node, f'"{h.text}" {problem}')
                    if h.h3_count == 1:
                        self.report('topic-single-child', h.node, f'"{h.text}" has one H3')
                elif seen_topic and h.index not in closing and not self.omits('part-after-topic', h.line):
                    late_parts.append(h)
        self.report_late_parts(late_parts, seen_topic, ordered)

    def report_late_parts(self, parts: list[Heading], topic: Heading | None, ordered: set[int]) -> None:
        if not parts or topic is None or topic.index in ordered:
            return
        detail = f'part "{parts[0].text}" follows topic "{topic.text}"'
        if len(parts) > 1:
            detail += f', followed by {len(parts) - 1} more part(s)'
        self.report('part-after-topic', parts[0].node, detail)

    def check_regions(self) -> None:
        for block in self.blocks:
            if is_heading_like_emphasis(block):
                self.report('bold-heading', block, f'"{block_text(block)}"')
        # Blocks before the first heading have no heading that could introduce them.
        lead = self.blocks[:self.headings[0].index] if self.headings else self.blocks
        self.check_list_intros(None, meaningful(lead))
        for h in self.headings:
            self.check_list_intros(h, meaningful(h.region))

    def check_list_intros(self, h: Heading | None, blocks: list[SyntaxTreeNode]) -> None:
        """Check that lists and tables start with an introductory paragraph."""
        # A convention that waives overviews still needs tables introduced,
        # unless a leaf section below H1 introduces them.
        waived = h is not None and (self.omits('h1-overview') if h.level == 1 else
                                    h.level == 2 and h.is_topic and self.omits('topic-overview', h.line))
        needs_overview = h is not None and (h.level == 1 or (h.level == 2 and h.is_topic)) and not waived
        needs_intro = h is not None and (waived or self.releases) and (h.level == 1 or h.has_children)
        for pos, block in enumerate(blocks):
            if block.type in LIST_TYPES:
                # Without list introductions, a heading need not introduce a list either.
                if self.omits('list-intro'):
                    continue
                code, what = 'list-intro', 'list'
            elif block.type == 'table':
                code, what = 'table-intro', 'table'
            else:
                continue
            previous = blocks[pos - 1] if pos else None
            # Badges cannot stand in for the introduction such a section still needs.
            if (previous is not None and previous.type == 'paragraph'
                    and not (needs_intro and is_badge_paragraph(previous))):
                continue
            if previous is None and needs_overview:
                continue  # The missing overview is reported for the heading.
            if previous is None and h is None:
                self.report(code, start_line(block), f'{what} starts the file without an introductory paragraph')
                continue
            if previous is None:
                if needs_intro:
                    self.report(code, start_line(block),
                                f'{what} follows H{h.level} without an introductory paragraph')
                    continue
                if len(blocks) == 1:
                    continue  # The heading introduces a block that is its only content.
                following = blocks[1]
                if following.type == 'paragraph' and not is_heading_like_emphasis(following):
                    # Whether the heading covers the block, or the paragraph
                    # carries on with items of its kind, depends on meaning.
                    self.report('heading-intro', start_line(block),
                                f'{what} follows the heading and precedes a paragraph')
                    continue
                self.report(code, start_line(block),
                            f'{what} follows the heading and precedes {block_kind(following, what)}')
                continue
            self.report(code, start_line(block), f'{what} follows {block_kind(previous, what)}')

    def check_lists(self) -> None:
        forms: dict[str, dict[str, list[int]]] = {}
        for index, block in enumerate(self.blocks):
            if block.type not in LIST_TYPES:
                continue
            deepest: dict[int, SyntaxTreeNode] = {}
            self.walk_list(block, 1, deepest, forms.setdefault(self.scope_of(index), {}))
            depth = max(deepest)
            if depth > MAX_LIST_DEPTH:
                self.report('list-depth-4', deepest[depth], f'list reaches depth {depth}')
            elif depth == MAX_LIST_DEPTH:
                self.report('list-depth-3', deepest[depth], f'list reaches depth {depth}')
        for scope, by_form in forms.items():
            if len(by_form) < 2:
                continue
            counts = ', '.join(f'{form} {len(lines)}' for form, lines in by_form.items())
            majority = max(by_form, key=lambda f: len(by_form[f]))
            first_other = min(line for f, lines in by_form.items() if f != majority for line in lines)
            self.report('name-form-mix', first_other, f'{scope} mixes name forms ({counts})')

    def walk_list(self, node: SyntaxTreeNode, depth: int, deepest: dict[int, SyntaxTreeNode],
                  forms: dict[str, list[int]], named_ancestor: str | None = None) -> None:
        deepest.setdefault(depth, node)
        items = [c for c in node.children if c.type == 'list_item']
        # A single nested item still marks a detail or exception of its parent.
        if len(items) == 1 and depth == 1:
            self.report('list-single', node, 'list has one item')
        if len(items) > MAX_LIST_ITEMS and not is_mechanically_ordered([item_key(i) for i in items]):
            self.report('list-length', node, f'{len(items)} items without mechanical order')
        numbered = node.type == 'ordered_list'
        for item in items:
            # A numbered step's leading UI text is not an item name.
            named = None if numbered else name_of(item)
            descendant = first_named_descendant(item)
            if named:
                # Link text follows its target's title, so it is not a form choice.
                if named[0] != 'link':
                    forms.setdefault(named[0], []).append(start_line(item))
                if descendant:
                    self.report('name-nesting', item,
                                f'"{named[1]}" has named descendant "{descendant[1]}" '
                                f'at line {descendant[0]}')
            if not numbered:
                self.check_item_block(item, named, descendant, named_ancestor)
            for child in item.children:
                if child.type in LIST_TYPES:
                    self.walk_list(child, depth + 1, deepest, forms,
                                   named[1] if named else named_ancestor)

    def check_item_block(self, item: SyntaxTreeNode, named, descendant, ancestor: str | None) -> None:
        """Treat an unnumbered list item of several sentences as a block that deserves a name.

        Where the name rules forbid a name, because a named item encloses this
        one or this one encloses named items, blocks are nested inside blocks,
        which suggests promoting the enclosing item to a heading. A numbered
        step is labeled by its position, so the caller does not treat it as a
        block, and its leading text does not name the items nested in it.
        """
        if named and descendant:
            return  # Reported as name-nesting.
        count = sum(len(self.sentences(c)) for c in item.children if c.type == 'paragraph')
        if count < 2:
            return
        if ancestor:
            self.report('nested-block', item,
                        f'item of {count} sentences sits inside named item "{ancestor}"')
        elif descendant and not named:
            self.report('nested-block', item,
                        f'item of {count} sentences holds named item "{descendant[1]}"')
        elif not named:
            self.report('item-name', item, f'item of {count} sentences has no name')

    def section_lines(self, k: int) -> int:
        """Lines from a heading to the next heading of the same or a higher level.

        Comparing these sizes among sibling headings shows when one sibling
        holds content of a different level of detail.
        """
        h = self.headings[k]
        for later in self.headings[k + 1:]:
            if later.level <= h.level:
                return later.line - h.line
        return self.line_count - h.line + 1

    def outline(self) -> list[str]:
        lines = [self.path]
        if self.convention:
            # Omitted findings are otherwise invisible, so the outline names the convention.
            lines.append(f'recognized as {self.convention.label}')
        for k, h in enumerate(self.headings):
            label = f'{"  " * (h.level - 1)}H{h.level} {h.text}'
            notes = [f'{self.section_lines(k)} lines']
            if h.level == 2 and not self.releases:
                notes.append('topic' if h.is_topic else 'part')
            overview = 'h1-overview' if h.level == 1 else 'topic-overview' if h.level == 2 and h.is_topic else None
            if overview and not self.omits(overview, h.line):
                notes.append('no overview' if overview_problem(h) else 'overview')
            stats = region_list_stats(h.region)
            if stats:
                notes.append(stats)
            lines.append(f'{label}  [{"; ".join(notes)}]')
        return lines


@cache
def index_files(folder: Path) -> dict[str, Path]:
    """Map the lowercase names of a folder's index files to their paths.

    Names are compared without case, so the folder is listed to learn each
    file's actual name. Only entries with an index name are then checked for
    being files: each check queries the file system, which is slow on network
    mounts for folders of many entries. Documents do not change during a run,
    so each folder is read once. A failed reading raises and is not kept, so
    the next lookup reads the folder again.
    """
    return {p.name.lower(): p for p in folder.iterdir()
            if p.name.lower() in INDEX_NAMES and p.is_file()}


def index_file(folder: Path, skip: Path | None = None) -> Path | None:
    try:
        names = index_files(folder)
    except OSError:  # pragma: no cover - an unreadable folder or index entry, which tests cannot create portably
        return None
    for name in INDEX_NAMES:
        found = names.get(name)
        if found and found != skip:
            return found
    return None


def folder_owner(folder: Path, root: Path) -> Path | None:
    """Return the document that owns a folder without its own index file.

    A companion file x.md owns the folder x/ beside it; otherwise the owner is
    the index file of the next folder up, repeated until the root.
    """
    while folder != root and root in folder.parents:
        companion = folder.with_name(folder.name + '.md')
        if companion.is_file():
            return companion
        folder = folder.parent
        found = index_file(folder)
        if found:
            return found
    return None


def parent_of(doc: Path, root: Path) -> Path | None:
    if index_file(doc.parent) == doc:
        return folder_owner(doc.parent, root)
    return index_file(doc.parent, skip=doc) or folder_owner(doc.parent, root)


def is_entry(doc: Path, root: Path | None) -> bool:
    """True for a document that needs no parent.

    Agent files are read by name, the collection root's index file enters the
    collection, and a README beside a SKILL.md introduces the folder to people
    browsing it.
    """
    name = doc.name.lower()
    if name in ENTRY_NAMES or (root is not None and doc == index_file(root)):
        return True
    return name == 'readme.md' and index_file(doc.parent).name.lower() == 'skill.md'


def tree_entry(doc: Path, root: Path | None) -> Path | None:
    """Return the entry of the tree that holds a document, or None when none is found.

    Without a collection root, parents are unknown, so only a document that is
    itself an entry is recognized.
    """
    while not is_entry(doc, root):
        parent = parent_of(doc, root) if root is not None else None
        if parent is None:
            return None
        doc = parent
    return doc


REPOSITORIES: dict[Path, tuple[str, str, set[str]] | None] = {}


def github_repository(root: Path) -> tuple[str, str, set[str]] | None:
    """Owner, name, and branch names of a repository whose origin is on GitHub."""
    if root not in REPOSITORIES:
        REPOSITORIES[root] = None
        # Git config values and ref names are UTF-8 whatever the locale.
        git = {'capture_output': True, 'encoding': 'utf-8', 'errors': 'replace'}
        try:
            url = subprocess.run(['git', '-C', str(root), 'config', '--get', 'remote.origin.url'], **git)
            refs = subprocess.run(['git', '-C', str(root), 'for-each-ref', '--format=%(refname)',
                                   'refs/heads', 'refs/remotes/origin'], **git)
        except FileNotFoundError:
            return None
        match = GITHUB_REMOTE.match(url.stdout.strip())
        if match:
            owner, name = match.group(1).lower(), match.group(2).lower()
            branches = {ref.split('/', 3)[3] if ref.startswith('refs/remotes/') else ref.split('/', 2)[2]
                        for ref in refs.stdout.split()} - {'HEAD'}
            REPOSITORIES[root] = (owner, name, branches)
    return REPOSITORIES[root]


def own_github_path(source: Path, href: str) -> Path | None:
    """Local path of a GitHub link to a branch of the repository that holds the source.

    Such links let a README read outside the repository, as on a package index,
    still reach the repository's files. A link to a commit or tag is left alone,
    because it shows history rather than the working tree.
    """
    match = GITHUB_LINK.match(href)
    root = find_root(source) if match else None
    info = github_repository(root) if root else None
    if info is None or (match.group(1).lower(), match.group(2).lower()) != info[:2]:
        return None
    parts = unquote(match.group(3)).strip('/').split('/')
    # A branch name can hold slashes, so the longest name that is a branch decides.
    for n in range(len(parts), 0, -1):
        if '/'.join(parts[:n]) in info[2]:
            target = Path(os.path.normpath(root.joinpath(*parts[n:])))
            if target.is_dir():
                target = index_file(target) or target
            return target
    return None


def link_target(source: Path, href: str) -> Path | None:
    """Resolve a link to a local file path, without following symbolic links."""
    if not href or href.startswith('#'):
        return None
    if URL_SCHEME.match(href):
        return own_github_path(source, href)
    path = unquote(href.split('#')[0].split('?')[0])
    if not path:
        return None
    base = Path('/') if path.startswith('/') else source.parent
    target = Path(os.path.normpath(base / path))
    if target.is_dir():
        target = index_file(target) or target
    return target


def through_symlink(source: Path, target: Path) -> bool:
    """True when the path from the linking file's folder to the target passes a symbolic link."""
    base, part = Path(os.path.commonpath([source.parent, target])), target
    while part != base:
        if part.is_symlink():
            return True
        part = part.parent
    return False


def find_root(path: Path) -> Path | None:
    for folder in path.parents:
        if (folder / '.git').exists():
            return folder
    return None


class Tree:
    """Documents around the checked files, for checks that span files."""

    def __init__(self, review: bool = False):
        self.cache: dict[Path, FileCheck | None] = {}
        # Summaries are information shown only in review, and judging them can
        # parse every child of an index, so a plain run skips them.
        self.review = review

    def load(self, path: Path) -> FileCheck | None:
        if path not in self.cache:
            try:
                self.cache[path] = FileCheck(str(path), path.read_text(encoding='utf-8'))
            except (OSError, UnicodeDecodeError):
                self.cache[path] = None
        return self.cache[path]

    def check(self, path: Path, check: FileCheck, root: Path | None) -> None:
        self.check_links(path, check)
        self.note_agent_tree(path, check, root)
        if root is not None:
            self.check_parent(path, check, root)
            self.check_agent_depth(path, check, root)
            if self.review:
                self.check_summaries(path, check, root)

    def note_agent_tree(self, path: Path, check: FileCheck, root: Path | None) -> None:
        """Name the agent tree and its depth rule in findings whose fix creates a file.

        Skills and agent instructions keep their documents directly below the
        entry, so a new file there is placed by that rule rather than in a
        companion folder.
        """
        found = [d for d in check.diagnostics if d.code in NEW_FILE_CODES]
        if not found:
            return
        entry = tree_entry(path, root)
        if entry is None or entry.name.lower() not in ENTRY_NAMES:
            return
        kind = 'skill' if entry.name.lower() == 'skill.md' else 'agent instruction'
        where = 'this file' if entry == path else relative(entry, path)
        note = (f'; in the {kind} tree of {where}, whose depth rule is at '
                f'{SKILL_DIR / "references" / AGENT_DEPTH_RULE}')
        for d in found:
            d.detail += note

    def check_agent_depth(self, path: Path, check: FileCheck, root: Path) -> None:
        """Report a document of an agent tree whose parent is not the entry.

        Agents often reach a document through another one only in part, so
        skills and agent instructions keep their documents directly below the
        entry. Some companion folders still fit, which only a reader can judge.
        """
        entry = tree_entry(path, root)
        if entry is None or entry == path or entry.name.lower() not in ENTRY_NAMES:
            return
        parent = parent_of(path, root)
        if parent != entry:
            check.report('agent-depth', 1,
                         f'parent {relative(parent, path)} is below the entry {relative(entry, path)}')

    def check_summaries(self, path: Path, check: FileCheck, root: Path) -> None:
        """Report children whose every link from this parent lacks a summary."""
        bare: dict[Path, int] = {}
        summarized: set[Path] = set()
        for href, line, alone, text in check.links():
            target = link_target(path, href)
            if target is None or target == path or not target.is_file():
                continue
            if target.suffix.lower() != '.md' or parent_of(target, root) != path:
                continue
            if alone and not self.titled_link(path, target, text):
                bare.setdefault(target, line)
            else:
                summarized.add(target)
        for target, line in bare.items():
            if target not in summarized:
                check.report('link-without-summary', line,
                             f'link to child {relative(target, path)} has no summary')

    def titled_link(self, path: Path, target: Path, text: str) -> bool:
        """True when a link's text is the title of a child whose convention lets the title summarize it.

        A child reached through a symbolic link belongs to another tree, so its
        headings are not read.
        """
        if through_symlink(path, target):
            return False
        child = self.load(target)
        if child is None or child.convention is None or 'link-without-summary' not in child.convention.incoming:
            return False
        return child.link_data.title_key == title_key(text)

    def check_links(self, path: Path, check: FileCheck) -> None:
        """Report relative links whose target or anchor is missing, and anchors to parts.

        URLs and absolute paths are not resolved, because their base depends on
        where the documents are served: a leading slash means the repository
        root on GitHub but the file system root locally. GitHub links to a
        branch of the document's own repository are the exception, and they
        are resolved against the working tree. A target reached
        through a symbolic link, such as a linked repository, is checked for
        existence only, since its headings belong to another tree.
        """
        for href, line, _, _ in check.links():
            if href.startswith('#'):
                target, other = path, check
            else:
                target = link_target(path, href)
                if target is None or href.startswith('/'):
                    continue
                if not target.exists():
                    check.report('link-broken', line, f'link to {relative(target, path)}')
                    continue
                # A query selects another view, such as GitHub's ?plain=1 source view with line anchors.
                if '#' not in href or '?' in href.split('#')[0] or target.suffix.lower() != '.md':
                    continue
                if not target.is_file() or through_symlink(path, target):
                    continue
                other = check if target == path else self.load(target)
                if other is None:
                    continue
            anchor = unquote(href.split('#', 1)[1])
            if not anchor:
                continue
            heading = other.anchors().get(anchor)
            where = 'this file' if other is check else relative(target, path)
            if heading is None:
                if anchor not in other.html_anchors():
                    check.report('anchor-missing', line, f'no heading in {where} has the anchor #{anchor}')
            elif (other is not check
                  and not (other.convention and 'anchor-to-part' in other.convention.incoming)
                  and (heading.level >= 3 or (heading.level == 2 and not heading.is_topic))):
                check.report('anchor-to-part', line, f'links to part "{heading.text}" in {where}')

    def check_parent(self, path: Path, check: FileCheck, root: Path) -> None:
        if is_entry(path, root):
            return
        parent = parent_of(path, root)
        if parent is None:
            return
        source = self.load(parent)
        if source is None:
            return
        if not any(link_target(parent, href) == path for href, _, _, _ in source.links()):
            check.report('doc-unlinked', 1, f'parent {relative(parent, path)} does not link here')


def relative(target: Path, source: Path) -> str:
    return os.path.relpath(target, source.parent)


def first_named_descendant(item: SyntaxTreeNode) -> tuple[int, str] | None:
    """Return (line, name) of the first named item nested in an item, skipping numbered steps."""
    for child in item.children:
        if child.type not in LIST_TYPES:
            continue
        for sub in child.children:
            named = None if child.type == 'ordered_list' else name_of(sub)
            if named:
                return start_line(sub), named[1]
            found = first_named_descendant(sub)
            if found:
                return found
    return None


def region_list_stats(region: list[SyntaxTreeNode]) -> str:
    depth = 0
    forms: dict[str, int] = {}

    def walk(node: SyntaxTreeNode, d: int) -> None:
        nonlocal depth
        depth = max(depth, d)
        for item in node.children:
            named = None if node.type == 'ordered_list' else name_of(item)
            if named:
                forms[named[0]] = forms.get(named[0], 0) + 1
            for child in item.children:
                if child.type in LIST_TYPES:
                    walk(child, d + 1)

    for block in region:
        if block.type in LIST_TYPES:
            walk(block, 1)
    if not depth:
        return ''
    text = f'list depth {depth}'
    if forms:
        text += ', names ' + ', '.join(f'{f} {n}' for f, n in forms.items())
    return text


IGNORE_FILE = '.mddtignore'


class IgnoreError(Exception):
    """A .mddtignore file exists but cannot be read."""


@dataclass
class IgnoreRule:
    pattern: re.Pattern
    negated: bool
    dir_only: bool


def _class_end(segment: str, start: int) -> int:
    """Index of the ] closing the character class opened at start, or -1."""
    k = start + 1
    if k < len(segment) and segment[k] in '!^':
        k += 1
    if k < len(segment) and segment[k] == ']':
        k += 1
    return segment.find(']', k)


def _segment_regex(segment: str) -> str:
    out, k = [], 0
    while k < len(segment):
        c = segment[k]
        if c == '*':
            while k + 1 < len(segment) and segment[k + 1] == '*':
                k += 1
            out.append('[^/]*')
        elif c == '?':
            out.append('[^/]')
        elif c == '\\' and k + 1 < len(segment):
            k += 1
            out.append(re.escape(segment[k]))
        elif c == '[' and _class_end(segment, k) != -1:
            end = _class_end(segment, k)
            body = segment[k + 1:end]
            negate = body[:1] in ('!', '^')
            body = body[1:] if negate else body
            out.append('[' + ('^' if negate else '') + body.replace('\\', '\\\\') + ']')
            k = end
        else:
            out.append(re.escape(c))
        k += 1
    return ''.join(out)


def parse_ignore_line(line: str) -> IgnoreRule | None:
    """Translate one .mddtignore line, or None for a blank line or comment.

    The syntax is the part of gitignore that decides which paths match:
    comments, negation, a trailing slash for folders, a slash inside the
    pattern to anchor it to the file's folder, escapes, and the wildcards
    *, ?, [...] and **.
    """
    while line.endswith(' ') and not line.endswith('\\ '):
        line = line[:-1]
    if not line or line.startswith('#'):
        return None
    negated = line.startswith('!')
    if negated:
        line = line[1:]
    dir_only = line.endswith('/')
    line = line.rstrip('/') if dir_only else line
    if not line:
        return None
    anchored = '/' in line
    segments = line.lstrip('/').split('/')
    last = len(segments) - 1
    parts = []
    for i, segment in enumerate(segments):
        if segment == '**':
            parts.append('.+' if i == last else '(?:[^/]+/)*')
        else:
            parts.append(_segment_regex(segment) + ('' if i == last else '/'))
    regex = ('' if anchored else '(?:[^/]+/)*') + ''.join(parts)
    return IgnoreRule(re.compile(regex, re.DOTALL), negated, dir_only)


class IgnoreRules:
    """The .mddtignore files of a tree, read directly rather than through Git.

    A file is read even when Git ignores it, since a repository that does not
    track the file still wants its rules applied. Like .gitignore, a file
    applies to the folder that holds it and below, patterns are relative to
    that folder, a deeper file overrides a shallower one, and the last
    matching line in the order of reading wins. A path inside an ignored
    folder stays ignored.
    """

    def __init__(self):
        self.cache: dict[Path, list[IgnoreRule]] = {}

    def rules_in(self, folder: Path) -> list[IgnoreRule]:
        if folder not in self.cache:
            path = folder / IGNORE_FILE
            rules: list[IgnoreRule] = []
            if path.is_file():
                try:
                    text = path.read_text(encoding='utf-8')
                except (OSError, UnicodeDecodeError) as exc:
                    raise IgnoreError(f'cannot read {path}: {exc}') from exc
                rules = [r for r in map(parse_ignore_line, text.splitlines()) if r]
            self.cache[folder] = rules
        return self.cache[folder]

    def ignores(self, path: Path, base: Path) -> bool:
        """True when a .mddtignore from base down to the path's folder ignores the path."""
        parts = path.relative_to(base).parts
        for i in range(1, len(parts) + 1):
            ignored = False
            for j in range(i):
                relative_path = '/'.join(parts[j:i])
                for rule in self.rules_in(base.joinpath(*parts[:j])):
                    if (i < len(parts) or not rule.dir_only) and rule.pattern.fullmatch(relative_path):
                        ignored = not rule.negated
            if ignored:
                return True
        return False


def collect(paths: list[str], excludes: list[str],
            fixed_root: Path | None = None) -> tuple[list[tuple[Path, Path | None]], list[str]]:
    """Expand arguments into Markdown files, each with the directory it came from.

    Files matching an exclude pattern and files a .mddtignore ignores are
    skipped even when named explicitly. A pattern matches a file's path
    relative to its collection root, the same root that decides parents, or
    the file name, so it works however the file argument is spelled. Without
    a collection root, the path is taken relative to the current directory.
    The .mddtignore files are read from the collection root, or the current
    directory without one, down to the file's folder; a file outside that top
    is judged by the .mddtignore in its own folder.
    Skipped files stay on disk, so links to them still resolve.
    """
    files, skipped = [], []
    ignore = IgnoreRules()
    for arg in paths:
        p = Path(os.path.abspath(arg))
        if p.is_dir():
            candidates, base = markdown_files(p), p
        elif p.is_file():
            candidates, base = [p], None
        else:
            raise FileNotFoundError(arg)
        for f in candidates:
            root = fixed_root or find_root(f) or base
            try:
                rel = os.path.relpath(f, root or os.getcwd()).replace(os.sep, '/')
            except ValueError:  # pragma: no cover - only on another Windows drive
                rel = f.name
            top = Path(root or os.getcwd())
            if top != f.parent and top not in f.parents:
                top = f.parent
            if ignore.ignores(f, top) or any(
                    fnmatch.fnmatch(rel, pattern) or fnmatch.fnmatch(f.name, pattern)
                    for pattern in excludes):
                skipped.append(display(f))
            else:
                files.append((f, base))
    return files, skipped


def markdown_files(folder: Path) -> list[Path]:
    """List Markdown files under a folder, honoring .gitignore inside a Git repository.

    Hidden folders are included, since agent instructions often live in them;
    .git and node_modules are skipped, and symbolic links to other trees, such
    as linked repositories, are not followed. When Git does not filter the
    files, folders whose own .gitignore ignores everything in them, as tool
    caches and virtual environments do, are skipped as well.
    """
    listed = None
    if find_root(folder / '_') is not None:
        try:
            result = subprocess.run(['git', '-C', str(folder), 'ls-files', '--cached', '--others',
                                     '--exclude-standard', '-z', '--', '.'], capture_output=True)
        except FileNotFoundError:
            print(f'mddt: git not found, so .gitignore is not applied in {display(folder)}',
                  file=sys.stderr)
        else:
            if result.returncode == 0:
                # Git prints paths as stored, so they decode as os.walk names them, whatever the locale.
                listed = {folder / os.fsdecode(rel) for rel in result.stdout.split(b'\0') if rel}

    def unreadable(error: OSError) -> None:
        raise error

    found = []
    listed_dirs = None if listed is None else {
        parent for path in listed if path.suffix.lower() == '.md' for parent in path.parents
    }
    for current, dirs, names in os.walk(folder, onerror=unreadable):
        dirs[:] = sorted(d for d in dirs if d not in ('.git', 'node_modules')
                         and not os.path.islink(os.path.join(current, d))
                         and (listed_dirs is None or Path(current) / d in listed_dirs)
                         and not (listed is None and ignores_itself(Path(current) / d)))
        for name in sorted(names):
            path = Path(current) / name
            if name.lower().endswith('.md') and (listed is None or path in listed):
                found.append(path)
    return found


def ignores_itself(folder: Path) -> bool:
    """True when a folder's own .gitignore holds only the pattern "*".

    Tools such as pytest, mypy, ruff, and uv mark the caches and virtual
    environments they create this way, so the folder holds no documents.
    """
    try:
        text = (folder / '.gitignore').read_text(encoding='utf-8')
    except (OSError, UnicodeDecodeError):
        return False
    patterns = [line.strip() for line in text.splitlines()]
    return [p for p in patterns if p and not p.startswith('#')] == ['*']


def display(path: Path) -> str:
    """Show paths below the working directory relatively, others in full."""
    try:
        rel = os.path.relpath(path)
    except ValueError:  # pragma: no cover - only on another Windows drive
        return str(path)
    return str(path) if rel.startswith('..') else rel


def sort_key(registry: dict, d: Diagnostic):
    entry = registry[d.code]
    order = list(registry).index(d.code)
    return GROUP_ORDER[entry['group']], SEVERITY_ORDER[entry['severity']], order, d.path, d.line


def render_text(registry: dict, fixes: dict[str, str], diagnostics: list[Diagnostic], outlines: dict[str, list[str]],
                checked: int, skipped: list[str]) -> str:
    out = []
    counts = {s: sum(registry[d.code]['severity'] == s for d in diagnostics) for s in SEVERITY_ORDER}
    if diagnostics:
        summary = f'{counts["error"]} error(s), {counts["warning"]} warning(s)'
        if counts['info']:
            summary += f', {counts["info"]} info'
        out.append(f'mddt: {summary} in {checked} file(s)')
    else:
        out.append(f'mddt: no problems in {checked} file(s)')
    if skipped:
        # Excluded folders can hold many files, so long lists are only counted.
        listed = ', '.join(skipped) if len(skipped) <= 5 else f'{len(skipped)} files'
        out.append(f'skipped: {listed}')
    # A clean run is easy to take for conformance, so every text run names the
    # reread that the findings do not replace.
    out.append('reread: findings cover only what a parser can decide; reread each changed part or topic as '
               f'{SKILL_DIR / "references" / "writing.md"}#checking describes')
    current = None
    for d in sorted(diagnostics, key=lambda d: sort_key(registry, d)):
        if d.code != current:
            if current is not None:
                out.extend(fix_lines(fixes, current))
            current = d.code
            entry = registry[d.code]
            out.append('')
            out.append(f'{entry["severity"]} {d.code}: {entry["summary"]}')
            out.append(f'  rule: {SKILL_DIR / "references" / entry["rule"]}')
        out.append(f'  {d.path}:{d.line}  {d.detail}')
    if current is not None:
        out.extend(fix_lines(fixes, current))
    for lines in outlines.values():
        out.append('')
        out.append('outline ' + lines[0])
        out.extend('  ' + line for line in lines[1:])
    return '\n'.join(out) + '\n'


def fix_lines(fixes: dict[str, str], code: str) -> list[str]:
    text = fixes.get(code, '(no fix guidance)').strip()
    return ['  fix:'] + ['    ' + line if line else '' for line in text.splitlines()]


def render_json(registry: dict, diagnostics: list[Diagnostic], outlines: dict[str, list[str]],
                checked: list[str], skipped: list[str]) -> str:
    data = {
        'files': checked,
        'skipped': skipped,
        'diagnostics': [
            {
                'file': d.path,
                'line': d.line,
                'endLine': d.end_line,
                'code': d.code,
                'severity': registry[d.code]['severity'],
                'message': f'{registry[d.code]["summary"]}: {d.detail}',
            }
            for d in sorted(diagnostics, key=lambda d: sort_key(registry, d))
        ],
    }
    if outlines:
        data['outlines'] = outlines
    return json.dumps(data, ensure_ascii=False, indent=2) + '\n'


def main(argv: list[str] | None = None) -> int:
    # Headings and paths can hold any character, so output is UTF-8 whatever the
    # locale; file names that the locale could not decode keep their original bytes.
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding='utf-8', errors='surrogateescape')
    ap = argparse.ArgumentParser(
        prog='mddt',
        description='Check Markdown files against the mddt document-tree model.',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog='The checker reference describes the files a run checks, the output, and the exit statuses:\n'
               f'  {SKILL_DIR / "references" / "checker.md"}')
    ap.add_argument('paths', nargs='+', help='Markdown files or directories to check')
    ap.add_argument('--outline', action='store_true',
                    help='print how each file was interpreted, even without structural findings')
    ap.add_argument('--review', action='store_true',
                    help='also report information for reviewing structure, and print every outline')
    ap.add_argument('--format', choices=('text', 'json'), default='text', help='output format')
    ap.add_argument('--exclude', action='append', default=[], metavar='GLOB',
                    help='skip files whose path relative to the collection root, or whose name, matches GLOB, '
                         'such as templates or fixtures, in addition to the files a .mddtignore '
                         'ignores; repeatable')
    ap.add_argument('--root', metavar='DIR',
                    help='collection root, which decides parents and the paths --exclude matches; '
                         'defaults to the Git repository root, then to a directory argument')
    args = ap.parse_args(argv)

    registry = load_registry()
    fixed_root = Path(os.path.abspath(args.root)) if args.root else None
    try:
        files, skipped = collect(args.paths, args.exclude, fixed_root)
    except FileNotFoundError as missing:
        print(f'mddt: no such file or directory: {missing}', file=sys.stderr)
        return 2
    except OSError as exc:
        print(f'mddt: cannot read input: {exc}', file=sys.stderr)
        return 2
    except IgnoreError as exc:
        print(f'mddt: {exc}', file=sys.stderr)
        return 2

    diagnostics: list[Diagnostic] = []
    outlines: dict[str, list[str]] = {}
    tree = Tree(review=args.review)
    for f, base in files:
        try:
            text = f.read_text(encoding='utf-8')
        except (OSError, UnicodeDecodeError) as exc:
            print(f'mddt: cannot read {f}: {exc}', file=sys.stderr)
            return 2
        check = FileCheck(display(f), text)
        try:
            found = check.run()
        except SentenceAnalysisError as exc:
            print(f'mddt: {exc}', file=sys.stderr)
            return 2
        tree.check(f, check, fixed_root or find_root(f) or base)
        # Information supports deliberate structural review and stays hidden otherwise.
        found = [d for d in check.diagnostics
                 if args.review or registry[d.code]['severity'] != 'info']
        diagnostics.extend(found)
        structural = any(registry[d.code]['group'] == 'structure' for d in found)
        if args.outline or args.review or (structural and args.format == 'text'):
            outlines[check.path] = check.outline()

    if args.format == 'json':
        sys.stdout.write(render_json(registry, diagnostics, outlines,
                                     [display(f) for f, _ in files], skipped))
    else:
        sys.stdout.write(render_text(registry, load_fixes(), diagnostics, outlines,
                                     len(files), skipped))
    return 1 if any(registry[d.code]['severity'] == 'error' for d in diagnostics) else 0


if __name__ == '__main__':  # pragma: no branch - the checker runs only as a script
    sys.exit(main())
