#!/usr/bin/env python3
#-------------------------------------------------------------------------------
# Copyright (c) 2026 FPT Telecom. All rights reserved.
#
# This source code and the associated design are the proprietary
# and confidential information of FPT Telecom.
# Any unauthorized use, reproduction, or disclosure is strictly prohibited.
#-------------------------------------------------------------------------------
# Origin          : the specification builder of the flow kit of the reference IP of the in-house RTL flow,
#                   adapted on 2026-11-28 by Ho Khanh Linh (linhhk26@fpt.com) to the two HAS of 22fdx/rx
#                   (LOCK.json, kind adapted, with the reasons).
#-------------------------------------------------------------------------------
"""Specification of one block (a unit) of 22fdx/rx for the RTL flow.

The HAS is the only source of the architecture; the block file holds what belongs to the block alone. A block file
lives beside the HAS it belongs to: digital/doc/blocks/ftel_dphy_rx_<block>.md for the receiver core and Block
No. 8 (HAS digital/doc/spec.md), top/doc/blocks/ftel_dphy_rx_<block>.md for the RX macro (HAS top/doc/spec.md).
The manifest at the top of the block file names the sections, tables and rows of its HAS that the block needs.
This script copies them word for word, derives the ports of the block from its link tables (has.interfaces:
Signal | From block | To block | Width) and from the pin tables of the HAS (has.pins: Signal or Port | Dir |
Width) for a block at the boundary or a block of the core whose ports a table lists (HAS digital §5.4: such a table
has a column "From / to", whose other end replaces the word Pin of the port table), adds the block file and writes
one Markdown file,
ftel_dphy_rx_<block>_spec.md, with its figures: the specification that the RTL flow parses. That file is never
edited by hand.

The layout of a HAS is read from the HAS itself: the table of blocks is the table of chapter 2 whose caption starts
with "Blocks of"; the requirement tables are the tables of Appendix A; the open items are the table of chapter 9;
parameters and registers are found by the column named Parameter and Name of Tables 3-1 and 6-1; the references
are the list items "[n]" of the section titled References; the id families are those of doc_kit.yaml.

Manifest keys: block, block_no, title, top_module, version, date, clock, reset (one mapping or a list; a clock or
reset that enters by a pin names it with pin:), reset_out (optional), has: function, tables, interfaces,
links_section (the section that holds the rules of the link tables, optional), pins, requirements, decisions,
parameters, registers, references, context, external, pin_prefix (per pin table, the protocol tag that the ports
of its pins take after their direction, PRT-01 of the RTL design rules: {"Table 5-3": apb} makes psel i_apb_psel).
Read by make_root.py only: reuse (cells of the IP; the two packages of the IP only with rtl_in_place) and given
(generated files) that a new unit receives read-only in src/reuse/, as module names. Read by make_root.py and
flow_import.py: rtl_in_place, the modules of a unit verified in place (RULE_DELTA RD-20), whose RTL stays in
logical/ as it is.

Usage:
  flow_spec.py <block> --out DIR      write DIR/ftel_dphy_rx_<block>_spec.md and DIR/figures/
  flow_spec.py <block> --check        check the manifest against its HAS, write nothing
  flow_spec.py <block> --check DIR    also compare with the file already in DIR
  flow_spec.py --index                read every section and table of both HAS with the parsers of this script
  flow_spec.py selftest               planted cases on a scratch HAS
Exit status: 0 = done and every check passes, 1 = a check fails, 2 = an input is missing.
"""
import argparse
import hashlib
import os
import re
import shutil
import sys
import tempfile

import yaml

HERE = os.path.dirname(os.path.abspath(__file__))
RX = os.path.dirname(os.path.dirname(HERE))
HAS_DIRS = {"digital": os.path.join(RX, "digital", "doc"), "top": os.path.join(RX, "top", "doc")}
PREFIX = "ftel_dphy_rx"

UNITS = r"(?:µs|ms|ns|ps|UI|dB|MHz|kHz|GHz|Mb/s|Gb/s|mV|V|pF|µm|%|ppm|bytes?|bits?|cycles?)"


class Fail(Exception):
    """A check that fails: the message says what and where."""


class Doc:
    """One HAS: its text, its folder (figures/, blocks/) and its id families."""
    def __init__(self, folder):
        self.folder = folder
        self.path = os.path.join(folder, "spec.md")
        self.spec = read(self.path)
        self.rel = os.path.relpath(self.path, RX) if self.path.startswith(RX) else "spec.md"
        kit = os.path.join(folder, "doc_kit.yaml")
        ids = (yaml.safe_load(read(kit)) or {}).get("ids", []) if os.path.isfile(kit) else []
        self.ids = r"(?:" + "|".join(ids) + r")" if ids else None


def read(path):
    if not os.path.isfile(path):
        print(f"ERROR: {path} not found", file=sys.stderr)
        sys.exit(2)
    with open(path, encoding="utf-8") as fh:
        return fh.read()


def split_front(text, path):
    """Manifest (YAML between the two '---' lines) and body of a block file."""
    m = re.match(r"---\n(.*?)\n---\n(.*)", text, re.S)
    if not m:
        raise Fail(f"{path}: no manifest between '---' lines")
    return yaml.safe_load(m.group(1)), m.group(2)


def heading_numbers(spec):
    """Number of every numbered heading: {'4.10': (line index, level)}."""
    out = {}
    for i, line in enumerate(spec.split("\n")):
        m = re.match(r"(#{2,4}) (\d+(?:\.\d+)*)\.? ", line)
        if m:
            out[m.group(2)] = (i, len(m.group(1)))
    return out


def section(doc, num):
    """Section num, heading included, up to the next heading of its level or above, or a '---' line."""
    lines = doc.spec.split("\n")
    heads = heading_numbers(doc.spec)
    if num not in heads:
        raise Fail(f"{doc.rel} has no section {num}")
    start, level = heads[num]
    end = len(lines)
    for i in range(start + 1, len(lines)):
        m = re.match(r"(#{1,6}) ", lines[i])
        if (m and len(m.group(1)) <= level) or lines[i].strip() == "---":
            end = i
            break
    return "\n".join(lines[start:end]).rstrip() + "\n"


def nested(doc, num):
    """Section num as a part of a Part: a chapter (level 2) and its headings go one level down, so that the
    copied text stays under the '## Part' heading that holds it."""
    text = section(doc, num)
    if heading_numbers(doc.spec)[num][1] > 2:
        return text
    return re.sub(r"^(#{2,5}) ", r"#\1 ", text, flags=re.M)


def table(doc, name):
    """Table 'Table N-M': (caption line, header lines, row lines)."""
    lines = doc.spec.split("\n")
    for i, line in enumerate(lines):
        if line.startswith(f"**{name}:"):
            j = i + 1
            while j < len(lines) and not lines[j].startswith("|"):
                j += 1
            k = j
            while k < len(lines) and lines[k].startswith("|"):
                k += 1
            if k - j < 3:
                raise Fail(f"{doc.rel}: {name} has no row")
            return line, lines[j:j + 2], lines[j + 2:k]
    raise Fail(f"{doc.rel} has no {name}")


def tables(doc):
    return re.findall(r"^\*\*(Table [0-9A-C]+-\d+):", doc.spec, re.M)


def cells(row):
    return [c.strip() for c in row.strip().strip("|").split("|")]


def column(doc, name, header):
    h = cells(table(doc, name)[1][0])
    if header not in h:
        raise Fail(f"{doc.rel}: {name} has no column {header}")
    return h.index(header)


def key_of(cell):
    """Key of a row: its first name in backquotes, else the cell; 'No.8' and 'No. 8' read as 8."""
    m = re.search(r"`([^`]+)`", cell)
    k = m.group(1) if m else cell.replace("**", "").strip()
    return re.sub(r"^No\.\s*", "", k)


def pick_rows(doc, name, keys, col, what, who="this block"):
    """Rows of a table whose key in column col is one of keys; every key must be found once."""
    cap, head, rows = table(doc, name)
    kept, found = [], set()
    for row in rows:
        key = key_of(cells(row)[col])
        if key in keys:
            kept.append(row)
            found.add(key)
    missing = [k for k in keys if k not in found]
    if missing:
        raise Fail(f"{doc.rel}: {name} has no {what} {', '.join(missing)}")
    return "\n".join([cap, "", f"Rows of {name} used by {who}:", ""] + head + kept) + "\n"


def blocks_table(doc):
    t = re.findall(r"^\*\*(Table 2-\d+): Blocks of", doc.spec, re.M)
    if len(t) != 1:
        raise Fail(f"{doc.rel}: no single table of chapter 2 whose caption starts with 'Blocks of'")
    return t[0]


def block_col(doc, name):
    h = cells(table(doc, name)[1][0])
    for c in ("No.", "Block"):
        if c in h:
            return h.index(c)
    raise Fail(f"{doc.rel}: {name} has no column No. or Block")


def req_tables(doc):
    return [t for t in tables(doc) if t.startswith("Table A-")]


def pick_reqs(doc, keys, who):
    """Requirements: rows of the tables of Appendix A, in their order, only the tables used."""
    out, left = [], list(keys)
    for name in req_tables(doc):
        ids = {key_of(cells(row)[0]) for row in table(doc, name)[2]}
        mine = [k for k in left if k in ids]
        if mine:
            out.append(pick_rows(doc, name, mine, 0, "requirement", who))
            left = [k for k in left if k not in mine]
    if left:
        raise Fail(f"{doc.rel}: the tables of Appendix A have no requirement {', '.join(left)}")
    return "\n".join(out)


def open_items_table(doc):
    t = [x for x in tables(doc) if x.startswith("Table 9-")]
    if not t:
        raise Fail(f"{doc.rel}: no table in chapter 9 (open items)")
    return t[0]


def references(doc, keys):
    """The list items '[n]' of the section titled References, those of keys."""
    m = re.search(r"^(#{2,3}) [\d.]+ References\n(.*?)(?=^#{1,3} |^---$)", doc.spec, re.M | re.S)
    if not m:
        raise Fail(f"{doc.rel}: no section titled References")
    items = re.findall(r"^- (\[\d+\].*?)(?=^- \[|\Z)", m.group(2), re.M | re.S)
    found = {re.match(r"\[\d+\]", i).group(0): "- " + i.rstrip() for i in items}
    missing = [k for k in keys if k not in found]
    if missing:
        raise Fail(f"{doc.rel}: the references have no {', '.join(missing)}")
    return "\n".join(["References used by this block:", ""] + [found[k] for k in keys]) + "\n" if keys else ""


LINK_HEAD = ["Signal", "From block", "To block", "Width"]
ATOM = r"(?:\d+|PARA_[A-Z0-9_]+(?:\s*[-+]\s*\d+)?)"
WIDTH = rf"{ATOM}(?:\s*[×*]\s*{ATOM})*"           # 8, PARA_N, 4 × 8 (a packed array, kept as written)


def widths_of(cell, n, where):
    """Widths of n signals of one row: one width per signal, or one width for all ('1 each')."""
    ws = [w.strip() for w in cell.replace("⚠️", "").replace("`", "").replace(" each", "").split(",")]
    ws = ws * n if len(ws) == 1 else ws
    if len(ws) != n or not all(re.fullmatch(WIDTH, w) for w in ws):
        raise Fail(f"{where}: signals and widths do not pair")
    return ws


def label(nos):
    return f"Block No. {nos[0]}" if len(nos) == 1 else f"Blocks No. {', '.join(nos[:-1])} and {nos[-1]}"


def link_rows(doc, name):
    """(signals, source, destinations, widths) of every row of a link table."""
    _, head, rows = table(doc, name)
    if cells(head[0])[:4] != LINK_HEAD:
        raise Fail(f"{doc.rel}: {name} is not a link table (Signal, From block, To block, Width)")
    out = []
    for row in rows:
        c = cells(row)
        sigs = re.findall(r"`([a-z][a-z0-9_]*)`", c[0])
        src, dsts = [key_of(c[1])], [key_of(d) for d in c[2].split(",")]
        if not sigs:
            raise Fail(f"{doc.rel}: {name}, row {c[0]}: no signal")
        out.append((sigs, src, dsts, widths_of(c[3], len(sigs), f"{doc.rel}: {name}, row {c[0]}")))
    return out


PIN_FORMS = (("Signal", "Dir", "Width"), ("Port", "Dir", "Width"), ("Signal", "Direction", "Width"))
DIRS = {"in": "in", "out": "out", "inout": "inout"}
DIR_WORD = {"in": "input", "out": "output", "inout": "inout"}


def pin_tables(has):
    out = []
    for entry in has.get("pins", []):
        if isinstance(entry, dict):
            out += [(name, list(only)) for name, only in entry.items()]
        else:
            out.append((entry, None))
    return out


def pin_rows(doc, name, only=None):
    """(pin, direction, width, row) of every pin of a pin table, or of the pins listed in only."""
    _, head, rows = table(doc, name)
    h = tuple(cells(head[0])[:3])
    if h not in PIN_FORMS:
        raise Fail(f"{doc.rel}: {name} is not a pin table (Signal or Port, Dir, Width)")
    out, found = [], set()
    for row in rows:
        c = cells(row)
        pins = re.findall(r"`([a-z][a-z0-9_]*)`", c[0])
        d = DIRS.get(c[1].strip().lower())
        ws = widths_of(c[2], len(pins), f"{doc.rel}: {name}, row {c[0]}") if pins else []
        kept = [(p, w) for p, w in zip(pins, ws) if only is None or p in only]
        if only is not None and not kept:
            continue
        if not kept or d is None:
            raise Fail(f"{doc.rel}: {name}, row {c[0]}: no pin or no direction In, Out or Inout")
        out += [(p, d, w, row) for p, w in kept]
        found.update(p for p, _ in kept)
    missing = [p for p in (only or []) if p not in found]
    if missing:
        raise Fail(f"{doc.rel}: {name} has no pin {', '.join(missing)}")
    return out


def as_list(entry):
    return entry if isinstance(entry, list) else [entry]


def where_of(other):
    return ", ".join(f"Block No. {o}" if o.isdigit() else o for o in other)


def port_of(pin, d):
    """Port name of a pin: kept when it already has the prefix of its direction, else i_, o_ or io_ added."""
    pre = {"in": "i_", "out": "o_", "inout": "io_"}[d]
    return pin if pin.startswith(pre) else pre + pin


END_RE = re.compile(r"(No\.\s?\d|PPI|AFE)?\s*`([a-z][a-z0-9_]*)`")


def pin_ends(doc, pins):
    """{(pin, direction): other end} of the pin tables whose header has a column "From / to" (ports of a block of
    the core, HAS digital §5.4; a block may have an input and an output of the same name); empty for the other pin
    tables. A row of several pins whose cell names as many signals
    pairs them by position, the owner (No.N, PPI or AFE) carried to the next names; any other row gives each of
    its pins the whole cell. No.N is written Block No. N."""
    out = {}
    for name, only in pins:
        _, head, rows = table(doc, name)
        h = cells(head[0])
        if "From / to" not in h:
            continue
        k = h.index("From / to")
        for row in rows:
            c = cells(row)
            names = re.findall(r"`([a-z][a-z0-9_]*)`", c[0])
            d = DIRS.get(c[1].strip().lower())
            cell = c[k] if k < len(c) else ""
            found, owner, ends = END_RE.findall(cell), "", []
            for o, s in found:
                owner = o or owner
                ends.append(f"{owner} `{s}`".strip())
            whole = cell
            for pin_i, pin in enumerate(names):
                end = ends[pin_i] if len(names) > 1 and len(ends) == len(names) else whole
                out[(pin, d)] = re.sub(r"\bNo\.\s?(\d)", r"Block No. \1", end)
    return out


def link_ports(doc, names, nos, clock, reset, pins=(), reset_out=(), prefix=None):
    """Port table of the design, from its link tables and pin tables (see the reference rules in the docstring)."""
    out = ["| Port | Direction | Width | Signal of the HAS | Other block |", "|---|---|---|---|---|"]
    ends = pin_ends(doc, pins)
    for c in as_list(clock):
        src = (ends.get((c["pin"], "in")) or f"Pin `{c['pin']}`") if c.get("pin") else "Clock of the domain"
        out.append(f"| `{c['port']}` | input | 1 | `{c['signal']}`, clock | {src} |")
    for r in as_list(reset):
        src = (ends.get((r["pin"], "in")) or f"Pin `{r['pin']}`") if r.get("pin") else "Reset control"
        level = r.get("level", "low")
        out.append(f"| `{r['port']}` | input | 1 | `{r['signal']}`, reset, active {level} | {src} |")
    for r in as_list(reset_out) if reset_out else []:
        out.append(f"| `{r['port']}` | output | 1 | `{r['signal']}`, reset | Reset made by this design |")
    internal = ["| Signal | From block | To block | Width |", "|---|---|---|---|"]
    seen, n_int = {r["port"] for r in (as_list(reset_out) if reset_out else [])}, 0
    link_row = {}
    clock_pins = {c["pin"] for c in as_list(clock) if c.get("pin")} | {r["pin"] for r in as_list(reset) if r.get("pin")}
    prefix = prefix or {}
    odd = sorted(set(prefix) - {name for name, _ in pins})
    if odd:
        raise Fail(f"pin_prefix names {odd}, which are not pin tables of the manifest")
    for name, only in pins:
        for pin, d, w, _ in pin_rows(doc, name, only):
            if pin in clock_pins:
                continue
            port = port_of(f"{prefix[name]}_{pin}" if name in prefix else pin, d)
            if port in seen or len(port) > 30:
                raise Fail(f"{doc.rel}: {name}: pin {pin} listed twice, or port {port} longer than 30 characters")
            seen.add(port)
            if (pin, d) in ends:
                out.append(f"| `{port}` | {DIR_WORD[d]} | {w} | `{pin}`, port of {name} | {ends[(pin, d)]} |")
            else:
                out.append(f"| `{port}` | {DIR_WORD[d]} | {w} | `{pin}`, pin of {name} | Pin |")
    for name in names:
        used = 0
        for sigs, src, dsts, widths in link_rows(doc, name):
            src_in = any(s in nos for s in src)
            ins, outs = [d for d in dsts if d in nos], [d for d in dsts if d not in nos]
            if not src_in and not ins:
                continue
            used += 1
            for s, w in zip(sigs, widths):
                if src_in and ins:
                    internal.append(f"| `{s}` | {src[0]} | {', '.join(ins)} | {w} |")
                    n_int += 1
                if src_in and not outs:
                    continue
                prefix, direction, other = ("o_", "output", outs) if src_in else ("i_", "input", src)
                port = prefix + s
                if port in seen:
                    prev = link_row.get(port)
                    if prev is None or prev[1:3] != (direction, w) or (direction == "input" and prev[3] != other):
                        raise Fail(f"{doc.rel}: {name}: signal {s} listed twice")
                    other = sorted(set(prev[3]) | set(other), key=lambda b: int(b) if b.isdigit() else 99)
                    out[prev[0]] = f"| `{port}` | {direction} | {w} | `{s}` | {where_of(other)} |"
                    link_row[port] = (prev[0], direction, w, other)
                    continue
                if len(port) > 30:
                    raise Fail(f"port {port} is longer than the 30 characters of the RTL design rules")
                seen.add(port)
                link_row[port] = (len(out), direction, w, other)
                out.append(f"| `{port}` | {direction} | {w} | `{s}` | {where_of(other)} |")
        if not used:
            raise Fail(f"{doc.rel}: {name} has no link of {label(nos)}")
    return "\n".join(out) + "\n", sorted(seen), ("\n".join(internal) + "\n") if n_int else ""


def neighbours(doc, names, nos):
    keys = set(nos)
    for name in names:
        for sigs, src, dsts, widths in link_rows(doc, name):
            if any(x in nos for x in src + dsts):
                keys.update(src + dsts)
    return sorted((k for k in keys if k.isdigit()), key=int)


def closure(text, doc, man, where):
    """Every section, table, figure and id of the HAS named in text is copied or declared external."""
    has = man["has"]
    ext = set(has.get("external", {}))
    heads = heading_numbers(doc.spec)
    copied = set(has.get("function", [])) | set(has.get("context", []))
    if has.get("links_section"):
        copied.add(has["links_section"])
    bad = []
    for m in re.finditer(rf"(?<![\d.\-vV])(?<!version )(\d+\.\d{{1,2}})(?![\d]|\.\d|\s*{UNITS})", text):
        num = m.group(1)
        if num in heads and heads[num][1] == 3 and num not in copied and num not in ext:
            bad.append(f"section {num}")
    spec_tables = set(tables(doc))
    by_rows = {blocks_table(doc)} | (set(req_tables(doc)) if has.get("requirements") else set())
    by_rows |= {t for t, k in (("Table 6-1", "registers"), ("Table 3-1", "parameters")) if has.get(k)}
    if has.get("decisions"):
        by_rows.add(open_items_table(doc))
    for name in set(re.findall(r"Table [0-9A-C]+-\d+", text)):
        if name in spec_tables and f"**{name}:" not in text and name not in ext and name not in by_rows:
            bad.append(name)
    spec_figs = set(re.findall(r"!\[(Figure [0-9A-C]+-\d+):", doc.spec))
    for name in set(re.findall(r"Figure [0-9A-C]+-\d+", text)):
        if name in spec_figs and f"![{name}:" not in text and name not in ext:
            bad.append(name)
    if doc.ids:
        known = set(has.get("requirements", [])) | set(has.get("decisions", []))
        for rid in set(re.findall(doc.ids, text)):
            if rid not in known and rid not in ext:
                bad.append(f"id {rid}")
    if bad:
        raise Fail(f"{where} names {', '.join(sorted(set(bad)))}: copy it (manifest) or list it under has.external")


def find_block(block):
    """The block file and the HAS folder it belongs to; exactly one HAS may hold the block."""
    hits = [(k, os.path.join(d, "blocks", f"{PREFIX}_{block}.md")) for k, d in HAS_DIRS.items()]
    hits = [(k, p) for k, p in hits if os.path.isfile(p)]
    if len(hits) != 1:
        raise Fail(f"block {block}: {len(hits)} block files {PREFIX}_{block}.md under */doc/blocks/ (one expected)")
    return HAS_DIRS[hits[0][0]], hits[0][1]


def build(block, folder=None, path=None):
    if folder is None:
        folder, path = find_block(block)
    doc = Doc(folder)
    rel = os.path.relpath(path, RX) if path.startswith(RX) else os.path.basename(path)
    man, body = split_front(read(path), rel)
    has = man["has"]
    if man.get("block") != block:
        raise Fail(f"{rel}: manifest says block {man.get('block')}")
    ver = re.search(r"\*\*DRAFT v(\d+\.\d+)\*\*", doc.spec)
    if not ver:
        raise Fail(f"{doc.rel}: no version line")
    no, top = man["block_no"], man["top_module"]
    nos = [str(x) for x in (no if isinstance(no, list) else [no])]
    who = "this block" if len(nos) == 1 else "these blocks"

    function = "\n".join(nested(doc, n) for n in has["function"])
    for name in has.get("tables", []):
        cap, head, rows = table(doc, name)
        function += "\n" + "\n".join([cap, ""] + head + rows) + "\n"
    rules = ""
    if has.get("links_section"):
        rules = section(doc, has["links_section"]).split("\n**Table ")[0].rstrip() + "\n"
    links = ""
    pins = pin_tables(has)
    for name, only in [(n, None) for n in has.get("interfaces", [])] + pins:
        if f"**{name}:" in function:
            continue
        cap, head, rows = table(doc, name)
        if only is not None:
            kept = list(dict.fromkeys(row for _, _, _, row in pin_rows(doc, name, only)))
            links += "\n".join([cap, "", f"Rows of {name} used by {who}:", ""] + head + kept) + "\n\n"
            continue
        links += "\n".join([cap, ""] + head + rows) + "\n\n"
    ports, port_names, internal = link_ports(doc, has.get("interfaces", []), nos, man["clock"], man["reset"], pins,
                                             man.get("reset_out"), has.get("pin_prefix"))
    if "\n## " not in body:
        raise Fail(f"{rel}: the body has no '## ' section")
    design = re.sub(r"^(#{2,5}) ", r"#\1 ", body[body.index("\n## "):].strip() + "\n", flags=re.M)
    normative = function + rules + links + design
    closure(normative, doc, man, f"The normative part of block {block}")
    for key in has.get("external", {}):
        if key not in normative:
            raise Fail(f"{rel}: has.external lists {key}, which the copied text does not name")

    bt = blocks_table(doc)
    parts = [
        f"# {PREFIX} {man['title']} ({label(nos)}): specification for the RTL flow\n",
        "## How to read this document\n",
        f"- Design under specification: module `{top}`, {label(nos)} of {doc.rel}. Its ports are the table "
        "\"Ports of the block\" of Part 3.\n"
        "- Parts 2 to 4 are normative: every rule in them that concerns this block is a requirement of the block. "
        "Part 5 gives the requirements, open items, parameters, registers and references that the block uses.\n"
        "- Part 6 is informative: it describes the whole IP. Only what it says of the clock and the reset of this "
        "block applies; no other requirement of the block comes from it.\n"
        "- The mark ⚠️ is a proposal of the draft, not yet agreed with every team; it is still the rule to "
        "implement and to verify. The mark ✅ is a rule checked against its source.\n"
        "- Section, table and figure numbers are those of the HAS, so that the references between the parts "
        "hold. \"Block No. n\" is a block of the table of Part 1.\n",
        "## Part 1. Scope\n",
        f"This document specifies {label(nos)}. The other rows are the blocks {'it is' if len(nos) == 1 else 'they are'} "
        "linked to; they are outside the design.\n",
        pick_rows(doc, bt, neighbours(doc, has.get("interfaces", []), nos), block_col(doc, bt), "block", who),
        f"## Part 2. Function (HAS {', '.join(has['function'])})\n",
        function,
        "## Part 3. Interfaces\n",
        rules, links.rstrip() + "\n",
        "### Ports of the block\n",
        f"Derived from the {'link tables and ' if has.get('interfaces') else ''}pin tables above: the ports of `{top}`.\n",
        ports,
        ("### Internal links of the design\n\nLinks between the blocks of this design: wires inside "
         f"`{top}`, not ports.\n\n" + internal) if internal else "",
        "## Part 4. Design of the block\n",
        design,
        "## Part 5. Requirements, open items, parameters, registers and references\n",
        pick_reqs(doc, has.get("requirements", []), who),
        pick_rows(doc, open_items_table(doc), has["decisions"], 0, "item", who) if has.get("decisions") else "",
        pick_rows(doc, "Table 3-1", has["parameters"], column(doc, "Table 3-1", "Parameter"), "parameter", who)
        if has.get("parameters") else "",
        pick_rows(doc, "Table 6-1", has["registers"], column(doc, "Table 6-1", "Name"), "register", who)
        if has.get("registers") else "",
        references(doc, has.get("references", [])),
        "## Part 6. Context of the IP (informative)\n",
        "#" + section_plain(doc, "## Conventions"),
        "\n".join(nested(doc, n) for n in has.get("context", [])),
        "## Part 7. Named above, outside this document\n",
        "\n".join(f"- {k}: {v}" for k, v in has.get("external", {}).items()) + "\n",
    ]
    text = "\n".join(p.rstrip("\n") + "\n" for p in parts if p)
    figs = sorted(set(re.findall(r"\]\(figures/([\w.\-]+)\)", text)))
    for f in figs:
        if not os.path.isfile(os.path.join(folder, "figures", f)):
            raise Fail(f"figures/{f} of {doc.rel} not found")
    digest = hashlib.sha256(text.encode("utf-8")).hexdigest()
    header = (f"<!-- GENERATED by verification/flow/flow_spec.py {block}. Do not edit: change {doc.rel} or {rel} "
              f"and generate again.\n     Sources: {doc.rel} DRAFT v{ver.group(1)}; {rel} v{man['version']} "
              f"({man['date']}).\n     sha256 of the text below this comment: {digest} -->\n")
    return header, text, figs, port_names, folder


def section_plain(doc, heading):
    lines = doc.spec.split("\n")
    if heading not in lines:
        raise Fail(f"{doc.rel} has no heading '{heading}'")
    start = lines.index(heading)
    end = next(i for i in range(start + 1, len(lines)) if lines[i].startswith("## "))
    return "\n".join(lines[start:end]).rstrip() + "\n"


def index(folders=None):
    """Every section and table of each HAS through the parsers above; a table that a parser cannot read fails."""
    bad = 0
    for key, folder in (folders or HAS_DIRS).items():
        doc = Doc(folder)
        heads = heading_numbers(doc.spec)
        for num in heads:
            section(doc, num)
        n_pin = n_link = 0
        for name in tables(doc):
            table(doc, name)
            if tuple(cells(table(doc, name)[1][0])[:3]) in PIN_FORMS:
                try:
                    pin_rows(doc, name)
                    n_pin += 1
                except Fail as e:
                    print(f"FAIL {e}")
                    bad += 1
            if cells(table(doc, name)[1][0])[:4] == LINK_HEAD:
                link_rows(doc, name)
                n_link += 1
        bt = blocks_table(doc)
        nb = len(table(doc, bt)[2])
        reqs = sum(len(table(doc, t)[2]) for t in req_tables(doc))
        oi = len(table(doc, open_items_table(doc))[2])
        refs = re.findall(r"^- (\[\d+\])", re.search(r"^#{2,3} [\d.]+ References\n(.*?)(?=^#{1,3} |^---$)",
                                                       doc.spec, re.M | re.S).group(1), re.M)
        column(doc, "Table 3-1", "Parameter")
        column(doc, "Table 6-1", "Name")
        print(f"{key}: {doc.rel} {len(heads)} sections, {len(tables(doc))} tables ({n_pin} pin tables, {n_link} link "
              f"tables), {bt} {nb} blocks, {reqs} requirements, {oi} open items, {len(refs)} references, "
              f"id families {'yes' if doc.ids else 'none'}")
    return bad


SELF_SPEC = """# x - Scratch HAS

**DRAFT v0.1** - scratch.

## Conventions

Marks.

## 1. Overview

### 1.1 References

- [1] A standard.
- [2] Another one.

## 2. Block Diagram

**Table 2-1: Blocks of the scratch**

| No. | Block | Module |
|---|---|---|
| 1 | Core | `m_core` |
| 2 | Regs | `m_regs` |

## 3. Parameters

**Table 3-1: Synthesis parameters**

| # | Parameter | Value |
|---|---|---|
| 1 | `PARA_N` | 4 |

## 4. Functions

### 4.1 Regs (Block No. 2)

The block holds `cfg_a` and reports `sts_b` (Table 5-2, §4.2 named on purpose only with external).

### 4.2 Core (Block No. 1)

The core.

## 5. Interfaces

### 5.1 Bus

**Table 5-1: Bus pins**

| Signal | Dir | Width | Description |
|---|---|---|---|
| `pclk` | In | 1 | clock |
| `psel`, `penable` | In | 1 each | control |
| `prdata` | Out | 4 × 8 | data |

### 5.2 Links

Each link is a wire.

**Table 5-2: Links of Block No. 2**

| Signal | From block | To block | Width |
|---|---|---|---|
| `cfg_a` | 2 | 1 | 8 |
| `sts_b`, `sts_c` | 1 | 2 | PARA_N |

## 6. Registers

**Table 6-1: Register map**

| Offset | Name | Access |
|---|---|---|
| 0x0 | `CFG_A` | RW |

## 9. Open Items

**Table 9-1: Open items**

| ID | Item |
|---|---|
| T1 | One |

## Appendix A. Requirements

**Table A-1: Requirements**

| ID | Requirement |
|---|---|
| Q1 | One |
"""

SELF_BLOCK = """---
block: regs
block_no: 2
title: Regs
top_module: m_regs
version: "0.1"
date: "2026-11-28"
has:
  function: ["4.1"]
  interfaces: ["Table 5-2"]
  links_section: "5.2"
  pins: ["Table 5-1"]
  requirements: [Q1]
  decisions: [T1]
  parameters: [PARA_N]
  registers: [CFG_A]
  references: ["[1]"]
  external:
    "4.2": "named on purpose"
clock: {port: i_clk, signal: pclk, pin: pclk}
reset: {port: i_rst_n, signal: presetn}
---

# Regs: design of the block

## 1. Clauses

None.
"""


def selftest():
    ok = True

    def expect(what, cond):
        nonlocal ok
        print(f"  {'ok  ' if cond else 'FAIL'} {what}")
        ok &= bool(cond)

    def run(spec=SELF_SPEC, blk=SELF_BLOCK, kit="ids: ['\\b[TQ]\\d+\\b']\n"):
        with tempfile.TemporaryDirectory() as t:
            os.makedirs(os.path.join(t, "figures"))
            os.makedirs(os.path.join(t, "blocks"))
            open(os.path.join(t, "spec.md"), "w").write(spec)
            open(os.path.join(t, "doc_kit.yaml"), "w").write(kit)
            p = os.path.join(t, "blocks", f"{PREFIX}_regs.md")
            open(p, "w").write(blk)
            try:
                return build("regs", t, p)
            except Fail as e:
                return str(e)

    r = run()
    expect("a clean block builds", isinstance(r, tuple))
    if isinstance(r, tuple):
        ports = r[3]
        expect("ports from the pin table (clock pin left out) and the link table",
               ports == ["i_penable", "i_psel", "i_sts_b", "i_sts_c", "o_cfg_a", "o_prdata"])
        expect("widths kept as written: a parameter, '1 each', a packed array",
               "| `i_sts_b` | input | PARA_N |" in r[1] and "| `o_prdata` | output | 4 × 8 |" in r[1]
               and "| `i_psel` | input | 1 |" in r[1])
        expect("rows of Appendix A, chapter 9, Table 3-1, Table 6-1 and the references copied",
               all(s in r[1] for s in ("| Q1 | One |", "| T1 | One |", "`PARA_N`", "`CFG_A`", "- [1] A standard.")))
    planted = [
        ("a missing table", SELF_BLOCK.replace('pins: ["Table 5-1"]', 'pins: ["Table 5-9"]'), "has no Table 5-9"),
        ("a missing register row", SELF_BLOCK.replace("registers: [CFG_A]", "registers: [CFG_Z]"), "no register CFG_Z"),
        ("a missing reference", SELF_BLOCK.replace('references: ["[1]"]', 'references: ["[7]"]'), "no [7]"),
        ("a section named but not copied", SELF_BLOCK.replace('    "4.2": "named on purpose"\n', '    "Q9": "x"\n'),
         "section 4.2"),
    ]
    for what, blk, want in planted:
        r = run(blk=blk)
        expect(f"{what} is caught", isinstance(r, str) and want in r)
    r = run(spec=SELF_SPEC.replace("| PARA_N |\n", "| 8, 8, 8 |\n"))
    expect("signals and widths that do not pair are caught", isinstance(r, str) and "do not pair" in r)
    r = run(blk=SELF_BLOCK.replace('  pins: ["Table 5-1"]\n', '  pins: ["Table 5-1"]\n  pin_prefix: {"Table 5-1": apb}\n'))
    expect("pin_prefix gives the ports of a pin table their protocol tag (i_apb_psel, o_apb_prdata), the clock pin "
           "left out", isinstance(r, tuple) and r[3] == ["i_apb_penable", "i_apb_psel", "i_sts_b", "i_sts_c", "o_apb_prdata",
                                                         "o_cfg_a"])
    r = run(blk=SELF_BLOCK.replace('  pins: ["Table 5-1"]\n', '  pins: ["Table 5-1"]\n  pin_prefix: {"Table 5-9": apb}\n'))
    expect("pin_prefix on a table that is not a pin table of the manifest is caught",
           isinstance(r, str) and "not pin tables" in r)
    r = run(blk=SELF_BLOCK.replace('function: ["4.1"]', 'function: ["4.1", "6"]'))
    expect("a chapter copied into a Part goes one level down (### 6. Registers)",
           isinstance(r, tuple) and "\n### 6. Registers\n" in r[1] and "\n## 6. Registers\n" not in r[1])
    r = run(spec=SELF_SPEC.replace("| `pclk` | In |", "| `pclk` | Sideways |"))
    expect("a pin without direction is caught", isinstance(r, str) and "no direction" in r)
    r = run(blk=SELF_BLOCK.replace("## 1. Clauses\n\nNone.", "## 1. Clauses\n\nSee T9."))
    expect("an id of the HAS outside the manifest is caught (T9)", isinstance(r, str) and "id T9" in r)
    r = run(spec=SELF_SPEC.replace(
        "| Signal | Dir | Width | Description |\n|---|---|---|---|\n| `pclk` | In | 1 | clock |\n"
        "| `psel`, `penable` | In | 1 each | control |\n| `prdata` | Out | 4 × 8 | data |\n",
        "| Signal | Dir | Width | Clock | From / to | Description |\n|---|---|---|---|---|---|\n"
        "| `pclk` | In | 1 | - | PPI `pclk` | clock |\n"
        "| `psel`, `penable` | In | 1 each | `pclk` | No.6 `sel`, No.3 `en` | control |\n"
        "| `prdata` | Out | 4 × 8 | `pclk` | No.1, No.3 `rd` | data |\n"
        "| `prdata` | In | 4 × 8 | `pclk` | No.5 `rdata` | data in |\n"))
    expect("a pin table with a column From / to gives each port its other end (paired by position, owner carried, "
           "an input and an output of one name kept apart) and the word port in place of Pin, the clock too",
           isinstance(r, tuple)
           and r[3] == ["i_penable", "i_prdata", "i_psel", "i_sts_b", "i_sts_c", "o_cfg_a", "o_prdata"]
           and "| `i_prdata` | input | 4 × 8 | `prdata`, port of Table 5-1 | Block No. 5 `rdata` |" in r[1]
           and "| `i_psel` | input | 1 | `psel`, port of Table 5-1 | Block No. 6 `sel` |" in r[1]
           and "| `i_penable` | input | 1 | `penable`, port of Table 5-1 | Block No. 3 `en` |" in r[1]
           and "| `o_prdata` | output | 4 × 8 | `prdata`, port of Table 5-1 | Block No. 1, Block No. 3 `rd` |" in r[1]
           and "| `i_clk` | input | 1 | `pclk`, clock | PPI `pclk` |" in r[1] and "| Pin |" not in r[1])
    with tempfile.TemporaryDirectory() as t:
        r = run()
        f = os.path.join(t, f"{PREFIX}_regs_spec.md")
        open(f, "w").write(r[0] + r[1])
        expect("a current specification passes the comparison of --check DIR", compare(f, r[0], r[1])[0])
        open(f, "w").write(r[0] + r[1].replace("One", "Two", 1))
        expect("a stale specification is caught by the comparison of --check DIR", not compare(f, r[0], r[1])[0])
    with tempfile.TemporaryDirectory() as t:
        os.makedirs(os.path.join(t, "figures"))
        open(os.path.join(t, "spec.md"), "w").write(SELF_SPEC.replace("| `prdata` | Out |", "| `prdata` | Up |"))
        open(os.path.join(t, "doc_kit.yaml"), "w").write("ids: []\n")
        expect("--index fails on a pin table it cannot read", index({"scratch": t}) == 1)
    print(f"SELFTEST: {'PASS' if ok else 'FAIL'}")
    return ok


def compare(target, header, text):
    """(same, note): the file in a design root against a new generation, its header comment aside."""
    old = read(target)
    body = old.split("-->\n", 1)[1] if "-->\n" in old else old
    return body == text, "" if old.startswith(header) else " (only the header differs)"


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("block", nargs="?", help="block name, as in */doc/blocks/ftel_dphy_rx_<block>.md, or selftest")
    ap.add_argument("--out", metavar="DIR", help="folder of the specification in the design root of the flow")
    ap.add_argument("--check", nargs="?", const="", metavar="DIR", help="check only; with DIR, compare its file")
    ap.add_argument("--index", action="store_true", help="read every section and table of both HAS")
    args = ap.parse_args()
    if args.block == "selftest":
        sys.exit(0 if selftest() else 1)
    if args.index:
        bad = index()
        print(f"index: {'PASS' if not bad else 'FAIL'}")
        sys.exit(1 if bad else 0)
    if not args.block or (args.out is None) == (args.check is None):
        ap.error("give <block> with --out DIR or --check [DIR], or --index, or selftest")
    name = f"{PREFIX}_{args.block}_spec.md"
    try:
        header, text, figs, ports, folder = build(args.block)
    except Fail as exc:
        print(f"FAIL {exc}")
        sys.exit(1)
    print(f"PASS manifest of {args.block}: {len(ports)} ports from the link and pin tables, {len(figs)} figures, "
          f"{len(text.splitlines())} lines")
    if args.check is not None:
        if args.check:
            target = os.path.join(args.check, name)
            same, note = compare(target, header, text)
            if not same:
                print(f"FAIL {target} differs from the sources: generate again and rerun the flow from its first gate")
                sys.exit(1)
            print(f"PASS {target} is current{note}")
        sys.exit(0)
    os.makedirs(os.path.join(args.out, "figures"), exist_ok=True)
    with open(os.path.join(args.out, name), "w", encoding="utf-8") as fh:
        fh.write(header + text)
    for f in figs:
        shutil.copyfile(os.path.join(folder, "figures", f), os.path.join(args.out, "figures", f))
    print(f"wrote {os.path.join(args.out, name)} and {len(figs)} figures")


if __name__ == "__main__":
    main()
