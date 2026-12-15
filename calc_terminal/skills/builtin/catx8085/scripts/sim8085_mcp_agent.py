#!/usr/bin/env python3
"""
CAT×8085 AI Agent, Skill Installer & MCP Bridge (`sim8085_mcp_agent.py` v2.0)
=============================================================================
Zero-dependency Model Context Protocol (MCP) JSON-RPC 2.0 server, HTTP REST API,
and universal Skill Installer for integrating CAT×8085 with:
  • CAT CLI (`cct-cli` / https://github.com/kazizillani-oss/CAT_v1.0/)
  • Claude Code (`claude mcp add sim8085 -- python sim8085_mcp_agent.py --mcp`)
  • Antigravity (`.agent/skills/cat-sim8085/SKILL.md` + MCP config)
  • Cursor / Windsurf / VS Code MCP
  • OpenAI / Gemini / Ollama function-calling models
  • Desktop GNUSim8085 (.asm strict validation + launcher)

Usage:
  MCP stdio server (CAT CLI / Claude / Antigravity): python sim8085_mcp_agent.py --mcp
  Local HTTP Agent API (port 8085)                 : python sim8085_mcp_agent.py --http --port 8085
  Install SKILL.md into CAT/Claude/Antigravity     : python sim8085_mcp_agent.py --install-skill .
  Print configs for all AI agents & models         : python sim8085_mcp_agent.py --print-configs
  Self-test MCP protocol handshake & tools         : python sim8085_mcp_agent.py --self-test
"""

from __future__ import annotations

import argparse
import http.server
import json
import shutil
import sys
from pathlib import Path
from typing import Any, Dict, List

# Import the core 8085 engine from sibling sim8085_tui.py
sys.path.insert(0, str(Path(__file__).resolve().parent))
from sim8085_tui import (  # noqa: E402
    EXAMPLES,
    Machine,
    REGS8,
    TASKS,
    assemble,
    export_assignment_document,
    open_in_gnusim8085,
    parse_number,
    render_assignment_card_svg,
    render_code_svg,
    render_output_svg,
    run_source,
    selftest as _selftest_v5,
)

SERVER_INFO = {
    "name": "cat-sim8085-mcp",
    "version": "3.1.0",
    "description": "CAT×8085 GNUSim8085 Terminal Replica, Live Stepper & Assignment Automation MCP Server",
}

MCP_TOOLS: List[Dict[str, Any]] = [
    {
        "name": "assemble_8085",
        "description": "Assemble Intel 8085 assembly code into hex machine bytes with strict GNUSim8085 syntax checking.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "code": {"type": "string", "description": "8085 assembly source code"},
                "load_addr": {"type": "string", "default": "4200H", "description": "Start address (default 4200H)"},
                "strict_gnusim": {
                    "type": "boolean",
                    "default": True,
                    "description": "Enforce GNUSim8085 rules (leading 0 on hex A-F, label shares line with instruction)",
                },
            },
            "required": ["code"],
        },
    },
    {
        "name": "run_8085",
        "description": "Execute Intel 8085 code to HLT with optional preloaded RAM/I/O and return exact GNUSim8085 registers and flags.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "code": {"type": "string"},
                "initial_memory": {"type": "object", "description": "Map of address->byte, e.g. {'2000H': '00H'}"},
                "initial_ports": {"type": "object", "description": "Map of port->byte, e.g. {'01H': '2AH'}"},
                "watch_addresses": {"type": "array", "items": {"type": "string"}, "description": "Addresses to read after execution"},
                "watch_ports": {"type": "array", "items": {"type": "string"}, "description": "I/O ports to read after execution"},
                "load_addr": {"type": "string", "default": "4200H"},
                "include_trace": {"type": "boolean", "default": False},
                "max_steps": {"type": "integer", "default": 10000},
            },
            "required": ["code"],
        },
    },
    {
        "name": "trace_8085",
        "description": "Step-by-step execution trace with per-line PC, bus activity, and register/flag deltas.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "code": {"type": "string"},
                "steps": {"type": "integer", "default": 50, "description": "Maximum number of instructions to trace (max 200)"},
                "initial_memory": {"type": "object"},
                "initial_ports": {"type": "object"},
                "load_addr": {"type": "string", "default": "4200H"},
            },
            "required": ["code"],
        },
    },
    {
        "name": "render_gnusim_svg",
        "description": "Render authentic GNUSim8085 SVG screenshots: <prefix>_code.svg, <prefix>_output.svg, and <prefix>_card.svg.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "code": {"type": "string", "description": "8085 assembly source code"},
                "question": {"type": "string", "default": "", "description": "Optional assignment question text for the combined card"},
                "initial_memory": {"type": "object", "description": "Optional initial memory bytes e.g. {'13': '10'} or {'2000H': '45H'}"},
                "initial_ports": {"type": "object", "description": "Optional initial I/O port bytes e.g. {'01H': '0AH'}"},
                "output_dir": {"type": "string", "default": "gnusim_svgs", "description": "Directory to save .svg files"},
                "prefix": {"type": "string", "default": "q1", "description": "Filename prefix (creates <prefix>_code.svg, <prefix>_output.svg, <prefix>_card.svg)"},
            },
            "required": ["code"],
        },
    },
    {
        "name": "generate_assignment_report",
        "description": "Build complete .docx, .html (print-to-PDF), or .md assignment sheets with embedded GNUSim8085 SVGs.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "title": {"type": "string", "default": "8085 Practical Assignment Solutions"},
                "output_path": {"type": "string", "description": "Destination .docx, .html, or .md file path"},
                "items": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "question": {"type": "string"},
                            "code": {"type": "string"},
                            "initial_memory": {"type": "object"},
                            "initial_ports": {"type": "object"},
                        },
                        "required": ["question", "code"],
                    },
                },
            },
            "required": ["output_path", "items"],
        },
    },
    {
        "name": "solve_practical_batch",
        "description": "Batch-verify multiple 8085 questions (including taken + not-taken conditional jump branches) from a single JSON spec.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "items": {
                    "type": "array",
                    "description": "List of questions to assemble, execute, and verify",
                    "items": {
                        "type": "object",
                        "properties": {
                            "id": {"type": "string"},
                            "question": {"type": "string"},
                            "code": {"type": "string"},
                            "load_addr": {"type": "string", "default": "4200H"},
                            "initial_memory": {"type": "object"},
                            "initial_ports": {"type": "object"},
                            "watch_addresses": {"type": "array", "items": {"type": "string"}},
                            "expect_regs": {"type": "object"},
                            "expect_flags": {"type": "object"},
                            "expect_mem": {"type": "object"},
                            "test_cases": {"type": "array", "items": {"type": "object"}},
                        },
                        "required": ["code"],
                    },
                },
                "strict_gnusim": {"type": "boolean", "default": True},
            },
            "required": ["items"],
        },
    },
]

def _pnum(v: Any) -> int:
    if isinstance(v, int):
        return v
    s = str(v).strip()
    n = parse_number(s)
    if n is None:
        if s.upper().startswith("0X"):
            return int(s, 16)
        return int(s, 16 if any(c in "ABCDEFabcdef" for c in s) else 10)
    return n


def _snap_regs(cpu) -> Dict[str, str]:
    reg_map = {k: cpu.r[i] for i, k in enumerate(REGS8)}
    out = {k: f"{reg_map[k]:02X}H" for k in ("A", "B", "C", "D", "E", "H", "L")}
    out["PC"] = f"{cpu.PC:04X}H"
    out["SP"] = f"{cpu.SP:04X}H"
    out["PSW"] = f"{cpu.psw:04X}H"
    return out


def _snap_flags(cpu) -> Dict[str, int]:
    return {"S": cpu.S, "Z": cpu.Z, "AC": cpu.AC, "P": cpu.P, "CY": cpu.CY}


def dispatch_tool(name: str, args: Dict[str, Any]) -> Dict[str, Any]:
    if name == "assemble_8085":
        load_addr = _pnum(args.get("load_addr", "4200H"))
        prog = assemble(args["code"], origin=load_addr, strict=bool(args.get("strict_gnusim", True)))
        return {
            "ok": prog.ok,
            "start_addr": f"{prog.origin:04X}H",
            "byte_count": len(prog.bytes),
            "machine_code": {f"{a:04X}H": f"{b:02X}H" for a, b in sorted(prog.bytes.items())},
            "symbols": {k: f"{v:04X}H" for k, v in prog.symbols.items()},
            "diagnostics": [d.to_dict() for d in prog.diags],
        }

    if name == "run_8085":
        load_addr = _pnum(args.get("load_addr", "4200H"))
        prog = assemble(args["code"], origin=load_addr, strict=False)
        if not prog.ok:
            return {"ok": False, "diagnostics": [d.to_dict() for d in prog.diags]}
        m = Machine()
        m.load(prog)
        for k, v in (args.get("initial_memory") or {}).items():
            m.cpu.mem[_pnum(k) & 0xFFFF] = _pnum(v) & 0xFF
        for k, v in (args.get("initial_ports") or {}).items():
            m.cpu.io[_pnum(k) & 0xFF] = _pnum(v) & 0xFF
        max_steps = int(args.get("max_steps", 10000))
        trace = []
        for _ in range(max_steps):
            if m.cpu.halted:
                break
            si = m.step(info=True)
            if si is None:
                break
            trace.append(si)
        watch = {f"{(_pnum(w) & 0xFFFF):04X}H": f"{m.cpu.mem[_pnum(w) & 0xFFFF]:02X}H" for w in (args.get("watch_addresses") or [])}
        watch_ports = {f"{(_pnum(wp) & 0xFF):02X}H": f"{m.cpu.io[_pnum(wp) & 0xFF]:02X}H" for wp in (args.get("watch_ports") or [])}
        out: Dict[str, Any] = {
            "ok": True,
            "halted": m.cpu.halted,
            "steps": len(trace),
            "t_states": getattr(m, "tstates", getattr(m, "cycles", len(trace) * 7)),
            "registers": _snap_regs(m.cpu),
            "flags": _snap_flags(m.cpu),
            "watched_memory": watch,
            "watched_ports": watch_ports,
        }
        if args.get("include_trace"):
            out["trace"] = [{"pc": f"{e.pc:04X}H", "mnemonic": e.text, "bus": f"{e.src} -> {e.dst} ({e.kind})"} for e in trace]
        return out

    if name in ("trace_8085", "step_8085"):
        load_addr = _pnum(args.get("load_addr", "4200H"))
        max_steps = max(1, min(200, int(args.get("steps", 10))))
        prog = assemble(args["code"], origin=load_addr, strict=False)
        if not prog.ok:
            return {"ok": False, "diagnostics": [d.to_dict() for d in prog.diags]}
        m = Machine()
        m.load(prog)
        for k, v in (args.get("initial_memory") or {}).items():
            m.cpu.mem[_pnum(k) & 0xFFFF] = _pnum(v) & 0xFF
        for k, v in (args.get("initial_ports") or {}).items():
            m.cpu.io[_pnum(k) & 0xFF] = _pnum(v) & 0xFF

        step_log: List[Dict[str, Any]] = []
        for idx in range(max_steps):
            if m.cpu.halted:
                break
            si = m.step(info=True)
            if si is None:
                break
            step_log.append({
                "step": idx + 1,
                "pc": f"{si.pc:04X}H",
                "line": prog.addr_line.get(si.pc, 0),
                "mnemonic": si.text,
                "changed_regs": {k: (f"{nv:04X}H" if k in ("PC", "SP", "PSW") else f"{nv:02X}H") for k, (_, nv) in si.regs.items()},
                "changed_flags": {k: nv for k, (_, nv) in si.flags.items()},
                "bus": f"{si.src} -> {si.dst} ({si.kind})",
            })
        return {
            "ok": True,
            "halted": m.cpu.halted,
            "steps_executed": len(step_log),
            "t_states": getattr(m, "tstates", getattr(m, "cycles", len(step_log) * 7)),
            "registers": _snap_regs(m.cpu),
            "flags": _snap_flags(m.cpu),
            "trace": step_log,
        }

    if name == "verify_assignment":
        prog = assemble(args["code"], origin=0x4200, strict=True)
        if not prog.ok:
            return {"ok": False, "all_passed": False, "diagnostics": [d.to_dict() for d in prog.diags]}
        case_results = []
        all_ok = True
        for tc in args["test_cases"]:
            m = Machine()
            m.load(prog)
            for k, v in (tc.get("init_mem") or {}).items():
                m.cpu.mem[_pnum(k) & 0xFFFF] = _pnum(v) & 0xFF
            for k, v in (tc.get("init_ports") or {}).items():
                m.cpu.io[_pnum(k) & 0xFF] = _pnum(v) & 0xFF
            for _ in range(10000):
                if m.cpu.halted:
                    break
                if m.step(info=True) is None:
                    break
            ok = m.cpu.halted
            diffs = []
            reg_vals = {k: m.cpu.r[i] for i, k in enumerate(REGS8)}
            reg_vals.update({"PC": m.cpu.PC, "SP": m.cpu.SP})
            for r, exp in (tc.get("expect_regs") or {}).items():
                got = reg_vals[r.upper()]
                if got != _pnum(exp):
                    ok = False
                    diffs.append(f"Reg {r}: got {got:02X}H, expected {_pnum(exp):02X}H")
            fvals = _snap_flags(m.cpu)
            for f, exp in (tc.get("expect_flags") or {}).items():
                got = fvals[f.upper()]
                if got != int(exp):
                    ok = False
                    diffs.append(f"Flag {f}: got {got}, expected {exp}")
            for a, exp in (tc.get("expect_mem") or {}).items():
                addr = _pnum(a) & 0xFFFF
                got = m.cpu.mem[addr]
                if got != _pnum(exp):
                    ok = False
                    diffs.append(f"Mem [{addr:04X}H]: got {got:02X}H, expected {_pnum(exp):02X}H")
            if not ok:
                all_ok = False
            case_results.append({"name": tc.get("name", "case"), "passed": ok, "diffs": diffs})
        return {"ok": True, "all_passed": all_ok, "cases": case_results}

    if name == "get_practical_12_task":
        tid = str(args["task_id"]).strip().upper()
        if tid == "ALL":
            return {"ok": _selftest_v5(verbose=False), "examples": len(EXAMPLES), "tasks": len(TASKS)}
        if tid.startswith("EX") and tid[2:].isdigit() and int(tid[2:]) in EXAMPLES:
            e = EXAMPLES[int(tid[2:])]
            return {"id": tid, "title": e["title"], "code": e["src"], "expect": e["expect"]}
        if tid.isdigit() and int(tid) in TASKS:
            t = TASKS[int(tid)]
            return {"id": f"T{int(tid):02d}", "title": t["title"], "code": t["src"], "cases": t["cases"]}
        return {"error": f"Unknown task_id '{tid}'. Use 1..20, EX1..EX10, or ALL."}

    if name == "export_gnusim8085":
        prog = assemble(args["code"], origin=0x4200, strict=True)
        out_path = Path(args["output_path"])
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(args["code"], encoding="utf-8")
        launch_msg = None
        if args.get("launch_gui"):
            _, launch_msg = open_in_gnusim8085(str(out_path))
        return {
            "ok": prog.ok,
            "saved_to": str(out_path.resolve()),
            "strict_gnusim_valid": prog.ok,
            "diagnostics": [d.to_dict() for d in prog.diags],
            "launch_message": launch_msg,
        }

    if name == "render_gnusim_svg":
        mem = {_pnum(k) & 0xFFFF: _pnum(v) & 0xFF for k, v in (args.get("initial_memory") or {}).items()}
        io = {_pnum(k) & 0xFF: _pnum(v) & 0xFF for k, v in (args.get("initial_ports") or {}).items()}
        res = run_source(args["code"], mem=mem, io=io, origin=0x4200, strict=False)
        if not res.get("ok"):
            return {"ok": False, "diagnostics": res.get("diagnostics", [])}
        regs = res["registers"]
        flags = res["flags"]
        mw = res.get("writes", {})
        changed = {k for k in ("A", "B", "C", "D", "E", "H", "L", "PC") if regs.get(k, 0) != 0}
        out_dir = Path(args.get("output_dir") or "gnusim_svgs")
        out_dir.mkdir(parents=True, exist_ok=True)
        pref = args.get("prefix") or "q1"
        code_svg = render_code_svg(args["code"])
        out_svg = render_output_svg(regs, flags, mem_writes=mw, changed_regs=changed)
        card_svg = render_assignment_card_svg(args.get("question") or "", args["code"], regs, flags, mem_writes=mw, changed_regs=changed)
        p_code = out_dir / f"{pref}_code.svg"
        p_out = out_dir / f"{pref}_output.svg"
        p_card = out_dir / f"{pref}_card.svg"
        p_code.write_text(code_svg, encoding="utf-8")
        p_out.write_text(out_svg, encoding="utf-8")
        p_card.write_text(card_svg, encoding="utf-8")
        return {
            "ok": True,
            "code_svg_path": str(p_code.resolve()),
            "output_svg_path": str(p_out.resolve()),
            "card_svg_path": str(p_card.resolve()),
            "registers": {k: f"{v:04X}H" if k in ("PC", "SP", "PSW") else f"{v:02X}H" for k, v in regs.items()},
            "flags": flags,
            "memory_written": res.get("memory_written", {}),
        }

    if name == "generate_assignment_report":
        norm_items = []
        for it in args["items"]:
            norm_items.append({
                "question": it["question"],
                "code": it["code"],
                "mem": {_pnum(k) & 0xFFFF: _pnum(v) & 0xFF for k, v in (it.get("initial_memory") or {}).items()},
                "io": {_pnum(k) & 0xFF: _pnum(v) & 0xFF for k, v in (it.get("initial_ports") or {}).items()},
            })
        return export_assignment_document(
            norm_items,
            output_path=args["output_path"],
            title=args.get("title") or "8085 Practical Assignment Solutions",
        )

    if name == "solve_practical_batch":
        strict = bool(args.get("strict_gnusim", True))
        results = []
        all_passed = True
        for idx, item in enumerate(args.get("items") or [], start=1):
            qid = str(item.get("id") or f"Q{idx}")
            code = item["code"]
            load_addr = _pnum(item.get("load_addr", "4200H"))
            prog = assemble(code, origin=load_addr, strict=strict)
            if not prog.ok:
                all_passed = False
                results.append({
                    "id": qid,
                    "question": item.get("question", ""),
                    "ok": False,
                    "passed": False,
                    "diagnostics": [d.to_dict() for d in prog.diags],
                })
                continue
            tcases = item.get("test_cases") or [
                {
                    "name": "default",
                    "init_mem": item.get("initial_memory") or {},
                    "init_ports": item.get("initial_ports") or {},
                    "watch_addresses": item.get("watch_addresses") or [],
                    "expect_regs": item.get("expect_regs") or {},
                    "expect_flags": item.get("expect_flags") or {},
                    "expect_mem": item.get("expect_mem") or {},
                }
            ]
            branch_out = []
            item_passed = True
            for tc in tcases:
                m = Machine()
                m.load(prog)
                for k, v in (tc.get("init_mem") or tc.get("initial_memory") or {}).items():
                    m.cpu.mem[_pnum(k) & 0xFFFF] = _pnum(v) & 0xFF
                for k, v in (tc.get("init_ports") or tc.get("initial_ports") or {}).items():
                    m.cpu.io[_pnum(k) & 0xFF] = _pnum(v) & 0xFF
                steps = 0
                for _ in range(10000):
                    if m.cpu.halted:
                        break
                    if m.step(info=True) is None:
                        break
                    steps += 1
                ok = m.cpu.halted
                diffs = []
                reg_vals = {k: m.cpu.r[i] for i, k in enumerate(REGS8)}
                reg_vals.update({"PC": m.cpu.PC, "SP": m.cpu.SP, "PSW": m.cpu.psw})
                for r, exp in (tc.get("expect_regs") or {}).items():
                    got = reg_vals[r.upper()]
                    if got != _pnum(exp):
                        ok = False
                        diffs.append(f"Reg {r}: got {got:02X}H, expected {_pnum(exp):02X}H")
                fvals = _snap_flags(m.cpu)
                for f, exp in (tc.get("expect_flags") or {}).items():
                    fkey = "CY" if f.upper() in ("C", "CY") else f.upper()
                    got = fvals[fkey]
                    if got != int(exp):
                        ok = False
                        diffs.append(f"Flag {f}: got {got}, expected {exp}")
                for a, exp in (tc.get("expect_mem") or {}).items():
                    addr = _pnum(a) & 0xFFFF
                    got = m.cpu.mem[addr]
                    if got != _pnum(exp):
                        ok = False
                        diffs.append(f"Mem [{addr:04X}H]: got {got:02X}H, expected {_pnum(exp):02X}H")
                if not ok:
                    item_passed = False
                watch = {
                    f"{(_pnum(w) & 0xFFFF):04X}H": f"{m.cpu.mem[_pnum(w) & 0xFFFF]:02X}H"
                    for w in (tc.get("watch_addresses") or item.get("watch_addresses") or [])
                }
                branch_out.append({
                    "name": tc.get("name", "default"),
                    "passed": ok,
                    "halted": m.cpu.halted,
                    "steps": steps,
                    "registers": _snap_regs(m.cpu),
                    "flags": fvals,
                    "watched_memory": watch,
                    "diffs": diffs,
                })
            if not item_passed:
                all_passed = False
            results.append({
                "id": qid,
                "question": item.get("question", ""),
                "ok": True,
                "passed": item_passed,
                "byte_count": len(prog.bytes),
                "cases": branch_out,
            })
        return {"ok": True, "all_passed": all_passed, "total": len(results), "results": results}

    if name == "convert_number":
        v = _pnum(args["value"])
        b8 = v & 0xFF
        hx = f"{b8:02X}H"
        gnusim_hex = f"0{hx}" if hx[0] in "ABCDEF" else hx
        signed8 = b8 - 256 if b8 >= 128 else b8
        ones = bin(b8).count("1")
        return {
            "decimal": v,
            "hex_8bit": hx,
            "gnusim8085_literal": gnusim_hex,
            "hex_16bit": f"{v & 0xFFFF:04X}H",
            "binary_8bit": f"{b8:08b}",
            "signed_2s_complement": signed8,
            "ones_count": ones,
            "parity": "EVEN (P=1)" if ones % 2 == 0 else "ODD (P=0)",
        }

    raise ValueError(f"Unknown tool: {name}")


# =============================================================================
# MCP JSON-RPC 2.0 STDIO LOOP (CAT CLI, Claude Code, Antigravity, Cursor, Windsurf)
# =============================================================================

def handle_mcp_request(req: Dict[str, Any]) -> Dict[str, Any] | None:
    method = req.get("method")
    rid = req.get("id")
    params = req.get("params") or {}

    if method == "initialize":
        return {
            "jsonrpc": "2.0",
            "id": rid,
            "result": {
                "protocolVersion": "2024-11-05",
                "capabilities": {"tools": {}},
                "serverInfo": SERVER_INFO,
            },
        }
    if method == "notifications/initialized":
        return None
    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": rid, "result": {"tools": MCP_TOOLS}}
    if method == "tools/call":
        tname = params.get("name", "")
        targs = params.get("arguments") or {}
        try:
            res = dispatch_tool(tname, targs)
            return {
                "jsonrpc": "2.0",
                "id": rid,
                "result": {"content": [{"type": "text", "text": json.dumps(res, indent=2)}]},
            }
        except Exception as e:
            return {
                "jsonrpc": "2.0",
                "id": rid,
                "result": {"content": [{"type": "text", "text": json.dumps({"error": str(e)})}], "isError": True},
            }
    if rid is not None:
        return {"jsonrpc": "2.0", "id": rid, "error": {"code": -32601, "message": f"Method not found: {method}"}}
    return None


def run_mcp_stdio() -> None:
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            req = json.loads(line)
            resp = handle_mcp_request(req)
            if resp is not None:
                sys.stdout.write(json.dumps(resp) + "\n")
                sys.stdout.flush()
        except Exception as e:
            sys.stdout.write(json.dumps({"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": str(e)}}) + "\n")
            sys.stdout.flush()


# =============================================================================
# LOCAL HTTP AUTOMATION BRIDGE (for CAT CLI / OpenAI / Gemini / Ollama / scripts)
# =============================================================================

class SimHTTPHandler(http.server.BaseHTTPRequestHandler):
    def _send(self, code: int, payload: Dict[str, Any]) -> None:
        body = json.dumps(payload, indent=2).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:
        if self.path == "/health":
            self._send(200, {"status": "ok", **SERVER_INFO})
        elif self.path == "/tools":
            self._send(200, {"tools": MCP_TOOLS})
        elif self.path == "/practical12":
            self._send(200, dispatch_tool("get_practical_12_task", {"task_id": "ALL"}))
        else:
            self._send(404, {"error": "Not found"})

    def do_POST(self) -> None:
        length = int(self.headers.get("Content-Length", "0"))
        raw = self.rfile.read(length).decode("utf-8") if length else "{}"
        data = json.loads(raw)
        tool_map = {
            "/assemble": "assemble_8085",
            "/run": "run_8085",
            "/trace": "trace_8085",
            "/step": "trace_8085",
            "/svg": "render_gnusim_svg",
            "/report": "generate_assignment_report",
            "/batch": "solve_practical_batch",
            "/verify": "verify_assignment",
            "/export": "export_gnusim8085",
            "/convert": "convert_number",
            "/practical12": "get_practical_12_task",
        }
        if self.path in tool_map:
            try:
                self._send(200, dispatch_tool(tool_map[self.path], data))
            except Exception as e:
                self._send(400, {"error": str(e)})
        else:
            self._send(404, {"error": f"Unknown endpoint: {self.path}"})


# =============================================================================
# UNIVERSAL AI AGENT CONFIGS & SKILL INSTALLER
# =============================================================================

EMBEDDED_FALLBACK_SKILL = """---
name: cat-sim8085
description: Automate Intel 8085 assembly editing, strict GNUSim8085 validation, step-by-step execution, and Practical 12 verification via CATx8085 MCP or HTTP bridge.
---
# CATx8085 & GNUSim8085 Automation Skill

1. Always enforce strict GNUSim8085 syntax: leading `0` on hex literals starting with `A-F` (`0A5H`, `0FFH`) and never place labels on standalone lines (`EQUAL: HLT`).
2. Use MCP tools (`assemble_8085`, `run_8085`, `step_8085`, `verify_assignment`, `export_gnusim8085`, `convert_number`, `get_practical_12_task`) via `python sim8085_mcp_agent.py --mcp` or HTTP bridge `http://127.0.0.1:8085`.
"""


def _merge_mcp_json(path: Path, server_name: str, entry: Dict[str, Any]) -> str:
    """Safely merge an MCP server entry into a JSON config file without clobbering existing settings."""
    path.parent.mkdir(parents=True, exist_ok=True)
    data: Dict[str, Any] = {}
    if path.exists():
        try:
            loaded = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(loaded, dict):
                data = loaded
        except Exception:
            data = {}
    servers = data.get("mcpServers")
    if not isinstance(servers, dict):
        servers = {}
    servers[server_name] = entry
    data["mcpServers"] = servers
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    return str(path)


def _gemini_command_toml(script_path: str) -> str:
    q = '"""'
    return (
        'description = "CATx8085 (/gnu8085) - GNUSim8085-exact Intel 8085 simulator, SVG screenshots, assignment automation & Opcode Vault"\n'
        f"prompt = {q}\n"
        f"You are running the catx8085 (/gnu8085) Intel 8085 workflow connected to the gnu8085 MCP server ({script_path}).\n\n"
        "For the user request ({{args}}):\n"
        "- If the user asks to play (e.g. 'play'), run a live 3-round 8085 Opcode Vault challenge, verifying every puzzle with run_8085/trace_8085.\n"
        "- Otherwise follow the 5-step CATx8085 workflow:\n"
        "  1. Parse every 8085 question, literal (binary/octal/decimal/hex), memory address, and I/O port.\n"
        "  2. Author strict GNUSim8085 assembly: leading 0 on A-F hex (0FFH, 0F0H), label shares line with instruction (STOP: HLT), respect decimal vs hex addresses (LDA 13 vs LDA 13H), end with HLT.\n"
        "  3. Execute & verify every program (and both taken + not-taken conditional jump branches) using assemble_8085, run_8085, trace_8085, or solve_practical_batch. Never guess register or flag outputs.\n"
        "  4. Capture authentic GNUSim8085 SVG screenshots (<prefix>_code.svg, <prefix>_output.svg, <prefix>_card.svg) with render_gnusim_svg.\n"
        "  5. Export multi-question .docx, .html (print-to-PDF), or .md reports with generate_assignment_report.\n"
        f"{q}\n"
    )


def install_skill(project_dir: str, include_global: bool = False) -> Dict[str, Any]:
    """Deeply integrate `/gnu8085` (skills, slash commands, workflows, and MCP server configs)
    for CAT CLI (CAT_v1.0), Claude Code, Gemini CLI, Antigravity, and Cursor."""
    here = Path(__file__).resolve().parent
    candidates = [here / "SKILL.md", here.parent / "SKILL.md", Path(project_dir).resolve() / "SKILL.md"]
    src = next((c for c in candidates if c.exists()), None)
    if src is None:
        return {"status": "error", "message": f"SKILL.md not found in {here}, {here.parent}, or {project_dir}"}
    root = Path(project_dir).resolve()
    script_path = str(Path(__file__).resolve())
    mcp_entry = {
        "command": sys.executable,
        "args": [script_path, "--mcp"],
    }

    # 1. Markdown skills, slash commands, workflows, and rules
    md_targets = [
        # CAT CLI (https://github.com/kazizillani-oss/CAT_v1.0)
        root / ".cat" / "skills" / "gnu8085" / "SKILL.md",
        root / ".cat" / "commands" / "gnu8085.md",
        # Claude Code
        root / ".claude" / "skills" / "gnu8085" / "SKILL.md",
        root / ".claude" / "commands" / "gnu8085.md",
        # Gemini CLI
        root / ".gemini" / "skills" / "gnu8085" / "SKILL.md",
        # Antigravity
        root / ".agent" / "skills" / "gnu8085" / "SKILL.md",
        root / ".agent" / "workflows" / "gnu8085.md",
        root / ".agent" / "rules" / "gnu8085.md",
        # Cursor / Windsurf
        root / ".cursor" / "rules" / "gnu8085.mdc",
    ]
    installed = []
    for dst in md_targets:
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
        installed.append(str(dst))

    # 2. Gemini CLI custom slash command (.toml)
    g_toml = root / ".gemini" / "commands" / "gnu8085.toml"
    g_toml.parent.mkdir(parents=True, exist_ok=True)
    g_toml.write_text(_gemini_command_toml(script_path), encoding="utf-8")
    installed.append(str(g_toml))

    # 3. Native MCP server configs (non-destructive JSON merge)
    mcp_files = [
        root / ".cat" / "mcp_servers.json",          # CAT CLI
        root / ".cat" / "mcp_gnu8085.json",          # CAT CLI standalone
        root / ".mcp.json",                          # Claude Code project MCP
        root / ".gemini" / "settings.json",          # Gemini CLI project MCP
        root / ".agents" / "mcp_config.json",        # Antigravity CLI workspace MCP
    ]
    for mf in mcp_files:
        installed.append(_merge_mcp_json(mf, "gnu8085", mcp_entry))

    # 4. Optional global user-home installation (--global)
    if include_global:
        home = Path.home()
        global_md = [
            home / ".cat" / "skills" / "gnu8085" / "SKILL.md",
            home / ".cat" / "commands" / "gnu8085.md",
            home / ".claude" / "skills" / "gnu8085" / "SKILL.md",
            home / ".claude" / "commands" / "gnu8085.md",
            home / ".gemini" / "skills" / "gnu8085" / "SKILL.md",
            home / ".gemini" / "antigravity" / "global_workflows" / "gnu8085.md",
        ]
        for dst in global_md:
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)
            installed.append(str(dst))

        g_home_toml = home / ".gemini" / "commands" / "gnu8085.toml"
        g_home_toml.parent.mkdir(parents=True, exist_ok=True)
        g_home_toml.write_text(_gemini_command_toml(script_path), encoding="utf-8")
        installed.append(str(g_home_toml))

        for mf in (
            home / ".cat" / "mcp_servers.json",
            home / ".gemini" / "settings.json",
            home / ".gemini" / "antigravity" / "mcp_config.json",
        ):
            installed.append(_merge_mcp_json(mf, "gnu8085", mcp_entry))

    return {
        "status": "installed",
        "project_dir": str(root),
        "global_installed": include_global,
        "platforms": ["CAT CLI", "Claude Code", "Gemini CLI", "Antigravity", "Cursor"],
        "files": installed,
    }


def print_agent_configs() -> None:
    script = str(Path(__file__).resolve())
    py = sys.executable
    out = {
        "cat_cli": {
            "repo": "https://github.com/kazizillani-oss/CAT_v1.0",
            "install_cmd": f'"{py}" "{script}" --install-all . --global',
            "mcp_config": {"mcpServers": {"gnu8085": {"command": py, "args": [script, "--mcp"]}}},
            "slash_command": "/gnu8085",
        },
        "claude_code": {
            "cli_cmd": f'claude mcp add --transport stdio gnu8085 -- "{py}" "{script}" --mcp',
            "project_mcp_file": ".mcp.json",
            "slash_command_file": ".claude/commands/gnu8085.md",
        },
        "gemini_cli": {
            "settings_file": ".gemini/settings.json (and ~/.gemini/settings.json)",
            "slash_command_file": ".gemini/commands/gnu8085.toml",
            "verify_cmd": "gemini  ->  /mcp  ->  /gnu8085",
        },
        "antigravity": {
            "workspace_mcp_file": ".agents/mcp_config.json",
            "global_mcp_file": "~/.gemini/antigravity/mcp_config.json",
            "workflow_file": ".agent/workflows/gnu8085.md",
            "verify_cmd": "agy  ->  /mcp  ->  /gnu8085",
        },
    }
    print(json.dumps(out, indent=2))


def run_self_test() -> None:
    r1 = handle_mcp_request({"jsonrpc": "2.0", "id": 1, "method": "initialize"})
    r2 = handle_mcp_request({"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
    r3 = handle_mcp_request({
        "jsonrpc": "2.0",
        "id": 3,
        "method": "tools/call",
        "params": {"name": "convert_number", "arguments": {"value": "10100101B"}},
    })
    r4 = handle_mcp_request({
        "jsonrpc": "2.0",
        "id": 4,
        "method": "tools/call",
        "params": {
            "name": "run_8085",
            "arguments": {
                "code": TASKS[20]["src"],
                "initial_memory": {"2000H": "10H", "2001H": "20H"},
                "watch_addresses": ["2070H"],
            },
        },
    })
    r5 = handle_mcp_request({
        "jsonrpc": "2.0",
        "id": 5,
        "method": "tools/call",
        "params": {
            "name": "trace_8085",
            "arguments": {
                "code": "MVI A, 3AH\nMVI B, 3AH\nSUB B\nJZ EQUAL\nMVI C, 22H\nEQUAL: HLT\n",
                "steps": 10,
            },
        },
    })
    assert r1 and r1["result"]["serverInfo"]["name"] == "cat-sim8085-mcp"
    assert r2 and len(r2["result"]["tools"]) == len(MCP_TOOLS)
    conv = json.loads(r3["result"]["content"][0]["text"])
    assert conv["gnusim8085_literal"] == "0A5H"
    run_res = json.loads(r4["result"]["content"][0]["text"])
    assert run_res["watched_memory"]["2070H"] == "01H"
    step_res = json.loads(r5["result"]["content"][0]["text"])
    assert step_res["halted"] is True
    assert step_res["registers"]["A"] == "00H"
    assert step_res["registers"]["B"] == "3AH"
    assert step_res["registers"]["PC"] == "420BH"
    assert step_res["flags"] == {"S": 0, "Z": 1, "AC": 0, "P": 1, "CY": 0}
    r6 = handle_mcp_request({
        "jsonrpc": "2.0",
        "id": 6,
        "method": "tools/call",
        "params": {
            "name": "render_gnusim_svg",
            "arguments": {
                "question": "1. Write an 8085 program to load 10H into A and jump to a label named STOP, skipping the instruction that loads 20H into B. Verify that B is still 00H.",
                "code": "MVI A, 10H\nJMP STOP\nMVI B, 20H\nSTOP: HLT\n",
                "output_dir": "/tmp/gnusim_test_svgs",
                "prefix": "q1",
            },
        },
    })
    svg_res = json.loads(r6["result"]["content"][0]["text"])
    assert svg_res["ok"] is True
    assert svg_res["registers"]["A"] == "10H"
    assert svg_res["registers"]["PSW"] == "0000H"
    assert Path(svg_res["card_svg_path"]).is_file()
    r7 = handle_mcp_request({
        "jsonrpc": "2.0",
        "id": 7,
        "method": "tools/call",
        "params": {
            "name": "solve_practical_batch",
            "arguments": {
                "items": [
                    {
                        "id": "IDE_WORKED",
                        "question": "Worked example from catx8085 SKILL.md",
                        "code": "MVI A, 50H\nMVI B, 20H\nSUB B\nJNZ NOTEQUAL\nMVI C, 33H\nNOTEQUAL: HLT\n",
                        "expect_regs": {"A": "30H", "B": "20H", "C": "00H", "PC": "420BH"},
                    },
                    {
                        "id": "VAULT_L2",
                        "question": "8085 Opcode Vault Boss Challenge",
                        "code": "MVI A, 42H\nRLC\nINR A\nHLT\n",
                        "expect_regs": {"A": "85H"},
                        "expect_flags": {"S": 1, "Z": 0, "AC": 0, "P": 0, "CY": 0},
                    },
                ],
            },
        },
    })
    batch_res = json.loads(r7["result"]["content"][0]["text"])
    assert batch_res["ok"] is True and batch_res["all_passed"] is True
    assert batch_res["results"][0]["byte_count"] == 11
    assert batch_res["results"][0]["cases"][0]["steps"] == 5
    print(json.dumps({
        "mcp_self_test": "PASSED",
        "tools": len(MCP_TOOLS),
        "sample_convert": conv,
        "sample_step_flags": step_res["flags"],
        "sample_task20_2070H": run_res["watched_memory"]["2070H"],
    }, indent=2))


def main() -> None:
    p = argparse.ArgumentParser(description="CAT×8085 MCP Server, Skill Installer & AI Agent Bridge")
    p.add_argument("--mcp", action="store_true", help="Run JSON-RPC 2.0 MCP server over stdio")
    p.add_argument("--http", action="store_true", help="Run local HTTP automation API")
    p.add_argument("--port", type=int, default=8085, help="HTTP port (default: 8085)")
    p.add_argument("--global", dest="install_global", action="store_true", help="Also install into user home configs")
    p.add_argument("--print-configs", action="store_true", help="Print CAT CLI, Claude Code, Antigravity, Cursor, Windsurf & LLM configs")
    p.add_argument("--install-skill", "--install-all", nargs="?", const=".", metavar="PROJECT_DIR", help="Install SKILL.md into .kind/, .claude/, and .agent/ folders")
    p.add_argument("--self-test", action="store_true", help="Run automated MCP protocol self-test")
    args = p.parse_args()

    if args.self_test:
        run_self_test()
    elif args.install_skill is not None:
        print(json.dumps(install_skill(args.install_skill, include_global=args.install_global), indent=2))
    elif args.print_configs:
        print_agent_configs()
    elif args.http:
        srv = http.server.HTTPServer(("127.0.0.1", args.port), SimHTTPHandler)
        print(f"CAT×8085 HTTP Agent Bridge listening on http://127.0.0.1:{args.port}")
        srv.serve_forever()
    else:
        run_mcp_stdio()


if __name__ == "__main__":
    main()
