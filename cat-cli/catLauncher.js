'use strict';

/**
 * CAT CLI launcher — collision-free detection and launch-plan construction
 * for the EXISTING Python/Textual CAT CLI.
 *
 * Preferred launch order:
 *   1. Explicit override in `cat.executable` (anything other than bare defaults)
 *   2. `catx`    (collision-free primary command on Windows, macOS, and Linux)
 *   3. `cat-cli` (collision-free descriptive alias)
 *   4. `cat`     (Windows only — never bare GNU coreutils `cat` on POSIX!)
 *   5. `<python> -m calc_terminal` fallback
 *
 * Why `catx` instead of `cat` on Windows:
 *   PowerShell 5.1 and 7 ship a built-in alias `cat -> Get-Content`. Running
 *   bare `cat` without a profile override opens `Path[0]:` instead of CAT CLI.
 */

const { execFile } = require('child_process');
const fs = require('fs');
const os = require('os');
const path = require('path');

/** The importable CAT package name (calc_terminal), verified in-repo. */
const CAT_MODULE = 'calc_terminal';
/** Default collision-free CLI executable name. */
const DEFAULT_EXECUTABLE = 'catx';
/** Bare default names that trigger auto-detection instead of acting as overrides. */
const BARE_DEFAULTS = new Set(['catx', 'catx.exe', 'catx.cmd', 'cat-cli', 'cat-cli.exe', 'cat-cli.cmd', 'cat', 'cat.exe', 'cat.cmd']);
/** Probe run against candidate interpreters to confirm CAT is importable. */
const IMPORT_PROBE = `import ${CAT_MODULE}`;
const DEFAULT_TIMEOUT_MS = 10000;
const UNSAFE_CMD_CHARS = /[&|<>^%\r\n`"]/;

const CAT_MISSING_MESSAGE =
	'CAT — Coding Agent Terminal is not installed or could not be detected.';
const PYTHON_MISSING_MESSAGE =
	'CAT — Coding Agent Terminal could not be started.\n' +
	`No Python interpreter with the "${CAT_MODULE}" package was found.\n` +
	'Please select/configure a Python interpreter (cat.pythonPath) or install CAT — Coding Agent Terminal.';

/**
 * Extra platform directories where pip/npm/CAT installers place shims even
 * before an open terminal's PATH has refreshed.
 */
function getExtraSearchDirs({ platform = process.platform, env = process.env, homedir = os.homedir(), readdirSync = fs.readdirSync } = {}) {
	const dirs = [];
	const push = (p) => {
		if (p && !dirs.includes(p)) {
			dirs.push(p);
		}
	};
	if (platform === 'win32') {
		const localApp = env.LOCALAPPDATA || path.join(homedir, 'AppData', 'Local');
		const appData = env.APPDATA || path.join(homedir, 'AppData', 'Roaming');
		push(path.join(localApp, 'Programs', 'CAT', 'bin'));
		push(path.join(appData, 'npm'));
		push(path.join(homedir, '.local', 'bin'));
		// Standard per-user Python Scripts directories
		for (const root of [path.join(localApp, 'Programs', 'Python'), path.join(appData, 'Python')]) {
			try {
				for (const entry of readdirSync(root)) {
					if (/^Python\d+/i.test(entry)) {
						push(path.join(root, entry, 'Scripts'));
					}
				}
			} catch {
				// directory absent — skip
			}
		}
		// Microsoft Store Python local-packages Scripts
		try {
			const pkgRoot = path.join(localApp, 'Packages');
			for (const entry of readdirSync(pkgRoot)) {
				if (entry.startsWith('PythonSoftwareFoundation.Python.3.')) {
					const pyCache = path.join(pkgRoot, entry, 'LocalCache', 'local-packages');
					try {
						for (const sub of readdirSync(pyCache)) {
							if (/^Python\d+/i.test(sub)) {
								push(path.join(pyCache, sub, 'Scripts'));
							}
						}
					} catch {
						// skip
					}
				}
			}
		} catch {
			// skip
		}
	} else {
		push(path.join(homedir, '.local', 'bin'));
		push('/usr/local/bin');
		push('/opt/homebrew/bin');
	}
	return dirs;
}

/**
 * Minimal `which`. Scans PATH (plus optional extraDirs for unrefreshed PATHs)
 * without spawning a shell. On Windows also tries PATHEXT extensions.
 */
function whichCommand(name, { platform = process.platform, env = process.env, existsSync = fs.existsSync, extraDirs = [] } = {}) {
	if (!name || name.includes('"')) {
		return null;
	}
	if (name.includes(path.sep) || name.includes('/')) {
		return existsSync(name) ? name : null;
	}
	const pathDirs = (env.PATH || env.Path || '').split(path.delimiter).filter(Boolean);
	const dirs = [...pathDirs];
	for (const d of (extraDirs || [])) {
		if (d && !dirs.includes(d)) {
			dirs.push(d);
		}
	}
	const exts = platform === 'win32'
		? (env.PATHEXT || '.COM;.EXE;.BAT;.CMD').split(';').filter(Boolean)
		: [''];
	for (const dir of dirs) {
		for (const ext of exts) {
			const candidate = path.join(dir, name + ext);
			try {
				if (existsSync(candidate)) {
					return candidate;
				}
			} catch {
				// unreadable directory — skip
			}
		}
	}
	return null;
}

/**
 * Split a configured command string into [executable, ...args], honouring
 * double quotes.
 */
function parseCommandString(command) {
	const parts = [];
	const re = /"([^"]*)"|(\S+)/g;
	let match;
	while ((match = re.exec(command)) !== null) {
		parts.push(match[1] !== undefined ? match[1] : match[2]);
	}
	return parts;
}

/** Quote a single token for display / terminal.sendText (safe for spaces, parens, etc.). */
function quoteToken(token, platform = process.platform) {
	if (!/[^A-Za-z0-9_.\-\/\\:@+=,]/.test(token)) {
		return token;
	}
	return platform === 'win32'
		? `"${token.replace(/"/g, '')}"`
		: `"${token.replace(/"/g, '\\"')}"`;
}

/**
 * Python candidate list, in priority order.
 */
function pythonCandidates({ platform = process.platform, pythonPath = '', vscodePython = '', workspaceRoot = '', autoDetect = true, env = process.env, existsSync = fs.existsSync, which = whichCommand } = {}) {
	const candidates = [];
	const push = (kind, command, extraArgs) => {
		if (command) {
			candidates.push({ kind, command, args: [...(extraArgs || [])] });
		}
	};

	if (pythonPath && pythonPath.trim()) {
		push('explicit', pythonPath.trim());
	}
	if (autoDetect && vscodePython && vscodePython.trim()) {
		push('vscode-python', vscodePython.trim());
	}
	if (autoDetect && workspaceRoot) {
		const venvNames = ['.venv', 'venv', 'env'];
		const pythonRel = platform === 'win32'
			? ['Scripts', 'python.exe']
			: ['bin', 'python'];
		for (const name of venvNames) {
			const interpreter = path.join(workspaceRoot, name, ...pythonRel);
			if (existsSync(interpreter)) {
				push(`venv:${name}`, interpreter);
			}
		}
	}
	if (autoDetect && which('conda', { platform, env, existsSync })) {
		push('conda', 'conda', ['run', '-n', 'base', 'python']);
	}
	if (autoDetect && workspaceRoot && existsSync(path.join(workspaceRoot, 'pyproject.toml'))
		&& which('poetry', { platform, env, existsSync })) {
		push('poetry', 'poetry', ['run', 'python']);
	}
	if (autoDetect) {
		if (platform === 'win32') {
			push('py', 'py', ['-3']);
			push('python', 'python');
		} else {
			push('python3', 'python3');
			push('python', 'python');
		}
	}
	return candidates;
}

/**
 * Run a short-lived non-interactive verification process safely with shell:false.
 * On Windows, .cmd/.bat shims cannot run with shell:false directly in Node 20+,
 * so they are invoked via cmd.exe /d /s /c only after rejecting metacharacters.
 */
function runProbe(command, args, { timeoutMs = DEFAULT_TIMEOUT_MS, platform = process.platform, env = process.env } = {}) {
	return new Promise((resolve) => {
		let execCmd = command;
		let execArgs = Array.isArray(args) ? [...args] : [];
		if (platform === 'win32' && /\.(cmd|bat)$/i.test(String(command))) {
			const allTokens = [command, ...execArgs];
			if (allTokens.some((t) => UNSAFE_CMD_CHARS.test(String(t)))) {
				resolve({ ok: false, stdout: '', stderr: '', code: -1, error: 'Rejected unsafe shell characters in batch command.' });
				return;
			}
			const quoted = allTokens.map((t) => (/\s/.test(t) ? `"${t}"` : t)).join(' ');
			execCmd = env.ComSpec || 'cmd.exe';
			execArgs = ['/d', '/s', '/c', `"${quoted}"`];
		}
		try {
			const child = execFile(execCmd, execArgs, {
				timeout: timeoutMs,
				windowsHide: true,
				shell: false,
				windowsVerbatimArguments: (platform === 'win32' && /\.(cmd|bat)$/i.test(String(command))),
				encoding: 'utf8',
				env,
			}, (error, stdout, stderr) => {
				const code = error && typeof error.code === 'number' ? error.code : (error ? -1 : 0);
				resolve({
					ok: !error,
					code,
					stdout: typeof stdout === 'string' ? stdout : '',
					stderr: typeof stderr === 'string' ? stderr : '',
					error: error ? (error.message || String(error)) : null,
				});
			});
			child.on('error', () => { /* handled via callback */ });
		} catch (error) {
			resolve({ ok: false, code: -1, stdout: '', stderr: '', error: error.message || String(error) });
		}
	});
}

/** Verify that a candidate interpreter can import the CAT package. */
async function verifyInterpreter(candidate, options = {}) {
	const probe = await runProbe(candidate.command, [...candidate.args, '-c', IMPORT_PROBE], options);
	return { verified: probe.ok, probe };
}

/** Verify that a resolved CAT CLI executable genuinely runs (`--version`). */
async function verifyExecutable(command, args = [], options = {}) {
	const probe = await runProbe(command, [...args, '--version'], options);
	const out = (probe.stdout || '').trim();
	const looksLikeCat = /cat|cct|\d+\.\d+/i.test(out);
	return { verified: Boolean(probe.ok && looksLikeCat), versionOutput: out, probe };
}

/** Find a Python interpreter that can import calc_terminal. */
async function findVerifiedPython(candidates, { verify = verifyInterpreter, ...probeOptions } = {}) {
	for (const candidate of candidates) {
		const { verified, probe } = await verify(candidate, probeOptions);
		if (verified) {
			return { candidate, probe };
		}
	}
	return null;
}

/**
 * Resolve the collision-free CAT launcher.
 * Order:
 *   1. Explicit override in `cat.executable` (not bare catx/cat-cli/cat/cat.exe)
 *   2. Venv Scripts/bin (`catx`, then `cat-cli`, then `cat` on win32)
 *   3. Verified Python Scripts dir (`catx`, then `cat-cli`, then `cat.exe` on win32)
 *   4. PATH + extra Windows install dirs (`catx` -> `cat-cli` -> `cat.exe` win32 / `cct` posix)
 *   5. null -> caller falls back to `<python> -m calc_terminal`
 */
function resolveCatLauncher({ command = '', workspaceRoot = '', python = null, platform = process.platform, env = process.env, existsSync = fs.existsSync, which = whichCommand, extraDirs = null } = {}) {
	const out = { kind: null, file: null, tokens: null };
	const trimmed = (command || '').trim();
	if (trimmed && !BARE_DEFAULTS.has(trimmed.toLowerCase())) {
		const tokens = parseCommandString(trimmed);
		if (tokens.length) {
			if (platform === 'win32' && tokens[0].toLowerCase() === 'cat') {
				tokens[0] = 'cat.exe';
			}
			out.kind = 'configured';
			out.tokens = tokens;
			out.file = tokens[0];
			return out;
		}
	}

	const preferredNames = platform === 'win32'
		? ['catx.exe', 'catx.cmd', 'cat-cli.exe', 'cat-cli.cmd', 'cat.exe', 'cat.cmd']
		: ['catx', 'cat-cli', 'cct'];

	if (workspaceRoot) {
		const scriptDir = platform === 'win32' ? 'Scripts' : 'bin';
		for (const envName of ['.venv', 'venv', 'env']) {
			for (const name of preferredNames) {
				const exe = path.join(workspaceRoot, envName, scriptDir, name);
				if (existsSync(exe)) {
					out.kind = 'venv-script';
					out.file = exe;
					out.tokens = [exe];
					return out;
				}
			}
		}
	}

	if (python && python.candidate && typeof python.candidate.command === 'string') {
		const pyCmd = python.candidate.command;
		if (pyCmd.includes(path.sep) || pyCmd.includes('/')) {
			const pyDir = path.dirname(pyCmd);
			const subs = platform === 'win32' ? ['Scripts', ''] : [''];
			for (const sub of subs) {
				for (const name of preferredNames) {
					const candidateExe = sub ? path.join(pyDir, sub, name) : path.join(pyDir, name);
					if (existsSync(candidateExe)) {
						out.kind = 'python-script';
						out.file = candidateExe;
						out.tokens = [candidateExe];
						return out;
					}
				}
			}
		}
	}

	const searchExtras = extraDirs !== null ? extraDirs : getExtraSearchDirs({ platform, env });
	const lookupNames = platform === 'win32'
		? ['catx', 'cat-cli', 'cat']
		: ['catx', 'cat-cli', 'cct'];
	for (const name of lookupNames) {
		const found = which(name, { platform, env, existsSync, extraDirs: searchExtras });
		if (found) {
			out.kind = 'path';
			out.file = found;
			out.tokens = [found];
			return out;
		}
	}
	return out;
}

module.exports = {
	CAT_MODULE,
	DEFAULT_EXECUTABLE,
	CAT_MISSING_MESSAGE,
	PYTHON_MISSING_MESSAGE,
	findVerifiedPython,
	getExtraSearchDirs,
	parseCommandString,
	pythonCandidates,
	quoteToken,
	resolveCatLauncher,
	runProbe,
	verifyExecutable,
	verifyInterpreter,
	whichCommand,
};
