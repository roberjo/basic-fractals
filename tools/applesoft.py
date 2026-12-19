#!/usr/bin/env python3
"""Applesoft BASIC tools: tokenizer, lister and linter.

    applesoft.py lint FRACTAL.BAS            check for Applesoft gotchas
    applesoft.py tokenize FRACTAL.BAS OUT    write the tokenized program
    applesoft.py list OUT                    detokenize (like LIST)

The tokenizer follows the rules of the Applesoft ROM's input parser, so
it reproduces its traps too: spaces are ignored (outside strings, REM and
DATA), and keywords are matched anywhere, even in the middle of a name.
That is why COLORSCHEME becomes COL OR SCHEME. The linter's job is to
catch those traps before the Apple II does.
"""

from __future__ import annotations

import re
import sys
from dataclasses import dataclass, field

# Token values $80-$EA, in ROM table order. Order matters: the parser takes
# the first keyword in this list that matches.
KEYWORDS = [
    "END", "FOR", "NEXT", "DATA", "INPUT", "DEL", "DIM", "READ", "GR", "TEXT",
    "PR#", "IN#", "CALL", "PLOT", "HLIN", "VLIN", "HGR2", "HGR", "HCOLOR=",
    "HPLOT", "DRAW", "XDRAW", "HTAB", "HOME", "ROT=", "SCALE=", "SHLOAD",
    "TRACE", "NOTRACE", "NORMAL", "INVERSE", "FLASH", "COLOR=", "POP", "VTAB",
    "HIMEM:", "LOMEM:", "ONERR", "RESUME", "RECALL", "STORE", "SPEED=", "LET",
    "GOTO", "RUN", "IF", "RESTORE", "&", "GOSUB", "RETURN", "REM", "STOP",
    "ON", "WAIT", "LOAD", "SAVE", "DEF", "POKE", "PRINT", "CONT", "LIST",
    "CLEAR", "GET", "NEW", "TAB(", "TO", "FN", "SPC(", "THEN", "AT", "NOT",
    "STEP", "+", "-", "*", "/", "^", "AND", "OR", ">", "=", "<", "SGN", "INT",
    "ABS", "USR", "FRE", "SCRN(", "PDL", "POS", "SQR", "RND", "LOG", "EXP",
    "COS", "SIN", "TAN", "ATN", "PEEK", "LEN", "STR$", "VAL", "ASC", "CHR$",
    "LEFT$", "RIGHT$", "MID$",
]
TOKEN = {kw: 0x80 + i for i, kw in enumerate(KEYWORDS)}
T_DATA, T_REM, T_AT, T_PRINT = TOKEN["DATA"], TOKEN["REM"], TOKEN["AT"], TOKEN["PRINT"]
T_GOTO, T_GOSUB, T_THEN = TOKEN["GOTO"], TOKEN["GOSUB"], TOKEN["THEN"]
T_FOR = TOKEN["FOR"]

# Statements from other BASICs that Applesoft does not have.
FOREIGN = {
    "WHILE", "WEND", "ELSE", "ELSEIF", "ENDIF", "SUB", "FUNCTION", "SELECT",
    "CASE", "CLS", "MOD", "DO", "LOOP", "UNTIL", "REPEAT", "LOCATE",
    "RANDOMIZE", "USING", "SWAP", "BEEP", "SCREEN", "CIRCLE", "LINE",
    "PSET", "PAINT", "SOUND", "PLAY", "TIMER", "INKEY$", "STRING$", "EXIT",
}

MAX_LINE_NUMBER = 63999
MAX_INPUT_LINE = 239  # the monitor's GETLN won't take more when typing


@dataclass
class Item:
    """One unit of tokenizer output: a token or a literal character."""
    value: int          # token byte, or ASCII code of a literal
    start: int          # span in the source line text
    end: int
    is_token: bool
    in_literal: bool = False  # inside a string, REM or DATA


@dataclass
class Line:
    number: int
    text: str           # source text after the line number
    items: list[Item] = field(default_factory=list)
    src_line: int = 0   # line in the source file, for messages

    @property
    def body(self) -> bytes:
        return bytes(i.value for i in self.items)


def _match(text: str, pos: int, kw: str) -> int | None:
    """Match kw at pos, skipping spaces in the input like the ROM does."""
    j = pos
    for ch in kw:
        while j < len(text) and text[j] == " ":
            j += 1
        if j >= len(text) or text[j] != ch:
            return None
        j += 1
    return j


def tokenize_text(text: str) -> list[Item]:
    items: list[Item] = []
    i, n = 0, len(text)
    in_data = False
    while i < n:
        ch = text[i]
        if ch == '"':
            j = text.find('"', i + 1)
            j = n if j < 0 else j + 1
            for k in range(i, j):
                items.append(Item(ord(text[k]), k, k + 1, False, True))
            i = j
            continue
        if in_data:
            if ch == ":":
                in_data = False
            else:
                items.append(Item(ord(ch), i, i + 1, False, True))
                i += 1
                continue
        if ch == " ":
            i += 1
            continue
        if ch == "?":
            items.append(Item(T_PRINT, i, i + 1, True))
            i += 1
            continue
        if "0" <= ch <= ";":  # digits, ':' and ';' are never keyword starts
            items.append(Item(ord(ch), i, i + 1, False))
            i += 1
            continue
        found = None
        for kw in KEYWORDS:
            end = _match(text, i, kw)
            if end is None:
                continue
            if kw == "AT":  # ROM special case: ATN, and "A TO"
                k = end
                while k < n and text[k] == " ":
                    k += 1
                if k < n and text[k] in "NO":
                    continue
            found = (kw, end)
            break
        if found is None:
            items.append(Item(ord(ch), i, i + 1, False))
            i += 1
            continue
        kw, end = found
        tok = TOKEN[kw]
        items.append(Item(tok, i, end, True))
        i = end
        if tok == T_REM:
            for k in range(i, n):
                items.append(Item(ord(text[k]), k, k + 1, False, True))
            i = n
        elif tok == T_DATA:
            in_data = True
    return items


def parse_source(source: str) -> list[Line]:
    lines = []
    for lineno, raw in enumerate(source.splitlines(), 1):
        stripped = raw.strip()
        if not stripped:
            continue
        m = re.match(r"\s*(\d+)\s?(.*)$", raw.rstrip("\r\n"))
        if not m:
            raise ValueError(f"source line {lineno}: no line number: {raw!r}")
        text = m.group(2).rstrip()
        lines.append(Line(int(m.group(1)), text, tokenize_text(text), lineno))
    return lines


def tokenize_program(source: str, base: int = 0x0801) -> bytes:
    """Tokenized program as it sits in memory at `base` (normally $0801)."""
    out = bytearray()
    addr = base
    for line in parse_source(source):
        body = line.body
        nxt = addr + 4 + len(body) + 1
        out += bytes([nxt & 0xFF, nxt >> 8, line.number & 0xFF, line.number >> 8])
        out += body + b"\x00"
        addr = nxt
    out += b"\x00\x00"
    return bytes(out)


def detokenize(program: bytes, base: int = 0x0801) -> str:
    """LIST a tokenized program (simplified spacing)."""
    out, pos = [], 0
    while pos + 1 < len(program):
        nxt = program[pos] | program[pos + 1] << 8
        if nxt == 0:
            break
        num = program[pos + 2] | program[pos + 3] << 8
        pos += 4
        parts = []
        while program[pos] != 0:
            b = program[pos]
            parts.append(f" {KEYWORDS[b - 0x80]} " if b >= 0x80 else chr(b))
            pos += 1
        pos += 1
        out.append(f"{num} " + re.sub(r"\s+", " ", "".join(parts)).strip())
        if pos != nxt - base:
            raise ValueError(f"line {num}: link pointer mismatch")
    return "\n".join(out) + "\n"


# --- linter ------------------------------------------------------------------

@dataclass
class Issue:
    src_line: int
    number: int | None
    message: str
    severity: str = "error"

    def __str__(self) -> str:
        where = f"line {self.number}" if self.number is not None else "file"
        return f"{self.severity}: {where} (source line {self.src_line}): {self.message}"


def _names(items: list[Item]):
    """Yield (name, kind) for each variable reference in a tokenized line.

    kind is the variable's type: '' float, '%' integer, '$' string, with
    '(' appended for arrays. Function names after FN are skipped.
    """
    i, n = 0, len(items)
    prev_fn = False
    while i < n:
        it = items[i]
        if it.in_literal or it.is_token or not chr(it.value).isalpha():
            prev_fn = it.is_token and it.value == TOKEN["FN"]
            i += 1
            continue
        j = i
        name = ""
        while j < n and not items[j].is_token and not items[j].in_literal \
                and chr(items[j].value).isalnum():
            name += chr(items[j].value)
            j += 1
        kind = ""
        if j < n and not items[j].is_token and chr(items[j].value) in "$%":
            kind = chr(items[j].value)
            j += 1
        if j < n and not items[j].is_token and chr(items[j].value) == "(":
            kind += "("
        if not prev_fn:
            yield name, kind, it.start
        prev_fn = False
        i = j


def _targets(items: list[Item]):
    """Line numbers referenced by GOTO, GOSUB, THEN and ON ... GOTO lists."""
    i, n = 0, len(items)
    while i < n:
        it = items[i]
        if it.is_token and it.value in (T_GOTO, T_GOSUB, T_THEN):
            j = i + 1
            while True:
                digits = ""
                while j < n and not items[j].is_token and chr(items[j].value).isdigit():
                    digits += chr(items[j].value)
                    j += 1
                if digits:
                    yield int(digits)
                if it.value != T_THEN and j < n and not items[j].is_token \
                        and chr(items[j].value) == ",":
                    j += 1
                    continue
                break
            i = j
        else:
            i += 1


def data_values(lines: list[Line]) -> list[str]:
    """Every DATA item in program order, split the way READ splits them.

    An unquoted item ends at a comma or a colon, and a colon also ends the
    DATA statement: the rest of the line is ordinary code, not data.
    """
    out: list[str] = []
    for ln in lines:
        t = ln.text
        for it in ln.items:
            if not (it.is_token and it.value == T_DATA):
                continue
            k = it.end
            while True:
                while k < len(t) and t[k] == " ":
                    k += 1
                if k < len(t) and t[k] == '"':
                    e = t.find('"', k + 1)
                    e = len(t) if e < 0 else e
                    out.append(t[k + 1:e])
                    k = e + 1
                    while k < len(t) and t[k] == " ":
                        k += 1
                else:
                    e = k
                    while e < len(t) and t[e] not in ",:":
                        e += 1
                    out.append(t[k:e].rstrip())
                    k = e
                if k < len(t) and t[k] == ",":
                    k += 1
                    continue
                break
    return out


_ASSIGN = re.compile(r"\s*[A-Z][A-Z0-9]*[$%]?\s*(\([^)]*\))?\s*=")


def lint_source(source: str) -> list[Issue]:
    issues: list[Issue] = []
    try:
        lines = parse_source(source)
    except ValueError as e:
        return [Issue(0, None, str(e))]

    numbers = set()
    last = -1
    for ln in lines:
        def add(msg, sev="error", ln=ln):
            issues.append(Issue(ln.src_line, ln.number, msg, sev))

        if ln.number > MAX_LINE_NUMBER:
            add(f"line number above {MAX_LINE_NUMBER}")
        if ln.number <= last:
            add(f"line number not in ascending order (after {last})")
        if ln.number in numbers:
            add("duplicate line number")
        numbers.add(ln.number)
        last = max(last, ln.number)

        full = f"{ln.number} {ln.text}"
        if len(full) > MAX_INPUT_LINE:
            add(f"{len(full)} characters; Applesoft's input line holds {MAX_INPUT_LINE}")
        bad = sorted({c for c in ln.text if ord(c) > 126 or (ord(c) < 32)})
        if bad:
            add(f"characters the Apple II can't type or show: {''.join(bad)!r}")

        literal = {k for it in ln.items if it.in_literal for k in range(it.start, it.end)}
        if not any(it.is_token and it.value == T_REM for it in ln.items):
            for m in re.finditer(r'"([^"]*)"', ln.text):
                if len(m.group(1)) > 40:
                    add(f'string of {len(m.group(1))} characters wraps on the 40-column screen',
                        "warning")
        if any(c.islower() for k, c in enumerate(ln.text) if k not in literal):
            add("lowercase outside strings/REM: Applesoft keywords must be uppercase")

        # Words in the source as the author wrote them, split on anything
        # that is not part of a name.
        for m in re.finditer(r"[A-Z][A-Z0-9]*[$%]?", ln.text):
            if m.start() in literal:
                continue
            word = m.group(0)
            if word in FOREIGN or word.rstrip("$%") in FOREIGN:
                add(f"{word} is not Applesoft (it's from another BASIC dialect)")
                continue
            for it in ln.items:
                if it.is_token and m.start() < it.start < m.end():
                    add(f"name {word} hides the keyword {KEYWORDS[it.value - 0x80]}; "
                        f"Applesoft reads it as "
                        f"{word[:it.start - m.start()]} {KEYWORDS[it.value - 0x80]} ...")
                    break

        for it in ln.items:
            if not it.is_token:
                continue
            span = ln.text[it.start:it.end]
            if " " in span:
                add(f"'{span}' is read as the keyword {KEYWORDS[it.value - 0x80]} "
                    f"(Applesoft ignores spaces)")
            elif it.value == T_AT and "DRAW" not in ln.text:
                add("AT keyword outside DRAW/XDRAW: probably a name like A next to T")

        toks = ln.items
        in_data = False
        quoted = False
        for it in toks:
            if it.is_token and it.value == T_DATA:
                in_data, quoted = True, False
            elif in_data and it.value == ord('"'):
                quoted = not quoted
            elif in_data and not quoted and it.value == ord(":"):
                in_data = False
                nxt = next((x for x in toks if x.start > it.start and x.value != 32), None)
                if nxt is not None and not nxt.is_token and not _ASSIGN.match(ln.text[it.start + 1:]):
                    add("':' ends the DATA statement, so the rest of the line isn't data; "
                        "put the item in quotes")
        for k, it in enumerate(toks):
            if it.is_token and it.value == T_FOR:
                rest = "".join(chr(t.value) for t in toks[k + 1:k + 4] if not t.is_token)
                if re.match(r"[A-Z][A-Z0-9]*%", rest):
                    add("FOR needs a real (floating point) variable, not an integer%")

    # Variable names: Applesoft only looks at the first two characters.
    seen: dict[tuple[str, str], tuple[str, Line]] = {}
    for ln in lines:
        for name, kind, _ in _names(ln.items):
            key = (name[:2], kind)
            if key in seen and seen[key][0] != name:
                other, oln = seen[key]
                issues.append(Issue(
                    ln.src_line, ln.number,
                    f"{name}{kind.rstrip('(')} and {other}{kind.rstrip('(')} (line {oln.number}) "
                    f"are the same variable: only the first two letters count"))
            else:
                seen.setdefault(key, (name, ln))

    for ln in lines:
        for target in _targets(ln.items):
            if target not in numbers:
                issues.append(Issue(ln.src_line, ln.number, f"jump to missing line {target}"))
    return issues


def main(argv: list[str]) -> int:
    if len(argv) < 3 or argv[1] not in {"lint", "tokenize", "list"}:
        print(__doc__)
        return 2
    cmd, path = argv[1], argv[2]
    if cmd == "list":
        sys.stdout.write(detokenize(open(path, "rb").read()))
        return 0
    source = open(path, encoding="utf-8", errors="replace").read()
    if cmd == "lint":
        issues = lint_source(source)
        for issue in issues:
            print(f"{path}: {issue}")
        errors = sum(i.severity == "error" for i in issues)
        print(f"{path}: {errors} error(s), {len(issues) - errors} warning(s)")
        return 1 if errors else 0
    issues = [i for i in lint_source(source) if i.severity == "error"]
    if issues:
        for issue in issues:
            print(f"{path}: {issue}")
        return 1
    open(argv[3], "wb").write(tokenize_program(source))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
