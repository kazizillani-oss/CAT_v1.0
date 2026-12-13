#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
CAT×8085 IDE v5.0 — Merged Animated GNUSim8085 Terminal Replica
==============================================================
Combines the complete 246-opcode 8085 engine, 30 FPS Fetch-Decode-Execute
Datapath animation, custom CodeEditor with breakpoints & typewriter reveal,
headless CLI/MCP/AI-agent loop (`demo.py`) WITH the Tall 3D Bevel CAT×8085
workbench, GNUSim8085 exact flag semantics, 3D color-coded KeyPad, Font Picker,
Error Pop-up Modals, Read-Only Execution Lock, and Desktop GNUSim8085 bridge.

Usage:
  python sim8085_tui.py                 Launch the animated 3D-Bevel TUI
  python sim8085_tui.py prog.asm        Open a file in the TUI
  python sim8085_tui.py selftest        Verify all 10 examples, 20 tasks & core tests
  python sim8085_tui.py mcp             Run built-in MCP stdio server (CAT CLI / Claude Code / Antigravity)
  python sim8085_tui.py --help          All CLI & AI agent commands

Requires Python 3.10+; TUI requires `pip install textual rich`.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path

__version__ = "5.4.0"

# =============================================================================
# 1. INTEL 8085 INSTRUCTION SET (ALL 246 DOCUMENTED OPCODES)
# =============================================================================
REGS8 = "BCDEHLMA"                       # register code = index (6 = M)
PAIRS = {"B": 0, "D": 1, "H": 2, "SP": 3}
PUSHPAIRS = {"B": 0, "D": 1, "H": 2, "PSW": 3}
COND = ["NZ", "Z", "NC", "C", "PO", "PE", "P", "M"]

NOARG = {
    "NOP": 0x00, "HLT": 0x76, "XCHG": 0xEB, "XTHL": 0xE3, "SPHL": 0xF9, "PCHL": 0xE9,
    "DAA": 0x27, "CMA": 0x2F, "STC": 0x37, "CMC": 0x3F, "RLC": 0x07, "RRC": 0x0F,
    "RAL": 0x17, "RAR": 0x1F, "DI": 0xF3, "EI": 0xFB, "RIM": 0x20, "SIM": 0x30, "RET": 0xC9,
}
ALU_R = {
    "ADD": 0x80, "ADC": 0x88, "SUB": 0x90, "SBB": 0x98,
    "ANA": 0xA0, "XRA": 0xA8, "ORA": 0xB0, "CMP": 0xB8,
}
IMM8 = {
    "ADI": 0xC6, "ACI": 0xCE, "SUI": 0xD6, "SBI": 0xDE,
    "ANI": 0xE6, "XRI": 0xEE, "ORI": 0xF6, "CPI": 0xFE, "IN": 0xDB, "OUT": 0xD3,
}
ADDR16 = {"LDA": 0x3A, "STA": 0x32, "LHLD": 0x2A, "SHLD": 0x22, "JMP": 0xC3, "CALL": 0xCD}
RETC: dict[str, int] = {}
for _i, _c in enumerate(COND):
    ADDR16["J" + _c] = 0xC2 | (_i << 3)
    ADDR16["C" + _c] = 0xC4 | (_i << 3)
    RETC["R" + _c] = 0xC0 | (_i << 3)
OTHERS = {"MOV", "MVI", "LXI", "INR", "DCR", "INX", "DCX", "DAD", "PUSH", "POP", "LDAX", "STAX", "RST"}
MNEMONICS = set(NOARG) | set(ALU_R) | set(IMM8) | set(ADDR16) | set(RETC) | OTHERS
DIRECTIVES = {"DB", "DW", "DS", "EQU", "SET", "ORG", "END"}
REGNAMES = set("ABCDEHLM") | {"SP", "PSW"}

DATA_OPS = {"MOV", "MVI", "LXI", "LDA", "STA", "LHLD", "SHLD", "LDAX", "STAX", "XCHG"}
ALU_OPS = set(ALU_R) | (set(IMM8) - {"IN", "OUT"}) | {"INR", "DCR", "INX", "DCX", "DAD", "DAA", "CMA", "CMC", "STC", "RLC", "RRC", "RAL", "RAR"}
JUMP_OPS = (set(ADDR16) - {"LDA", "STA", "LHLD", "SHLD"}) | set(RETC) | {"RET", "RST", "PCHL"}


def op_category(mn: str) -> str:
    if mn in DATA_OPS:
        return "DATA"
    if mn in ALU_OPS:
        return "ALU"
    if mn in JUMP_OPS:
        return "JUMP"
    return "SYS"


SUMMARY = {
    "MOV": "MOV d,s  copy register/memory(M) s to d", "MVI": "MVI r,d8  load 8-bit immediate",
    "LXI": "LXI rp,d16  load 16-bit immediate into B/D/H/SP", "LDA": "LDA a16  A <- [a16]",
    "STA": "STA a16  [a16] <- A", "LHLD": "LHLD a16  HL <- [a16]", "SHLD": "SHLD a16  [a16] <- HL",
    "LDAX": "LDAX B|D  A <- [BC|DE]", "STAX": "STAX B|D  [BC|DE] <- A", "XCHG": "swap HL and DE",
    "ADD": "ADD r  A <- A+r", "ADC": "ADC r  A <- A+r+CY", "ADI": "ADI d8  A <- A+d8", "ACI": "ACI d8  A <- A+d8+CY",
    "SUB": "SUB r  A <- A-r (CY=borrow)", "SBB": "SBB r  A <- A-r-CY", "SUI": "SUI d8  A <- A-d8", "SBI": "SBI d8  A <- A-d8-CY",
    "INR": "INR r  r <- r+1 (CY unchanged)", "DCR": "DCR r  r <- r-1 (CY unchanged)", "INX": "INX rp  rp <- rp+1 (no flags)",
    "DCX": "DCX rp  rp <- rp-1 (no flags)", "DAD": "DAD rp  HL <- HL+rp (CY only)", "DAA": "decimal adjust A",
    "ANA": "ANA r  A <- A AND r (CY=0, AC=1)", "ANI": "ANI d8  A <- A AND d8", "ORA": "ORA r  A <- A OR r (CY=AC=0)",
    "ORI": "ORI d8  A <- A OR d8", "XRA": "XRA r  A <- A XOR r (CY=AC=0)", "XRI": "XRI d8  A <- A XOR d8",
    "CMP": "CMP r  compare A-r (A kept; Z=equal, CY=A<r)", "CPI": "CPI d8  compare A-d8", "CMA": "A <- NOT A",
    "CMC": "complement carry", "STC": "set carry", "RLC": "rotate A left", "RRC": "rotate A right",
    "RAL": "rotate A left through carry", "RAR": "rotate A right through carry",
    "JMP": "JMP label  always jump", "JZ": "jump if Z=1", "JNZ": "jump if Z=0", "JC": "jump if CY=1", "JNC": "jump if CY=0",
    "JP": "jump if S=0 (positive)", "JM": "jump if S=1 (minus)", "JPE": "jump if P=1 (even)", "JPO": "jump if P=0 (odd)",
    "CALL": "CALL label  push PC, jump", "RET": "pop PC", "RST": "RST n  call vector n*8", "PCHL": "PC <- HL",
    "PUSH": "PUSH B|D|H|PSW", "POP": "POP B|D|H|PSW", "XTHL": "swap HL with top of stack", "SPHL": "SP <- HL",
    "IN": "IN p  A <- port p", "OUT": "OUT p  port p <- A", "HLT": "stop", "NOP": "no operation",
    "EI": "enable interrupts", "DI": "disable interrupts", "RIM": "read interrupt mask", "SIM": "set interrupt mask",
}


def hexlit(v: int, w: int = 2) -> str:
    """Assembler hex literal with leading 0 when starting with A-F (GNUSim8085 rule)."""
    s = f"{v:0{w}X}"
    return ("0" + s if s[0] in "ABCDEF" else s) + "H"


def _build_optable():
    t: list = [None] * 256
    for m, o in NOARG.items():
        t[o] = (m, 1)
    for m, b in ALU_R.items():
        for r in range(8):
            t[b | r] = (f"{m} {REGS8[r]}", 1)
    for r in range(8):
        t[0x04 | r << 3] = (f"INR {REGS8[r]}", 1)
        t[0x05 | r << 3] = (f"DCR {REGS8[r]}", 1)
        t[0x06 | r << 3] = (f"MVI {REGS8[r]},d8", 2)
        for s in range(8):
            o = 0x40 | r << 3 | s
            if o != 0x76:
                t[o] = (f"MOV {REGS8[r]},{REGS8[s]}", 1)
    for m, o in IMM8.items():
        t[o] = (f"{m} d8", 2)
    for m, o in ADDR16.items():
        t[o] = (f"{m} a16", 3)
    for m, o in RETC.items():
        t[o] = (m, 1)
    for p, i in PAIRS.items():
        t[0x01 | i << 4] = (f"LXI {p},d16", 3)
        t[0x03 | i << 4] = (f"INX {p}", 1)
        t[0x0B | i << 4] = (f"DCX {p}", 1)
        t[0x09 | i << 4] = (f"DAD {p}", 1)
    for p, i in PUSHPAIRS.items():
        t[0xC5 | i << 4] = (f"PUSH {p}", 1)
        t[0xC1 | i << 4] = (f"POP {p}", 1)
    t[0x0A], t[0x1A], t[0x02], t[0x12] = ("LDAX B", 1), ("LDAX D", 1), ("STAX B", 1), ("STAX D", 1)
    for n in range(8):
        t[0xC7 | n << 3] = (f"RST {n}", 1)
    return t


OPTABLE = _build_optable()
PARITY = [1 if bin(i).count("1") % 2 == 0 else 0 for i in range(256)]


def disasm(mem, pc: int) -> tuple[str, int]:
    ent = OPTABLE[mem[pc & 0xFFFF]]
    if ent is None:
        return f"DB {hexlit(mem[pc & 0xFFFF])}  ; illegal", 1
    fmt, size = ent
    if size == 2:
        fmt = fmt.replace("d8", hexlit(mem[(pc + 1) & 0xFFFF]))
    elif size == 3:
        v = mem[(pc + 1) & 0xFFFF] | mem[(pc + 2) & 0xFFFF] << 8
        fmt = fmt.replace("d16", hexlit(v, 4)).replace("a16", hexlit(v, 4))
    return fmt, size


def route_of(text: str) -> tuple[str, str, str]:
    """(kind, source, destination) of a disassembled instruction for the Datapath animation."""
    parts = text.split(None, 1)
    m = parts[0]
    ops = [o.strip() for o in parts[1].split(",")] if len(parts) > 1 else []
    if m == "MOV":
        d, s = ops
        return ("store" if d == "M" else "load" if s == "M" else "move"), s, d
    if m in ("MVI", "LXI"):
        return "move", "IMM", ops[0]
    if m in ALU_R:
        return "alu", ops[0], "A"
    if m in IMM8 and m not in ("IN", "OUT"):
        return "alu", "IMM", "A"
    if m in ("INR", "DCR", "INX", "DCX"):
        return "alu", ops[0], ops[0]
    if m == "DAD":
        return "alu", ops[0], "HL"
    if m in ("DAA", "CMA", "RLC", "RRC", "RAL", "RAR"):
        return "alu", "A", "A"
    if m in ("STC", "CMC"):
        return "alu", "", "CY"
    if m in ("LDA", "LDAX"):
        return "load", "MEM", "A"
    if m == "LHLD":
        return "load", "MEM", "HL"
    if m in ("STA", "STAX"):
        return "store", "A", "MEM"
    if m == "SHLD":
        return "store", "HL", "MEM"
    if m == "PUSH":
        return "stack", ops[0], "SP"
    if m == "POP":
        return "stack", "SP", ops[0]
    if m == "XTHL":
        return "stack", "HL", "SP"
    if m == "IN":
        return "io", "PORT", "A"
    if m == "OUT":
        return "io", "A", "PORT"
    if m == "XCHG":
        return "move", "DE", "HL"
    if m == "SPHL":
        return "move", "HL", "SP"
    if m[0] in "JCR" and (m in ADDR16 or m in RETC or m in ("RST", "RET")) or m == "PCHL":
        return "branch", "IMM", "PC"
    return "ctl", "", ""


# =============================================================================
# 2. NUMBERS, EXPRESSIONS & TWO-PASS 8085 ASSEMBLER
# =============================================================================
class AsmError(Exception):
    pass


def parse_number(tok: str):
    t = tok.strip().upper()
    if re.fullmatch(r"0X[0-9A-F]+", t):
        return int(t[2:], 16)
    if re.fullmatch(r"[0-9][0-9A-F]*H", t):
        return int(t[:-1], 16)
    if re.fullmatch(r"[01]+B", t):
        return int(t[:-1], 2)
    if re.fullmatch(r"[0-7]+[OQ]", t):
        return int(t[:-1], 8)
    if re.fullmatch(r"[0-9]+D?", t):
        return int(t.rstrip("D"), 10)
    return None


def parse_hex_flexible(raw: str) -> int:
    s = raw.strip().upper()
    if not s:
        raise ValueError("Empty input")
    if s.endswith("D") and re.fullmatch(r"[0-9]+D", s):
        return int(s[:-1], 10)
    if s.endswith("B") and re.fullmatch(r"[01]+B", s):
        return int(s[:-1], 2)
    if (s.endswith("O") or s.endswith("Q")) and re.fullmatch(r"[0-7]+[OQ]", s):
        return int(s[:-1], 8)
    if s.startswith("0X"):
        s = s[2:]
    if s.endswith("H"):
        s = s[:-1]
    if not re.fullmatch(r"[0-9A-F]+", s):
        raise ValueError(f"Invalid value '{raw}' (use Hex like 000DH/0A, or Dec with D like 13D/10D)")
    return int(s, 16)


_TOK = re.compile(r"""\s*(?:('(?:\\.|[^'\\])*'|"(?:\\.|[^"\\])*")|([A-Za-z0-9_?@.$]+)|(\S))""")


def eval_expr(s: str, syms: dict, here: int) -> int:
    toks = []
    for m in _TOK.finditer(s):
        if m.group(1) is not None:
            toks.append(("s", m.group(1)))
        elif m.group(2):
            toks.append(("w", m.group(2)))
        elif m.group(3):
            toks.append(("o", m.group(3)))
    if not toks:
        raise AsmError("missing value")
    pos = [0]

    def peek():
        return toks[pos[0]] if pos[0] < len(toks) else (None, None)

    def nxt():
        pos[0] += 1
        return toks[pos[0] - 1]

    def atom():
        k, v = peek()
        if k is None:
            raise AsmError("unexpected end of expression")
        nxt()
        if k == "o":
            if v == "-":
                return -atom()
            if v == "+":
                return atom()
            if v == "(":
                r = expr()
                if peek() != ("o", ")"):
                    raise AsmError("missing )")
                nxt()
                return r
            raise AsmError(f"unexpected '{v}'")
        if k == "s":
            body = v[1:-1].encode().decode("unicode_escape")
            if len(body) != 1:
                raise AsmError(f"character constant {v} must be one character")
            return ord(body)
        if v == "$":
            return here
        n = parse_number(v)
        if n is not None:
            return n
        if v.upper() in syms:
            return syms[v.upper()]
        hint = ""
        if re.fullmatch(r"[0-9A-Fa-f]+[Hh]", v):
            hint = f" — hex numbers that start with a letter need a leading 0 (write 0{v.upper()})"
        raise AsmError(f"undefined symbol '{v}'{hint}")

    def term():
        r = atom()
        while peek()[0] == "o" and peek()[1] in "*/":
            op = nxt()[1]
            b = atom()
            r = r * b if op == "*" else (r // b if b else 0)
        return r

    def expr():
        r = term()
        while peek()[0] == "o" and peek()[1] in "+-":
            op = nxt()[1]
            b = term()
            r = r + b if op == "+" else r - b
        return r

    val = expr()
    if pos[0] != len(toks):
        raise AsmError(f"unexpected '{toks[pos[0]][1]}'")
    return val


def strip_comment(raw: str) -> str:
    q = None
    for i, ch in enumerate(raw):
        if q:
            if ch == q:
                q = None
        elif ch in "'\"":
            q = ch
        elif ch == ";":
            return raw[:i]
    return raw


def split_operands(s: str) -> list[str]:
    out, cur, q = [], "", None
    for ch in s:
        if q:
            cur += ch
            if ch == q:
                q = None
        elif ch in "'\"":
            q = ch
            cur += ch
        elif ch == ",":
            out.append(cur.strip())
            cur = ""
        else:
            cur += ch
    if cur.strip() or out:
        out.append(cur.strip())
    return out


LABEL_RE = re.compile(r"^\s*([A-Za-z_?@.][A-Za-z0-9_?@.$]*)\s*:\s*(.*)$")


@dataclass
class Diag:
    line: int
    msg: str
    level: str = "error"

    def to_dict(self):
        return {"line": self.line, "level": self.level, "message": self.msg}


@dataclass
class Program:
    origin: int = 0
    bytes: dict = field(default_factory=dict)
    listing: list = field(default_factory=list)
    symbols: dict = field(default_factory=dict)
    kinds: dict = field(default_factory=dict)
    line_addr: dict = field(default_factory=dict)
    addr_line: dict = field(default_factory=dict)
    diags: list = field(default_factory=list)
    end: int = 0
    code_end: int = 0
    has_hlt: bool = False
    n_lines: int = 0

    @property
    def errors(self):
        return [d for d in self.diags if d.level == "error"]

    @property
    def ok(self):
        return not self.errors


def _msize(mn: str) -> int:
    if mn in IMM8 or mn == "MVI":
        return 2
    if mn in ADDR16 or mn == "LXI":
        return 3
    return 1


def assemble(source: str, origin: int = 0, strict: bool = False) -> Program:
    p = Program(origin=origin)
    lines = source.splitlines()
    p.n_lines = len(lines)
    items = []
    addr = origin
    syms: dict = {}

    def err(ln, msg, level="error"):
        p.diags.append(Diag(ln, msg, level))

    # Pass 1: labels & sizes
    for ln, raw in enumerate(lines, 1):
        text = strip_comment(raw).strip()
        if not text:
            continue
        label = None
        m = LABEL_RE.match(text)
        if m:
            label, text = m.group(1), m.group(2).strip()
        else:
            t = text.split(None, 2)
            if len(t) >= 2 and t[1].upper() in ("EQU", "SET", "DB", "DW", "DS") and t[0].upper() not in MNEMONICS | DIRECTIVES:
                label = t[0]
                text = text[len(t[0]):].strip()
        is_equ = bool(text) and text.split(None, 1)[0].upper() in ("EQU", "SET")
        if label is not None:
            up = label.upper()
            if up in MNEMONICS or up in DIRECTIVES or up in REGNAMES:
                err(ln, f"'{label}' is a reserved word and cannot be used as a label")
            elif up in syms:
                err(ln, f"label '{label}' is defined more than once")
            elif not is_equ:
                syms[up] = addr
                p.kinds[up] = "label"
        if not text:
            msg = f"label '{label}' is alone on its line — GNUSim8085 rejects this; put the instruction on the same line (e.g. {label}: HLT)"
            err(ln, msg, "error" if strict else "warning")
            continue
        parts = text.split(None, 1)
        mn = parts[0].upper()
        opstr = parts[1] if len(parts) > 1 else ""
        ops = split_operands(opstr)
        if mn in ("EQU", "SET"):
            if label is None:
                err(ln, f"{mn} needs a name")
                continue
            try:
                syms[label.upper()] = eval_expr(opstr, syms, addr)
                p.kinds[label.upper()] = "equ"
            except AsmError as e:
                err(ln, str(e))
            continue
        if mn == "END":
            break
        if mn == "ORG":
            try:
                addr = eval_expr(opstr, syms, addr) & 0xFFFF
            except AsmError as e:
                err(ln, f"ORG: {e}")
            continue
        if mn == "DB":
            size = 0
            for o in ops:
                size += len(o[1:-1].encode().decode("unicode_escape")) if len(o) > 2 and o[0] == o[-1] == '"' else 1
            if label and label.upper() in p.kinds:
                p.kinds[label.upper()] = "data"
        elif mn == "DW":
            size = 2 * len(ops)
            if label and label.upper() in p.kinds:
                p.kinds[label.upper()] = "data"
        elif mn == "DS":
            try:
                size = eval_expr(opstr, syms, addr)
            except AsmError as e:
                err(ln, f"DS: {e}")
                size = 0
        elif mn in MNEMONICS:
            size = _msize(mn)
        else:
            err(ln, f"unknown instruction '{parts[0]}'")
            continue
        items.append((ln, addr, mn, ops, text, size, opstr))
        addr += size
        if addr > 0x10000:
            err(ln, "program does not fit in 64K memory")
            break
    p.symbols = syms

    # Pass 2: encode
    def v8(e, here):
        v = eval_expr(e, syms, here)
        if not -128 <= v <= 255:
            raise AsmError(f"value {v} does not fit in 8 bits (00H–0FFH)")
        return v & 0xFF

    def v16(e, here):
        v = eval_expr(e, syms, here)
        if not -32768 <= v <= 65535:
            raise AsmError(f"value {v} does not fit in 16 bits")
        return v & 0xFFFF

    def reg(o):
        o = o.strip().upper()
        if len(o) == 1 and o in REGS8:
            return REGS8.index(o)
        raise AsmError(f"'{o}' is not a register (use A B C D E H L or M)")

    def pair(o, table):
        o = o.strip().upper()
        if o in table:
            return table[o]
        raise AsmError(f"'{o}' is not a valid register pair here (use {', '.join(table)})")

    def need(n, mn, ops):
        if len(ops) != n:
            raise AsmError(f"{mn} expects {n} operand{'s' if n != 1 else ''}, found {len(ops)}")

    def encode(mn, ops, here, size):
        if mn == "DB":
            out = []
            for o in ops:
                if len(o) > 2 and o[0] == o[-1] == '"':
                    out += list(o[1:-1].encode().decode("unicode_escape").encode("latin-1"))
                else:
                    out.append(v8(o, here))
            return out
        if mn == "DW":
            out = []
            for o in ops:
                w = v16(o, here)
                out += [w & 0xFF, w >> 8]
            return out
        if mn == "DS":
            return [0] * size
        if mn in NOARG or mn in RETC:
            need(0, mn, ops)
            return [NOARG.get(mn, RETC.get(mn))]
        if mn == "MOV":
            need(2, mn, ops)
            d, s = reg(ops[0]), reg(ops[1])
            if d == 6 and s == 6:
                raise AsmError("MOV M,M is not allowed")
            return [0x40 | d << 3 | s]
        if mn == "MVI":
            need(2, mn, ops)
            return [0x06 | reg(ops[0]) << 3, v8(ops[1], here)]
        if mn == "LXI":
            need(2, mn, ops)
            w = v16(ops[1], here)
            return [0x01 | pair(ops[0], PAIRS) << 4, w & 0xFF, w >> 8]
        if mn in ("INR", "DCR"):
            need(1, mn, ops)
            return [(0x04 if mn == "INR" else 0x05) | reg(ops[0]) << 3]
        if mn in ("INX", "DCX", "DAD"):
            need(1, mn, ops)
            return [{"INX": 0x03, "DCX": 0x0B, "DAD": 0x09}[mn] | pair(ops[0], PAIRS) << 4]
        if mn in ("PUSH", "POP"):
            need(1, mn, ops)
            return [(0xC5 if mn == "PUSH" else 0xC1) | pair(ops[0], PUSHPAIRS) << 4]
        if mn in ("LDAX", "STAX"):
            need(1, mn, ops)
            r = ops[0].strip().upper()
            if r not in ("B", "D"):
                raise AsmError(f"{mn} works only with B or D")
            return [{"LDAX": 0x0A, "STAX": 0x02}[mn] | (0x10 if r == "D" else 0)]
        if mn in ALU_R:
            need(1, mn, ops)
            return [ALU_R[mn] | reg(ops[0])]
        if mn in IMM8:
            need(1, mn, ops)
            return [IMM8[mn], v8(ops[0], here)]
        if mn in ADDR16:
            need(1, mn, ops)
            w = v16(ops[0], here)
            return [ADDR16[mn], w & 0xFF, w >> 8]
        if mn == "RST":
            need(1, mn, ops)
            n = eval_expr(ops[0], syms, here)
            if not 0 <= n <= 7:
                raise AsmError("RST number must be 0–7")
            return [0xC7 | n << 3]
        raise AsmError(f"cannot encode {mn}")

    for ln, a, mn, ops, text, size, opstr in items:
        try:
            data = encode(mn, ops, a, size)
        except AsmError as e:
            err(ln, str(e))
            continue
        except (UnicodeError, ValueError) as e:
            err(ln, f"bad string/escape: {e}")
            continue
        for i, b in enumerate(data):
            p.bytes[(a + i) & 0xFFFF] = b
        p.listing.append((ln, a, data, text))
        is_code = mn not in ("DB", "DW", "DS")
        if is_code:
            p.line_addr[ln] = a
            p.code_end = max(p.code_end, a + len(data))
            if mn == "HLT":
                p.has_hlt = True
        for i in range(len(data)):
            p.addr_line[(a + i) & 0xFFFF] = ln
    p.end = max((a + len(d) for _, a, d, _ in p.listing), default=origin)
    if not p.bytes and not p.errors:
        err(1, "Empty program: enter at least one valid 8085 instruction.")
    elif p.ok and p.listing and not p.has_hlt:
        err(0, "no HLT found — execution will stop at end of code showing partial output", "warning")
    p.diags.sort(key=lambda d: (d.line, d.level))
    return p


# =============================================================================
# 3. CPU (EXACT GNUSIM8085 FLAG & REGISTER SEMANTICS)
# =============================================================================
class StepInfo:
    __slots__ = (
        "pc", "op", "size", "text", "regs", "flags", "mem", "io",
        "kind", "src", "dst", "taken", "halted", "error", "reads",
    )

    def __init__(self):
        self.regs, self.flags, self.mem, self.io, self.reads = {}, {}, [], [], []
        self.taken = True
        self.halted = False
        self.error = ""


class CPU:
    def __init__(self):
        self.mem = bytearray(0x10000)
        self.io = bytearray(256)
        self.reset_regs()
        self.reset_flags()
        self.halted = False
        self._wlog = None
        self._rlog = None

    def reset_regs(self):
        self.r = [0] * 8          # B C D E H L (M) A
        self.SP = 0xFFFF          # GNUSim8085 default SP = FF FF
        self.PC = 0
        self.intr = 0
        self.psw = 0x0000         # GNUSim8085 PSW register starts 00 00 (updated by POP PSW)

    def reset_flags(self):
        self.S = self.Z = self.AC = self.P = self.CY = 0

    A = property(lambda s: s.r[7], lambda s, v: s.r.__setitem__(7, v & 0xFF))
    B = property(lambda s: s.r[0], lambda s, v: s.r.__setitem__(0, v & 0xFF))
    C = property(lambda s: s.r[1], lambda s, v: s.r.__setitem__(1, v & 0xFF))
    D = property(lambda s: s.r[2], lambda s, v: s.r.__setitem__(2, v & 0xFF))
    E = property(lambda s: s.r[3], lambda s, v: s.r.__setitem__(3, v & 0xFF))
    H = property(lambda s: s.r[4], lambda s, v: s.r.__setitem__(4, v & 0xFF))
    L = property(lambda s: s.r[5], lambda s, v: s.r.__setitem__(5, v & 0xFF))
    HL = property(lambda s: s.r[4] << 8 | s.r[5], lambda s, v: (s.r.__setitem__(4, (v >> 8) & 0xFF), s.r.__setitem__(5, v & 0xFF)))
    F = property(lambda s: s.S << 7 | s.Z << 6 | s.AC << 4 | s.P << 2 | s.CY)

    def set_F(self, v):
        self.S, self.Z, self.AC, self.P, self.CY = (v >> 7) & 1, (v >> 6) & 1, (v >> 4) & 1, (v >> 2) & 1, v & 1

    def pair(self, i):
        return [self.r[0] << 8 | self.r[1], self.r[2] << 8 | self.r[3], self.HL, self.SP][i]

    def set_pair(self, i, v):
        v &= 0xFFFF
        if i == 3:
            self.SP = v
        else:
            self.r[i * 2], self.r[i * 2 + 1] = v >> 8, v & 0xFF

    def get_r(self, c):
        if c == 6:
            a = self.HL
            if self._rlog is not None:
                self._rlog.append(a)
            return self.mem[a]
        return self.r[c]

    def set_r(self, c, v):
        if c == 6:
            self._wr(self.HL, v)
        else:
            self.r[c] = v & 0xFF

    def _wr(self, a, v):
        a &= 0xFFFF
        v &= 0xFF
        if self._wlog is not None:
            self._wlog.append((a, self.mem[a], v))
        self.mem[a] = v

    def _rd(self, a):
        a &= 0xFFFF
        if self._rlog is not None:
            self._rlog.append(a)
        return self.mem[a]

    def _imm8(self):
        v = self.mem[self.PC]
        self.PC = (self.PC + 1) & 0xFFFF
        return v

    def _imm16(self):
        lo = self._imm8()
        return lo | self._imm8() << 8

    def push(self, v):
        self.SP = (self.SP - 1) & 0xFFFF
        self._wr(self.SP, v >> 8)
        self.SP = (self.SP - 1) & 0xFFFF
        self._wr(self.SP, v & 0xFF)

    def pop(self):
        lo = self._rd(self.SP)
        self.SP = (self.SP + 1) & 0xFFFF
        hi = self._rd(self.SP)
        self.SP = (self.SP + 1) & 0xFFFF
        return hi << 8 | lo

    def _szp(self, v):
        self.S, self.Z, self.P = v >> 7, int(v == 0), PARITY[v]

    def _alu(self, k, v):
        a = self.r[7]
        if k in (0, 1):                       # ADD / ADC
            c = self.CY if k == 1 else 0
            t = a + v + c
            self.CY, self.AC = int(t > 0xFF), int((a & 15) + (v & 15) + c > 15)
            self.r[7] = t & 0xFF
            self._szp(self.r[7])
        elif k in (2, 3, 7):                  # SUB / SBB / CMP (GNUSim8085 half-borrow AC rule)
            c = self.CY if k == 3 else 0
            t = a - v - c
            self.CY = int(t < 0)
            self.AC = int((a & 15) < (v & 15) + c)
            self._szp(t & 0xFF)
            if k != 7:
                self.r[7] = t & 0xFF
        elif k == 4:
            self.r[7] = a & v
            self.CY, self.AC = 0, 1
            self._szp(self.r[7])
        else:                                 # XRA / ORA
            self.r[7] = a ^ v if k == 5 else a | v
            self.CY = self.AC = 0
            self._szp(self.r[7])

    def _cond(self, i):
        return (not self.Z, self.Z, not self.CY, self.CY, not self.P, self.P, not self.S, self.S)[i]

    def step(self, info: bool = True):
        mem, r = self.mem, self.r
        pc = self.PC
        op = mem[pc]
        si = None
        if info:
            si = StepInfo()
            si.pc, si.op = pc, op
            si.text, si.size = disasm(mem, pc)
            si.kind, si.src, si.dst = route_of(si.text)
            before = (tuple(r), self.SP, (self.S, self.Z, self.AC, self.P, self.CY))
            self._wlog, self._rlog = [], []
        self.PC = (pc + 1) & 0xFFFF
        if OPTABLE[op] is None:
            self.PC = pc
            self.halted = True
            if si:
                si.halted, si.error = True, f"illegal opcode {hexlit(op)} at {hexlit(pc, 4)}"
                self._wlog = self._rlog = None
            return si
        hi, lo3 = op >> 6, op & 7
        taken = True
        if op == 0x76:
            self.halted = True
            if si:
                si.halted = True
        elif hi == 1:
            self.set_r(op >> 3 & 7, self.get_r(lo3))
        elif hi == 2:
            self._alu(op >> 3 & 7, self.get_r(lo3))
        elif lo3 == 6 and hi == 0:
            self.set_r(op >> 3 & 7, self._imm8())
        elif lo3 == 6 and hi == 3:
            self._alu(op >> 3 & 7, self._imm8())
        elif lo3 == 4 and hi == 0:
            c = op >> 3 & 7
            v = (self.get_r(c) + 1) & 0xFF
            self.AC = int((v & 15) == 0)
            self.set_r(c, v)
            self._szp(v)
        elif lo3 == 5 and hi == 0:
            c = op >> 3 & 7
            old_v = self.get_r(c)
            v = (old_v - 1) & 0xFF
            self.AC = int((old_v & 15) == 0)
            self.set_r(c, v)
            self._szp(v)
        elif op & 0xCF == 0x01:
            self.set_pair(op >> 4 & 3, self._imm16())
        elif op & 0xCF == 0x03:
            self.set_pair(op >> 4 & 3, self.pair(op >> 4 & 3) + 1)
        elif op & 0xCF == 0x0B:
            self.set_pair(op >> 4 & 3, self.pair(op >> 4 & 3) - 1)
        elif op & 0xCF == 0x09:
            t = self.HL + self.pair(op >> 4 & 3)
            self.CY = int(t > 0xFFFF)
            self.HL = t & 0xFFFF
        elif op in (0x02, 0x12):
            self._wr(self.pair(op >> 4 & 1), r[7])
        elif op in (0x0A, 0x1A):
            r[7] = self._rd(self.pair(op >> 4 & 1))
        elif op == 0x22:
            a = self._imm16()
            self._wr(a, r[5])
            self._wr(a + 1, r[4])
        elif op == 0x2A:
            a = self._imm16()
            r[5], r[4] = self._rd(a), self._rd(a + 1)
        elif op == 0x32:
            self._wr(self._imm16(), r[7])
        elif op == 0x3A:
            r[7] = self._rd(self._imm16())
        elif op == 0x07:
            self.CY = r[7] >> 7
            r[7] = (r[7] << 1 | self.CY) & 0xFF
        elif op == 0x0F:
            self.CY = r[7] & 1
            r[7] = (r[7] >> 1 | self.CY << 7) & 0xFF
        elif op == 0x17:
            c = self.CY
            self.CY = r[7] >> 7
            r[7] = (r[7] << 1 | c) & 0xFF
        elif op == 0x1F:
            c = self.CY
            self.CY = r[7] & 1
            r[7] = (r[7] >> 1 | c << 7) & 0xFF
        elif op == 0x27:                      # DAA
            a, lo, add, cy = r[7], r[7] & 15, 0, self.CY
            if self.AC or lo > 9:
                add = 6
            if cy or a > 0x99:
                add |= 0x60
                cy = 1
            self.AC = int(lo + (add & 15) > 15)
            r[7] = (a + add) & 0xFF
            self.CY = cy
            self._szp(r[7])
        elif op == 0x2F:
            r[7] ^= 0xFF
        elif op == 0x37:
            self.CY = 1
        elif op == 0x3F:
            self.CY ^= 1
        elif op & 0xCF == 0xC5:
            i = op >> 4 & 3
            self.push(r[7] << 8 | self.F if i == 3 else self.pair(i))
        elif op & 0xCF == 0xC1:
            v = self.pop()
            i = op >> 4 & 3
            if i == 3:
                r[7] = v >> 8
                self.set_F(v & 0xFF)
                self.psw = v & 0xFFFF
            else:
                self.set_pair(i, v)
        elif op == 0xC3:
            self.PC = self._imm16()
        elif op & 0xC7 == 0xC2:
            a = self._imm16()
            taken = bool(self._cond(op >> 3 & 7))
            if taken:
                self.PC = a
        elif op == 0xCD:
            a = self._imm16()
            self.push(self.PC)
            self.PC = a
        elif op & 0xC7 == 0xC4:
            a = self._imm16()
            taken = bool(self._cond(op >> 3 & 7))
            if taken:
                self.push(self.PC)
                self.PC = a
        elif op == 0xC9:
            self.PC = self.pop()
        elif op & 0xC7 == 0xC0:
            taken = bool(self._cond(op >> 3 & 7))
            if taken:
                self.PC = self.pop()
        elif op & 0xC7 == 0xC7:
            self.push(self.PC)
            self.PC = (op & 0x38)
        elif op == 0xE9:
            self.PC = self.HL
        elif op == 0xF9:
            self.SP = self.HL
        elif op == 0xEB:
            d, h = r[2] << 8 | r[3], self.HL
            self.HL = d
            r[2], r[3] = h >> 8, h & 0xFF
        elif op == 0xE3:
            lo, hi_ = self._rd(self.SP), self._rd(self.SP + 1)
            self._wr(self.SP, r[5])
            self._wr(self.SP + 1, r[4])
            r[5], r[4] = lo, hi_
        elif op == 0xD3:
            port = self._imm8()
            self.io[port] = r[7]
            if si:
                si.io.append((port, r[7]))
        elif op == 0xDB:
            port = self._imm8()
            r[7] = self.io[port]
        elif op == 0x20:
            r[7] = self.intr
        elif op == 0x30:
            self.intr = r[7] & 0x0F
        if info:
            names = ["B", "C", "D", "E", "H", "L", None, "A"]
            for i, n in enumerate(names):
                if n and before[0][i] != r[i]:
                    si.regs[n] = (before[0][i], r[i])
            if before[1] != self.SP:
                si.regs["SP"] = (before[1], self.SP)
            for n, o, v in zip(("S", "Z", "AC", "P", "CY"), before[2], (self.S, self.Z, self.AC, self.P, self.CY)):
                if o != v:
                    si.flags[n] = (o, v)
            si.mem, si.reads = self._wlog, self._rlog
            if si.kind == "branch":
                si.taken = taken
                if taken:
                    si.regs["PC"] = (pc, self.PC)
            self._wlog = self._rlog = None
        return si


# =============================================================================
# 4. MACHINE (CPU + PROGRAM + BREAKPOINTS + STEP OVER/OUT)
# =============================================================================
MAX_STEPS = 2_000_000


class Machine:
    def __init__(self):
        self.cpu = CPU()
        self.prog: Program | None = None
        self.breakpoints: set[int] = set()
        self.steps = 0
        self.status = "idle"
        self.message = ""
        self.hit_end_without_hlt = False

    def load(self, prog: Program):
        self.prog = prog
        for a, b in prog.bytes.items():
            self.cpu.mem[a] = b
        self.cpu.PC = prog.origin
        self.cpu.halted = False
        self.hit_end_without_hlt = False
        self.steps = 0
        self.status = "ready"

    def reset(self, what: str = "registers"):
        c = self.cpu
        if what in ("registers", "all"):
            c.reset_regs()
            c.reset_flags()
            c.halted = False
            self.hit_end_without_hlt = False
        if what == "flags":
            c.reset_flags()
        if what in ("memory", "all"):
            c.mem[:] = bytes(0x10000)
        if what in ("io", "all"):
            c.io[:] = bytes(256)
        if what == "stack":
            c.SP = 0xFFFF
        if what in ("registers", "all"):
            self.steps = 0
            self.status = "idle" if what == "all" or not self.prog else "ready"
            if self.prog and what == "registers":
                c.PC = self.prog.origin

    def bp_addrs(self) -> set[int]:
        if not self.prog:
            return set()
        return {self.prog.line_addr[ln] for ln in self.breakpoints if ln in self.prog.line_addr}

    def current_line(self):
        return self.prog.addr_line.get(self.cpu.PC) if self.prog else None

    def step(self, info=True):
        c = self.cpu
        if c.halted:
            return None
        if self.prog and self.prog.bytes and c.PC not in self.prog.bytes:
            c.halted = True
            self.hit_end_without_hlt = True
            self.status = "halted"
            self.message = f"reached end of code @ {hexlit(c.PC, 4)} without HLT (partial output kept)"
            si = StepInfo()
            si.pc, si.op, si.text, si.size, si.halted = c.PC, 0, "END (NO HLT)", 1, True
            si.kind, si.src, si.dst = "ctl", "", ""
            si.error = self.message
            return si
        si = c.step(info)
        self.steps += 1
        if c.halted:
            self.status = "error" if (si and si.error) else "halted"
            self.message = si.error if si and si.error else f"halted after {self.steps} step{'s' if self.steps != 1 else ''}"
        return si

    def run(self, max_steps: int = MAX_STEPS, honor_bp: bool = True, stop_when=None) -> str:
        c = self.cpu
        bps = self.bp_addrs() if honor_bp else set()
        n = 0
        first = True
        while n < max_steps:
            if c.halted:
                return "error" if self.status == "error" else "halt"
            if not first and c.PC in bps:
                self.status = "ready"
                self.message = f"breakpoint at line {self.prog.addr_line.get(c.PC)}"
                return "breakpoint"
            first = False
            self.step(info=False)
            n += 1
            if stop_when and stop_when():
                return "stopped"
        self.status, self.message = "ready", f"stopped after {max_steps:,} steps (possible infinite loop)"
        return "limit"

    def step_over(self):
        c = self.cpu
        text, size = disasm(c.mem, c.PC)
        mn = text.split()[0]
        if mn in ADDR16 and mn.startswith("C"):
            ret, sp0 = (c.PC + size) & 0xFFFF, c.SP
            self.step(info=False)
            if c.PC == ret or c.halted:
                return "halt" if c.halted else "step"
            return self.run(honor_bp=True, stop_when=lambda: c.PC == ret and c.SP == sp0)
        self.step(info=False)
        return "halt" if c.halted else "step"

    def step_out(self):
        c, sp0, n = self.cpu, self.cpu.SP, 0
        while n < MAX_STEPS and not c.halted:
            op = c.mem[c.PC]
            is_ret = op == 0xC9 or (op & 0xC7 == 0xC0 and c._cond(op >> 3 & 7))
            self.step(info=False)
            n += 1
            if is_ret and c.SP > sp0:
                return "step"
        return "halt" if c.halted else "limit"


def parse_kv_list(items) -> dict:
    out = {}
    if isinstance(items, dict):
        items = [f"{k}={v}" for k, v in items.items()]
    for it in items or []:
        k, _, v = str(it).partition("=")
        out[eval_expr(k, {}, 0) & 0xFFFF] = eval_expr(v, {}, 0) & 0xFF
    return out


def run_source(source: str, mem: dict | None = None, io: dict | None = None, origin: int = 0x4200,
               max_steps: int = MAX_STEPS, trace: bool = False, strict: bool = False, regs: dict | None = None) -> dict:
    prog = assemble(source, origin, strict)
    res = {"ok": prog.ok, "diagnostics": [d.to_dict() for d in prog.diags], "bytes": len(prog.bytes)}
    if not prog.ok:
        res["status"] = "assemble_error"
        return res
    m = Machine()
    for a, v in (mem or {}).items():
        m.cpu.mem[a] = v
    for a, v in (io or {}).items():
        m.cpu.io[a] = v
    for k, v in (regs or {}).items():
        if k in "BCDEHLA" and len(k) == 1:
            m.cpu.r[REGS8.index(k)] = v
    m.load(prog)
    lines = []
    writes = {}
    reason = "limit"
    n = 0
    while n < max_steps:
        if m.cpu.halted:
            reason = "error" if m.status == "error" else "halt"
            break
        si = m.step(info=True)
        n += 1
        if si is None:
            break
        for a, _, nv in si.mem:
            writes[a] = nv
        if trace and len(lines) < 5000:
            ch = " ".join(f"{k}:{o:02X}->{v:02X}" if k not in ("SP", "PC") else f"{k}:{o:04X}->{v:04X}" for k, (o, v) in si.regs.items())
            fl = " ".join(f"{k}={v}" for k, (o, v) in si.flags.items())
            lines.append(f"{si.pc:04X}  {si.text:<16} {ch} {fl}".rstrip())
    else:
        m.message = f"stopped after {max_steps:,} steps (possible infinite loop)"
    c = m.cpu
    res.update({
        "status": reason, "message": m.message, "steps": m.steps,
        "registers": {"A": c.A, "B": c.B, "C": c.C, "D": c.D, "E": c.E, "H": c.H, "L": c.L, "PSW": c.psw, "SP": c.SP, "PC": c.PC, "Int": c.intr},
        "writes": writes,
        "flags": {"S": c.S, "Z": c.Z, "AC": c.AC, "P": c.P, "CY": c.CY},
        "memory_written": {f"{a:04X}": f"{v:02X}" for a, v in sorted(writes.items())},
        "io": {f"{i:02X}": f"{c.io[i]:02X}" for i in range(256) if c.io[i]},
    })
    res["_cpu"] = c
    if trace:
        res["trace"] = lines
    return res


def public(res: dict) -> dict:
    return {k: v for k, v in res.items() if not k.startswith("_")}


# =============================================================================
# 5. BUILT-IN PRACTICAL 12 LIBRARY (10 EXAMPLES + 20 TASKS) + DESKTOP GNUSIM
# =============================================================================
def _t(src: str) -> str:
    return "\n".join(l.rstrip() for l in src.strip("\n").splitlines()) + "\n"


EXAMPLES = {
    1: dict(title="JMP — jump over an instruction", src=_t("""
MVI A, 05H      ; A = 05H
JMP NEXT        ; always jump to NEXT
MVI B, 10H      ; skipped
NEXT: HLT       ; stop"""), expect={"A": 0x05, "B": 0x00}),
    2: dict(title="JZ — subtract two equal numbers", src=_t("""
MVI A, 25H      ; A = 25H
MVI B, 25H      ; B = 25H
SUB B           ; A = 00H, Z = 1
JZ ZERO         ; Z = 1, so jump to ZERO
MVI C, 01H      ; skipped
JMP DONE        ; skipped
ZERO: MVI C, 00H ; C = 00H
DONE: HLT       ; stop"""), expect={"A": 0, "C": 0, "Z": 1}),
    3: dict(title="JNZ — subtract a smaller number from a larger one", src=_t("""
MVI A, 30H      ; A = 30H
MVI B, 10H      ; B = 10H
SUB B           ; A = 20H, Z = 0
JNZ NEXT        ; Z = 0, so jump to NEXT
MVI C, 11H      ; skipped
NEXT: MVI D, 55H ; D = 55H
HLT             ; stop"""), expect={"A": 0x20, "D": 0x55, "C": 0, "Z": 0}),
    4: dict(title="JC — add FFH and 01H", src=_t("""
MVI A, 0FFH     ; A = FFH
MVI B, 01H      ; B = 01H
ADD B           ; FFH + 01H = 100H, A = 00H, CY = 1
JC CARRY        ; CY = 1, so jump to CARRY
MVI C, 00H      ; skipped
JMP DONE        ; skipped
CARRY: MVI C, 01H ; C = 01H
DONE: HLT       ; stop"""), expect={"A": 0, "C": 1, "CY": 1}),
    5: dict(title="JNC — add 20H and 10H", src=_t("""
MVI A, 20H      ; A = 20H
MVI B, 10H      ; B = 10H
ADD B           ; A = 30H, CY = 0
JNC NOCARRY     ; CY = 0, so jump to NOCARRY
MVI C, 01H      ; skipped
JMP DONE        ; skipped
NOCARRY: MVI C, 00H ; C = 00H
DONE: HLT       ; stop"""), expect={"A": 0x30, "C": 0, "CY": 0}),
    6: dict(title="JP — result of subtraction is positive", src=_t("""
MVI A, 40H      ; A = 40H
MVI B, 10H      ; B = 10H
SUB B           ; A = 30H, S = 0
JP POS          ; S = 0, so jump to POS
MVI C, 00H      ; skipped
JMP DONE        ; skipped
POS: MVI C, 01H ; C = 01H
DONE: HLT       ; stop"""), expect={"A": 0x30, "C": 1, "S": 0}),
    7: dict(title="JM — result of subtraction is negative", src=_t("""
MVI A, 10H      ; A = 10H
MVI B, 20H      ; B = 20H
SUB B           ; A = F0H, S = 1, CY = 1
JM NEG          ; S = 1, so jump to NEG
MVI C, 00H      ; skipped
JMP DONE        ; skipped
NEG: MVI C, 01H ; C = 01H
DONE: HLT       ; stop"""), expect={"A": 0xF0, "C": 1, "S": 1, "CY": 1}),
    8: dict(title="JPE — even parity (A = 03H)", src=_t("""
MVI A, 03H      ; A = 0000 0011
ORA A           ; update flags, P = 1 (two 1s)
JPE EVEN        ; P = 1, so jump to EVEN
MVI C, 00H      ; skipped
JMP DONE        ; skipped
EVEN: MVI C, 01H ; C = 01H
DONE: HLT       ; stop"""), expect={"A": 3, "C": 1, "P": 1}),
    9: dict(title="JPO — odd parity (A = 0BH)", src=_t("""
MVI A, 0BH      ; A = 0000 1011
ORA A           ; update flags, P = 0 (three 1s)
JPO ODD         ; P = 0, so jump to ODD
MVI C, 00H      ; skipped
JMP DONE        ; skipped
ODD: MVI C, 01H ; C = 01H
DONE: HLT       ; stop"""), expect={"A": 0x0B, "C": 1, "P": 0}),
    10: dict(title="Loop using JNZ — decrement B from 05H to 00H", src=_t("""
MVI B, 05H      ; B = 05H
LOOP: DCR B     ; B = B - 1
JNZ LOOP        ; if B is not zero, jump back to LOOP
HLT             ; stop"""), expect={"B": 0, "Z": 1}),
}


def case(name, expect, patch=(), mem=None):
    return dict(name=name, expect=expect, patch=list(patch), mem=mem or {})


TASKS = {
    1: dict(title="JMP over MVI B,20H", question="Load 10H into A and jump to STOP, skipping MVI B, 20H.",
            src=_t("MVI A, 10H      ; A = 10H\nJMP STOP        ; jump to STOP\nMVI B, 20H      ; skipped\nSTOP: HLT       ; stop"),
            why="JMP skips MVI B,20H so B stays 00H.", cases=[case("run", {"A": 0x10, "B": 0x00})]),
    2: dict(title="JZ EQUAL (3AH - 3AH)", question="Subtract 3AH from 3AH and jump to EQUAL if zero, skipping MVI C, 22H.",
            src=_t("MVI A, 3AH      ; A = 3AH\nMVI B, 3AH      ; B = 3AH\nSUB B           ; A = 00H, Z = 1\nJZ EQUAL        ; Z = 1 -> jump\nMVI C, 22H      ; skipped\nEQUAL: HLT      ; stop"),
            why="3AH - 3AH = 00H sets Z=1, AC=0, P=1, so JZ jumps.",
            cases=[case("equal -> jump taken", {"A": 0, "C": 0, "Z": 1, "AC": 0, "P": 1}),
                   case("not equal (B=3BH)", {"C": 0x22, "Z": 0}, [("MVI B, 3AH", "MVI B, 3BH")])]),
    3: dict(title="JNZ NOTEQUAL (50H - 20H)", question="Subtract 20H from 50H and jump to NOTEQUAL if non-zero.",
            src=_t("MVI A, 50H\nMVI B, 20H\nSUB B\nJNZ NOTEQUAL\nMVI C, 33H\nNOTEQUAL: HLT"),
            why="50H - 20H = 30H (Z=0), so JNZ jumps.",
            cases=[case("jump taken", {"A": 0x30, "C": 0, "Z": 0}),
                   case("B=50H -> zero", {"C": 0x33, "Z": 1}, [("MVI B, 20H", "MVI B, 50H")])]),
    4: dict(title="JC CARRY (F0H + 20H)", question="Add 0F0H and 20H and jump to CARRY if CY=1.",
            src=_t("MVI A, 0F0H\nMVI B, 20H\nADD B\nJC CARRY\nMVI C, 44H\nCARRY: HLT"),
            why="F0H + 20H = 110H sets CY=1.",
            cases=[case("carry -> jump", {"A": 0x10, "C": 0, "CY": 1}),
                   case("A=10H -> no carry", {"A": 0x30, "C": 0x44, "CY": 0}, [("MVI A, 0F0H", "MVI A, 10H")])]),
    5: dict(title="JNC NOCARRY (15H + 25H)", question="Add 15H and 25H and jump to NOCARRY if CY=0.",
            src=_t("MVI A, 15H\nMVI B, 25H\nADD B\nJNC NOCARRY\nMVI C, 55H\nNOCARRY: HLT"),
            why="15H + 25H = 3AH (CY=0).",
            cases=[case("no carry", {"A": 0x3A, "C": 0, "CY": 0}),
                   case("A=0F0H -> carry", {"C": 0x55, "CY": 1}, [("MVI A, 15H", "MVI A, 0F0H")])]),
    6: dict(title="Compare 45H & 45H -> 2060H", question="Compare 45H and 45H; store 01H if equal else 00H at 2060H.",
            src=_t("MVI A, 45H\nMVI B, 45H\nMVI C, 00H\nSUB B\nJNZ SAVE\nMVI C, 01H\nSAVE: MOV A, C\nSTA 2060H\nHLT"),
            why="Equal numbers set Z=1 so C=01H is stored at 2060H.",
            cases=[case("equal", {"C": 1, "mem": {0x2060: 1}}),
                   case("B=46H", {"C": 0, "mem": {0x2060: 0}}, [("MVI B, 45H", "MVI B, 46H")])]),
    7: dict(title="Carry check 9AH + 75H -> 2061H", question="Add 9AH + 75H; store 01H at 2061H if carry else 00H.",
            src=_t("MVI A, 9AH\nMVI B, 75H\nADD B\nMVI C, 00H\nJNC SAVE\nMVI C, 01H\nSAVE: MOV A, C\nSTA 2061H\nHLT"),
            why="9AH + 75H = 10FH sets CY=1.",
            cases=[case("carry", {"C": 1, "mem": {0x2061: 1}, "CY": 1}),
                   case("B=25H", {"C": 0, "mem": {0x2061: 0}, "CY": 0}, [("MVI B, 75H", "MVI B, 25H")])]),
    8: dict(title="Zero test [2000H] -> [2002H]", question="Check if [2000H] is zero; store FFH at 2002H if zero else 00H.",
            src=_t("LDA 2000H\nORA A\nJZ ZERO\nMVI A, 00H\nJMP SAVE\nZERO: MVI A, 0FFH\nSAVE: STA 2002H\nHLT"),
            why="ORA A sets Z without changing A.",
            cases=[case("2000H=00H", {"mem": {0x2002: 0xFF}}, mem={0x2000: 0x00}),
                   case("2000H=45H", {"mem": {0x2002: 0x00}}, mem={0x2000: 0x45})]),
    9: dict(title="Non-zero test 0FH - 0EH -> 2062H", question="Subtract 0EH from 0FH; store 01H at 2062H if non-zero else 00H.",
            src=_t("MVI A, 0FH\nMVI B, 0EH\nSUB B\nJZ ISZERO\nMVI A, 01H\nJMP SAVE\nISZERO: MVI A, 00H\nSAVE: STA 2062H\nHLT"),
            why="0FH - 0EH = 01H (Z=0).",
            cases=[case("non-zero", {"mem": {0x2062: 1}, "Z": 0}),
                   case("B=0FH", {"mem": {0x2062: 0}, "Z": 1}, [("MVI B, 0EH", "MVI B, 0FH")])]),
    10: dict(title="Sum 24H + 31H if no carry -> 2063H", question="Add 24H + 31H; store sum at 2063H if no carry else 00H.",
             src=_t("MVI A, 24H\nMVI B, 31H\nADD B\nJNC SAVE\nMVI A, 00H\nSAVE: STA 2063H\nHLT"),
             why="24H + 31H = 55H (CY=0).",
             cases=[case("no carry", {"mem": {0x2063: 0x55}, "CY": 0}),
                    case("A=0F4H", {"mem": {0x2063: 0x00}, "CY": 1}, [("MVI A, 24H", "MVI A, 0F4H")])]),
    11: dict(title="Sign test 40H - 50H -> 2064H", question="Subtract 50H from 40H; store 01H at 2064H if negative else 00H.",
             src=_t("MVI A, 40H\nMVI B, 50H\nSUB B\nJM NEG\nMVI A, 00H\nJMP SAVE\nNEG: MVI A, 01H\nSAVE: STA 2064H\nHLT"),
             why="40H - 50H = F0H sets S=1.",
             cases=[case("negative", {"mem": {0x2064: 1}, "S": 1}),
                    case("A=60H", {"mem": {0x2064: 0}, "S": 0}, [("MVI A, 40H", "MVI A, 60H")])]),
    12: dict(title="Sign test 70H - 20H -> 2065H", question="Subtract 20H from 70H; store 01H at 2065H if positive else 00H.",
             src=_t("MVI A, 70H\nMVI B, 20H\nSUB B\nJP POS\nMVI A, 00H\nJMP SAVE\nPOS: MVI A, 01H\nSAVE: STA 2065H\nHLT"),
             why="70H - 20H = 50H sets S=0.",
             cases=[case("positive", {"mem": {0x2065: 1}, "S": 0}),
                    case("B=80H", {"mem": {0x2065: 0}, "S": 1}, [("MVI B, 20H", "MVI B, 80H")])]),
    13: dict(title="Parity of 06H -> 2066H", question="Check even parity of 06H; store 01H at 2066H if even else 00H.",
             src=_t("MVI A, 06H\nORA A\nJPE EVEN\nMVI A, 00H\nJMP SAVE\nEVEN: MVI A, 01H\nSAVE: STA 2066H\nHLT"),
             why="06H has two 1-bits (even, P=1).",
             cases=[case("even", {"mem": {0x2066: 1}, "P": 1}),
                    case("A=07H", {"mem": {0x2066: 0}, "P": 0}, [("MVI A, 06H", "MVI A, 07H")])]),
    14: dict(title="Parity of 13H -> 2067H", question="Check odd parity of 00010011b (13H); store 01H at 2067H if odd.",
             src=_t("MVI A, 13H\nORA A\nJPO ODD\nMVI A, 00H\nJMP SAVE\nODD: MVI A, 01H\nSAVE: STA 2067H\nHLT"),
             why="13H has three 1-bits (odd, P=0).",
             cases=[case("odd", {"mem": {0x2067: 1}, "P": 0}),
                    case("A=12H", {"mem": {0x2067: 0}, "P": 1}, [("MVI A, 13H", "MVI A, 12H")])]),
    15: dict(title="0A5H + 5BH -> OVER -> 2068H", question="Add 0A5H + 5BH; if carry jump OVER and store 01H at 2068H.",
             src=_t("MVI A, 0A5H\nMVI B, 5BH\nADD B\nJC OVER\nHLT\nOVER: MVI A, 01H\nSTA 2068H\nHLT"),
             why="A5H + 5BH = 100H sets CY=1 and Z=1.",
             cases=[case("carry", {"mem": {0x2068: 1}, "CY": 1, "Z": 1}),
                    case("B=5AH", {"mem": {0x2068: 0}, "A": 0xFF, "CY": 0}, [("MVI B, 5BH", "MVI B, 5AH")], mem={0x2068: 0})]),
    16: dict(title="Loop DCR D (07H->00H) -> 2069H", question="Decrement D from 07H to 00H and store at 2069H.",
             src=_t("MVI D, 07H\nLOOP: DCR D\nJNZ LOOP\nMOV A, D\nSTA 2069H\nHLT"),
             why="Loop ends when D=00H (Z=1).",
             cases=[case("preset FFH", {"D": 0, "Z": 1, "mem": {0x2069: 0}}, mem={0x2069: 0xFF})]),
    17: dict(title="Add 05H five times -> 206AH", question="Add 05H five times using C as counter; store at 206AH.",
             src=_t("MVI A, 00H\nMVI C, 05H\nLOOP: ADI 05H\nDCR C\nJNZ LOOP\nSTA 206AH\nHLT"),
             why="5 x 05H = 19H.", cases=[case("run", {"A": 0x19, "C": 0, "mem": {0x206A: 0x19}})]),
    18: dict(title="Sum 1+2+3+4+5 -> 206BH", question="Sum first 5 natural numbers using a loop; store at 206BH.",
             src=_t("MVI A, 00H\nMVI B, 05H\nLOOP: ADD B\nDCR B\nJNZ LOOP\nSTA 206BH\nHLT"),
             why="1+2+3+4+5 = 15 = 0FH.", cases=[case("run", {"A": 0x0F, "B": 0, "mem": {0x206B: 0x0F}})]),
    19: dict(title="Multiply 08H x 04H -> 206CH", question="Multiply 08H by 04H via repeated addition; store at 206CH.",
             src=_t("MVI A, 00H\nMVI B, 08H\nMVI C, 04H\nLOOP: ADD B\nDCR C\nJNZ LOOP\nSTA 206CH\nHLT"),
             why="8 x 4 = 32 = 20H.", cases=[case("run", {"A": 0x20, "C": 0, "mem": {0x206C: 0x20}})]),
    20: dict(title="3-way compare [2000H] vs [2001H] -> 2070H", question="Compare [2000H] and [2001H]: 00H equal, 01H smaller, 02H larger.",
             src=_t("LDA 2001H\nMOV B, A\nLDA 2000H\nSUB B\nJZ EQUAL\nJC BORROW\nMVI A, 02H\nJMP SAVE\nEQUAL: MVI A, 00H\nJMP SAVE\nBORROW: MVI A, 01H\nSAVE: STA 2070H\nHLT"),
             why="JZ checks equal, JC checks borrow (first < second), else first > second.",
             cases=[case("10H < 20H", {"mem": {0x2070: 1}, "CY": 1}, mem={0x2000: 0x10, 0x2001: 0x20}),
                    case("30H > 10H", {"mem": {0x2070: 2}, "CY": 0}, mem={0x2000: 0x30, 0x2001: 0x10}),
                    case("25H = 25H", {"mem": {0x2070: 0}, "Z": 1}, mem={0x2000: 0x25, 0x2001: 0x25})]),
}


def find_gnusim8085() -> str | None:
    exe = shutil.which("gnusim8085") or shutil.which("gnusim8085.exe")
    if exe:
        return exe
    for base in (os.environ.get("ProgramFiles(x86)", ""), os.environ.get("ProgramFiles", ""), os.environ.get("LOCALAPPDATA", "")):
        if base:
            for rel in ("GNUSim8085/gnusim8085.exe", "gnusim8085/bin/gnusim8085.exe", "GNUSim8085/bin/gnusim8085.exe"):
                cand = Path(base) / rel
                if cand.is_file():
                    return str(cand)
    return None


def open_in_gnusim8085(asm_path: str) -> tuple[bool, str]:
    exe = find_gnusim8085()
    if not exe:
        return False, "Desktop GNUSim8085 not found on PATH or Program Files."
    try:
        subprocess.Popen([exe, str(Path(asm_path).resolve())])
        return True, f"Launched GNUSim8085: {Path(asm_path).name}"
    except Exception as e:
        return False, f"Failed to launch GNUSim8085: {e}"


def _apply_patch(src: str, patch) -> str:
    for old, new in patch:
        if old not in src:
            raise ValueError(f"patch target {old!r} not in source")
        src = src.replace(old, new, 1)
    return src


def check_expect(res: dict, expect: dict) -> list[str]:
    bad = []
    if not res.get("ok"):
        return ["assembly failed: " + "; ".join(f"line {d['line']}: {d['message']}" for d in res["diagnostics"] if d["level"] == "error")]
    if res["status"] != "halt":
        bad.append(f"program did not halt cleanly ({res['status']}: {res.get('message', '')})")
    c = res["_cpu"]
    for k, v in expect.items():
        if k == "mem":
            for a, mv in v.items():
                if c.mem[a] != mv:
                    bad.append(f"[{a:04X}H] = {c.mem[a]:02X}H, expected {mv:02X}H")
        elif k in ("S", "Z", "AC", "P", "CY"):
            if getattr(c, k) != v:
                bad.append(f"flag {k} = {getattr(c, k)}, expected {v}")
        elif k in "ABCDEHL" and len(k) == 1:
            if c.r[REGS8.index(k)] != v:
                bad.append(f"{k} = {c.r[REGS8.index(k)]:02X}H, expected {v:02X}H")
    return bad


def verify_task(n: int, source: str) -> dict:
    t = TASKS[n]
    out = {"task": n, "title": t["title"], "cases": [], "passed": True}
    for cs in t["cases"]:
        try:
            src = _apply_patch(source, cs["patch"])
        except ValueError:
            out["cases"].append({"name": cs["name"], "result": "skipped", "detail": "variant not applicable"})
            continue
        r = run_source(src, mem=cs["mem"])
        bad = check_expect(r, cs["expect"])
        out["cases"].append({"name": cs["name"], "result": "pass" if not bad else "fail", "detail": bad})
        if bad:
            out["passed"] = False
    if not any(c["result"] == "pass" for c in out["cases"]):
        out["passed"] = False
    return out


def selftest(verbose=True) -> bool:
    ok = True
    rows = []
    for n, e in EXAMPLES.items():
        r = run_source(e["src"])
        rows.append((f"Example {n}", e["title"], check_expect(r, e["expect"]), r.get("steps", 0)))
    for n, t in TASKS.items():
        for cs in t["cases"]:
            r = run_source(_apply_patch(t["src"], cs["patch"]), mem=cs["mem"])
            rows.append((f"Task {n}", cs["name"], check_expect(r, cs["expect"]), r.get("steps", 0)))
    # Core checks
    checks = [
        ("DAA 99+1 -> 00, CY=1", (r := run_source("MVI A, 99H\nADI 01H\nDAA\nHLT\n"))["registers"]["A"] == 0 and r["flags"]["CY"] == 1),
        ("PUSH/POP + LXI", (r := run_source("LXI SP, 3000H\nLXI B, 1234H\nPUSH B\nPOP D\nHLT\n"))["registers"]["D"] == 0x12 and r["registers"]["E"] == 0x34),
        ("CALL/RET", (r := run_source("LXI SP, 3000H\nCALL SUB1\nHLT\nSUB1: MVI A, 77H\nRET\n"))["registers"]["A"] == 0x77),
        ("GNUSim8085 3AH-3AH AC=0", (r := run_source("MVI A, 3AH\nMVI B, 3AH\nSUB B\nJZ EQ\nMVI C, 22H\nEQ: HLT\n", origin=0x4200))["flags"] == {"S": 0, "Z": 1, "AC": 0, "P": 1, "CY": 0} and r["registers"]["PC"] == 0x420B),
        ("Empty program rejected", not assemble("").ok),
        ("Missing HLT partial output", (r := run_source("MVI A, 3AH\nMVI B, 10H\nADD B\n"))["registers"]["A"] == 0x4A and r["steps"] == 3 and "without HLT" in r.get("message", "")),
        ("GNUSim8085 PSW=00 00 (MVI A,10H / JMP STOP)", (r := run_source("MVI A, 10H\nJMP STOP\nMVI B, 20H\nSTOP: HLT\n", origin=0x4200))["registers"]["A"] == 0x10 and r["registers"]["PSW"] == 0x0000 and r["registers"]["B"] == 0x00 and r["registers"]["PC"] == 0x4208),
        ("Practical 5 (ANA/ORA/XRA/CMA)", (r := run_source("MVI A, 55H\nANI 0FH\nORI 50H\nXRI 0FH\nCMA\nHLT\n"))["registers"]["A"] == 0xA5),
        ("Practical 6 (LDA 13 / STA 12)", (r := run_source("LDA 13\nSTA 12\nHLT\n", mem={13: 10}))["registers"]["A"] == 10 and r["registers"]["PSW"] == 0 and r["writes"].get(12) == 10),
        ("Practical 7 (IN 01H / ADI 05H / OUT 02H)", (r := run_source("IN 01H\nADI 05H\nOUT 02H\nHLT\n", io={1: 0x0A}))["registers"]["A"] == 0x0F),
        ("Practical 8 (LXI/LDAX/INR/INX/STAX)", (r := run_source("LXI B, 0010H\nLDAX B\nINR A\nINX B\nSTAX B\nHLT\n", mem={0x10: 0x05}))["registers"]["A"] == 0x06 and r["registers"]["C"] == 0x11 and r["writes"].get(0x11) == 0x06),
        ("Agent SVG Snapshot Engine", "<svg" in render_code_svg("MVI A, 10H\nHLT") and "<svg" in render_output_svg({"A": 0x10, "PSW": 0, "PC": 0x4208, "SP": 0xFFFF}, {"S": 0, "Z": 0, "AC": 0, "P": 0, "CY": 0}) and "Registers" in render_assignment_card_svg("1. Test", "MVI A, 10H\nHLT", {"A": 0x10, "PSW": 0, "PC": 0x4208, "SP": 0xFFFF}, {"S": 0, "Z": 0, "AC": 0, "P": 0, "CY": 0})),
    ]
    rows += [("Core", name, [] if good else ["failed"], 0) for name, good in checks]
    for tag, name, bad, _ in rows:
        if bad:
            ok = False
        if verbose:
            print(f"  {'PASS' if not bad else 'FAIL'}  {tag:<10} {name}" + (f"   <- {'; '.join(bad)}" if bad else ""))
    if verbose:
        print(f"\n  {sum(1 for r in rows if not r[2])}/{len(rows)} checks passed")
    return ok


def export_assignment(student="", roll="", batch="", title="Practical 12 — 8085 Jump Instructions") -> str:
    L = [f"# {title}", ""]
    if student or roll or batch:
        L.append(" | ".join(x for x in (f"Name: {student}" if student else "", f"Roll No: {roll}" if roll else "", f"Batch: {batch}" if batch else "") if x))
        L.append("")
    for n, t in TASKS.items():
        L += [f"## Task {n}: {t['title']}", "", f"**Question.** {t['question']}", "", "```asm", t["src"].rstrip(), "```", ""]
        L += ["| Case | A | B | C | D | S | Z | AC | P | CY | Memory |", "|---|---|---|---|---|---|---|---|---|---|---|"]
        for cs in t["cases"]:
            r = run_source(_apply_patch(t["src"], cs["patch"]), mem=cs["mem"])
            c = r["_cpu"]
            watch = sorted(set(list(cs["mem"]) + [int(a, 16) for a in r["memory_written"]]))
            mm = ", ".join(f"[{a:04X}H]={c.mem[a]:02X}H" for a in watch) or "—"
            L.append(f"| {cs['name']} | {c.A:02X}H | {c.B:02X}H | {c.C:02X}H | {c.D:02X}H | {c.S} | {c.Z} | {c.AC} | {c.P} | {c.CY} | {mm} |")
        L += ["", f"**Result.** {t['why']}", ""]
    return "\n".join(L)


# =============================================================================
# 6. AI AGENT LOOP & BUILT-IN MCP SERVER (CAT CLI / CLAUDE CODE / ANTIGRAVITY)
# =============================================================================
GUIDE = """You write 8085 assembly for GNUSim8085 / CATx8085. Follow these rules:
1. Reply with ONE ```asm code block containing the complete program.
2. Put every label on the SAME line as its instruction (LOOP: DCR B).
3. Hex numbers starting with A-F need a leading 0 (0FFH, 0A5H).
4. End with HLT.
"""


def extract_asm(text: str) -> str:
    m = re.findall(r"```(?:asm|assembly|8085|nasm|text)?[ \t]*\n(.*?)```", text, re.S | re.I)
    if m:
        return max(m, key=len).strip("\n") + "\n"
    return "\n".join(l for l in text.splitlines() if l.strip()) + "\n"


def agent_command(spec: str):
    spec = spec or os.environ.get("SIM8085_AGENT_CMD", "") or "claude"
    if spec == "claude":
        exe = shutil.which("claude")
        if not exe:
            raise RuntimeError("`claude` not found on PATH")
        return [exe, "-p", "{prompt}"]
    if spec.startswith("ollama:"):
        exe = shutil.which("ollama")
        if not exe:
            raise RuntimeError("`ollama` not found on PATH")
        return [exe, "run", spec.split(":", 1)[1], "{prompt}"]
    if spec == "cat":
        tmpl = os.environ.get("SIM8085_CAT_CMD")
        if not tmpl:
            raise RuntimeError("Set SIM8085_CAT_CMD or connect CAT CLI via MCP (`python sim8085_tui.py mcp`)")
        return shlex.split(tmpl, posix=os.name != "nt")
    if spec.startswith("cmd:"):
        return shlex.split(spec[4:], posix=os.name != "nt")
    return shlex.split(spec, posix=os.name != "nt")


def call_agent(prompt: str, spec: str = "", timeout: int = 300) -> str:
    argv = agent_command(spec)
    use_stdin = not any("{prompt}" in a for a in argv)
    argv = [a.replace("{prompt}", prompt) for a in argv]
    if argv and not os.path.isabs(argv[0]):
        argv[0] = shutil.which(argv[0]) or argv[0]
    p = subprocess.run(argv, input=prompt if use_stdin else None, capture_output=True, text=True, timeout=timeout, encoding="utf-8", errors="replace")
    if p.returncode != 0 and not p.stdout.strip():
        raise RuntimeError(f"agent exited {p.returncode}: {p.stderr.strip()[:400]}")
    return p.stdout


def agent_solve(question: str, spec: str = "", tries: int = 3, task: int | None = None, mem: dict | None = None, log=print) -> dict:
    prompt = f"{GUIDE}\nQuestion:\n{question}\n"
    last = {}
    for attempt in range(1, tries + 1):
        log(f"[agent] attempt {attempt}/{tries} ...")
        src = extract_asm(call_agent(prompt, spec))
        res = run_source(src, mem=mem)
        problems = [f"line {d['line']}: {d['message']}" for d in res["diagnostics"] if d["level"] == "error"]
        if not problems and task:
            for c in verify_task(task, src)["cases"]:
                if c["result"] == "fail":
                    problems.append(f"case '{c['name']}' failed: " + "; ".join(c["detail"]))
        last = {"source": src, "result": public(res), "attempt": attempt, "problems": problems}
        if not problems:
            last["ok"] = True
            return last
        prompt = f"{GUIDE}\nQuestion:\n{question}\n\nPrevious:\n```asm\n{src}```\nErrors:\n- " + "\n- ".join(problems) + "\nFix it."
    last["ok"] = False
    return last



# =============================================================================
# 6B. AGENT SVG SNAPSHOT ENGINE & ASSIGNMENT DOCUMENT BUILDER (GNUSim8085 STYLE)
# =============================================================================
import html as _html_mod

_SVG_COLORS = {
    "mnemonic": "#B91C1C",
    "directive": "#9333EA",
    "reg": "#16A34A",
    "label": "#9333EA",
    "ref": "#111827",
    "number": "#D946EF",
    "string": "#0284C7",
    "comment": "#2563EB",
    "punct": "#111827",
    "plain": "#111827",
}


def _svg_esc(s: str) -> str:
    return _html_mod.escape(s, quote=True)


def _svg_code_lines_markup(code: str, x0: int = 16, y0: int = 34, line_h: int = 34, font_size: int = 24) -> tuple[str, int, int]:
    lines = code.replace("\r\n", "\n").strip("\n").split("\n") or [""]
    parts = []
    max_cols = 10
    for idx, raw in enumerate(lines):
        y = y0 + idx * line_h
        lno = str(idx + 1)
        keys = highlight(raw)
        max_cols = max(max_cols, len(raw) + len(lno) + 2)
        spans = [f'<tspan fill="#000000" font-weight="700">{lno} </tspan>']
        run, rk = "", None
        for ch, k in zip(raw, keys):
            if k != rk:
                if run:
                    col = _SVG_COLORS.get(rk, "#111827")
                    it = ' font-style="italic"' if rk == "comment" else ""
                    spans.append(f'<tspan fill="{col}" font-weight="700"{it}>{_svg_esc(run)}</tspan>')
                run, rk = ch, k
            else:
                run += ch
        if run:
            col = _SVG_COLORS.get(rk, "#111827")
            it = ' font-style="italic"' if rk == "comment" else ""
            spans.append(f'<tspan fill="{col}" font-weight="700"{it}>{_svg_esc(run)}</tspan>')
        parts.append(f'<text x="{x0}" y="{y}" font-family="Consolas, DejaVu Sans Mono, monospace" font-size="{font_size}" xml:space="preserve">{"".join(spans)}</text>')
    width = max(320, int(max_cols * (font_size * 0.62)) + x0 * 2 + 12)
    height = max(120, y0 + len(lines) * line_h + 10)
    return "\n".join(parts), width, height


def render_code_svg(code: str, bg: str = "#E5E7EB") -> str:
    """Render GNUSim8085 syntax-highlighted 8085 assembly code as a crisp SVG image."""
    body, w, h = _svg_code_lines_markup(code, x0=18, y0=38, line_h=36, font_size=24)
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">\n'
        f'  <rect width="100%" height="100%" fill="{bg}" rx="4"/>\n'
        f'  {body}\n'
        f'</svg>\n'
    )


def _svg_regs_flags_group(regs: dict, flags: dict, ox: int = 12, oy: int = 12, changed_regs: set | None = None) -> tuple[str, int, int]:
    ch = set(changed_regs or ())
    a = regs.get("A", 0)
    b, c = regs.get("B", 0), regs.get("C", 0)
    d, e = regs.get("D", 0), regs.get("E", 0)
    h, l = regs.get("H", 0), regs.get("L", 0)
    psw = regs.get("PSW", 0)
    pc = regs.get("PC", 0x4200)
    sp = regs.get("SP", 0xFFFF)
    intr = regs.get("Int", 0)

    def _w(k):
        return ' font-weight="700" fill="#111827"' if k in ch else ' fill="#374151"'

    rw, rh = 198, 250
    fw, fh = 64, 250
    g = [f'<g transform="translate({ox},{oy})" font-family="Segoe UI, Arial, sans-serif">']
    # Registers frame
    g.append(f'  <rect x="0" y="10" width="{rw}" height="{rh}" fill="#F3F4F6" stroke="#D1D5DB" stroke-width="1.2"/>')
    g.append('  <rect x="4" y="0" width="76" height="18" fill="#E5E7EB"/>')
    g.append('  <text x="6" y="14" font-size="14" font-weight="700" fill="#1F2937">Registers</text>')

    reg_rows = [
        ("A", f"{a:02X}", None, "A", None),
        ("BC", f"{b:02X}", f"{c:02X}", "B", "C"),
        ("DE", f"{d:02X}", f"{e:02X}", "D", "E"),
        ("HL", f"{h:02X}", f"{l:02X}", "H", "L"),
        ("PSW", f"{(psw >> 8) & 0xFF:02X}", f"{psw & 0xFF:02X}", "PSW", "PSW"),
        ("PC", f"{(pc >> 8) & 0xFF:02X}", f"{pc & 0xFF:02X}", "PCh", "PC"),
        ("SP", f"{(sp >> 8) & 0xFF:02X}", f"{sp & 0xFF:02X}", "SP", "SP"),
        ("Int-Reg", f"{intr:02X}", None, "Int", None),
    ]
    for i, (lbl, v1, v2, k1, k2) in enumerate(reg_rows):
        y = 38 + i * 29
        g.append(f'  <text x="36" y="{y}" font-size="13" font-style="italic" fill="#374151" text-anchor="middle">{lbl}</text>')
        if v2 is None:
            g.append(f'  <text x="132" y="{y}" font-size="13" text-anchor="middle"{_w(k1)}>{v1}</text>')
        else:
            g.append(f'  <text x="100" y="{y}" font-size="13" text-anchor="middle"{_w(k1)}>{v1}</text>')
            g.append(f'  <text x="164" y="{y}" font-size="13" text-anchor="middle"{_w(k2)}>{v2}</text>')

    # Flags frame
    fx = rw + 14
    g.append(f'  <rect x="{fx}" y="10" width="{fw}" height="{fh}" fill="#F3F4F6" stroke="#D1D5DB" stroke-width="1.2"/>')
    g.append(f'  <rect x="{fx + 4}" y="0" width="36" height="18" fill="#E5E7EB"/>')
    g.append(f'  <text x="{fx + 6}" y="14" font-size="14" font-weight="700" fill="#1F2937">Flag</text>')
    f_items = [
        ("S", flags.get("S", 0)),
        ("Z", flags.get("Z", 0)),
        ("AC", flags.get("AC", 0)),
        ("P", flags.get("P", 0)),
        ("C", flags.get("CY", flags.get("C", 0))),
    ]
    for i, (fl, fv) in enumerate(f_items):
        y = 44 + i * 44
        fw_attr = ' font-weight="700" fill="#111827"' if fv else ' fill="#374151"'
        g.append(f'  <text x="{fx + 22}" y="{y}" font-size="13" font-style="italic" fill="#374151" text-anchor="middle">{fl}</text>')
        g.append(f'  <text x="{fx + 46}" y="{y}" font-size="13" text-anchor="middle"{fw_attr}>{fv}</text>')
    g.append("</g>")
    return "\n".join(g), fx + fw, rh + 14


def render_output_svg(regs: dict, flags: dict, mem_writes: dict | None = None, io_writes: dict | None = None,
                      changed_regs: set | None = None, bg: str = "#E5E7EB") -> str:
    """Render authentic GNUSim8085 Registers + Flags (+ optional Memory/I/O writes) as an SVG image."""
    grp, gw, gh = _svg_regs_flags_group(regs, flags, ox=12, oy=10, changed_regs=changed_regs)
    extra = []
    eh = 0
    if mem_writes:
        items = "   ".join(f"M[{a:04X}H]={v:02X}H" for a, v in sorted(mem_writes.items())[:6])
        extra.append(f'  <text x="14" y="{gh + 26}" font-family="Consolas, monospace" font-size="12" font-weight="700" fill="#0369A1">MEM: {_svg_esc(items)}</text>')
        eh += 20
    if io_writes:
        items = "   ".join(f"PORT[{p:02X}H]={v:02X}H" for p, v in sorted(io_writes.items())[:6])
        extra.append(f'  <text x="14" y="{gh + 26 + eh}" font-family="Consolas, monospace" font-size="12" font-weight="700" fill="#15803D">I/O: {_svg_esc(items)}</text>')
        eh += 20
    w = gw + 24
    h = gh + 20 + eh
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">\n'
        f'  <rect width="100%" height="100%" fill="{bg}" rx="4"/>\n'
        f'  {grp}\n'
        + ("\n".join(extra) + "\n" if extra else "")
        + "</svg>\n"
    )


def render_assignment_card_svg(question: str, code: str, regs: dict, flags: dict,
                               mem_writes: dict | None = None, io_writes: dict | None = None,
                               changed_regs: set | None = None, bg: str = "#E5E7EB") -> str:
    """Render complete GNUSim8085 assignment answer card SVG:
    Question on top, Registers+Flags on bottom-left, Syntax-Highlighted Code on bottom-right."""
    import textwrap
    q_lines = textwrap.wrap(question.strip(), width=82) if question.strip() else []
    q_top = 34
    q_svg = []
    for i, ql in enumerate(q_lines):
        if i == 0 and re.match(r"^\d+\.", ql):
            num, rest = ql.split(".", 1)
            q_svg.append(
                f'  <text x="24" y="{q_top + i * 28}" font-family="Georgia, Times New Roman, serif" font-size="20" fill="#111827">'
                f'<tspan font-weight="700">{_svg_esc(num)}.</tspan>{_svg_esc(rest)}</text>'
            )
        else:
            q_svg.append(f'  <text x="44" y="{q_top + i * 28}" font-family="Georgia, Times New Roman, serif" font-size="20" fill="#111827">{_svg_esc(ql)}</text>')
    body_y = (q_top + len(q_lines) * 28 + 18) if q_lines else 20

    grp, gw, gh = _svg_regs_flags_group(regs, flags, ox=42, oy=body_y, changed_regs=changed_regs or {"PC"})
    code_x = 42 + gw + 36
    code_svg, cw, ch = _svg_code_lines_markup(code, x0=code_x, y0=body_y + 38, line_h=44, font_size=28)

    extra = []
    eh = 0
    if mem_writes:
        items = "   ".join(f"M[{a:04X}H]={v:02X}H" for a, v in sorted(mem_writes.items())[:8])
        extra.append(f'  <text x="42" y="{body_y + max(gh, ch) + 24}" font-family="Consolas, monospace" font-size="14" font-weight="700" fill="#0369A1">Memory Output: {_svg_esc(items)}</text>')
        eh += 24
    if io_writes:
        items = "   ".join(f"PORT[{p:02X}H]={v:02X}H" for p, v in sorted(io_writes.items())[:8])
        extra.append(f'  <text x="42" y="{body_y + max(gh, ch) + 24 + eh}" font-family="Consolas, monospace" font-size="14" font-weight="700" fill="#15803D">I/O Port Output: {_svg_esc(items)}</text>')
        eh += 24

    total_w = max(920, code_x + cw)
    total_h = body_y + max(gh, ch) + 24 + eh
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{total_w}" height="{total_h}" viewBox="0 0 {total_w} {total_h}">\n'
        f'  <rect width="100%" height="100%" fill="{bg}" rx="4"/>\n'
        + ("\n".join(q_svg) + "\n" if q_svg else "")
        + f'  {grp}\n'
        + f'  {code_svg}\n'
        + ("\n".join(extra) + "\n" if extra else "")
        + "</svg>\n"
    )


def export_assignment_document(items: list[dict], output_path: str, title: str = "8085 Practical Assignment Solutions") -> dict:
    """Simulate a batch of 8085 questions, generate GNUSim8085 SVGs (code, output, combined card),
    and compile them into an .html (print-ready PDF), .docx, or .md report."""
    out_p = Path(output_path)
    out_p.parent.mkdir(parents=True, exist_ok=True)
    svg_dir = out_p.parent / (out_p.stem + "_svgs")
    svg_dir.mkdir(parents=True, exist_ok=True)

    rendered = []
    for idx, it in enumerate(items, 1):
        q = it.get("question", f"{idx}. 8085 Program")
        code = it["code"]
        mem = it.get("mem") or {}
        io = it.get("io") or {}
        origin = it.get("origin", 0x4200)
        res = run_source(code, mem=mem, io=io, origin=origin, strict=False)
        regs = res.get("registers", {})
        flags = res.get("flags", {})
        mw = res.get("writes", {})
        iow = {}
        changed = {k for k in ("A", "B", "C", "D", "E", "H", "L", "PC") if regs.get(k, 0) != 0}
        code_svg = render_code_svg(code)
        out_svg = render_output_svg(regs, flags, mem_writes=mw, io_writes=iow, changed_regs=changed)
        card_svg = render_assignment_card_svg(q, code, regs, flags, mem_writes=mw, io_writes=iow, changed_regs=changed)
        f_code = svg_dir / f"q{idx:02d}_code.svg"
        f_out = svg_dir / f"q{idx:02d}_output.svg"
        f_card = svg_dir / f"q{idx:02d}_card.svg"
        f_code.write_text(code_svg, encoding="utf-8")
        f_out.write_text(out_svg, encoding="utf-8")
        f_card.write_text(card_svg, encoding="utf-8")
        rendered.append({
            "index": idx, "question": q, "ok": res.get("ok", False),
            "registers": regs, "flags": flags, "mem_writes": mw,
            "code_svg": str(f_code), "output_svg": str(f_out), "card_svg": str(f_card),
            "card_svg_text": card_svg,
        })

    ext = out_p.suffix.lower()
    if ext == ".docx":
        try:
            from docx import Document  # type: ignore
            from docx.shared import Inches  # type: ignore
            doc = Document()
            doc.add_heading(title, level=0)
            for r in rendered:
                doc.add_heading(r["question"], level=2)
                # Try converting SVG -> PNG via cairosvg if available, else embed text + SVG path
                png_done = False
                try:
                    import cairosvg  # type: ignore
                    png_path = Path(r["card_svg"]).with_suffix(".png")
                    cairosvg.svg2png(url=r["card_svg"], write_to=str(png_path), scale=2.0)
                    doc.add_picture(str(png_path), width=Inches(6.3))
                    png_done = True
                except Exception:
                    pass
                if not png_done:
                    doc.add_paragraph(items[r["index"] - 1]["code"])
                    rf = r["registers"]
                    fl = r["flags"]
                    doc.add_paragraph(
                        f"Output: A={rf.get('A',0):02X}H B={rf.get('B',0):02X}H C={rf.get('C',0):02X}H "
                        f"D={rf.get('D',0):02X}H E={rf.get('E',0):02X}H H={rf.get('H',0):02X}H L={rf.get('L',0):02X}H "
                        f"PC={rf.get('PC',0):04X}H SP={rf.get('SP',0):04X}H PSW={rf.get('PSW',0):04X}H | "
                        f"S={fl.get('S',0)} Z={fl.get('Z',0)} AC={fl.get('AC',0)} P={fl.get('P',0)} C={fl.get('CY',0)}"
                    )
                    doc.add_paragraph(f"[SVG Card: {r['card_svg']}]")
            doc.save(str(out_p))
        except ImportError:
            # Fallback to HTML if python-docx not installed
            out_p = out_p.with_suffix(".html")
            ext = ".html"

    if ext in (".html", ".htm"):
        cards_html = "\n".join(f'<div class="card">{r["card_svg_text"]}</div>' for r in rendered)
        html_doc = (
            "<!DOCTYPE html><html><head><meta charset='utf-8'>"
            f"<title>{_svg_esc(title)}</title>"
            "<style>body{font-family:Georgia,serif;background:#f8fafc;margin:24px;color:#111827}"
            "h1{border-bottom:2px solid #b45309;padding-bottom:8px}"
            ".card{margin:18px 0;page-break-inside:avoid}svg{max-width:100%;height:auto;border:1px solid #cbd5e1}</style>"
            f"</head><body><h1>{_svg_esc(title)}</h1>{cards_html}</body></html>"
        )
        out_p.write_text(html_doc, encoding="utf-8")
    elif ext == ".md":
        md = [f"# {title}\n"]
        for r in rendered:
            md.append(f"## {r['question']}\n")
            md.append(f"![Q{r['index']} Card]({Path(r['card_svg']).name})\n")
        out_p.write_text("\n".join(md), encoding="utf-8")

    return {
        "ok": True,
        "output_file": str(out_p.resolve()),
        "svg_dir": str(svg_dir.resolve()),
        "count": len(rendered),
        "items": [{k: v for k, v in r.items() if k != "card_svg_text"} for r in rendered],
    }

def _tool_check(a):
    p = assemble(a["source"], int(a.get("origin", 0x4200)), bool(a.get("strict")))
    return {"ok": p.ok, "diagnostics": [d.to_dict() for d in p.diags], "bytes": len(p.bytes),
            "symbols": {k: f"{v:04X}H" for k, v in p.symbols.items()}}


def _tool_run(a):
    mem = parse_kv_list(a.get("memory")) if a.get("memory") else {}
    return public(run_source(a["source"], mem=mem, origin=int(a.get("origin", 0x4200)), trace=bool(a.get("trace"))))


TOOLS = {
    "asm_check": ("Assemble 8085 source and return diagnostics and symbols.", {"source": {"type": "string"}, "origin": {"type": "integer"}, "strict": {"type": "boolean"}}, ["source"], _tool_check),
    "asm_run": ("Assemble and run 8085 source.", {"source": {"type": "string"}, "memory": {"type": "object"}, "trace": {"type": "boolean"}}, ["source"], _tool_run),
    "task_list": ("List Practical 12 tasks.", {}, [], lambda a: [{"id": n, "title": t["title"], "question": t["question"]} for n, t in TASKS.items()]),
    "task_verify": ("Grade a solution against Practical 12 task test cases.", {"id": {"type": "integer"}, "source": {"type": "string"}}, ["id", "source"], lambda a: verify_task(int(a["id"]), a["source"])),
    "instruction_info": ("Describe an 8085 mnemonic.", {"mnemonic": {"type": "string"}}, ["mnemonic"], lambda a: {"mnemonic": a["mnemonic"].upper(), "summary": SUMMARY.get(a["mnemonic"].upper(), "unknown")}),
}


def mcp_serve():
    def send(obj):
        sys.stdout.write(json.dumps(obj) + "\n")
        sys.stdout.flush()

    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except ValueError:
            continue
        mid, method, params = msg.get("id"), msg.get("method"), msg.get("params") or {}
        if mid is None:
            continue
        if method == "initialize":
            send({"jsonrpc": "2.0", "id": mid, "result": {"protocolVersion": params.get("protocolVersion", "2024-11-05"), "capabilities": {"tools": {}}, "serverInfo": {"name": "cat-sim8085", "version": __version__}}})
        elif method == "tools/list":
            send({"jsonrpc": "2.0", "id": mid, "result": {"tools": [{"name": n, "description": d, "inputSchema": {"type": "object", "properties": props, "required": req}} for n, (d, props, req, _) in TOOLS.items()]}})
        elif method == "tools/call":
            try:
                out = TOOLS[params.get("name")][3](params.get("arguments") or {})
                send({"jsonrpc": "2.0", "id": mid, "result": {"content": [{"type": "text", "text": json.dumps(out, indent=2)}]}})
            except Exception as e:
                send({"jsonrpc": "2.0", "id": mid, "result": {"isError": True, "content": [{"type": "text", "text": str(e)}]}})
        else:
            send({"jsonrpc": "2.0", "id": mid, "error": {"code": -32601, "message": f"method not found: {method}"}})


# =============================================================================
# 7. TERMINAL FONT HELPER (WINDOWS TERMINAL LIVE UPDATE + SAFE 9-14PT CLAMP)
# =============================================================================
AVAILABLE_FONTS: list[tuple[str, str]] = [
    ("Cascadia Code", "Modern ligature monospace (Windows Terminal default)"),
    ("Cascadia Mono", "Crisp clean monospace without ligatures"),
    ("JetBrains Mono", "High-readability developer IDE font"),
    ("Fira Code", "Classic programming font with crisp glyphs"),
    ("Consolas", "Classic Windows IDE monospace"),
    ("DejaVu Sans Mono", "GNUSim8085 Linux/GTK standard monospace"),
    ("Ubuntu Mono", "Compact terminal monospace"),
    ("Courier New", "Traditional typewriter monospace"),
    ("Lucida Console", "High-contrast retro terminal font"),
    ("MS Gothic", "Sharp narrow CJK/ASCII monospace"),
]


def _find_windows_terminal_settings() -> Path | None:
    local_app = os.environ.get("LOCALAPPDATA", "")
    if not local_app:
        return None
    for rel in (
        "Packages/Microsoft.WindowsTerminal_8wekyb3d8bbwe/LocalState/settings.json",
        "Packages/Microsoft.WindowsTerminalPreview_8wekyb3d8bbwe/LocalState/settings.json",
        "Microsoft/Windows Terminal/settings.json",
    ):
        cand = Path(local_app) / rel
        if cand.is_file():
            return cand
    return None


def apply_terminal_font(face: str, size: int, weight: str = "normal") -> tuple[bool, str]:
    safe_size = max(9, min(14, int(size)))
    cfg = Path.home() / ".cat8085_config.json"
    try:
        cfg.write_text(json.dumps({"font_face": face, "font_size": safe_size, "font_weight": weight}, indent=2), encoding="utf-8")
    except Exception:
        pass
    wt = _find_windows_terminal_settings()
    if not wt:
        return False, f"Saved {face} ({safe_size}pt, {weight})."
    try:
        raw = wt.read_text(encoding="utf-8")
        bak = wt.with_suffix(".json.cat8085.bak")
        if not bak.exists():
            bak.write_text(raw, encoding="utf-8")
        data = json.loads(re.sub(r"(?m)^\s*//.*$", "", raw))
        font_obj = data.setdefault("profiles", {}).setdefault("defaults", {}).get("font")
        if not isinstance(font_obj, dict):
            font_obj = {}
        font_obj["face"] = face
        font_obj["size"] = safe_size
        if weight in ("normal", "bold"):
            font_obj["weight"] = weight
        data["profiles"]["defaults"]["font"] = font_obj
        wt.write_text(json.dumps(data, indent=4), encoding="utf-8")
        return True, f"Windows Terminal updated live: {face} {safe_size}pt"
    except Exception as e:
        return False, f"Saved preference ({face} {safe_size}pt); WT patch skipped: {e}"


def load_saved_font_prefs() -> tuple[str, int, str]:
    cfg = Path.home() / ".cat8085_config.json"
    if cfg.is_file():
        try:
            d = json.loads(cfg.read_text(encoding="utf-8"))
            return str(d.get("font_face", "Cascadia Code")), max(9, min(14, int(d.get("font_size", 11)))), str(d.get("font_weight", "normal"))
        except Exception:
            pass
    return "Cascadia Code", 11, "normal"


# =============================================================================
# 8. ANIMATED 3D-BEVEL TERMINAL UI WIDGETS (30 FPS ENGINE)
# =============================================================================
try:
    from rich.segment import Segment
    from rich.style import Style
    from rich.text import Text
    from textual import events
    from textual.app import App, ComposeResult
    from textual.binding import Binding
    from textual.containers import Horizontal, Vertical, VerticalScroll
    from textual.screen import ModalScreen
    from textual.strip import Strip
    from textual.widget import Widget
    from textual.widgets import Button, Input, Label, ListItem, ListView, OptionList, RichLog, Static, TabbedContent, TabPane
    from textual.widgets.option_list import Option
    HAVE_TEXTUAL = True
except ImportError:
    HAVE_TEXTUAL = False

    class _Stub:
        def __init__(self, *a, **k):
            pass

        @classmethod
        def __class_getitem__(cls, item):
            return cls

    App = Widget = ModalScreen = Static = _Stub
    Binding = lambda *a, **k: None                    # noqa: E731

# Midnight Obsidian + Electric Cyan / Gold / Emerald / Crimson Palette
BG, BG1, BG2, LINE = "#070B14", "#0B1120", "#0F172A", "#1E293B"
TEXT, DIM, MUTE = "#E2E8F0", "#94A3B8", "#475569"
GOLD, GOLD_HI, CRIMSON, CRIM_HI = "#FACC15", "#FEF08A", "#DC2626", "#EF4444"
CYAN, GREEN, PURPLE, BLUE, ORANGE = "#38BDF8", "#22C55E", "#C084FC", "#60A5FA", "#F472B6"
FLASH = 20


def blend(c1: str, c2: str, t: float) -> str:
    t = max(0.0, min(1.0, t))
    a = [int(c1[i:i + 2], 16) for i in (1, 3, 5)]
    b = [int(c2[i:i + 2], 16) for i in (1, 3, 5)]
    return "#%02x%02x%02x" % tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


_GLYPHS = {
    "C": [" ██████╗", "██╔════╝", "██║     ", "██║     ", "╚██████╗", " ╚═════╝"],
    "A": [" █████╗ ", "██╔══██╗", "███████║", "██╔══██║", "██║  ██║", "╚═╝  ╚═╝"],
    "T": ["████████╗", "╚══██╔══╝", "   ██║   ", "   ██║   ", "   ██║   ", "   ╚═╝   "],
    "X": ["██╗  ██╗", "╚██╗██╔╝", " ╚███╔╝ ", " ██╔██╗ ", "██╔╝ ██╗", "╚═╝  ╚═╝"],
    "8": [" █████╗ ", "██╔══██╗", "╚█████╔╝", "██╔══██╗", "╚█████╔╝", " ╚════╝ "],
    "0": [" ██████╗ ", "██╔═████╗", "██║██╔██║", "████╔╝██║", "╚██████╔╝", " ╚═════╝ "],
    "5": ["███████╗", "██╔════╝", "██████╗ ", "╚════██╗", "██████╔╝", "╚═════╝ "],
}
WORDMARK = ["".join(_GLYPHS[ch][r] for ch in "CATX8085") for r in range(6)]

TEMPLATE = """;<Program title>

jmp start

;data


;code
start: nop


hlt
"""

TOK_RE = re.compile(
    r"(?P<comment>;.*$)|(?P<string>'(?:\\.|[^'\\])*'|\"(?:\\.|[^\"\\])*\")"
    r"|(?P<word>[A-Za-z_?@.$][\w?@.$]*|\d[\w]*)|(?P<punct>[,:+\-*/()])"
)
SYN = {
    "mnemonic": Style(color=CRIM_HI, bold=True),
    "directive": Style(color=CYAN, bold=True),
    "register": Style(color=GREEN, bold=True),
    "number": Style(color=ORANGE, bold=True),
    "label": Style(color=PURPLE, bold=True),
    "ref": Style(color="#F8FAFC", bold=True),
    "comment": Style(color=BLUE, italic=True),
    "string": Style(color=GREEN),
    "punct": Style(color=DIM),
    "plain": Style(color=TEXT),
    "bad": Style(color="#FF6B6B", underline=True),
} if HAVE_TEXTUAL else {}
_syn_cache: dict = {}


def highlight(line: str) -> list:
    hit = _syn_cache.get(line)
    if hit is not None:
        return hit
    keys = ["plain"] * len(line)
    seen_mn = False
    for m in TOK_RE.finditer(line):
        kind, (a, b) = m.lastgroup, m.span()
        if kind == "word":
            w, up = m.group(), m.group().upper()
            rest = line[b:].lstrip()
            if not seen_mn and rest.startswith(":"):
                k = "label"
            elif not seen_mn and up in MNEMONICS:
                k, seen_mn = "mnemonic", True
            elif not seen_mn and up in DIRECTIVES:
                k, seen_mn = "directive", True
            elif not seen_mn and rest.split(None, 1)[:1] and rest.split(None, 1)[0].upper() in DIRECTIVES:
                k = "label"
            elif not seen_mn:
                k, seen_mn = "bad", True
            elif up in REGNAMES:
                k = "register"
            elif parse_number(w) is not None:
                k = "number"
            elif up in DIRECTIVES:
                k = "directive"
            else:
                k = "ref"
        else:
            k = kind
        for i in range(a, b):
            keys[i] = k
    if len(_syn_cache) > 4000:
        _syn_cache.clear()
    _syn_cache[line] = keys
    return keys


def _clip_set(text: str, app=None) -> None:
    if app is not None and hasattr(app, "copy_to_clipboard"):
        try:
            app.copy_to_clipboard(text)
        except Exception:
            pass
    try:
        if sys.platform == "win32":
            subprocess.run(["clip"], input=text.encode("utf-16le"), check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        elif sys.platform == "darwin":
            subprocess.run(["pbcopy"], input=text.encode("utf-8"), check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        else:
            for cmd in (["xclip", "-selection", "clipboard"], ["xsel", "--clipboard", "--input"], ["wl-copy"]):
                if shutil.which(cmd[0]):
                    subprocess.run(cmd, input=text.encode("utf-8"), check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                    break
    except Exception:
        pass


def _clip_get(fallback: str = "") -> str:
    try:
        if sys.platform == "win32":
            r = subprocess.run(
                ["powershell", "-NoProfile", "-Command", "Get-Clipboard -Raw"],
                capture_output=True, text=True, timeout=2,
            )
            if r.returncode == 0 and r.stdout:
                return r.stdout.rstrip("\r\n") if r.stdout.endswith("\r\n") and "\n" not in r.stdout[:-2] else r.stdout
        elif sys.platform == "darwin":
            r = subprocess.run(["pbpaste"], capture_output=True, text=True, timeout=2)
            if r.returncode == 0:
                return r.stdout
        else:
            for cmd in (["xclip", "-selection", "clipboard", "-o"], ["xsel", "--clipboard", "--output"], ["wl-paste", "-n"]):
                if shutil.which(cmd[0]):
                    r = subprocess.run(cmd, capture_output=True, text=True, timeout=2)
                    if r.returncode == 0:
                        return r.stdout
    except Exception:
        pass
    return fallback


class CodeEditor(Widget):
    """Custom 30 FPS syntax-highlighted 8085 code editor with full text selection
    (Ctrl+A, Shift+Arrows, mouse drag), Ctrl+C/X/V clipboard, clickable breakpoints,
    pulsing emerald execution glow, and instant auto-stop on edit."""
    can_focus = True
    DEFAULT_CSS = "CodeEditor { background: #020617; }"

    def __init__(self, **kw):
        super().__init__(**kw)
        self.lines = [""]
        self.row = self.col = self.top = self.left = 0
        self.sel_anchor: tuple[int, int] | None = None
        self._dragging = False
        self._clipboard = ""
        self.undo_stack: list = []
        self.redo_stack: list = []
        self.exec_line: int | None = None
        self.last_exec_line: int | None = None
        self.bps: set = set()
        self.errs: dict = {}
        self.blink = True
        self.exec_t = 0
        self.read_only = False
        self.bold_mode = False
        self.spacious_mode = False
        self.on_change = None
        self.on_edit_unlock = None

    @property
    def text(self) -> str:
        return "\n".join(self.lines)

    def set_text(self, text: str, keep_undo=False):
        self.lines = text.replace("\r\n", "\n").replace("\t", "    ").split("\n") or [""]
        self.row = self.col = self.top = self.left = 0
        self.sel_anchor = None
        if not keep_undo:
            self.undo_stack, self.redo_stack = [], []
        self._changed()

    def _unlock_if_running(self):
        if self.read_only:
            self.read_only = False
            if self.on_edit_unlock:
                self.on_edit_unlock()

    def _changed(self):
        if self.on_change:
            self.on_change()
        if hasattr(self, "refresh"):
            self.refresh()

    def _snap(self):
        self.undo_stack.append((list(self.lines), self.row, self.col))
        del self.undo_stack[:-300]
        self.redo_stack.clear()

    def has_selection(self) -> bool:
        return self.sel_anchor is not None and self.sel_anchor != (self.row, self.col)

    def selection_bounds(self) -> tuple[tuple[int, int], tuple[int, int]] | None:
        if not self.has_selection():
            return None
        a, b = self.sel_anchor, (self.row, self.col)
        return (a, b) if a <= b else (b, a)

    def clear_selection(self):
        self.sel_anchor = None

    def select_all(self):
        self.sel_anchor = (0, 0)
        self.row = len(self.lines) - 1
        self.col = len(self.lines[self.row])
        self._ensure_visible()
        if hasattr(self, "refresh"):
            self.refresh()

    def selected_text(self) -> str:
        b = self.selection_bounds()
        if not b:
            return ""
        (r1, c1), (r2, c2) = b
        if r1 == r2:
            return self.lines[r1][c1:c2]
        parts = [self.lines[r1][c1:]]
        for r in range(r1 + 1, r2):
            parts.append(self.lines[r])
        parts.append(self.lines[r2][:c2])
        return "\n".join(parts)

    def delete_selection(self, snap: bool = True) -> bool:
        b = self.selection_bounds()
        if not b:
            return False
        if snap:
            self._snap()
        (r1, c1), (r2, c2) = b
        self.lines[r1] = self.lines[r1][:c1] + self.lines[r2][c2:]
        if r2 > r1:
            del self.lines[r1 + 1:r2 + 1]
        self.row, self.col = r1, c1
        self.sel_anchor = None
        return True

    def insert_text(self, s: str, snap=True):
        self._unlock_if_running()
        if snap:
            self._snap()
        if self.has_selection():
            self.delete_selection(snap=False)
        s = s.replace("\r\n", "\n").replace("\r", "\n").replace("\t", "    ")
        for i, part in enumerate(s.split("\n")):
            if i:
                ln = self.lines[self.row]
                self.lines[self.row] = ln[:self.col]
                self.lines.insert(self.row + 1, ln[self.col:])
                self.row, self.col = self.row + 1, 0
            ln = self.lines[self.row]
            self.lines[self.row] = ln[:self.col] + part + ln[self.col:]
            self.col += len(part)
        self._ensure_visible()
        self._changed()

    def scroll_to_line(self, line_no: int):
        if line_no < 1:
            return
        r = min(len(self.lines) - 1, line_no - 1)
        h = max(1, self.size.height)
        if r < self.top:
            self.top = r
        elif r >= self.top + h:
            self.top = max(0, r - h // 2)
        if hasattr(self, "refresh"):
            self.refresh()

    def _ensure_visible(self):
        h, w = max(1, self.size.height), max(10, self.size.width - self.gw)
        if self.row < self.top:
            self.top = self.row
        elif self.row >= self.top + h:
            self.top = self.row - h + 1
        if self.col < self.left:
            self.left = self.col
        elif self.col >= self.left + w - 1:
            self.left = self.col - w + 2

    @property
    def gw(self) -> int:
        return (5 if self.spacious_mode else 4) + max(3, len(str(len(self.lines))))

    def toggle_breakpoint(self, line: int | None = None):
        line = line or self.row + 1
        self.bps ^= {line}
        if hasattr(self, "refresh"):
            self.refresh()
        return line in self.bps

    def on_focus(self, _):
        self.blink = True
        self.refresh()

    def on_resize(self, _):
        self._ensure_visible()

    def on_paste(self, event: events.Paste):
        self.insert_text(event.text)
        event.stop()

    def on_mouse_scroll_down(self, event):
        self.top = min(max(0, len(self.lines) - 1), self.top + 3)
        self.refresh()
        event.stop()

    def on_mouse_scroll_up(self, event):
        self.top = max(0, self.top - 3)
        self.refresh()
        event.stop()

    def _pos_from_mouse(self, x: int, y: int) -> tuple[int, int]:
        r = max(0, min(len(self.lines) - 1, self.top + y))
        c = max(0, min(len(self.lines[r]), self.left + x - self.gw))
        return r, c

    def on_mouse_down(self, event: events.MouseDown):
        self.focus()
        r = max(0, min(len(self.lines) - 1, self.top + event.y))
        if event.x < 2:
            self.toggle_breakpoint(r + 1)
            if hasattr(self.app, "bp_changed"):
                self.app.bp_changed()
            return
        r, c = self._pos_from_mouse(event.x, event.y)
        if event.shift:
            if self.sel_anchor is None:
                self.sel_anchor = (self.row, self.col)
            self.row, self.col = r, c
        else:
            self.row, self.col = r, c
            self.sel_anchor = (r, c)
            self._dragging = True
            self.capture_mouse()
        self.refresh()

    def on_mouse_move(self, event: events.MouseMove):
        if self._dragging:
            self.row, self.col = self._pos_from_mouse(event.x, event.y)
            self._ensure_visible()
            self.refresh()

    def on_mouse_up(self, event: events.MouseUp):
        if self._dragging:
            self._dragging = False
            self.release_mouse()
            if self.sel_anchor == (self.row, self.col):
                self.sel_anchor = None
            self.refresh()

    def _move_cursor(self, base_key: str, keep_sel: bool):
        if keep_sel:
            if self.sel_anchor is None:
                self.sel_anchor = (self.row, self.col)
        else:
            self.clear_selection()
        ln = self.lines[self.row]
        if base_key == "left":
            if self.col > 0:
                self.col -= 1
            elif self.row > 0:
                self.row -= 1
                self.col = len(self.lines[self.row])
        elif base_key == "right":
            if self.col < len(ln):
                self.col += 1
            elif self.row < len(self.lines) - 1:
                self.row, self.col = self.row + 1, 0
        elif base_key == "up":
            self.row = max(0, self.row - 1)
            self.col = min(self.col, len(self.lines[self.row]))
        elif base_key == "down":
            self.row = min(len(self.lines) - 1, self.row + 1)
            self.col = min(self.col, len(self.lines[self.row]))
        elif base_key == "home":
            first = len(ln) - len(ln.lstrip())
            self.col = first if self.col != first else 0
        elif base_key == "end":
            self.col = len(ln)
        elif base_key in ("pageup", "pagedown"):
            d = max(1, self.size.height - 1) * (-1 if base_key == "pageup" else 1)
            self.row = max(0, min(len(self.lines) - 1, self.row + d))
            self.col = min(self.col, len(self.lines[self.row]))
        elif base_key == "ctrl+home":
            self.row = self.col = 0
        elif base_key == "ctrl+end":
            self.row = len(self.lines) - 1
            self.col = len(self.lines[self.row])

    def on_key(self, event: events.Key):
        k, ln = event.key, self.lines[self.row]
        handled = True
        nav_keys = ("left", "right", "up", "down", "home", "end", "pageup", "pagedown", "ctrl+home", "ctrl+end")
        if k in nav_keys:
            self._move_cursor(k, keep_sel=False)
        elif k.startswith("shift+") and k[6:] in nav_keys:
            self._move_cursor(k[6:], keep_sel=True)
        elif k == "ctrl+a":
            self.select_all()
        elif k == "ctrl+c":
            txt = self.selected_text() if self.has_selection() else self.lines[self.row]
            self._clipboard = txt
            _clip_set(txt, getattr(self, "app", None))
        elif k == "ctrl+x":
            self._unlock_if_running()
            if self.has_selection():
                txt = self.selected_text()
                self._clipboard = txt
                _clip_set(txt, getattr(self, "app", None))
                self.delete_selection(snap=True)
                self._changed()
            else:
                self._clipboard = self.lines[self.row]
                _clip_set(self._clipboard, getattr(self, "app", None))
                self._snap()
                del self.lines[self.row]
                if not self.lines:
                    self.lines = [""]
                self.row = min(self.row, len(self.lines) - 1)
                self.col = min(self.col, len(self.lines[self.row]))
                self._changed()
        elif k == "ctrl+v":
            txt = _clip_get(self._clipboard)
            if txt:
                self.insert_text(txt)
        elif k == "enter":
            self._unlock_if_running()
            indent = ln[:len(ln) - len(ln.lstrip())]
            self.insert_text("\n" + (indent if self.col >= len(indent) and not self.has_selection() else ""))
        elif k == "backspace":
            self._unlock_if_running()
            if self.has_selection():
                self.delete_selection(snap=True)
            else:
                self._snap()
                if self.col > 0:
                    self.lines[self.row] = ln[:self.col - 1] + ln[self.col:]
                    self.col -= 1
                elif self.row > 0:
                    prev = self.lines[self.row - 1]
                    self.lines[self.row - 1] = prev + ln
                    del self.lines[self.row]
                    self.row, self.col = self.row - 1, len(prev)
            self._changed()
        elif k == "delete":
            self._unlock_if_running()
            if self.has_selection():
                self.delete_selection(snap=True)
            else:
                self._snap()
                if self.col < len(ln):
                    self.lines[self.row] = ln[:self.col] + ln[self.col + 1:]
                elif self.row < len(self.lines) - 1:
                    self.lines[self.row] = ln + self.lines[self.row + 1]
                    del self.lines[self.row + 1]
            self._changed()
        elif k == "tab":
            self.insert_text("    ")
        elif k == "ctrl+z":
            self._unlock_if_running()
            if self.undo_stack:
                self.redo_stack.append((list(self.lines), self.row, self.col))
                self.lines, self.row, self.col = self.undo_stack.pop()
                self.clear_selection()
                self._changed()
        elif k == "ctrl+y":
            self._unlock_if_running()
            if self.redo_stack:
                self.undo_stack.append((list(self.lines), self.row, self.col))
                self.lines, self.row, self.col = self.redo_stack.pop()
                self.clear_selection()
                self._changed()
        elif k == "ctrl+d":
            self._unlock_if_running()
            self._snap()
            self.clear_selection()
            self.lines.insert(self.row + 1, ln)
            self.row += 1
            self._changed()
        elif event.is_printable and event.character:
            self.insert_text(event.character)
        else:
            handled = False
        if handled:
            self.blink = True
            self._ensure_visible()
            self.refresh()
            event.stop()
            event.prevent_default()

    def render_line(self, y: int) -> Strip:
        w = self.size.width
        idx = self.top + y
        bg = "#020617"
        if idx >= len(self.lines):
            return Strip([Segment(" " * w, Style(bgcolor=bg))])
        ln = self.lines[idx]
        lno = idx + 1
        is_exec = (self.exec_line == lno)
        is_last = (self.last_exec_line == lno and not is_exec)
        if is_exec:
            pulse = 0.65 + 0.35 * (1.0 if (self.exec_t // 6) % 2 == 0 else 0.5)
            bg = blend("#020617", "#14532D", pulse)
        elif is_last:
            bg = "#0F172A"
        elif idx == self.row and self.has_focus and not self.read_only:
            bg = "#131C31"
        if lno in self.errs:
            bg = blend(bg, "#5A1020", 0.75)

        sel = self.selection_bounds()
        sel_c1 = sel_c2 = -1
        if sel:
            (r1, c1), (r2, c2) = sel
            if r1 <= idx <= r2:
                sel_c1 = c1 if idx == r1 else 0
                sel_c2 = c2 if idx == r2 else len(ln) + 1

        g = self.gw
        num_w = max(3, len(str(len(self.lines))))
        mark, mstyle = " ", Style(bgcolor=bg)
        if lno in self.errs:
            mark, mstyle = "✖", Style(color="#FF6B6B", bgcolor=bg, bold=True)
        elif is_exec:
            mark, mstyle = "▶", Style(color="#0F172A", bgcolor=GREEN, bold=True)
        elif is_last:
            mark, mstyle = "✓", Style(color=CYAN, bgcolor=bg, bold=True)
        elif lno in self.bps:
            mark, mstyle = "●", Style(color=CRIM_HI, bgcolor=bg, bold=True)

        pad_after = "  " if self.spacious_mode else " "
        segs = [
            Segment(mark, mstyle),
            Segment(f"{lno:>{num_w}}", Style(color=GOLD if is_exec else MUTE, bgcolor=bg, bold=is_exec)),
            Segment(" │" + pad_after, Style(color=GREEN if is_exec else LINE, bgcolor=bg)),
        ]
        cw = max(1, w - g)
        keys = highlight(ln)
        vis = ln[self.left:self.left + cw]
        cur = self.col - self.left if (idx == self.row and self.has_focus and self.blink) else -1
        run, rs = "", None
        for i, ch in enumerate(vis):
            col_abs = self.left + i
            in_sel = (sel_c1 <= col_abs < sel_c2)
            k = keys[col_abs]
            if in_sel:
                st = Style(color="#FFFFFF", bgcolor="#1D4ED8", bold=True if self.bold_mode else None)
            else:
                st = SYN[k] + Style(bgcolor=bg, bold=True if self.bold_mode else None)
                if is_exec and k == "plain":
                    st = st + Style(color=GOLD_HI)
            if i == cur:
                st = Style(color="#0F172A", bgcolor=GOLD, bold=True)
            if st != rs:
                if run:
                    segs.append(Segment(run, rs))
                run, rs = "", st
            run += ch
        if run:
            segs.append(Segment(run, rs))
        if cur >= len(vis) >= 0 and cur < cw:
            segs.append(Segment(" " * (cur - len(vis)), Style(bgcolor=bg)))
            segs.append(Segment(" ", Style(bgcolor=GOLD)))
        if lno in self.errs and w - g - len(vis) > 6:
            segs.append(Segment("  ← " + self.errs[lno][:max(0, cw - len(vis) - 6)], Style(color="#FF6B6B", bgcolor=bg, italic=True)))
        end_bg = "#1D4ED8" if (sel_c1 >= 0 and sel_c2 > len(ln)) else bg
        return Strip(segs).adjust_cell_length(w, Style(bgcolor=end_bg))


class Panel(Widget):
    DEFAULT_CSS = "Panel { background: #0F172A; }"

    def render(self):
        return self.build()

    def build(self):
        return Text("")


def _fl(app, key, base=TEXT, hot=GOLD):
    f = app.flash.get(key, 0)
    return Style(color=blend(base, hot, f / FLASH), bold=f > 0)


class RegPanel(Panel):
    """Tall 3D Bevel Registers Panel with pixel-aligned columns, 30 FPS glow decay + 8-bit A LEDs."""
    def build(self):
        app, c = self.app, self.app.m.cpu
        t = Text()

        def row_single(name, key, v):
            t.append(f" {name:<4} ", Style(color=DIM, italic=True))
            t.append("  ")
            t.append(f"{v:02X}", _fl(app, key))
            t.append("  \n")

        def row_pair(name, k1, v1, k2, v2):
            t.append(f" {name:<4} ", Style(color=DIM, italic=True))
            t.append(f"{v1:02X}", _fl(app, k1))
            t.append("  ")
            t.append(f"{v2:02X}", _fl(app, k2))
            t.append("\n")

        row_single("A", "A", c.A)
        row_pair("BC", "B", c.B, "C", c.C)
        row_pair("DE", "D", c.D, "E", c.E)
        row_pair("HL", "H", c.H, "L", c.L)
        row_pair("PSW", "PSW", (c.psw >> 8) & 0xFF, "PSWl", c.psw & 0xFF)
        row_pair("PC", "PC", c.PC >> 8, "PCl", c.PC & 255)
        row_pair("SP", "SP", c.SP >> 8, "SPl", c.SP & 255)
        row_single("Int", "Int", c.intr)
        b = f"{c.A:08b}"
        t.append(" A ", Style(color=DIM, italic=True))
        for i, ch in enumerate(b):
            t.append("●" if ch == "1" else "·", Style(color=GREEN if ch == "1" else MUTE, bold=ch == "1"))
            if i == 3:
                t.append(" ")
        t.append(f" {c.A:3d}", Style(color=CYAN))
        return t


class FlagPanel(Panel):
    """Tall 3D Bevel Flags Panel with glowing LED indicators."""
    def build(self):
        app, c = self.app, self.app.m.cpu
        t = Text()
        for label, key, v in (("S", "S", c.S), ("Z", "Z", c.Z), ("AC", "AC", c.AC), ("P", "P", c.P), ("C", "CY", c.CY)):
            f = app.flash.get(key, 0)
            col = blend(GREEN if v else MUTE, "#FFFFFF", f / FLASH) if f else (GREEN if v else DIM)
            t.append(f" {label:<2} ", Style(color=DIM, italic=True))
            t.append(("● " if v else "○ ") + str(v) + "\n", Style(color=col, bold=bool(v)))
        return t


class DataPath(Panel):
    """Animated 30 FPS Fetch → Decode → Execute → Write-Back pipeline with travelling ◆ packet."""
    STAGES = ("FETCH", "DECODE", "EXECUTE", "WRITE-BACK")
    T = 18

    def build(self):
        app = self.app
        si, t = app.last, app.dp_t
        w = max(44, self.size.width)
        out = Text()
        stage = 4 if si is None else min(3, t * 4 // self.T) if t < self.T else 3
        out.append(" ")
        for i, s in enumerate(self.STAGES):
            if si is not None and i == stage and t < self.T:
                out.append(f" {s} ", Style(color="#0F172A", bgcolor=GOLD, bold=True))
            elif si is not None and i <= stage:
                out.append(f" {s} ", Style(color=CYAN, bold=True))
            else:
                out.append(f" {s} ", Style(color=MUTE))
            out.append(" ▸ " if i < 3 else "", Style(color=MUTE))
        out.append(f"  [{app.speed_label}]  Steps:{app.m.steps}", Style(color=DIM))
        out.append("\n")

        bus = max(18, min(48, w - 42))
        if si is None:
            pos = (app.dp_frame // 2) % (bus + 8) - 4
            line = Text(" ")
            line.append("MEM ", Style(color=CYAN, bold=True))
            for i in range(bus):
                d = abs(i - pos)
                line.append("◆" if d == 0 else "━", Style(color=blend(GOLD, MUTE, d / 3)) if d < 3 else Style(color=MUTE))
            line.append(" CPU", Style(color=GREEN, bold=True))
            out.append_text(line)
            out.append(f"   {app.last_msg or app.idle_hint}", Style(color=CRIM_HI if app.m.status == "error" else DIM))
            return out

        raw = " ".join(f"{app.m.cpu.mem[(si.pc + i) & 0xFFFF]:02X}" for i in range(si.size))
        src, dst = si.src or "BUS", si.dst or "CPU"
        pos = int((min(max(t - 4, 0), 10) / 10) * (bus - 1))
        line = Text(f" {src:>4} ", Style(color=CYAN, bold=True))
        for i in range(bus):
            on = (t < self.T and abs(i - pos) < 1)
            trail = (t < self.T and 0 < pos - i <= 4)
            line.append("◆" if on else "━", Style(color=GOLD_HI if on else (GREEN if trail else MUTE)))
        line.append(f" {dst:<4}  ", Style(color=PURPLE, bold=True))
        mn, _, ops = si.text.partition(" ")
        line.append(f"{si.pc:04X}H ", Style(color=GOLD, bold=True))
        line.append(f"[{raw:<8}] ", Style(color=DIM))
        line.append(f"{mn} ", Style(color=CRIM_HI, bold=True))
        line.append(ops, Style(color=TEXT))
        if si.kind == "branch":
            line.append(" " + ("→ TAKEN" if si.taken else "→ NOT TAKEN"), Style(color=GREEN if si.taken else DIM, bold=si.taken))
        out.append_text(line)
        out.append("\n ")
        shown = False
        for n, (o, v) in si.regs.items():
            ww = 4 if n in ("SP", "PC") else 2
            out.append(f"{n}:{o:0{ww}X}→", Style(color=DIM))
            out.append(f"{v:0{ww}X}  ", Style(color=GOLD, bold=True))
            shown = True
        for n, (o, v) in si.flags.items():
            out.append(f"{n}:{o}→{v}  ", Style(color=GREEN, bold=True))
            shown = True
        for a, o, v in si.mem[:3]:
            out.append(f"[{a:04X}]:{o:02X}→{v:02X}  ", Style(color=ORANGE, bold=True))
            shown = True
        for p, v in si.io:
            out.append(f"PORT[{p:02X}]←{v:02X}  ", Style(color=CYAN, bold=True))
            shown = True
        if not shown:
            out.append(app.last_msg or "no register/flag change", Style(color=DIM, italic=True))
        return out


class MemView(Panel):
    """Memory / I/O inspector supporting both Hex+ASCII Grid (demo.py) and GNUSim8085 Table view."""
    can_focus = True
    ports = False

    def __init__(self, **kw):
        super().__init__(**kw)
        self.base = 0x0000
        self.mode = "hex"  # "hex" (Hex+ASCII) or "table" (GNUSim8085 Address/Dec/Data)

    def _sync_input(self):
        if self.ports:
            return
        try:
            inp = self.app.q("#mem-goto-in", Input)
            if not inp.has_focus:
                inp.value = f"{self.base:04X}H"
        except Exception:
            pass

    def _step_base(self, delta: int):
        if self.ports:
            return
        align = 0xFFF8 if self.mode == "hex" else 0xFFFF
        self.base = max(0, min(0xFF80, self.base + delta)) & align
        self._sync_input()
        self.refresh()

    def on_key(self, event: events.Key):
        if self.ports:
            return
        stride = 8 if self.mode == "hex" else 1
        step = {"pagedown": stride * 12, "pageup": -stride * 12, "down": stride, "up": -stride}.get(event.key)
        if step is not None:
            self._step_base(step)
            event.stop()

    def on_mouse_scroll_down(self, e):
        if not self.ports:
            self._step_base(8 if self.mode == "hex" else 2)
            e.stop()

    def on_mouse_scroll_up(self, e):
        if not self.ports:
            self._step_base(-8 if self.mode == "hex" else -2)
            e.stop()

    def build(self):
        app, c = self.app, self.app.m.cpu
        data = c.io if self.ports else c.mem
        pre = "io:" if self.ports else "m:"
        w = max(36, self.size.width)
        rows = max(4, self.size.height - 3)
        t = Text()
        marks = {} if self.ports else {c.PC: ("PC", GOLD), c.SP: ("SP", PURPLE), c.HL: ("HL", CYAN)}

        if not self.ports and self.mode == "table":
            t.append(" Address(Hex)  Address   Data (Hex/Dec)\n", Style(color=GOLD, bold=True))
            for r in range(rows):
                a = (self.base + r) & 0xFFFF
                v = data[a]
                f = app.flash.get(pre + str(a), 0)
                st_a = Style(color=CYAN, bold=True)
                st_d = Style(color=blend(TEXT if v else MUTE, ORANGE, f / FLASH), bold=f > 0 or bool(v))
                if a in marks:
                    st_d = Style(color="#0F172A", bgcolor=marks[a][1], bold=True)
                t.append(f"  {a:04X}H        ", st_a)
                t.append(f"{a:<8d}  ", Style(color=DIM))
                t.append(f"{v:02X}H ({v:3d})", st_d)
                if a in marks:
                    t.append(f" ◀{marks[a][0]}", Style(color=marks[a][1], bold=True))
                t.append("\n")
            t.append(" PgUp/PgDn page • ↑↓ row • scroll • follow writes", Style(color=MUTE, italic=True))
            return t

        cols = 8
        show_ascii = (not self.ports) and (w >= 40)
        hdr = (" ADDR  " if not self.ports else " PORT  ") + " ".join(f"{i:02X}" for i in range(cols))
        if show_ascii:
            hdr += "  ASCII"
        t.append(hdr + "\n", Style(color=GOLD, bold=True))
        for r in range(rows):
            a0 = ((self.base & 0xFFF8) + r * cols) & 0xFFFF if not self.ports else (r * cols) & 0xFF
            t.append(f" {a0:04X}  " if not self.ports else f"  {a0:02X}H  ", Style(color=GOLD if not self.ports else CYAN, bold=True))
            ascii_chars = []
            for i in range(cols):
                a = (a0 + i) & (255 if self.ports else 0xFFFF)
                v = data[a]
                f = app.flash.get(pre + str(a), 0)
                st = Style(color=blend(TEXT if v else MUTE, ORANGE, f / FLASH), bold=f > 0 or bool(v))
                if a in marks and not self.ports:
                    st = Style(color="#0F172A", bgcolor=marks[a][1], bold=True)
                t.append(f"{v:02X}", st)
                t.append(" ")
                ascii_chars.append(chr(v) if 32 <= v < 127 else "·")
            if show_ascii:
                t.append(" ")
                for ch in ascii_chars:
                    t.append(ch, Style(color=CYAN if ch != "·" else MUTE))
            t.append("\n")
        if not self.ports:
            t.append(" PgUp/PgDn page • ↑↓ line • scroll • follow writes", Style(color=MUTE, italic=True))
        return t


class PortView(MemView):
    ports = True


class StackView(Panel):
    def build(self):
        c = self.app.m.cpu
        t = Text()
        t.append(f" SP = {c.SP:04X}H\n\n", Style(color=GOLD, bold=True))
        for i in range(0, 16, 2):
            a = (c.SP + i) & 0xFFFF
            lo, hi = c.mem[a], c.mem[(a + 1) & 0xFFFF]
            f = self.app.flash.get(f"m:{a}", 0) + self.app.flash.get(f"m:{(a + 1) & 0xFFFF}", 0)
            t.append(f" {a:04X}H : ", Style(color=CYAN))
            t.append(f"{hi:02X}{lo:02X}H", Style(color=blend(TEXT, GOLD, min(1, f / FLASH)), bold=f > 0))
            t.append("  ◀ SP\n" if i == 0 else "\n", Style(color=PURPLE, bold=True))
        return t


class SymView(Panel):
    def build(self):
        app, p = self.app, self.app.m.prog
        t = Text()
        t.append(" SYMBOL        ADDR    KIND   BYTE\n", Style(color=GOLD, bold=True))
        if not p or not p.symbols:
            t.append("\n Labels & constants appear after Assemble (F5)\n", Style(color=MUTE, italic=True))
            return t
        for n, v in p.symbols.items():
            kind = p.kinds.get(n, "equ")
            t.append(f" {n:<13} ", Style(color=PURPLE, bold=True))
            t.append(f"{v & 0xFFFF:04X}H   ", Style(color=CYAN))
            t.append(f"{kind:<6} ", Style(color=DIM))
            t.append(f"{app.m.cpu.mem[v & 0xFFFF]:02X}H\n" if kind != "equ" else f"= {v}\n", Style(color=GREEN))
        return t


# =============================================================================
# 9. MODALS: SHIMMER SPLASH, 3D ERROR POPUP, FONT PICKER, LIBRARY PICKER
# =============================================================================
class Splash(ModalScreen[None]):
    """Shimmering 40 FPS CAT×8085 Wordmark + Animated 8085 CPU Bus Splash."""
    BINDINGS = [Binding("enter", "go", ""), Binding("escape", "go", ""), Binding("space", "go", "")]
    DEFAULT_CSS = """
    Splash { align: center middle; background: rgba(7, 11, 20, 0.94); }
    #splash-box { width: 74; max-width: 94%; height: auto; border: tall #38BDF8; background: #0F172A; padding: 1 2; align: center middle; }
    #logo { width: 100%; text-align: center; height: auto; }
    #splash-btn { width: 100%; height: 1; border: none; background: #16A34A; color: #FFFFFF; margin-top: 1; padding: 0; }
    #splash-btn:hover { background: #38BDF8; color: #0F172A; }
    """

    def __init__(self):
        super().__init__()
        self.f = 0

    def compose(self):
        with Vertical(id="splash-box"):
            yield Static("", id="logo")
            yield Button("▶ Start Coding  [Enter / Esc]", id="splash-btn")

    def on_mount(self):
        self.set_interval(1 / 35, self.tick)
        self.query_one("#splash-btn", Button).focus()

    def tick(self):
        self.f += 1
        W = len(WORDMARK[0])
        reveal = min(W, self.f * 3)
        t = Text()
        for r, row in enumerate(WORDMARK):
            for i, ch in enumerate(row):
                if i > reveal:
                    t.append(" ")
                    continue
                shimmer = max(0.0, 1 - abs(i - ((self.f * 2) % (W + 16)) + 6) / 10)
                base = blend(CYAN, GOLD, r / 6)
                t.append(ch, Style(color=blend(base, "#FFFFFF", shimmer * 0.85), bold=True))
            t.append("\n")
        waves = ["▸▸▸▸▸", "━▶━━▶", "══▶══", "─▸──▸", "▶▸▶▸▶"]
        w = waves[(self.f // 3) % len(waves)]
        t.append(f"\n  INTEL 8085 SIMULATOR IDE  ·  3D BEVEL + DATAPATH  ·  v{__version__}\n", Style(color=GOLD, bold=True))
        t.append(f"  [ CPU 8085 ]  {w}  [ A • BC • DE • HL ]  {w}  [ S Z AC P C ]\n", Style(color=GREEN, bold=True))
        t.append("  F5 Asm · F6 Run · F7 Step · F8 Over · F4 Stop · Ctrl+K AI · Ctrl+L Library · Ctrl+F Font", Style(color=DIM))
        self.query_one("#logo", Static).update(t)

    def action_go(self):
        self.dismiss(None)

    def on_button_pressed(self, _):
        self.dismiss(None)


class AlertModal(ModalScreen[None]):
    BINDINGS = [Binding("escape", "close", ""), Binding("enter", "close", "")]
    DEFAULT_CSS = """
    AlertModal { align: center middle; background: rgba(2, 6, 23, 0.80); }
    #alert-box { width: 64; max-width: 90%; height: auto; border: tall #EF4444; background: #0F172A; padding: 1 2; }
    #alert-box.warn { border: tall #FACC15; }
    #alert-title { text-style: bold; color: #EF4444; margin-bottom: 1; }
    #alert-title.warn { color: #FACC15; }
    #alert-body { color: #E2E8F0; margin-bottom: 1; }
    #alert-ok { width: 100%; height: 1; border: none; background: #EF4444; color: #FFFFFF; padding: 0; }
    #alert-ok.warn { background: #EAB308; color: #0F172A; }
    #alert-ok:hover { background: #38BDF8; color: #0F172A; }
    """

    def __init__(self, title: str, msg: str, severity: str = "error"):
        super().__init__()
        self._t, self._m, self._s = title, msg, severity

    def compose(self):
        w = "warn" if self._s == "warning" else ""
        with Vertical(id="alert-box", classes=w):
            yield Static(("⚠ " if w else "✖ ") + self._t, id="alert-title", classes=w)
            yield Static(self._m, id="alert-body")
            yield Button("OK  [Enter / Esc]", id="alert-ok", classes=w)

    def on_mount(self):
        self.query_one("#alert-ok", Button).focus()

    def on_button_pressed(self, _):
        self.dismiss(None)

    def action_close(self):
        self.dismiss(None)


class FontModal(ModalScreen):
    BINDINGS = [Binding("escape", "cancel", "")]
    DEFAULT_CSS = """
    FontModal { align: center middle; background: rgba(2, 6, 23, 0.82); }
    #font-dialog { width: 64; max-width: 92%; height: auto; border: tall #38BDF8; border-title-color: #FACC15; border-title-style: bold; background: #0F172A; padding: 1 2; }
    #font-search { height: 1; border: none; background: #020617; color: #E2E8F0; margin-bottom: 1; padding: 0 1; }
    #font-list { height: 8; border: tall #334155; background: #020617; margin-bottom: 1; }
    #font-preview { height: 4; border: tall #475569; background: #020617; padding: 0 1; margin-bottom: 1; }
    #font-note { height: auto; color: #94A3B8; margin-bottom: 1; }
    .font-row { height: 1; margin-bottom: 1; align-vertical: middle; }
    #font-size-in { width: 6; height: 1; border: none; background: #020617; color: #FACC15; margin-right: 1; padding: 0 1; }
    #f-dec, #f-inc { min-width: 3; width: 3; height: 1; border: none; background: #1E293B; color: #FACC15; margin-right: 1; padding: 0; }
    #f-dec:hover, #f-inc:hover { background: #38BDF8; color: #0F172A; }
    #fw-normal, #fw-bold, #fw-spacious { width: 1fr; min-width: 0; height: 1; border: none; background: #1E293B; color: #E2E8F0; margin-right: 1; padding: 0; }
    #fw-normal:hover, #fw-bold:hover, #fw-spacious:hover { background: #38BDF8; color: #0F172A; }
    #fw-normal.on, #fw-bold.on, #fw-spacious.on { background: #38BDF8; color: #0F172A; text-style: bold; }
    #font-actions { height: 1; margin-top: 1; }
    #font-apply { width: 1fr; min-width: 0; height: 1; border: none; background: #16A34A; color: #FFFFFF; margin-right: 1; padding: 0; }
    #font-cancel { width: 1fr; min-width: 0; height: 1; border: none; background: #334155; color: #F8FAFC; padding: 0; }
    #font-apply:hover, #font-cancel:hover { background: #38BDF8; color: #0F172A; }
    """

    def __init__(self, face: str, size: int, weight: str):
        super().__init__()
        self.sel_face, self.sel_size = face, max(9, min(14, int(size)))
        self.sel_weight = weight if weight in ("normal", "bold", "spacious") else "normal"

    def compose(self):
        dlg = Vertical(id="font-dialog")
        dlg.border_title = "Select Font & CAT×8085 IDE Style"
        with dlg:
            yield Input(placeholder="Search monospace fonts...", id="font-search")
            yield ListView(*[ListItem(Label(f"{n:<18} [dim]{d}[/]"), id=f"fnt-{i}") for i, (n, d) in enumerate(AVAILABLE_FONTS)], id="font-list")
            yield Static("", id="font-preview")
            yield Static("Terminal pt (9-14 safe limit) scales window; IDE Style updates ONLY code editor.", id="font-note")
            with Horizontal(classes="font-row"):
                yield Label("Terminal Size (9-14pt): ")
                yield Button("-", id="f-dec")
                yield Input(value=str(self.sel_size), id="font-size-in")
                yield Button("+", id="f-inc")
            with Horizontal(classes="font-row"):
                yield Label("IDE Style: ")
                yield Button("Normal", id="fw-normal", classes="on" if self.sel_weight == "normal" else "")
                yield Button("Bold", id="fw-bold", classes="on" if self.sel_weight == "bold" else "")
                yield Button("Spacious", id="fw-spacious", classes="on" if self.sel_weight == "spacious" else "")
            with Horizontal(id="font-actions"):
                yield Button("✓ Apply", id="font-apply")
                yield Button("Cancel [Esc]", id="font-cancel")

    def on_mount(self):
        lv = self.query_one("#font-list", ListView)
        for i, (n, _) in enumerate(AVAILABLE_FONTS):
            if n.lower() == self.sel_face.lower():
                lv.index = i
                break
        self._upd()

    def _upd(self):
        st = "bold " if self.sel_weight in ("bold", "spacious") else ""
        self.query_one("#font-preview", Static).update(
            f"[{st}#38BDF8]{self.sel_face} • {self.sel_size}pt  |  IDE: {self.sel_weight.upper()}[/]\n"
            f"[{st}#EF4444]MVI[/] [{st}#22C55E]A[/], [{st}#F472B6]3AH[/]  [italic #60A5FA]; Live 8085 syntax preview[/]"
        )

    def on_input_changed(self, e: Input.Changed):
        if e.input.id == "font-search":
            q = e.value.strip().lower()
            for i, (n, d) in enumerate(AVAILABLE_FONTS):
                self.query_one(f"#fnt-{i}", ListItem).display = (not q) or (q in n.lower()) or (q in d.lower())

    def on_list_view_highlighted(self, e: ListView.Highlighted):
        if e.item and e.item.id and e.item.id.startswith("fnt-"):
            self.sel_face = AVAILABLE_FONTS[int(e.item.id[4:])][0]
            self._upd()

    def on_button_pressed(self, e: Button.Pressed):
        b = e.button.id or ""
        if b == "f-dec":
            self.sel_size = max(9, self.sel_size - 1)
            self.query_one("#font-size-in", Input).value = str(self.sel_size)
            self._upd()
        elif b == "f-inc":
            self.sel_size = min(14, self.sel_size + 1)
            self.query_one("#font-size-in", Input).value = str(self.sel_size)
            self._upd()
        elif b in ("fw-normal", "fw-bold", "fw-spacious"):
            self.sel_weight = b[3:]
            for w in ("normal", "bold", "spacious"):
                btn = self.query_one(f"#fw-{w}", Button)
                if w == self.sel_weight:
                    btn.add_class("on")
                else:
                    btn.remove_class("on")
            self._upd()
        elif b == "font-apply":
            try:
                self.sel_size = max(9, min(14, int(self.query_one("#font-size-in", Input).value.strip())))
            except ValueError:
                pass
            self.dismiss((self.sel_face, self.sel_size, self.sel_weight))
        elif b == "font-cancel":
            self.dismiss(None)

    def action_cancel(self):
        self.dismiss(None)


class ListScreen(ModalScreen):
    DEFAULT_CSS = """
    ListScreen { align: center middle; background: rgba(2, 6, 23, 0.82); }
    ListScreen > Vertical { width: 82; max-width: 92%; height: 80%; background: #0F172A; border: tall #38BDF8; padding: 1 2; }
    ListScreen OptionList { height: 1fr; background: #020617; border: none; }
    ListScreen OptionList > .option-list--option-highlighted { background: #38BDF8; color: #0F172A; text-style: bold; }
    """

    def __init__(self, title, options):
        super().__init__()
        self._t, self._opts = title, options

    def compose(self):
        with Vertical():
            yield Static(Text(f" {self._t}  (Enter = typewriter load · Esc = close)", Style(color=GOLD, bold=True)))
            yield OptionList(*[Option(lab, id=oid) if oid else Option(Text(lab, Style(color=GOLD, bold=True)), disabled=True) for oid, lab in self._opts])

    def on_option_list_option_selected(self, e):
        self.dismiss(e.option.id)

    def on_key(self, e):
        if e.key == "escape":
            self.dismiss(None)


# =============================================================================
# 10. MAIN APPLICATION: CAT×8085 IDE v5.0
# =============================================================================
SPEEDS = [(1, "1/s"), (3, "3/s"), (8, "8/s"), (25, "25/s"), (0, "TURBO")]


class CAT8085App(App):
    TITLE = f"CAT×8085 IDE v{__version__}"
    CSS = """
    Screen { background: #070B14; color: #E2E8F0; }
    #toolbar { height: 3; background: #0F172A; border-bottom: tall #38BDF8; padding: 0 1; align-vertical: middle; }
    #toolbar Button { min-width: 6; height: 1; margin-right: 1; border: none; padding: 0 1; }
    #btn-asm { background: #0284C7; color: #FFFFFF; }
    #btn-step { background: #7C3AED; color: #FFFFFF; }
    #btn-run { background: #16A34A; color: #FFFFFF; }
    #btn-stop { background: #DC2626; color: #FFFFFF; }
    #btn-reset { background: #B45309; color: #FFFFFF; }
    #btn-speed { background: #1E293B; color: #FACC15; }
    #btn-font { background: #1E293B; color: #38BDF8; }
    #btn-save { background: #334155; color: #F8FAFC; }
    #btn-gnusim { background: #0D9488; color: #FFFFFF; }

    #workspace { height: 1fr; }

    /* LEFT HARDWARE COLUMN — Tall 3D Bevel Cards */
    #left-panel { width: 38; border-right: tall #1E293B; background: #0B1120; padding: 1 1 0 1; }
    #reg-flag-row { height: 11; margin-bottom: 1; }
    #regs-box { width: 23; height: 11; border: tall #38BDF8; border-title-color: #38BDF8; border-title-style: bold; background: #0F172A; padding: 0; margin-right: 1; }
    #flags-box { width: 11; height: 11; border: tall #22C55E; border-title-color: #22C55E; border-title-style: bold; background: #0F172A; padding: 0; }
    .bevel-card { border: tall #475569; border-title-color: #FACC15; border-title-style: bold; background: #0F172A; padding: 0 1; margin-bottom: 1; height: auto; }
    .bevel-card:focus-within { border: tall #38BDF8; }
    .lbl-row { height: 1; color: #94A3B8; }
    .lbl-half { width: 1fr; text-align: center; color: #94A3B8; }
    .ctrl-row { height: 1; margin-bottom: 1; }
    .card-input { width: 1fr; min-width: 0; height: 1; border: none; background: #020617; color: #F472B6; padding: 0 1; }
    #dec-in, #io-port-in, #mem-addr-in { margin-right: 1; }
    #btn-io-dec, #btn-io-inc, #btn-mem-dec, #btn-mem-inc { min-width: 3; width: 3; height: 1; border: none; background: #1E293B; color: #FACC15; margin-right: 1; padding: 0; }
    #btn-io-dec:hover, #btn-io-inc:hover, #btn-mem-dec:hover, #btn-mem-inc:hover { background: #38BDF8; color: #0F172A; }
    #btn-to-hex, #btn-to-dec { width: 1fr; min-width: 0; height: 1; border: none; background: #1E293B; color: #E2E8F0; padding: 0; }
    #btn-to-hex { margin-right: 1; }
    #btn-to-hex:hover, #btn-to-dec:hover { background: #38BDF8; color: #0F172A; }
    #btn-set-io, #btn-set-mem { width: 100%; min-width: 0; height: 1; border: none; background: #1E293B; color: #38BDF8; padding: 0; }
    #btn-set-io:hover, #btn-set-mem:hover { background: #38BDF8; color: #0F172A; }
    #conv-bin-preview { color: #94A3B8; text-align: center; height: 1; }

    /* CENTER COLUMN — CATx8085 IDE + Animated Datapath + Bottom File/Load Bar */
    #center-panel { width: 1fr; background: #070B14; padding: 1 1 0 1; }
    #ide-frame { height: 1fr; border: tall #38BDF8; border-title-color: #FACC15; border-title-style: bold; background: #020617; margin-bottom: 1; }
    #ide-frame:focus-within { border: tall #22C55E; }
    #ide-frame.locked { border: tall #22C55E; border-title-color: #22C55E; }
    CodeEditor { height: 1fr; width: 100%; }
    #dp { height: 5; border: tall #38BDF8; border-title-color: #38BDF8; border-title-style: bold; background: #0B1120; margin-bottom: 1; }
    #editor-bar { height: 3; background: #0F172A; border: tall #334155; padding: 0 1; align-vertical: middle; }
    #load-addr-input { width: 8; height: 1; border: none; background: #020617; color: #22C55E; margin-right: 1; padding: 0 1; }
    #file-input { width: 1fr; height: 1; border: none; background: #020617; color: #38BDF8; margin-right: 1; padding: 0 1; }
    #btn-open { min-width: 6; height: 1; border: none; background: #1E293B; color: #E2E8F0; padding: 0 1; }
    #btn-open:hover { background: #38BDF8; color: #0F172A; }
    #cmdbar { display: none; height: 1; border: none; background: #1E1B4B; color: #FACC15; padding: 0 1; margin-top: 1; }

    /* RIGHT COLUMN — 5 Authentic Tabs + 3D Bevel KeyPad + Trace Log */
    #right-panel { width: 46; border-left: tall #1E293B; background: #0B1120; padding: 1 1 0 1; }
    #right-tabs { height: 2fr; }
    #kp-filter-row { height: 1; padding: 0; margin-bottom: 1; }
    #kp-filter-row Button { width: 1fr; min-width: 0; height: 1; border: none; background: #1E293B; color: #E2E8F0; margin-right: 1; padding: 0; }
    #kp-filter-row Button:hover { background: #38BDF8; color: #0F172A; }
    #kp-filter-row Button.kp-active { background: #38BDF8; color: #0F172A; text-style: bold; }
    #kp-help { height: 1; padding: 0 1; background: #0F172A; color: #FACC15; border: none; margin-bottom: 1; }
    #kp-scroll { height: 1fr; padding: 0; overflow-x: hidden; scrollbar-size: 1 0; scrollbar-color: #38BDF8; scrollbar-background: #0F172A; }
    #kp-scroll .kp-row { height: 3; width: 100%; margin: 0; padding: 0; }
    #kp-scroll Button.kp-key { width: 1fr; min-width: 0; height: 3; background: #131C31; border: tall #334155; padding: 0; margin: 0; text-style: bold; }
    #kp-scroll Button.kp-DATA { color: #7DD3FC; border: tall #0284C7; }
    #kp-scroll Button.kp-ALU  { color: #FCA5A5; border: tall #B91C1C; }
    #kp-scroll Button.kp-JUMP { color: #D8B4FE; border: tall #7E22CE; }
    #kp-scroll Button.kp-SYS  { color: #86EFAC; border: tall #15803D; }
    #kp-scroll Button.kp-key:hover { background: #38BDF8; color: #0F172A; border: tall #FACC15; }
    #kp-scroll .kp-spacer { width: 1fr; min-width: 0; height: 3; margin: 0; }
    #mem-search-row { height: 3; background: #0F172A; border: tall #334155; padding: 0 1; margin-bottom: 1; align-vertical: middle; }
    #mem-search-row:focus-within { border: tall #38BDF8; }
    #mem-start-lbl { width: 6; color: #94A3B8; text-style: bold; }
    #mem-goto-in { width: 1fr; min-width: 10; height: 1; border: none; background: #020617; color: #38BDF8; padding: 0 1; margin-right: 1; }
    #btn-mem-goto { width: 6; min-width: 6; height: 1; border: none; background: #0284C7; color: #FFFFFF; padding: 0; }
    #btn-mem-goto:hover { background: #38BDF8; color: #0F172A; }
    #mem-quick-row { height: 1; padding: 0 1; margin-bottom: 1; }
    #mem-quick-row Button { width: 1fr; min-width: 0; height: 1; border: none; background: #1E293B; color: #E2E8F0; margin-right: 1; padding: 0; }
    #mem-quick-row Button:hover { background: #38BDF8; color: #0F172A; }
    #btn-mem-mode { background: #334155; color: #FACC15; margin-right: 0; }
    MemView, PortView, StackView, SymView { height: 1fr; padding: 0 1; }
    #log-box { height: 9; border: tall #38BDF8; border-title-color: #FACC15; border-title-style: bold; background: #020617; padding: 0 1; margin-top: 1; overflow-x: hidden; scrollbar-size: 1 0; scrollbar-color: #38BDF8; scrollbar-background: #0F172A; }
    """

    BINDINGS = [
        Binding("f5", "assemble", "Assemble", show=False),
        Binding("f6", "run_anim", "Run", show=False),
        Binding("f7", "step_in", "Step In", show=False),
        Binding("f8", "step_over", "Step Over", show=False),
        Binding("f9", "step_out", "Step Out", show=False),
        Binding("f4", "stop_exec", "Stop", show=False),
        Binding("ctrl+b", "toggle_bp", "Breakpoint", show=False),
        Binding("ctrl+r", "reset_regs", "Reset", show=False),
        Binding("ctrl+k", "open_cmd", "AI Bar", show=False),
        Binding("ctrl+f", "open_font", "Font", show=False),
        Binding("f11", "toggle_zen", "Zoom", show=False),
        Binding("ctrl+s", "save_file", "Save", show=False),
        Binding("escape", "escape", "Stop/Close", show=False),
        Binding("ctrl+q", "quit", "Quit", show=False),
    ]

    def __init__(self, path: str | None = None, splash: bool = True):
        super().__init__()
        self.m = Machine()
        self.m.cpu.PC = 0x4200
        self.path = path or "untitled.asm"
        self.splash = splash
        self.flash: dict = {}
        self.last: StepInfo | None = None
        self.dp_t = self.dp_frame = 0
        self.last_msg = ""
        self.idle_hint = "F5 Asm · F6 Run · F7 Step · Ctrl+K Cmd · Ctrl+F Font"
        self.speed_idx = 1
        self.running = False
        self.stepping = False
        self.assembled_src: str | None = None
        self.assembled_origin = 0x4200
        self.task_id: int | None = None
        self.agent_spec = ""
        self._acc = 0.0
        self._skip_bp = True
        self._ttimer = None
        self._need_regs = True
        self.zen_mode = False
        self.font_face, self.font_size, self.font_weight = load_saved_font_prefs()

    @property
    def speed_label(self) -> str:
        return SPEEDS[self.speed_idx][1]

    def compose(self) -> ComposeResult:
        with Horizontal(id="toolbar"):
            yield Button("⚙ Asm", id="btn-asm")
            yield Button("⏭ Step", id="btn-step")
            yield Button("▶ Run", id="btn-run")
            yield Button("■ Stop", id="btn-stop")
            yield Button("↺ Reset", id="btn-reset")
            yield Button(f"Spd:{self.speed_label}", id="btn-speed")
            yield Button("Aa Font", id="btn-font")
            yield Button("💾 Save", id="btn-save")
            yield Button("🖥 GNUSim", id="btn-gnusim")

        with Horizontal(id="workspace"):
            with VerticalScroll(id="left-panel"):
                with Horizontal(id="reg-flag-row"):
                    r = RegPanel(id="regs-box")
                    r.border_title = "Registers"
                    yield r
                    f = FlagPanel(id="flags-box")
                    f.border_title = "Flag"
                    yield f

                c_card = Vertical(classes="bevel-card")
                c_card.border_title = "Decimal - Hex Conversion"
                with c_card:
                    with Horizontal(classes="lbl-row"):
                        yield Label("Decimal", classes="lbl-half")
                        yield Label("Hex", classes="lbl-half")
                    with Horizontal(classes="ctrl-row"):
                        yield Input(value="0", placeholder="Dec", id="dec-in", classes="card-input")
                        yield Input(value="00", placeholder="Hex", id="hex-in", classes="card-input")
                    with Horizontal(classes="ctrl-row"):
                        yield Button("→ To Hex", id="btn-to-hex")
                        yield Button("← To Dec", id="btn-to-dec")
                    yield Static("BIN: 0000 0000b • P=1 (EVEN)", id="conv-bin-preview")

                io_card = Vertical(classes="bevel-card")
                io_card.border_title = "I/O Ports"
                with io_card:
                    with Horizontal(classes="ctrl-row"):
                        yield Input(value="00", placeholder="Port", id="io-port-in", classes="card-input")
                        yield Button("-", id="btn-io-dec")
                        yield Button("+", id="btn-io-inc")
                        yield Input(value="00", placeholder="Val", id="io-val-in", classes="card-input")
                    yield Button("↻ Update Port Value", id="btn-set-io")

                mem_card = Vertical(classes="bevel-card")
                mem_card.border_title = "Memory"
                with mem_card:
                    with Horizontal(classes="ctrl-row"):
                        yield Input(value="0000", placeholder="Addr", id="mem-addr-in", classes="card-input")
                        yield Button("-", id="btn-mem-dec")
                        yield Button("+", id="btn-mem-inc")
                        yield Input(value="00", placeholder="Val", id="mem-val-in", classes="card-input")
                    yield Button("↻ Update Memory", id="btn-set-mem")

            with Vertical(id="center-panel"):
                ide = Vertical(id="ide-frame")
                ide.border_title = "CAT×8085 IDE"
                with ide:
                    yield CodeEditor(id="editor")
                dp = DataPath(id="dp")
                dp.border_title = "8085 Datapath Pipeline"
                yield dp
                with Horizontal(id="editor-bar"):
                    yield Label("Load me at: ")
                    yield Input(value="4200H", id="load-addr-input")
                    yield Label("File: ")
                    yield Input(value=self.path, id="file-input")
                    yield Button("Open", id="btn-open")
                yield Input(id="cmdbar", placeholder="mem 2000H=45H · goto 4200H · ask <question> · reset")

            with Vertical(id="right-panel"):
                with TabbedContent(id="right-tabs", initial="tab-keypad"):
                    with TabPane("Data", id="tab-data"):
                        yield SymView(id="symv")
                    with TabPane("Stack", id="tab-stack"):
                        yield StackView(id="stackv")
                    with TabPane("KeyPad", id="tab-keypad"):
                        with Horizontal(id="kp-filter-row"):
                            yield Button("All", id="kpf-ALL", classes="kp-active")
                            yield Button("Data", id="kpf-DATA")
                            yield Button("ALU", id="kpf-ALU")
                            yield Button("Jump", id="kpf-JUMP")
                            yield Button("Sys", id="kpf-SYS")
                        yield Static("Click any 3D keycap to insert  (Cyan=Data Red=ALU Purple=Jump Green=Sys)", id="kp-help")
                        yield VerticalScroll(id="kp-scroll")
                    with TabPane("Memory", id="tab-mem"):
                        with Horizontal(id="mem-search-row"):
                            yield Label("Start", id="mem-start-lbl")
                            yield Input(value="0000H", placeholder="Hex addr (0000H..FFFFH)", id="mem-goto-in")
                            yield Button("OK", id="btn-mem-goto")
                        with Horizontal(id="mem-quick-row"):
                            yield Button("0000", id="btn-m0000")
                            yield Button("2000", id="btn-m2000")
                            yield Button("4200", id="btn-m4200")
                            yield Button("▲", id="btn-mprev")
                            yield Button("▼", id="btn-mnext")
                            yield Button("Table", id="btn-mem-mode")
                        yield MemView(id="memv")
                    with TabPane("I/O", id="tab-io"):
                        yield PortView(id="portv")
                log_box = RichLog(id="log-box", highlight=True, markup=True, wrap=True, min_width=0)
                log_box.border_title = "Assembler & Trace Log"
                yield log_box

    def q(self, sel, typ=None):
        base = self.screen_stack[0]
        return base.query_one(sel, typ) if typ else base.query_one(sel)

    def _populate_keypad(self, cat: str = "ALL"):
        scroll = self.q("#kp-scroll", VerticalScroll)
        scroll.remove_children()
        mnems = [m for m in sorted(MNEMONICS) if cat == "ALL" or op_category(m) == cat]
        rows = []
        for i in range(0, len(mnems), 4):
            chunk = mnems[i:i + 4]
            ws: list = []
            for mn in chunk:
                b = Button(mn, id=f"kp-{mn}", classes=f"kp-key kp-{op_category(mn)}")
                b.tooltip = SUMMARY.get(mn, mn)
                ws.append(b)
            while len(ws) < 4:
                ws.append(Static("", classes="kp-spacer"))
            rows.append(Horizontal(*ws, classes="kp-row"))
        if rows:
            scroll.mount(*rows)

    def on_mount(self):
        self.editor: CodeEditor = self.q("#editor", CodeEditor)
        self.editor.on_change = self._edited
        self.editor.on_edit_unlock = self._unlock_from_edit
        self.editor.bold_mode = self.font_weight in ("bold", "spacious")
        self.editor.spacious_mode = self.font_weight == "spacious"
        self._populate_keypad("ALL")
        if self.path != "untitled.asm" and Path(self.path).is_file():
            self.editor.set_text(Path(self.path).read_text(encoding="utf-8"))
        else:
            self.editor.set_text(TEMPLATE)
        self.set_interval(1 / 30, self._frame)
        self.set_msg("Ready — F5 Assemble, F6 Run, F7 Step-by-Step, Ctrl+F Font", "ok")
        self.editor.focus()
        if self.splash:
            self.push_screen(Splash())

    def on_resize(self, event):
        try:
            w = event.size.width
            left, right = self.q("#left-panel"), self.q("#right-panel")
            if w < 110:
                left.styles.width, right.styles.width = 34, 36
            elif w < 140:
                left.styles.width, right.styles.width = 38, 44
            else:
                left.styles.width, right.styles.width = 38, 48
        except Exception:
            pass

    def set_msg(self, text: str, level: str = "ok", row: bool = True):
        self.last_msg = text
        if row:
            col = {"ok": "#22C55E", "warn": "#FACC15", "error": "#EF4444"}.get(level, "#E2E8F0")
            self.q("#log-box", RichLog).write(Text.from_markup(f"[{col}]{text}[/]"), expand=True)

    def _popup(self, title: str, msg: str, severity: str = "error"):
        self.push_screen(AlertModal(title, msg, severity=severity))

    def _set_locked(self, locked: bool, label: str = "RUNNING"):
        self.editor.read_only = locked
        frame = self.q("#ide-frame")
        if locked:
            frame.add_class("locked")
            frame.border_title = f"CAT×8085 IDE  [▶ {label} — Type to Edit]"
        else:
            frame.remove_class("locked")
            frame.border_title = "CAT×8085 IDE"

    def _unlock_from_edit(self):
        if self.running or self.stepping:
            self.action_stop_exec(quiet=True)
            self.set_msg("Execution stopped — editor unlocked for editing.", "warn", row=False)

    def _edited(self):
        self.editor.errs = {}
        if self.assembled_src != self.editor.text:
            self.editor.exec_line = None
            self.editor.last_exec_line = None
            if not self.editor.text.strip():
                self.m.reset("registers")
                self.m.prog = None
                self.last = None
                self._need_regs = True

    # ---- 30 FPS Animation Engine ----------------------------------------------
    def _frame(self):
        self.dp_frame += 1
        if self.last is not None:
            self.dp_t += 1
        changed = False
        if self.flash:
            for k in list(self.flash):
                self.flash[k] -= 1
                if self.flash[k] <= 0:
                    del self.flash[k]
            changed = True
        if self.running:
            self._run_tick()
            changed = True
        self.editor.exec_t = self.dp_frame
        if self.dp_frame % 15 == 0:
            self.editor.blink = not self.editor.blink
            self.editor.refresh()
        elif self.editor.exec_line and self.dp_frame % 6 == 0:
            self.editor.refresh()
        self.q("#dp").refresh()
        if changed or self._need_regs:
            self._need_regs = False
            self.q("#regs-box").refresh()
            self.q("#flags-box").refresh()
            active = self.q("#right-tabs", TabbedContent).active
            view = {"tab-stack": "#stackv", "tab-mem": "#memv", "tab-io": "#portv", "tab-data": "#symv"}.get(active)
            if view:
                self.q(view).refresh()

    # ---- Assemble, Step, Animated Run -----------------------------------------
    def _load_addr(self) -> int:
        raw = self.q("#load-addr-input", Input).value.strip() or "4200H"
        val = parse_hex_flexible(raw)
        if not (0 <= val <= 0xFFFF):
            raise ValueError("Address must be 0000H..FFFFH")
        return val

    def _needs_asm(self) -> bool:
        try:
            org = self._load_addr()
        except ValueError:
            return True
        return self.m.prog is None or self.assembled_src != self.editor.text or self.assembled_origin != org

    def action_assemble(self, show_popup: bool = True) -> bool:
        self.action_stop_exec(quiet=True)
        try:
            origin = self._load_addr()
        except ValueError as e:
            self.m.reset("registers")
            self.m.prog = None
            self._need_regs = True
            if show_popup:
                self._popup("Invalid Load Address", str(e))
            return False

        src = self.editor.text
        if not src.strip():
            self.m.reset("registers")
            self.m.prog = None
            self.last = None
            self.editor.exec_line = None
            self._need_regs = True
            self.set_msg("Empty code — previous output cleared.", "error")
            if show_popup:
                self._popup("Empty Code", "Code editor is empty. Previous register & flag outputs have been cleared.")
            return False

        prog = assemble(src, origin, strict=True)
        self.editor.errs = {d.line: d.msg for d in prog.errors if d.line}
        if not prog.ok:
            self.m.reset("registers")
            self.m.prog = None
            self.last = None
            self.editor.exec_line = None
            self._need_regs = True
            errs = [f"Line {d.line}: {d.msg}" for d in prog.errors[:8]]
            for msg in errs:
                self.set_msg(msg, "error")
            self.editor.refresh()
            if show_popup:
                self._popup("Syntax / Assembly Error", "\n".join(errs))
            return False

        self.m.breakpoints = set(self.editor.bps)
        self.m.reset("registers")
        self.m.load(prog)
        self.assembled_src, self.assembled_origin = src, origin
        self.last = None
        self.editor.exec_line = None
        self.editor.last_exec_line = None
        for a in list(prog.bytes)[:256]:
            self.flash[f"m:{a}"] = FLASH
        self._need_regs = True
        self.set_msg(f"OK | Assembled {len(prog.bytes)}B @ {origin:04X}H", "ok")
        if show_popup and not prog.has_hlt:
            self.set_msg("WARN | No HLT instruction — will stop at end of code with partial output.", "warn")
            self._popup("Missing HLT Instruction", "Program assembled without HLT.\n\nExecution will stop at the end of your code and display the partial register & flag output.", severity="warning")
        self.editor.refresh()
        return True

    def _after_step(self, si: StepInfo | None):
        if si is not None:
            for n in si.regs:
                self.flash[n] = FLASH
                if n in ("PC", "SP"):
                    self.flash[n + "l"] = FLASH
            for n in si.flags:
                self.flash[n] = FLASH
                self.flash["F"] = FLASH
            if "A" in si.regs:
                self.flash["F"] = FLASH
            for a, _, _ in si.mem:
                self.flash[f"m:{a}"] = FLASH
                self.q("#memv", MemView).base = a & 0xFFF8
            for p, _ in si.io:
                self.flash[f"io:{p}"] = FLASH
            self.last, self.dp_t = si, 0
            ln = self.m.prog.addr_line.get(si.pc) if self.m.prog else None
            self.editor.last_exec_line = ln
            if si.text != "END (NO HLT)":
                self.set_msg(f"L{ln or '?'} | {si.text}", "ok")

        self._need_regs = True
        if self.m.cpu.halted:
            self.running = False
            self.stepping = False
            self._set_locked(False)
            self.editor.exec_line = None
            self.editor.refresh()
            if self.m.hit_end_without_hlt:
                c = self.m.cpu
                self.set_msg(self.m.message, "warn")
                self._popup(
                    "Missing HLT Instruction (Partial Output)",
                    f"Reached end of code @ {c.PC:04X}H without HLT.\n\n"
                    f"Partial output: A={c.A:02X}H B={c.B:02X}H C={c.C:02X}H  S={c.S} Z={c.Z} AC={c.AC} P={c.P} C={c.CY}",
                    severity="warning",
                )
            else:
                c = self.m.cpu
                self.set_msg(f"✓ HLT | A={c.A:02X}H B={c.B:02X}H C={c.C:02X}H PC={c.PC:04X}H ({self.m.steps} steps)", "ok")
        else:
            nxt = self.m.current_line()
            self.editor.exec_line = nxt
            if nxt:
                self.editor.scroll_to_line(nxt)
            self.editor.refresh()

    def _run_tick(self):
        c, m = self.m.cpu, self.m
        ips = SPEEDS[self.speed_idx][0]
        bps = m.bp_addrs()
        n = 500 if ips == 0 else None
        if n is None:
            self._acc += ips / 30
            n = int(self._acc)
            self._acc -= n
        for i in range(n):
            if c.PC in bps and not self._skip_bp:
                self.running = False
                self._set_locked(True, "BREAKPOINT")
                self.set_msg(f"Breakpoint at line {m.prog.addr_line.get(c.PC)}", "warn")
                return
            self._skip_bp = False
            si = m.step(info=(ips <= 25 or i == n - 1))
            if c.halted:
                self._after_step(si)
                return
            if si is not None and ips <= 25:
                self._after_step(si)

    def action_step_in(self):
        if self.running:
            return
        if self._needs_asm() or self.m.cpu.halted or self.m.hit_end_without_hlt:
            if not self.action_assemble(show_popup=True):
                return
            self.stepping = True
            self._set_locked(True, "STEPPING")
            ln = self.m.current_line()
            self.editor.exec_line = ln
            if ln:
                self.editor.scroll_to_line(ln)
            self.set_msg(f"Step ready on L{ln} — press Step [F7] to execute", "ok")
            self.editor.refresh()
            return
        if not self.stepping:
            self.stepping = True
            self._set_locked(True, "STEPPING")
            ln = self.m.current_line()
            self.editor.exec_line = ln
            if ln:
                self.editor.scroll_to_line(ln)
            self.editor.refresh()
            return
        self._after_step(self.m.step(info=True))

    def action_run_anim(self):
        if self.running:
            self.action_stop_exec()
            return
        if self._needs_asm() or self.m.cpu.halted or self.m.hit_end_without_hlt:
            if not self.action_assemble(show_popup=True):
                return
        self.m.breakpoints = set(self.editor.bps)
        self.running, self.stepping, self._skip_bp, self._acc = True, True, True, 0.0
        self._set_locked(True, "RUNNING")
        ln = self.m.current_line()
        self.editor.exec_line = ln
        if ln:
            self.editor.scroll_to_line(ln)
        self.set_msg(f"Running line-by-line ({self.speed_label})...", "ok")
        self.editor.refresh()

    def action_step_over(self):
        if not self.running and not self._needs_asm():
            self.m.step_over()
            self._after_step(None)

    def action_step_out(self):
        if not self.running and not self._needs_asm():
            self.m.step_out()
            self._after_step(None)

    def action_stop_exec(self, quiet: bool = False):
        if self.running or self.stepping:
            self.running = False
            self.stepping = False
            self._set_locked(False)
            self.editor.exec_line = None
            self.editor.refresh()
            if not quiet:
                self.set_msg("Stopped — editor unlocked.", "warn")

    def action_reset_regs(self):
        self.action_stop_exec(quiet=True)
        self.m.reset("registers")
        self.last = None
        self.editor.last_exec_line = None
        self._need_regs = True
        self.set_msg("Registers & Flags reset to 00H / 0 (SP=FFFFH).", "warn")

    def bp_changed(self):
        self.m.breakpoints = set(self.editor.bps)

    def action_toggle_bp(self):
        on = self.editor.toggle_breakpoint()
        self.bp_changed()
        self.set_msg(f"Breakpoint {'set' if on else 'cleared'} on L{self.editor.row + 1}", "ok")

    def action_toggle_zen(self):
        self.zen_mode = not self.zen_mode
        self.q("#left-panel").display = not self.zen_mode
        self.q("#right-panel").display = not self.zen_mode

    def action_escape(self):
        bar = self.q("#cmdbar", Input)
        if bar.display:
            bar.display = False
            self.editor.focus()
        elif self.running or self.stepping:
            self.action_stop_exec()

    def action_open_cmd(self):
        bar = self.q("#cmdbar", Input)
        bar.display = True
        bar.value = ""
        bar.focus()

    def action_open_font(self):
        def _cb(res):
            if not res:
                return
            old = (self.font_face, self.font_size)
            self.font_face, self.font_size, self.font_weight = res
            self.editor.bold_mode = self.font_weight in ("bold", "spacious")
            self.editor.spacious_mode = self.font_weight == "spacious"
            self.editor.refresh()
            if (self.font_face, self.font_size) != old:
                ok, msg = apply_terminal_font(self.font_face, self.font_size, "bold" if self.font_weight == "bold" else "normal")
                self.set_msg(msg, "ok" if ok else "warn")
            else:
                self.set_msg(f"IDE Style updated to {self.font_weight}", "ok")

        self.push_screen(FontModal(self.font_face, self.font_size, self.font_weight), _cb)

    def action_open_library(self):
        opts = [(None, "─ Practical 12 Worked Examples ─")] + [(f"ex:{n}", f" EX{n:<2}  {e['title']}") for n, e in EXAMPLES.items()]
        opts += [(None, "─ Practical 12 Tasks (Verified) ─")] + [(f"task:{n}", f" T{n:02d}  {t['title']}") for n, t in TASKS.items()]

        def _cb(sel):
            if not sel:
                return
            k, n = sel.split(":")
            self._load_library_item(k, int(n))

        self.push_screen(ListScreen("Practical 12 Library", opts), _cb)

    def _load_library_item(self, kind: str, n: int):
        if kind == "ex":
            self.task_id = None
            self.animate_load(EXAMPLES[n]["src"])
            self.q("#file-input", Input).value = f"practical12_ex{n}.asm"
            self.set_msg(f"Loaded Example {n}: {EXAMPLES[n]['title']}", "ok")
        else:
            t = TASKS[n]
            self.task_id = n
            for a, v in t["cases"][0]["mem"].items():
                self.m.cpu.mem[a] = v
                self.flash[f"m:{a}"] = FLASH
            self.animate_load(t["src"])
            self.q("#file-input", Input).value = f"practical12_task_{n:02d}.asm"
            self.set_msg(f"Loaded Task {n}: {t['title']}", "ok")

    def animate_load(self, text: str):
        self.action_stop_exec(quiet=True)
        if self._ttimer:
            self._ttimer.stop()
        self.editor.set_text("")
        self._tb, self._tp = text, 0
        self._ttimer = self.set_interval(1 / 60, self._type_tick)

    def _type_tick(self):
        n = max(3, len(self._tb) // 55)
        self.editor.insert_text(self._tb[self._tp:self._tp + n], snap=False)
        self._tp += n
        if self._tp >= len(self._tb):
            self._ttimer.stop()
            self._ttimer = None
            self.editor.undo_stack = []
            self.editor.row = self.editor.col = self.editor.top = 0
            self.editor.refresh()

    def action_save_file(self):
        target = self.q("#file-input", Input).value.strip() or "untitled.asm"
        Path(target).write_text(self.editor.text, encoding="utf-8")
        self.path = target
        self.set_msg(f"Saved {Path(target).name}", "ok")

    # ---- Left-Panel Converter / I/O / Memory + Button Events ------------------
    def _upd_conv(self, v: int):
        b8 = f"{v & 0xFF:08b}"
        p = "P=1 (EVEN)" if b8.count("1") % 2 == 0 else "P=0 (ODD)"
        self.q("#conv-bin-preview", Static).update(f"BIN: {b8[:4]} {b8[4:]}b • {p}")

    def on_input_submitted(self, e: Input.Submitted):
        iid = e.input.id or ""
        if iid == "dec-in":
            self._do_to_hex()
        elif iid == "hex-in":
            self._do_to_dec()
        elif iid == "mem-goto-in":
            try:
                a = parse_hex_flexible(e.value)
                if not (0 <= a <= 0xFFFF):
                    raise ValueError("0000H..FFFFH")
                mv = self.q("#memv", MemView)
                mv.base = (a & 0xFFF8) if mv.mode == "hex" else a
                e.input.value = f"{mv.base:04X}H"
                mv.refresh()
            except ValueError as ex:
                self._popup("Invalid Memory Address", str(ex))
        elif iid == "cmdbar":
            e.input.display = False
            self.editor.focus()
            self._exec_cmd(e.value)

    def _do_to_hex(self):
        raw = self.q("#dec-in", Input).value.strip()
        try:
            v = int(raw, 10)
            if not (-32768 <= v <= 65535):
                raise ValueError("Range: -32768..65535")
            if v < 0:
                v = v & 0xFF if v >= -128 else v & 0xFFFF
            self.q("#hex-in", Input).value = f"{v & 0xFF:02X}" if v <= 0xFF else f"{v & 0xFFFF:04X}"
            self._upd_conv(v)
        except ValueError as ex:
            self._popup("Invalid Decimal Input", f"'{raw}' is invalid.\n{ex}")

    def _do_to_dec(self):
        raw = self.q("#hex-in", Input).value.strip()
        try:
            v = parse_hex_flexible(raw)
            if not (0 <= v <= 0xFFFF):
                raise ValueError("Range: 00H..FFFFH")
            self.q("#dec-in", Input).value = str(v)
            self._upd_conv(v)
        except ValueError as ex:
            self._popup("Invalid Hex Input", f"'{raw}' is invalid.\n{ex}")

    def on_button_pressed(self, e: Button.Pressed):
        bid = e.button.id or ""
        if bid == "btn-asm":
            self.action_assemble(show_popup=True)
        elif bid == "btn-step":
            self.action_step_in()
        elif bid == "btn-run":
            self.action_run_anim()
        elif bid == "btn-stop":
            self.action_stop_exec()
        elif bid == "btn-reset":
            self.action_reset_regs()
        elif bid == "btn-speed":
            self.speed_idx = (self.speed_idx + 1) % len(SPEEDS)
            self.q("#btn-speed", Button).label = f"Spd:{self.speed_label}"
        elif bid == "btn-lib":
            self.action_open_library()
        elif bid == "btn-font":
            self.action_open_font()
        elif bid == "btn-save":
            self.action_save_file()
        elif bid == "btn-gnusim":
            self.action_save_file()
            ok, msg = open_in_gnusim8085(self.path)
            self.set_msg(msg, "ok" if ok else "warn")
        elif bid == "btn-open":
            target = self.q("#file-input", Input).value.strip()
            if target and Path(target).is_file():
                self.path = target
                self.animate_load(Path(target).read_text(encoding="utf-8"))
                self.set_msg(f"Opened {target}", "ok")
            else:
                self._popup("File Not Found", f"Could not open '{target}'.")
        elif bid == "btn-to-hex":
            self._do_to_hex()
        elif bid == "btn-to-dec":
            self._do_to_dec()
        elif bid in ("btn-io-dec", "btn-io-inc"):
            try:
                p = (parse_hex_flexible(self.q("#io-port-in", Input).value) + (1 if bid.endswith("inc") else -1)) & 0xFF
            except ValueError:
                p = 0
            self.q("#io-port-in", Input).value = f"{p:02X}"
            self.q("#io-val-in", Input).value = f"{self.m.cpu.io[p]:02X}"
        elif bid == "btn-set-io":
            try:
                p = parse_hex_flexible(self.q("#io-port-in", Input).value)
                v = parse_hex_flexible(self.q("#io-val-in", Input).value)
                if not (0 <= p <= 0xFF and 0 <= v <= 0xFF):
                    raise ValueError("Both Port & Value must be 00H..FFH.")
                self.m.cpu.io[p] = v
                self.flash[f"io:{p}"] = FLASH
                self.set_msg(f"PORT[{p:02X}H ({p})] = {v:02X}H ({v})", "ok")
            except ValueError as ex:
                self._popup("Invalid I/O Port Input", str(ex))
        elif bid in ("btn-mem-dec", "btn-mem-inc"):
            try:
                a = (parse_hex_flexible(self.q("#mem-addr-in", Input).value) + (1 if bid.endswith("inc") else -1)) & 0xFFFF
            except ValueError:
                a = 0x2000
            self.q("#mem-addr-in", Input).value = f"{a:04X}"
            self.q("#mem-val-in", Input).value = f"{self.m.cpu.mem[a]:02X}"
            self.q("#memv", MemView).base = a & 0xFFF8
            self.q("#memv").refresh()
        elif bid == "btn-set-mem":
            try:
                a = parse_hex_flexible(self.q("#mem-addr-in", Input).value)
                v = parse_hex_flexible(self.q("#mem-val-in", Input).value)
                if not (0 <= a <= 0xFFFF and 0 <= v <= 0xFF):
                    raise ValueError("Addr must be 0000H..FFFFH and Value 00H..FFH.")
                self.m.cpu.mem[a] = v
                self.flash[f"m:{a}"] = FLASH
                mv = self.q("#memv", MemView); mv.base = (a & 0xFFF8) if mv.mode == "hex" else a; mv._sync_input(); mv.refresh(); self.set_msg(f"MEM[{a:04X}H ({a})] = {v:02X}H ({v})", "ok")
            except ValueError as ex:
                self._popup("Invalid Memory Input", str(ex))
        elif bid == "btn-mem-goto":
            try:
                a = parse_hex_flexible(self.q("#mem-goto-in", Input).value)
                if not (0 <= a <= 0xFFFF):
                    raise ValueError("Address must be 0000H..FFFFH.")
                mv = self.q("#memv", MemView)
                mv.base = (a & 0xFFF8) if mv.mode == "hex" else a
                self.q("#mem-goto-in", Input).value = f"{mv.base:04X}H"
                mv.refresh()
            except ValueError as ex:
                self._popup("Invalid Memory Address", str(ex))
        elif bid == "btn-m0000":
            mv = self.q("#memv", MemView); mv.base = 0x0000; mv._sync_input(); mv.refresh()
        elif bid == "btn-m2000":
            mv = self.q("#memv", MemView); mv.base = 0x2000; mv._sync_input(); mv.refresh()
        elif bid == "btn-m4200":
            mv = self.q("#memv", MemView); mv.base = 0x4200; mv._sync_input(); mv.refresh()
        elif bid == "btn-mprev":
            self.q("#memv", MemView)._step_base(-16)
        elif bid == "btn-mnext":
            self.q("#memv", MemView)._step_base(16)
        elif bid == "btn-mem-mode":
            mv = self.q("#memv", MemView)
            mv.mode = "table" if mv.mode == "hex" else "hex"
            self.q("#btn-mem-mode", Button).label = "Hex" if mv.mode == "table" else "Table"
            mv.refresh()
        elif bid.startswith("kpf-"):
            cat = bid[4:]
            for c_id in ("ALL", "DATA", "ALU", "JUMP", "SYS"):
                fb = self.q(f"#kpf-{c_id}", Button)
                if c_id == cat:
                    fb.add_class("kp-active")
                else:
                    fb.remove_class("kp-active")
            self._populate_keypad(cat)
        elif bid.startswith("kp-"):
            mn = bid[3:]
            self.q("#kp-help", Static).update(f"[bold #22C55E]{mn}[/] — {SUMMARY.get(mn, mn)}")

            self.editor.insert_text(mn + " ")
            self.editor.focus()

    def _exec_cmd(self, s: str):
        parts = s.strip().split(None, 1)
        if not parts:
            return
        cmd, arg = parts[0].lower(), (parts[1] if len(parts) > 1 else "")
        try:
            if cmd == "task":
                self._load_library_item("task", int(arg))
            elif cmd == "ex":
                self._load_library_item("ex", int(arg))
            elif cmd == "mem":
                for a, v in parse_kv_list(arg.split()).items():
                    self.m.cpu.mem[a] = v
                    self.flash[f"m:{a}"] = FLASH
                self.set_msg(f"Memory set: {arg}", "ok")
            elif cmd == "verify" and self.task_id:
                v = verify_task(self.task_id, self.editor.text)
                self.set_msg(f"Task {v['task']}: {'PASSED' if v['passed'] else 'FAILED'}", "ok" if v["passed"] else "error")
            elif cmd == "agent":
                self.agent_spec = arg
                self.set_msg(f"Agent = {arg or '(default)'}", "ok")
            elif cmd == "ask" and arg:
                self.set_msg(f"Asking agent ({self.agent_spec or 'default'})...", "warn")

                def _work():
                    try:
                        res = agent_solve(arg, self.agent_spec, 3, None, None, log=lambda m: self.call_from_thread(self.set_msg, m, "warn"))
                        self.call_from_thread(self.animate_load, res["source"])
                        self.call_from_thread(self.set_msg, "Agent solution loaded!" if res["ok"] else "Agent finished with warnings.", "ok" if res["ok"] else "warn")
                    except Exception as ex:
                        self.call_from_thread(self.set_msg, f"Agent error: {ex}", "error")

                self.run_worker(_work, thread=True, exclusive=True)
            elif cmd == "reset":
                self.action_reset_regs()
            else:
                self.set_msg(f"Unknown command '{cmd}' (try: task 6, ex 1, mem 2000H=45H, ask <q>, verify)", "warn")
        except Exception as ex:
            self.set_msg(f"{cmd}: {ex}", "error")


# =============================================================================
# 11. CLI & ENTRYPOINT
# =============================================================================
def cli_main(args) -> int:
    cmd = args.cmd
    if cmd == "selftest":
        return 0 if selftest() else 1
    if cmd == "mcp":
        mcp_serve()
        return 0
    if cmd == "run":
        src = sys.stdin.read() if args.file == "-" else Path(args.file).read_text(encoding="utf-8")
        r = run_source(src, mem=parse_kv_list(args.mem), origin=args.origin, trace=args.trace, strict=args.strict)
        print(json.dumps(public(r), indent=2))
        return 0 if r["ok"] and r.get("status") == "halt" else 1
    if cmd == "check":
        src = sys.stdin.read() if args.file == "-" else Path(args.file).read_text(encoding="utf-8")
        p = assemble(src, args.origin, args.strict)
        print(json.dumps(_tool_check({"source": src, "origin": args.origin, "strict": args.strict}), indent=2))
        return 0 if p.ok else 1
    if cmd == "verify":
        v = verify_task(args.id, Path(args.file).read_text(encoding="utf-8"))
        print(json.dumps(v, indent=2))
        return 0 if v["passed"] else 1
    if cmd == "assignment":
        md = export_assignment(args.name, args.roll, args.batch)
        if args.out:
            Path(args.out).write_text(md, encoding="utf-8")
            print(f"wrote {args.out}")
        else:
            print(md)
        return 0
    return 0


def build_parser():
    ap = argparse.ArgumentParser(prog="sim8085_tui", description="CAT×8085 IDE v5.0 — Animated GNUSim8085 Terminal Replica")
    ap.add_argument("--version", action="version", version=f"CAT×8085 IDE v{__version__}")
    sp = ap.add_subparsers(dest="cmd")
    sp.add_parser("selftest", help="verify all 10 examples, 20 tasks & core CPU tests")
    sp.add_parser("mcp", help="run MCP JSON-RPC 2.0 stdio server")
    r = sp.add_parser("run", help="assemble & run headlessly")
    r.add_argument("file")
    r.add_argument("--mem", action="append", default=[])
    r.add_argument("--origin", type=int, default=0x4200)
    r.add_argument("--trace", action="store_true")
    r.add_argument("--strict", action="store_true")
    c = sp.add_parser("check", help="assemble only")
    c.add_argument("file")
    c.add_argument("--origin", type=int, default=0x4200)
    c.add_argument("--strict", action="store_true")
    v = sp.add_parser("verify", help="verify a Practical 12 task solution")
    v.add_argument("id", type=int)
    v.add_argument("file")
    a = sp.add_parser("assignment", help="export all 20 solutions as Markdown")
    a.add_argument("--name", default="")
    a.add_argument("--roll", default="")
    a.add_argument("--batch", default="")
    a.add_argument("--out", default="")
    return ap


COMMANDS = {"selftest", "mcp", "run", "check", "verify", "assignment"}


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    for s in (sys.stdout, sys.stderr):
        try:
            s.reconfigure(encoding="utf-8")
        except Exception:
            pass
    if argv and (argv[0] in COMMANDS or argv[0] in ("-h", "--help", "--version")):
        return cli_main(build_parser().parse_args(argv))
    if not HAVE_TEXTUAL:
        print("Install Textual & Rich for the TUI:  pip install textual rich", file=sys.stderr)
        return 2
    splash = "--no-splash" not in argv
    files = [a for a in argv if not a.startswith("--")]
    CAT8085App(files[0] if files else None, splash=splash).run()
    return 0


if __name__ == "__main__":
    sys.exit(main())