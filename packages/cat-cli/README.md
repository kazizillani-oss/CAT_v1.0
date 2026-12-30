<p align="center">
  <img src="https://capsule-render.vercel.app/api?type=waving&color=0:09090b,30:312e81,65:155e75,100:09090b&height=240&section=header&text=CAT%20CLI&fontSize=82&fontColor=ffffff&fontAlignY=38&desc=CODING%20AGENT%20TERMINAL&descAlignY=61&descSize=18&animation=fadeIn" width="100%" alt="CAT CLI — Coding Agent Terminal" />
</p>

<h3 align="center">An AI-powered coding workspace built for your terminal (v1.0.5-ab).</h3>

<p align="center">
  Recommended collision-free command on Windows PowerShell, macOS & Linux: <code>catx</code> (also <code>cat-cli</code> and backward-compatible <code>cat</code>).
</p>

> **Windows PowerShell Note:** Built-in PowerShell alias `cat -> Get-Content` can show `Path[0]:`. Run **`catx`** (or **`cat-cli`**) to launch CAT CLI reliably without changing PowerShell aliases.

<p align="center">
  Agentic workflows · MCP connectivity · Developer tools · Interactive TUI
</p>

<p align="center">
  <a href="https://www.npmjs.com/package/@fomojiauth/catcli">
    <img src="https://img.shields.io/npm/v/%40fomojiauth%2Fcatcli?style=for-the-badge&logo=npm&logoColor=white&label=npm" alt="npm version">
  </a>
  <a href="https://www.npmjs.com/package/@fomojiauth/catcli">
    <img src="https://img.shields.io/npm/dt/%40fomojiauth%2Fcatcli?style=for-the-badge&logo=npm&logoColor=white&label=downloads" alt="npm downloads">
  </a>
  <a href="https://github.com/kazizillani-oss/CAT_v1.0/stargazers">
    <img src="https://img.shields.io/github/stars/kazizillani-oss/CAT_v1.0?style=for-the-badge&logo=github&label=stars" alt="GitHub stars">
  </a>
  <a href="https://github.com/kazizillani-oss/CAT_v1.0/network/members">
    <img src="https://img.shields.io/github/forks/kazizillani-oss/CAT_v1.0?style=for-the-badge&logo=github&label=forks" alt="GitHub forks">
  </a>
</p>

<p align="center">
  <a href="https://github.com/kazizillani-oss/CAT_v1.0/issues">
    <img src="https://img.shields.io/github/issues/kazizillani-oss/CAT_v1.0?style=for-the-badge&logo=github&label=issues" alt="GitHub issues">
  </a>
  <a href="https://github.com/kazizillani-oss/CAT_v1.0/commits/main">
    <img src="https://img.shields.io/github/last-commit/kazizillani-oss/CAT_v1.0?style=for-the-badge&logo=git&label=last%20commit" alt="Last commit">
  </a>
  <a href="https://github.com/kazizillani-oss/CAT_v1.0/blob/main/LICENSE">
    <img src="https://img.shields.io/github/license/kazizillani-oss/CAT_v1.0?style=for-the-badge&label=license" alt="License">
  </a>
  <img src="https://img.shields.io/badge/Node.js-18%2B-339933?style=for-the-badge&logo=nodedotjs&logoColor=white" alt="Node.js">
  <img src="https://img.shields.io/badge/Python-3.10%2B-3776AB?style=for-the-badge&logo=python&logoColor=white" alt="Python">
  <img src="https://img.shields.io/badge/Bun-compatible-000000?style=for-the-badge&logo=bun&logoColor=white" alt="Bun">
</p>

---

## 🐈 About CAT CLI

**CAT CLI (Coding Agent Terminal)** is an autonomous AI coding assistant, Model Context Protocol (MCP) client, and skeuomorphic terminal workstation designed for high-velocity software engineering, reasoning, and system design.

Built independently by **Kazi Zillani**, CAT CLI combines agent-oriented workflows, developer tools, and an interactive terminal experience.

## ✨ Features

- **Interactive terminal workspace** — Work directly from your terminal.
- **AI coding assistance** — Explore code, reason about problems, and handle development tasks.
- **Agent modes** — Purpose-oriented workflows for planning, building, debugging, and research.
- **MCP connectivity** — Connect compatible MCP servers and inspect their tools.
- **Bundled skills** — Reusable resources for architecture, reasoning, and frontend development.
- **Cross-platform launcher** — Install using npm and launch the CAT CLI application.

## ⚙️ Requirements

- Node.js 18 or newer
- Python 3.10 or newer
- Internet connection for initial installation

## 🚀 Installation

### npm

```bash
npm install -g @fomojiauth/catcli
```

### Launch CAT CLI

```bash
catx
```

**Windows PowerShell users:** Use `catx` instead of `cat`, because PowerShell already uses `cat` as an alias for `Get-Content`.

### Run without global installation

```bash
npx --yes --package @fomojiauth/catcli catx
```

### Bun

```bash
bun add -g @fomojiauth/catcli
```

### pnpm

```bash
pnpm add -g @fomojiauth/catcli
```

## ⚡ Quick Start

Launch the interactive terminal:

```bash
catx
```

Open a project:

```bash
catx /path/to/project
```

Run a headless query:

```bash
catx -p "Analyze the authentication architecture in src/"
```

Check the installed version:

```bash
catx --version
```

## 🧠 Bundled MCP Skills & Extensions

CAT CLI includes skill resources with attribution to their original creators.

| Skill | Description | Creator |
|---|---|---|
| **REA** | Reasoning & Execution Architecture | [Morluto](https://github.com/morluto/rea) |
| **Archify** | Architecture & Blueprinting | [tt-a1i](https://github.com/tt-a1i/archify) |
| **Remotion** | Code-Driven Video Synthesis | [Remotion](https://github.com/remotion-dev/skills) |
| **SkillOpt** | Skill & Context Optimization | [Microsoft Research](https://github.com/microsoft/skillopt) |
| **Page Mascot** | Interactive Cursor Companion | [nilbuild](https://github.com/nilbuild/page-mascot) |
| **Frontend Design** | Modern UI/UX Systems | [Anthropic Quickstarts](https://github.com/anthropics/anthropic-quickstarts) |

Please refer to the original projects for their respective licenses and usage terms.

## 🔌 Model Context Protocol (MCP)

CAT CLI supports connecting to local and remote MCP servers.

```text
/mcp list          List active MCP servers
/mcp connect <id>  Connect to an MCP server
/mcp tools <id>    Inspect tools provided by a server
```

Connected MCP tools integrate into CAT CLI's Extensions & Component Manager.

## 🔗 Project Links

- **npm:** https://www.npmjs.com/package/@fomojiauth/catcli
- **GitHub:** https://github.com/kazizillani-oss/CAT_v1.0
- **Official website:** https://catx.vercel.app

## 📜 License

MIT © Kazi Zillani

---

<p align="center">
  <strong>Built independently by Kazi Zillani.</strong>
  <br>
  <sub>CAT CLI — Code, reason, and build from your terminal.</sub>
</p>