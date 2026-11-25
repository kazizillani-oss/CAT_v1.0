# Third-Party Attributions & Open Source Notices

CAT CLI integrates open-source Agent Skills, developer workflows, and Model Context Protocol (MCP) standards. We deeply thank and credit the original creators, maintainers, and organizations for their extraordinary work.

All third-party skills remain licensed under their respective upstream open-source licenses. Inclusion in CAT CLI does not imply endorsement by the original authors.

---

## Bundled Agent Skill Ecosystems

| # | CAT Skill ID | Skill / Ecosystem | Original Creator | Repository | License | Upstream Commit |
|---:|---|---|---|---|---|---|
| 1 | `rea-reverse-engineer` | Reverse Engineer Anything (REA) | morluto (`@morluto`) | https://github.com/morluto/rea | MIT | `3cb75d46bf6e` |
| 2 | `archify` | Archify Codebase Architecture Mapper | tt-a1i (`@tt-a1i`) | https://github.com/tt-a1i/archify | MIT | `e37848822238` |
| 3 | `remotion-best-practices` | Remotion Best Practices | Jonny Burger & Remotion Team (`@remotion-dev`) | https://github.com/remotion-dev/skills | MIT | `7e541aa4d736` |
| 4 | `skillopt-sleep` | SkillOpt Autonomous Skill Optimizer | Microsoft Research (`@microsoft`) | https://github.com/microsoft/SkillOpt | MIT | `45f65ca04f5f` |
| 5 | `page-mascot` | Page Mascot Cursor-Tracking Companion | nilbuild (`@nilbuild`) | https://github.com/nilbuild/page-mascot | MIT | `76a44ed91800` |
| 6 | `frontend-design` | Frontend Design System Guidelines | Anthropic (`@anthropic`) | https://github.com/anthropics/skills | MIT | `2c5958ecac7c` |
| 7 | `skill-creator` | Skill Creator Authoring & Packaging | Anthropic (`@anthropic`) | https://github.com/anthropics/skills/tree/main/skills/skill-creator | MIT | `a149b5c328ef` |
| 8 | `mcp-builder` | Model Context Protocol (MCP) Builder | Anthropic (`@anthropics`) | https://github.com/anthropics/skills | MIT | `cat_v0900` |
| 9 | `find-skills` | Find Skills Discovery & Search | Vercel Labs (`@vercel-labs`) | https://github.com/vercel-labs/skills/blob/main/skills/find-skills/SKILL.md | MIT | `c594e21a08bd` |
| 10 | `superpowers` | Superpowers Agent Capability Extension | Jesse Vincent (`@obra`) | https://github.com/obra/superpowers | MIT | `cat_v0900` |
| 11 | `ts-wizard` | TypeScript Wizardry (Matt Pocock Skills) | Matt Pocock (`@mattpocock`) | https://github.com/mattpocock/skills | MIT | `cat_v0900` |
| 12 | `ui-ux-pro-max` | UI/UX Pro Max Design System | Next Level Builder (`@nextlevelbuilder`) | https://github.com/nextlevelbuilder/ui-ux-pro-max-skill | MIT | `cat_v0900` |
| 13 | `cloudflare-security` | Cloudflare Edge Security & WAF Audit | Cloudflare (`@cloudflare`) | https://github.com/cloudflare/security-audit-skill | Apache-2.0 | `cat_v0900` |
| 14 | `addy-agent-skills` | Web Performance & Core Web Vitals | Addy Osmani (`@addyosmani`) | https://github.com/addyosmani/agent-skills | MIT | `cat_v0900` |
| 15 | `impeccable` | Impeccable Visual & Design Critique | Paul Bakaus (`@pbakaus`) | https://github.com/pbakaus/impeccable | MIT | `cat_v0900` |
| 16 | `humanizer` | Natural Humanizer & Tone Polishing | Blader (`@blader`) & CAT Team | https://github.com/blader/humanizer | MIT | `cat_v0900` |

## CAT-Native Core Skills (MIT)

- `brainstorming`, `planning`, `code-review`, `debugging`, `testing`, `security-audit`, `git-workflow`, `documentation`, `research`, `browser-automation`, `refactoring`, `seo-optimization`, `scientific-research`, `cat-project-analyzer`, `cat-auto-fix`, `cat-context-manager`, `cat-dependency-doctor`, `cat-performance`, `cat-api-builder`, `cat-database`, `cat-test-generator`, `cat-deployment`, `cat-quantum`.

## Security Notice for Audit Skills
- Bundled audit skills (`cloudflare-security`, `security-audit`) **never auto-execute on load**.
- Executing untrusted project-controlled code requires **OS-enforced sandbox isolation** (e.g., Docker/Podman/Firejail/bwrap); user approval alone does not bypass the isolation gate.
