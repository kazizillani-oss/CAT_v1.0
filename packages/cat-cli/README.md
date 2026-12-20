<!-- 3D-style animated header -->
<p align="center">
  <img src="https://capsule-render.vercel.app/api?type=waving&color=0:111827,50:312e81,100:0f766e&height=210&section=header&text=CAT%20CLI&fontSize=68&fontColor=ffffff&fontAlignY=38&desc=Coding%20Agent%20Terminal&descAlignY=60&descSize=19&animation=fadeIn" alt="CAT CLI — Coding Agent Terminal" width="100%" />
</p>

<div align="center">

### An AI-powered coding workspace in your terminal.

[![npm version](https://img.shields.io/npm/v/%40fomojiauth%2Fcatcli?style=for-the-badge&logo=npm&logoColor=white)](https://www.npmjs.com/package/@fomojiauth/catcli)
[![npm downloads](https://img.shields.io/npm/dw/%40fomojiauth%2Fcatcli?style=for-the-badge&logo=npm&logoColor=white)](https://www.npmjs.com/package/@fomojiauth/catcli)
[![GitHub stars](https://img.shields.io/github/stars/kazizillani-oss/CAT_v1.0?style=for-the-badge&logo=github)](https://github.com/kazizillani-oss/CAT_v1.0/stargazers)
[![GitHub forks](https://img.shields.io/github/forks/kazizillani-oss/CAT_v1.0?style=for-the-badge&logo=github)](https://github.com/kazizillani-oss/CAT_v1.0/network/members)

[![License](https://img.shields.io/github/license/kazizillani-oss/CAT_v1.0?style=for-the-badge)](LICENSE)
[![Last commit](https://img.shields.io/github/last-commit/kazizillani-oss/CAT_v1.0?style=for-the-badge&logo=git)](https://github.com/kazizillani-oss/CAT_v1.0/commits/main)
[![Open issues](https://img.shields.io/github/issues/kazizillani-oss/CAT_v1.0?style=for-the-badge&logo=github)](https://github.com/kazizillani-oss/CAT_v1.0/issues)
[![Node.js](https://img.shields.io/badge/Node.js-18%2B-339933?style=for-the-badge&logo=nodedotjs&logoColor=white)](https://nodejs.org/)
[![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)
[![Bun](https://img.shields.io/badge/Bun-compatible-000000?style=for-the-badge&logo=bun&logoColor=white)](https://bun.sh/)

</div>

---

**CAT CLI (Coding Agent Terminal)** is an AI-powered terminal coding workspace that brings agentic workflows, project reasoning, development tools, and Model Context Protocol (MCP) connectivity into one interactive interface.

Built as an independent project by **Kazi Zillani**, CAT CLI combines a terminal-first workflow with an extensible assistant experience.

## ✨ Highlights

- **Interactive terminal workspace** — work with CAT CLI directly from your terminal.
- **AI coding assistance** — ask questions, reason about code, and work through development tasks.
- **Agent modes** — use purpose-oriented workflows for planning, building, debugging, and research.
- **MCP connectivity** — connect compatible MCP servers and inspect their available tools.
- **Extensible skills** — use bundled skills for architecture, frontend work, and other workflows.
- **Cross-platform launcher** — install the npm launcher and run the Python-based CAT CLI.

## 🚀 Installation

### Requirements

- Node.js 18 or newer
- Python 3.10 or newer
- Internet connection for the initial Python package installation

### Install globally with npm

```bash
npm install -g @fomojiauth/catcli
```

### Launch CAT CLI

```bash
catx
```

On Windows PowerShell, use `catx`: `cat` is already an alias for PowerShell's `Get-Content`.

You can also run the package without a global install:

```bash
npx --yes --package @fomojiauth/catcli catx
```

### Other package managers

```bash
# Bun
bun add -g @fomojiauth/catcli

# pnpm
pnpm add -g @fomojiauth/catcli

# Yarn
yarn global add @fomojiauth/catcli
```

## ⚡ Quick Start

After installation, launch CAT CLI:

```bash
catx
```

From inside CAT CLI, choose a project/workspace and use the available modes and commands. To check the installed launcher version:

```bash
catx --version
```

## 🧠 Bundled Skills

CAT CLI includes integrations and skill resources with attribution to their original creators:

| Skill | Purpose | Original project |
|---|---|---|
| **REA** | Reasoning and execution architecture | [Morluto](https://github.com/morluto/rea) |
| **Archify** | Software architecture and blueprinting | [tt-a1i](https://github.com/tt-a1i/archify) |
| **Remotion** | Code-driven video creation with React | [Remotion](https://github.com/remotion-dev/skills) |
| **SkillOpt** | Skill and context optimization | [Microsoft](https://github.com/microsoft/skillopt) |
| **Page Mascot** | Interactive cursor companion | [nilbuild](https://github.com/nilbuild/page-mascot) |
| **Frontend Design** | Frontend design patterns and UI guidance | [Anthropic Quickstarts](https://github.com/anthropics/anthropic-quickstarts) |

Please refer to each upstream project for its own license and usage terms.

## 🔌 Model Context Protocol (MCP)

CAT CLI supports connecting to MCP servers and inspecting their tools from its MCP interface.

Common MCP commands:

```text
/mcp list          List active MCP servers
/mcp connect <id>  Connect to an MCP server
/mcp tools <id>    Inspect tools provided by a server
```

## 📦 Package

- **npm:** [@fomojiauth/catcli](https://www.npmjs.com/package/@fomojiauth/catcli)
- **Repository:** [kazizillani-oss/CAT_v1.0](https://github.com/kazizillani-oss/CAT_v1.0)
- **Website & project articles:** [catx.vercel.app](https://catx.vercel.app)

## 🤝 Contributing

Issues, ideas, and contributions are welcome. Please open an issue before starting a large change so the scope can be discussed.

## 📜 License

CAT CLI is released under the [MIT License](LICENSE).

---

<div align="center">
  <strong>Built independently by Kazi Zillani.</strong><br/>
  <sub>CAT CLI — Code, reason, and build from your terminal.</sub>
</div>