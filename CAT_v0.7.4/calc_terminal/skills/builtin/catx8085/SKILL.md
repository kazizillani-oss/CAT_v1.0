---
name: catx8085
description: CATx8085 (catx8085) - universal Intel 8085 assembly simulator, terminal IDE and assignment automation skill for Gemini, CAT CLI, Claude Code, Antigravity, and Cursor, invoked as /gnu8085. Use whenever the user mentions catx8085, CAT×8085, /gnu8085, GNUSim8085, Intel 8085 assembly programs, 8085 practicals or assignment PDFs, register/flag simulation, generating GNUSim8085 SVG screenshots and DOCX/HTML/PDF answer sheets, or playing the 8085 Opcode Vault mini-game.
---


<div align="center">

<img src="catx8085-banner.svg" alt="CAT×8085 IDE banner" width="100%">

<br>

**GNUSim8085-exact Intel 8085 simulator · terminal IDE · SVG screenshot engine · multi-agent assignment automator**

<br>

![Intel 8085](https://img.shields.io/badge/Intel-8085-0071C5?style=for-the-badge&logo=intel&logoColor=white)
![GNUSim8085 Exact](https://img.shields.io/badge/GNUSim8085-Exact_Behavior-A42E2B?style=for-the-badge&logo=gnu&logoColor=white)
![Skill](https://img.shields.io/badge/Skill-catx8085-facc15?style=for-the-badge&labelColor=0f172a)
![Command](https://img.shields.io/badge/Command-%2Fgnu8085-8b5cf6?style=for-the-badge)
![Verified](https://img.shields.io/badge/Never_Guess-Always_Execute-ef4444?style=for-the-badge)

![Simulator](https://img.shields.io/badge/Simulator-v5.4.0-8b5cf6?style=flat-square)
![MCP Agent](https://img.shields.io/badge/MCP_Agent-v3.1.0-8b5cf6?style=flat-square)
![Selftest](https://img.shields.io/badge/Selftest-58_checks_passing-2ea44f?style=flat-square)
![MCP Tools](https://img.shields.io/badge/MCP_Tools-6-14b8a6?style=flat-square)
![Python](https://img.shields.io/badge/Python-scripts-3776AB?style=flat-square&logo=python&logoColor=white)

![CAT CLI](https://img.shields.io/badge/CAT_CLI-supported-f59e0b?style=flat-square)
![Claude Code](https://img.shields.io/badge/Claude_Code-supported-D97757?style=flat-square&logo=anthropic&logoColor=white)
![Gemini](https://img.shields.io/badge/Gemini-App_%26_CLI-4285F4?style=flat-square&logo=googlegemini&logoColor=white)
![Antigravity](https://img.shields.io/badge/Antigravity-supported-ec4899?style=flat-square)
![Cursor](https://img.shields.io/badge/Cursor-supported-334155?style=flat-square&logo=cursor&logoColor=white)

![DOCX](https://img.shields.io/badge/Export-.docx-2B579A?style=flat-square)
![HTML](https://img.shields.io/badge/Export-.html-E34F26?style=flat-square&logo=html5&logoColor=white)
![PDF](https://img.shields.io/badge/Export-Print--ready_PDF-ef4444?style=flat-square)
![Markdown](https://img.shields.io/badge/Export-.md-083fa1?style=flat-square&logo=markdown&logoColor=white)
![SVG](https://img.shields.io/badge/Screenshots-Authentic_SVG-ffb13b?style=flat-square)

![IDE](https://img.shields.io/badge/IDE-Terminal_UI-22d3ee?style=flat-square&labelColor=0f172a)
![Pipeline](https://img.shields.io/badge/Pipeline-Fetch_%E2%96%B8_Decode_%E2%96%B8_Execute_%E2%96%B8_Write--back-facc15?style=flat-square&labelColor=0f172a)
![Trace](https://img.shields.io/badge/Log-Assembler_%26_Trace-4ade80?style=flat-square&labelColor=0f172a)
![Hex Dump](https://img.shields.io/badge/Memory-Hex_Dump_%2B_ASCII-f472b6?style=flat-square&labelColor=0f172a)
![Converter](https://img.shields.io/badge/Converter-Dec_%E2%86%94_Hex_%2B_Bin-38bdf8?style=flat-square&labelColor=0f172a)

![Startup PC](https://img.shields.io/badge/Startup_PC-4200H-334155?style=flat-square)
![Startup SP](https://img.shields.io/badge/Startup_SP-FFFFH-334155?style=flat-square)
![Branches](https://img.shields.io/badge/Branches-Taken_%2B_Not_Taken-14b8a6?style=flat-square)
![Hex Rule](https://img.shields.io/badge/Hex_Rule-Leading_0_on_A--F-f59e0b?style=flat-square)
![Install](https://img.shields.io/badge/Install-One_Command-2ea44f?style=flat-square)
![Non-destructive](https://img.shields.io/badge/Setup-Non--destructive-2ea44f?style=flat-square)
![Easter Egg](https://img.shields.io/badge/Easter_Egg-Opcode_Vault-ec4899?style=flat-square)
![Diagrams](https://img.shields.io/badge/Diagrams-Mermaid_%2B_ASCII-ff3670?style=flat-square&logo=mermaid&logoColor=white)
![Visuals](https://img.shields.io/badge/Visuals-16-ff3670?style=flat-square)

<br>

**[Feature Map](#map)** · **[Quick Rules](#rules)** · **[IDE Tour](#ide)** · **[Trigger](#trigger)** · **[Workflow](#workflow)** · **[Syntax](#syntax)** · **[Accuracy](#accuracy)** · **[CPU Model](#cpu)** · **[MCP Tools](#tools)** · **[Platforms](#platforms)** · **[Commands](#commands)** · **[Gotchas](#gotchas)** · **[Opcode Vault](#vault)**

</div>

<br>

| ⚙️ Exact Engine | 📸 Authentic Screenshots | 📄 Submission-Ready Docs | 🖥️ Live IDE | 🤖 Multi-Agent |
|:---:|:---:|:---:|:---:|:---:|
| Runs real Intel 8085 machine code with GNUSim8085 register and flag behavior | GNUSim8085 SVGs of the code editor and Registers/Flags panel | Multi-question `.docx`, `.html` (print to PDF), or `.md` answer sheets | Step, run, and inspect registers, flags, memory, I/O, and the datapath | CAT CLI, Claude Code, Gemini, Antigravity, Cursor |

> **Core engine:** `scripts/sim8085_tui.py` (v5.4.0) + `scripts/sim8085_mcp_agent.py` (v3.1.0)

<a id="map"></a>

## 🗺️ Feature Map

```mermaid
mindmap
  root((CAT×8085))
    Engine
      GNUSim8085-exact flags
      Real machine code
      58-check selftest
    IDE
      Registers and Flags
      Memory hex dump
      Datapath pipeline
      Trace log
    Screenshots
      code.svg
      output.svg
      card.svg
    Documents
      .docx
      .html and PDF
      .md
    Agents
      CAT CLI
      Claude Code
      Gemini
      Antigravity
      Cursor
    MCP tools
      assemble
      run
      trace
      render
      report
      batch
    Opcode Vault
      Level 1
      Boss level
      Live play
```

<a id="rules"></a>

## 🧭 Quick Rules for Agents

> [!IMPORTANT]
> **Six non-negotiables. Everything else in this file expands on them.**
>
> 1. **Execute, never guess.** Every program is run through the simulator before any register or flag value is reported.
> 2. **Leading `0` on hex literals starting with A–F:** `0FFH`, never `FFH`.
> 3. **A label shares its line with an instruction:** `STOP: HLT`.
> 4. **Decimal vs. hex addresses differ:** `LDA 13` is `000DH`, `LDA 13H` is `0013H`.
> 5. **Every program ends with `HLT`.**
> 6. **Conditional jumps are run twice:** once taken, once not taken.

<a id="ide"></a>

## 🖥️ IDE Tour

<div align="center">

<img src="assets/catx8085-ide.png" alt="CAT×8085 IDE: registers and flags on the left, code editor in the center, memory hex dump on the right, datapath pipeline and trace log at the bottom" width="100%">

![Asm](https://img.shields.io/badge/Asm-0e7490?style=for-the-badge)
![Step](https://img.shields.io/badge/%C2%BB_Step-7c3aed?style=for-the-badge)
![Run](https://img.shields.io/badge/%E2%96%B6_Run-16a34a?style=for-the-badge)
![Stop](https://img.shields.io/badge/%E2%96%A0_Stop-dc2626?style=for-the-badge)
![Reset](https://img.shields.io/badge/%E2%86%BB_Reset-c2410c?style=for-the-badge)
![Speed](https://img.shields.io/badge/Spd%3A3%2Fs-334155?style=for-the-badge)
![Font](https://img.shields.io/badge/Aa_Font-334155?style=for-the-badge)
![Save](https://img.shields.io/badge/Save-475569?style=for-the-badge)
![GNUSim](https://img.shields.io/badge/GNUSim-0f766e?style=for-the-badge)

</div>

| Panel | Where | What it shows |
|---|---|---|
| **Toolbar** | Top | `Asm` · `Step` · `Run` · `Stop` · `Reset` · `Spd:3/s` · `Font` · `Save` · `GNUSim` |
| **Registers** | Top left | `A`, `BC`, `DE`, `HL`, `PSW`, `PC`, `SP`, `Int`, plus a binary/decimal readout of `A` |
| **Flag** | Top left | `S`, `Z`, `AC`, `P`, `C` with an indicator and 0/1 value |
| **Decimal – Hex Conversion** | Left | Decimal ↔ hex converter with a binary and parity readout (`BIN: 0000 0000b • P=1 (EVEN)`) |
| **I/O Ports** | Left | Port number with `−` / `+`, value field, **Update Port Value** |
| **Memory** | Left | Address with `−` / `+`, value field, **Update Memory** |
| **CAT×8085 IDE** | Center | Line-numbered, syntax-colored code editor |
| **8085 Datapath Pipeline** | Center, lower | `FETCH ▸ DECODE ▸ EXECUTE ▸ WRITE-BACK` animation at the current speed, a step counter, the MEM ↔ CPU bus, and CPU status |
| **Right tabs** | Right | `Data` · `Stack` · `KeyPad` · `Memory` · `I/O`. The Memory tab has a start-address field, jump buttons (`0000`, `2000`, `4200`), `▲` / `▼` paging, a `Table` view, and a hex dump with an ASCII column |
| **Assembler & Trace Log** | Bottom right | Per-line assembled instructions with labels resolved to addresses, then the final register summary |
| **Load bar** | Bottom | `Load me at: 4200H`, file name (`untitled.asm`), **Open** |

### ⚙️ Datapath loop

```mermaid
flowchart LR
    MEM[("MEM")] -->|"opcode byte"| F["FETCH"]
    F --> D["DECODE"]
    D --> E["EXECUTE"]
    E --> W["WRITE-BACK"]
    W -->|"PC advances"| F
    W --> CPU["CPU: registers + flags"]
    classDef stage fill:#0f172a,stroke:#38bdf8,color:#facc15
    class F,D,E,W stage
```

### 📸 Worked example captured from the IDE

```asm
MVI A, 50H
MVI B, 20H
SUB B
JNZ NOTEQUAL
MVI C, 33H
NOTEQUAL: HLT
```

| Item | Result |
|---|---|
| Assembly | `Assembled 11B @ 4200H` (label `NOTEQUAL` resolves to `420AH`) |
| Final state | `A=30H`  `B=20H`  `C=00H`  `PC=420BH` in **5 steps** |
| Why `C` is `00H` | `SUB B` leaves a non-zero result, so `JNZ` is taken and `MVI C, 33H` is skipped |

> Re-run with `MVI B, 50H` to exercise the not-taken branch.

**Control flow** (addresses follow from the instruction sizes):

```mermaid
flowchart TD
    A["4200H · MVI A, 50H"] --> B["4202H · MVI B, 20H"]
    B --> C["4204H · SUB B<br/>A = 50H − 20H = 30H"]
    C --> D{"4205H · JNZ NOTEQUAL<br/>Z = 0 ?"}
    D -- "yes: taken" --> F["420AH · NOTEQUAL: HLT"]
    D -- "no: not taken" --> E["4208H · MVI C, 33H"]
    E --> F
    classDef hit fill:#16a34a,stroke:#166534,color:#ffffff
    classDef skip fill:#334155,stroke:#64748b,color:#cbd5e1,stroke-dasharray: 4 3
    class A,B,C,D,F hit
    class E skip
```

**Machine code map** (standard 8085 encodings; for real assignments, take the bytes from `assemble_8085`):

| Address | Bytes | Instruction |
|---|---|---|
| `4200H` | `3E 50` | `MVI A, 50H` |
| `4202H` | `06 20` | `MVI B, 20H` |
| `4204H` | `90` | `SUB B` |
| `4205H` | `C2 0A 42` | `JNZ NOTEQUAL` (target `420AH`, low byte first) |
| `4208H` | `0E 33` | `MVI C, 33H` *(skipped in this run)* |
| `420AH` | `76` | `NOTEQUAL: HLT` |

<a id="trigger"></a>

## 🎯 When to Trigger

Use this skill when:

- 🔹 The user invokes `/gnu8085` or mentions **catx8085**, or sends Intel 8085 assembly questions, lab practicals, or assignment PDFs.
- 🔹 The user asks for exact GNUSim8085 register and flag states: `A`, `BC`, `DE`, `HL`, `PSW`, `PC`, `SP`, `Int-Reg`, `S`, `Z`, `AC`, `P`, `C`.
- 🔹 The user wants authentic GNUSim8085 SVG snapshots of code input and Registers/Flags output embedded in `.docx`, `.html`, `.pdf`, or `.md` files.
- 🔹 The user invokes `/gnu8085 play` or asks to play the hidden **8085 Opcode Vault** mini-game.

<a id="workflow"></a>

## 🚀 Automation Workflow

```mermaid
flowchart LR
    A["📥 1. Parse"] --> B["✍️ 2. Author"]
    B --> C["▶️ 3. Execute & Verify"]
    C --> D["📸 4. Capture SVGs"]
    D --> E["📦 5. Export"]
    C -. "every conditional jump:<br/>taken + not taken" .-> C
```

### 1 · 📥 Parse Assignment

Extract every 8085 question, input literal (binary, octal, decimal, hex), memory address, and I/O port from the prompt or attached PDF.

### 2 · ✍️ Author Strict GNUSim8085 Assembly

Follow the [Syntax Rules](#syntax). End every program with `HLT`.

### 3 · ▶️ Execute & Verify (Never Guess)

Run every program through `scripts/sim8085_tui.py` or `scripts/sim8085_mcp_agent.py`. For conditional jumps, run **both** the taken and the not-taken branch.

```mermaid
flowchart TD
    P{"Program has a<br/>conditional jump?"} -->|no| R1["Run once to HLT"]
    P -->|yes| T["Run with the branch TAKEN"]
    T --> N["Run with the branch NOT TAKEN"]
    N --> V["Record both outcomes"]
    R1 --> V
    V --> OK["✅ Safe to report registers and flags"]
```

### 4 · 📸 Capture GNUSim8085 SVG Snapshots

Call `render_code_svg`, `render_output_svg`, and `render_assignment_card_svg` (or the MCP tool `render_gnusim_svg`).

| Output file | What it contains |
|---|---|
| `<prefix>_code.svg` | GNUSim8085 syntax-highlighted code editor card |
| `<prefix>_output.svg` | GNUSim8085 Registers and Flags output panel |
| `<prefix>_card.svg` | Combined Question + Registers/Flags + Code assignment sheet |

### 5 · 📦 Export Submission Document

Build multi-question `.docx`, `.html` (print-to-PDF), or `.md` reports with `export_assignment_document` (or the MCP tool `generate_assignment_report`).

### 🔁 Session Sequence

```mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant A as Agent
    participant S as Simulator
    participant V as SVG engine
    participant X as Exporter
    U->>A: /gnu8085 and an assignment PDF
    A->>A: Parse questions, literals, addresses, ports
    A->>A: Author strict GNUSim8085 assembly
    loop every question
        A->>S: assemble_8085, then run_8085
        S-->>A: Hex bytes, registers, flags
        opt conditional jump
            A->>S: run again with the other branch
            S-->>A: Second set of registers and flags
        end
        A->>V: render_gnusim_svg
        V-->>A: prefix_code.svg, prefix_output.svg, prefix_card.svg
    end
    A->>X: generate_assignment_report
    X-->>A: .docx, .html or .md
    A-->>U: Finished answer sheet
```

<a id="syntax"></a>

## ✍️ Assembly Syntax Rules

| Rule | ✅ Correct | ❌ Wrong |
|---|---|---|
| Hex literals starting with `A`–`F` get a leading `0` | `0FFH`, `0F0H`, `0A5H`, `0AH`, `0FH` | `FFH`, `F0H`, `A5H` (parsed as undefined labels) |
| A label shares its line with an instruction | `STOP: HLT`<br>`LOOP: DCR B` | `STOP:` on one line, `HLT` on the next |
| Decimal vs. hex addressing | `LDA 13` reads decimal 13 = `000DH`<br>`LDA 13H` reads hex `0013H` | Treating `LDA 13` as hex |
| Program termination | Last instruction is `HLT` | No `HLT` |

<a id="accuracy"></a>

## 🧠 Hardware Accuracy Matrix

| Subsystem | GNUSim8085 Exact Rule |
|---|---|
| **Startup state** | `PC = 4200H`, `SP = FFFFH`, `PSW = 00 00` (updates only on `POP PSW`), `Int-Reg = 00` |
| **Logical ops** | `ANA`/`ANI` set `CY=0, AC=1` · `ORA`/`ORI`/`XRA`/`XRI` set `CY=0, AC=0` · `CMA` touches no flags |
| **Data transfer** | `MOV`, `MVI`, `LDA`, `STA`, `IN`, `OUT`, `LXI`, `LDAX`, `STAX`, `INX`, `DCX` affect no flags |
| **Half-borrow (AC)** | `SUB`/`SBB`/`SUI`/`SBI`/`CMP`/`CPI` use `(A & 0xF) < (V & 0xF) + CY` — e.g. `3AH - 3AH` → `Z=1, AC=0, P=1, C=0` |
| **Inc / Dec** | `INR` and `DCR` update `S`, `Z`, `AC`, `P` while preserving `CY` |

<a id="cpu"></a>

## 🧩 8085 CPU at a Glance

### Register file

```text
8-bit pairs                          16-bit registers
┌───────┬───────┐                    ┌─────────────────┐
│   B   │   C   │  = BC              │       PC        │  program counter
├───────┼───────┤                    ├─────────────────┤
│   D   │   E   │  = DE              │       SP        │  stack pointer
├───────┼───────┤                    └─────────────────┘
│   H   │   L   │  = HL   (M = byte at [HL])
└───────┴───────┘

┌───────┬──────────────────────────┐
│   A   │ S  Z  -  AC  -  P  -  CY │  = PSW  (accumulator + flags)
└───────┴──────────────────────────┘
```

### Flag register layout

| Bit | 7 | 6 | 5 | 4 | 3 | 2 | 1 | 0 |
|---|:-:|:-:|:-:|:-:|:-:|:-:|:-:|:-:|
| **Flag** | `S` | `Z` | – | `AC` | – | `P` | – | `CY` |
| **Meaning** | Sign | Zero | unused | Aux carry | unused | Parity | unused | Carry |

### Flag impact heatmap

| Instruction group | S | Z | AC | P | CY |
|---|:-:|:-:|:-:|:-:|:-:|
| `SUB` `SBB` `SUI` `SBI` `CMP` `CPI` | 🟩 | 🟩 | 🟩 | 🟩 | 🟩 |
| `ANA` `ANI` | 🟩 | 🟩 | 🟦 `1` | 🟩 | 🟦 `0` |
| `ORA` `ORI` `XRA` `XRI` | 🟩 | 🟩 | 🟦 `0` | 🟩 | 🟦 `0` |
| `INR` `DCR` | 🟩 | 🟩 | 🟩 | 🟩 | ⬜ |
| `CMA` | ⬜ | ⬜ | ⬜ | ⬜ | ⬜ |
| `MOV` `MVI` `LDA` `STA` `IN` `OUT` `LXI` `LDAX` `STAX` `INX` `DCX` | ⬜ | ⬜ | ⬜ | ⬜ | ⬜ |

🟩 updated from the result · 🟦 forced to the value shown · ⬜ unchanged

### Memory map (not to scale)

```text
FFFFH ┌──────────────────────────────────┐  SP starts here, stack grows down
      │             Stack  ↓             │
      │              · · ·               │
      │           free memory            │
      │              · · ·               │
4200H ├──────────────────────────────────┤  PC starts here, "Load me at"
      │           your program           │
      ├──────────────────────────────────┤
      │   low memory (LDA 13 -> 000DH)   │
0000H └──────────────────────────────────┘
```

<a id="tools"></a>

## 🛠️ MCP Tool Arsenal

| Tool | Purpose |
|---|---|
| `assemble_8085` | Assemble source code, validate syntax, and return hex machine bytes |
| `run_8085` | Execute to `HLT` with optional preloaded RAM/I/O and return registers + flags |
| `trace_8085` | Step-by-step execution trace with per-line PC and register deltas |
| `render_gnusim_svg` | Render authentic GNUSim8085 SVG screenshots (code, output, combined card) |
| `generate_assignment_report` | Build complete `.docx`, `.html`, or `.md` assignment sheets with embedded SVGs |
| `solve_practical_batch` | Batch-verify multiple questions from a single JSON spec |

```mermaid
flowchart LR
    S1["assemble_8085<br/>hex bytes"] --> S2["run_8085<br/>registers + flags"]
    S2 --> S3["trace_8085<br/>per-step deltas"]
    S2 --> S4["render_gnusim_svg<br/>3 SVG cards"]
    S3 --> S4
    S4 --> S5["generate_assignment_report<br/>.docx / .html / .md"]
    B["solve_practical_batch<br/>many questions, one JSON spec"]
    classDef tool fill:#0f172a,stroke:#38bdf8,color:#e2e8f0
    classDef batch fill:#0f172a,stroke:#facc15,color:#facc15,stroke-dasharray: 4 3
    class S1,S2,S3,S4,S5 tool
    class B batch
```

<a id="platforms"></a>

## 🔌 Connected AI Platforms

| Platform | Command | Config & Skill Paths |
|---|---|---|
| 🐱 **CAT CLI** | `/gnu8085` | `.cat/mcp_servers.json`, `.cat/skills/gnu8085/SKILL.md`, `.cat/commands/gnu8085.md` |
| 🟠 **Claude Code** | `/gnu8085` | `.mcp.json`, `.claude/skills/gnu8085/SKILL.md`, `.claude/commands/gnu8085.md` |
| 🔷 **Gemini App & CLI** | `/gnu8085` | Native Gemini Skill + `.gemini/settings.json`, `.gemini/commands/gnu8085.toml`, `.gemini/skills/gnu8085/SKILL.md` |
| 🌌 **Antigravity** | `/gnu8085` | `.agents/mcp_config.json`, `.agent/skills/gnu8085/SKILL.md`, `.agent/workflows/gnu8085.md`, `.agent/rules/gnu8085.md` |

### 🌳 Installed layout (from the platform paths)

```text
your-project/
├── scripts/
│   ├── sim8085_tui.py              engine + terminal IDE   (v5.4.0)
│   └── sim8085_mcp_agent.py        MCP agent               (v3.1.0)
├── .cat/                           CAT CLI
│   ├── mcp_servers.json
│   ├── skills/gnu8085/SKILL.md
│   └── commands/gnu8085.md
├── .mcp.json                       Claude Code MCP config
├── .claude/
│   ├── skills/gnu8085/SKILL.md
│   └── commands/gnu8085.md
├── .gemini/                        Gemini App & CLI
│   ├── settings.json
│   ├── commands/gnu8085.toml
│   └── skills/gnu8085/SKILL.md
├── .agents/mcp_config.json         Antigravity MCP config
└── .agent/
    ├── skills/gnu8085/SKILL.md
    ├── workflows/gnu8085.md
    └── rules/gnu8085.md
```

<a id="commands"></a>

## ⌨️ Command Cheat Sheet

| Goal | Command |
|---|---|
| Start the skill in any connected agent | `/gnu8085` |
| Play the Opcode Vault mini-game | `/gnu8085 play` |
| Verify the simulator (all 58 checks) | `python scripts/sim8085_tui.py selftest` |
| Wire every platform, non-destructively | `python scripts/sim8085_mcp_agent.py --install-all . --global` |

<a id="gotchas"></a>

## ⚠️ Gotchas

> [!WARNING]
> **Never omit the leading `0` on A–F hex literals.** Write `0FFH`, not `FFH`, or GNUSim8085 treats them as undefined labels.

> [!IMPORTANT]
> **Always re-run the selftest after modifying simulator code** to confirm all 58 checks pass:
>
> ```bash
> python scripts/sim8085_tui.py selftest
> ```

<a id="vault"></a>

<details>
<summary><b>🎮 [EASTER EGG] Play "8085 Opcode Vault" Mini-Game (Click to Unlock)</b></summary>

<br>

Try the sample puzzles in [references/opcode-vault.md](references/opcode-vault.md), or launch the live challenge below:

### 🕹️ Interactive Agent Mode

Type `/gnu8085 play` in Gemini, CAT CLI, Claude Code, or Antigravity to start a live **3-round 8085 Opcode Vault** challenge where the agent generates fresh assembly puzzles and verifies your answers on the live 8085 CPU!

```mermaid
flowchart TB
    S["/gnu8085 play"] --> G
    subgraph loop["Repeat for 3 rounds"]
        G["Agent generates a fresh puzzle"] --> U["You predict the registers and flags"]
        U --> V["Agent verifies on the live 8085 CPU"]
        V --> G
    end
    V --> E["Challenge complete"]
```

</details>

<br>

```text
 ██████╗ █████╗ ████████╗    ██╗  ██╗     █████╗  ██████╗  █████╗ ███████╗
██╔════╝██╔══██╗╚══██╔══╝    ╚██╗██╔╝    ██╔══██╗██╔═████╗██╔══██╗██╔════╝
██║     ███████║   ██║        ╚███╔╝     ╚█████╔╝██║██╔██║╚█████╔╝███████╗
██║     ██╔══██║   ██║        ██╔██╗     ██╔══██╗████╔╝██║██╔══██╗╚════██║
╚██████╗██║  ██║   ██║       ██╔╝ ██╗    ╚█████╔╝╚██████╔╝╚█████╔╝███████║
 ╚═════╝╚═╝  ╚═╝   ╚═╝       ╚═╝  ╚═╝     ╚════╝  ╚═════╝  ╚════╝ ╚══════╝
  GNUSim8085-exact Intel 8085 simulator · IDE · SVG screenshots · /gnu8085
```

<div align="center">

<sub>CAT×8085 · <code>catx8085</code> · simulator v5.4.0 · MCP agent v3.1.0</sub>

</div>