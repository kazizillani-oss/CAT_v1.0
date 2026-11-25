---
name: cloudflare-security
description: Comprehensive application and Cloudflare edge security audit: WAF rules, Zero Trust, SSRF/XSS/Injection prevention, CSP, Workers security, and secret leak checks.
---

# Cloudflare Edge Security & Application Security Audit
*Credited to Cloudflare (`@cloudflare`) — `https://github.com/cloudflare/security-audit-skill` (Apache-2.0)*

## Mandatory Safety & Execution Policy
1. **NEVER Auto-Run on Load**: Simply loading, enabling, installing, or detecting this skill MUST NEVER automatically scan, execute project scripts, run tests, or probe external URLs.
2. **Static Inspection First**: Always start with read-only static inspection (`read_file`, `search_workspace`, `security_scanner`) of Workers configs (`wrangler.toml`), middleware, CORS, CSP headers, auth handlers, and secret hygiene.
3. **OS-Enforced Isolation Gate Before Any Code Execution**:
   - Executing project-controlled code, PoCs, local builds, or dynamic exploit/test harnesses during a security audit is **blocked unless OS-enforced isolation is verified** (`verify_os_sandbox_isolation()` via container runtime such as Docker/Podman, Linux `firejail`/`bwrap`, or restricted OS sandbox container).
   - **User approval alone MUST NOT bypass OS isolation** when running untrusted repository code under a security audit.

## Security Audit Checklist
1. **Edge & Zero Trust**: Verify Cloudflare Access policies, JWT signature verification, origin-pull mTLS, and strict WAF rate limiting.
2. **Input & Injection Defense**: Audit parameterized SQL/D1 queries, command arguments (`shell=False`), SSRF allowlists, and strict CORS origins (never wildcard `*` with credentials).
3. **Secret & Config Hygiene**: Ensure API tokens, signing keys, and bindings (`env.*`) are never hardcoded in JS/TS/Python sources or exported transcripts.
4. **Remediation Output**: Report severity, exact file/line, exploit precondition, and concrete code-level remediation steps.
