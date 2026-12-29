'use strict';

/**
 * CAT CLI Intelligent Installation Recovery & Diagnostics Manager.
 *
 * Recovery order (strictly user-initiated; cancellation never triggers fallback):
 *   0. Existing CAT CLI verification (catx -> cat-cli -> cat (win32) -> python -m calc_terminal)
 *   1. Level 1 — PyPI (`python -m pip install --upgrade cct-cli`, retry with `--user`)
 *   2. Level 2 — npm (`npm install -g @fomojiauth/catcli`)
 *   3. Level 3 — GitHub stable release clone into extension global storage cache +
 *                validated `catSetup.exe` (SHA-256 checksum or Authenticode signature;
 *                never silently elevates, never clones into user workspace)
 */

const crypto = require('crypto');
const fs = require('fs');
const os = require('os');
const path = require('path');
const {
	getExtraSearchDirs,
	pythonCandidates,
	resolveCatLauncher,
	runProbe,
	verifyExecutable,
	whichCommand,
} = require('./catLauncher');

const PYPI_PACKAGE = 'cct-cli';
const NPM_PACKAGE = '@fomojiauth/catcli';
const GITHUB_REPO = 'https://github.com/kazizillani-oss/CAT_v1.0.git';
const INSTALL_TIMEOUT_MS = 180000;

function sha256File(filePath, { readFileSync = fs.readFileSync } = {}) {
	const buf = readFileSync(filePath);
	return crypto.createHash('sha256').update(buf).digest('hex').toLowerCase();
}

/**
 * Collect real environment diagnostics for troubleshooting & VS Code Output logs.
 */
async function collectDiagnostics({
	platform = process.platform,
	env = process.env,
	existsSync = fs.existsSync,
	which = whichCommand,
	run = runProbe,
	workspaceRoot = '',
	extraDirs = null,
} = {}) {
	const extras = extraDirs !== null ? extraDirs : getExtraSearchDirs({ platform, env });
	const pyList = pythonCandidates({ platform, workspaceRoot, env, existsSync, which });
	let pythonInfo = { available: false, command: null, version: null, pipAvailable: false };
	for (const cand of pyList) {
		const ver = await run(cand.command, [...cand.args, '--version'], { timeoutMs: 6000, platform, env });
		if (ver.ok && /Python\s+\d+/i.test(`${ver.stdout} ${ver.stderr}`)) {
			const pip = await run(cand.command, [...cand.args, '-m', 'pip', '--version'], { timeoutMs: 6000, platform, env });
			pythonInfo = {
				available: true,
				command: cand.command,
				args: cand.args,
				version: (`${ver.stdout} ${ver.stderr}`).trim(),
				pipAvailable: Boolean(pip.ok),
			};
			break;
		}
	}

	const npmPath = which('npm', { platform, env, existsSync, extraDirs: extras });
	let npmInfo = { available: false, path: null, version: null };
	if (npmPath) {
		const ver = await run(npmPath, ['--version'], { timeoutMs: 6000, platform, env });
		npmInfo = {
			available: Boolean(ver.ok),
			path: npmPath,
			version: ver.ok ? ver.stdout.trim() : null,
		};
	}

	const gitPath = which('git', { platform, env, existsSync, extraDirs: extras });
	const existing = [];
	const probeNames = platform === 'win32' ? ['catx', 'cat-cli', 'cat'] : ['catx', 'cat-cli', 'cct'];
	for (const nm of probeNames) {
		const found = which(nm, { platform, env, existsSync, extraDirs: extras });
		if (found) {
			existing.push({ name: nm, path: found });
		}
	}

	const shell = platform === 'win32'
		? (env.PSModulePath ? `PowerShell / ${env.ComSpec || 'cmd.exe'}` : (env.ComSpec || 'cmd.exe'))
		: (env.SHELL || 'sh');

	return {
		os: `${os.type()} ${os.release()} (${os.arch()})`,
		platform,
		windowsVersion: platform === 'win32' ? os.release() : 'N/A',
		shell,
		python: pythonInfo,
		npm: npmInfo,
		git: { available: Boolean(gitPath), path: gitPath || null },
		existingExecutables: existing,
	};
}

/**
 * Validate `catSetup.exe` before execution:
 *   1. File must exist and be non-empty.
 *   2. Must match a companion `.sha256` checksum sidecar OR pass Windows
 *      Authenticode signature verification (`Get-AuthenticodeSignature`).
 */
async function verifyInstallerSecurity(installerPath, {
	platform = process.platform,
	env = process.env,
	existsSync = fs.existsSync,
	readFileSync = fs.readFileSync,
	statSync = fs.statSync,
	run = runProbe,
} = {}) {
	if (!installerPath || !existsSync(installerPath)) {
		return { verified: false, reason: 'catSetup.exe was not found in the official release/repository.' };
	}
	try {
		const st = statSync(installerPath);
		if (!st || st.size <= 0) {
			return { verified: false, reason: 'catSetup.exe is empty (0 bytes).' };
		}
	} catch (e) {
		return { verified: false, reason: `Cannot stat catSetup.exe: ${e.message}` };
	}

	// Check companion SHA-256 sidecar first
	const sidecar = `${installerPath}.sha256`;
	if (existsSync(sidecar)) {
		try {
			const raw = String(readFileSync(sidecar, 'utf8')).trim();
			const match = raw.match(/([0-9a-fA-F]{64})/);
			if (match) {
				const actual = sha256File(installerPath, { readFileSync });
				if (actual === match[1].toLowerCase()) {
					return { verified: true, method: 'sha256', hash: actual };
				}
				return { verified: false, reason: `SHA-256 mismatch for catSetup.exe (expected ${match[1].toLowerCase()}, got ${actual}).` };
			}
		} catch (e) {
			return { verified: false, reason: `Failed reading checksum sidecar: ${e.message}` };
		}
	}

	// Fallback: valid Windows Authenticode signature
	if (platform === 'win32') {
		const escaped = installerPath.replace(/'/g, "''");
		const res = await run('powershell', [
			'-NoProfile', '-NonInteractive', '-Command',
			`(Get-AuthenticodeSignature -LiteralPath '${escaped}').Status`,
		], { timeoutMs: 12000, platform, env });
		if (res.ok && res.stdout.trim().toLowerCase() === 'valid') {
			return { verified: true, method: 'authenticode' };
		}
		return {
			verified: false,
			reason: `catSetup.exe has no valid SHA-256 sidecar or Authenticode signature (status: ${(res.stdout || res.error || 'unknown').trim()}). Refusing to execute an unverified binary.`,
		};
	}

	return { verified: false, reason: 'No published SHA-256 checksum available to verify installer.' };
}

/**
 * Format a clean, honest diagnostics summary matching VS Code Output expectations.
 */
function formatDiagnosticsReport(result, diag) {
	const lines = ['CAT CLI Installation Manager', ''];
	if (diag) {
		lines.push(`[${diag.platform === 'win32' ? '✓' : 'i'}] OS: ${diag.os}`);
		lines.push(`[${diag.python.available ? '✓' : '!'}] Python: ${diag.python.available ? `${diag.python.version} (pip: ${diag.python.pipAvailable ? 'yes' : 'no'})` : 'not found'}`);
		lines.push(`[${diag.npm.available ? '✓' : '!'}] npm: ${diag.npm.available ? diag.npm.version : 'not found'}`);
		lines.push(`[${diag.git.available ? '✓' : '!'}] git: ${diag.git.available ? diag.git.path : 'not found'}`);
		if (diag.existingExecutables.length) {
			lines.push(`[i] Existing executables: ${diag.existingExecutables.map((e) => e.path).join(', ')}`);
		}
		lines.push('');
	}
	for (const a of (result.attempts || [])) {
		const mark = a.ok ? '✓' : '!';
		lines.push(`[${mark}] ${a.source}: ${a.message}${typeof a.code === 'number' ? ` (exit ${a.code})` : ''}`);
		if (!a.ok && a.error) {
			lines.push(`    ${String(a.error).trim().slice(0, 400)}`);
		}
	}
	lines.push('');
	if (result.status === 'success' || result.status === 'already_installed') {
		lines.push('Installation successful!');
		lines.push(`Launch command: ${result.executable || 'catx'}`);
		lines.push(`Installation source: ${result.source}`);
	} else if (result.status === 'cancelled') {
		lines.push('Installation cancelled by user.');
	} else {
		lines.push('CAT CLI installation could not be completed.');
		lines.push('Attempted:');
		for (const a of (result.attempts || [])) {
			lines.push(`[!] ${a.source}`);
		}
		lines.push('View installation diagnostics for details.');
	}
	return lines.join('\n');
}

/**
 * Check if a verified CAT executable is already usable (catx -> cat-cli -> cat -> python -m calc_terminal).
 */
async function checkExistingCat({
	platform = process.platform,
	env = process.env,
	workspaceRoot = '',
	python = null,
	existsSync = fs.existsSync,
	which = whichCommand,
	extraDirs = null,
	verifyExec = verifyExecutable,
} = {}) {
	const launcher = resolveCatLauncher({ workspaceRoot, python, platform, env, existsSync, which, extraDirs });
	if (launcher && launcher.tokens && launcher.tokens.length) {
		const v = await verifyExec(launcher.tokens[0], launcher.tokens.slice(1), { platform, env });
		if (v.verified) {
			return { found: true, kind: launcher.kind, command: launcher.tokens[0], args: launcher.tokens.slice(1), versionOutput: v.versionOutput };
		}
	}
	if (python && python.candidate) {
		const v = await verifyExec(python.candidate.command, [...python.candidate.args, '-m', 'calc_terminal'], { platform, env });
		if (v.verified) {
			return { found: true, kind: 'python-module', command: python.candidate.command, args: [...python.candidate.args, '-m', 'calc_terminal'], versionOutput: v.versionOutput };
		}
	}
	return { found: false };
}

/**
 * Intelligent multi-level recovery installer:
 *   Existing -> PyPI -> npm -> GitHub stable release + verified catSetup.exe.
 *
 * All side effects are injectable for deterministic offline unit tests.
 */
async function runIntelligentInstall({
	storageDir = '',
	workspaceRoot = '',
	platform = process.platform,
	env = process.env,
	existsSync = fs.existsSync,
	mkdirSync = fs.mkdirSync,
	readFileSync = fs.readFileSync,
	statSync = fs.statSync,
	which = whichCommand,
	run = runProbe,
	verifyExec = verifyExecutable,
	verifyInstaller = verifyInstallerSecurity,
	extraDirs = null,
	isCancelled = () => false,
	onProgress = () => {},
} = {}) {
	const attempts = [];
	const extras = extraDirs !== null ? extraDirs : getExtraSearchDirs({ platform, env });
	const diag = await collectDiagnostics({ platform, env, existsSync, which, run, workspaceRoot, extraDirs: extras });
	const pyRef = diag.python.available ? { candidate: { command: diag.python.command, args: diag.python.args || [], kind: 'detected' } } : null;

	// Step 0: Check existing working CAT installation
	const existing = await checkExistingCat({ platform, env, workspaceRoot, python: pyRef, existsSync, which, extraDirs: extras, verifyExec });
	if (existing.found) {
		const res = {
			status: 'already_installed',
			source: 'existing',
			executable: existing.command,
			args: existing.args,
			versionOutput: existing.versionOutput,
			attempts: [{ source: 'Existing', ok: true, message: `Verified ${existing.command} (${existing.versionOutput || 'ok'})`, code: 0 }],
			diagnostics: diag,
		};
		res.report = formatDiagnosticsReport(res, diag);
		return res;
	}

	if (isCancelled()) {
		const res = { status: 'cancelled', source: null, executable: null, attempts, diagnostics: diag };
		res.report = formatDiagnosticsReport(res, diag);
		return res;
	}

	// Level 1: PyPI (`python -m pip install --upgrade cct-cli`)
	if (diag.python.available && diag.python.pipAvailable) {
		onProgress('Level 1/3: Installing cct-cli from PyPI...');
		const pyArgs = [...(diag.python.args || []), '-m', 'pip', 'install', '--upgrade', '--pre', PYPI_PACKAGE];
		let pipRes = await run(diag.python.command, pyArgs, { timeoutMs: INSTALL_TIMEOUT_MS, platform, env });
		if (!pipRes.ok && !isCancelled()) {
			pipRes = await run(
				diag.python.command,
				[...(diag.python.args || []), '-m', 'pip', 'install', '--upgrade', '--pre', '--user', PYPI_PACKAGE],
				{ timeoutMs: INSTALL_TIMEOUT_MS, platform, env }
			);
		}
		if (isCancelled()) {
			attempts.push({ source: 'PyPI', ok: false, message: 'Cancelled by user', code: -1 });
			const res = { status: 'cancelled', source: null, executable: null, attempts, diagnostics: diag };
			res.report = formatDiagnosticsReport(res, diag);
			return res;
		}
		if (pipRes.ok) {
			const verified = await checkExistingCat({ platform, env, workspaceRoot, python: pyRef, existsSync, which, extraDirs: extras, verifyExec });
			if (verified.found) {
				attempts.push({ source: 'PyPI', ok: true, message: `Installed & verified ${verified.command}`, code: 0 });
				const res = {
					status: 'success',
					source: 'PyPI',
					executable: verified.command,
					args: verified.args,
					versionOutput: verified.versionOutput,
					attempts,
					diagnostics: diag,
				};
				res.report = formatDiagnosticsReport(res, diag);
				return res;
			}
			attempts.push({ source: 'PyPI', ok: false, message: 'pip exited 0, but CAT executable failed verification', code: pipRes.code, error: 'Post-install --version check failed.' });
		} else {
			attempts.push({ source: 'PyPI', ok: false, message: 'PyPI installation failed', code: pipRes.code, error: pipRes.stderr || pipRes.error });
		}
	} else {
		attempts.push({ source: 'PyPI', ok: false, message: diag.python.available ? 'pip unavailable' : 'Python not found', code: -1 });
	}

	if (isCancelled()) {
		const res = { status: 'cancelled', source: null, executable: null, attempts, diagnostics: diag };
		res.report = formatDiagnosticsReport(res, diag);
		return res;
	}

	// Level 2: npm Automatic Fallback (`npm install -g @fomojiauth/catcli`)
	if (diag.npm.available && diag.npm.path) {
		onProgress('Level 2/3: PyPI failed — falling back to npm (@fomojiauth/catcli)...');
		const npmRes = await run(diag.npm.path, ['install', '-g', NPM_PACKAGE], { timeoutMs: INSTALL_TIMEOUT_MS, platform, env });
		if (isCancelled()) {
			attempts.push({ source: 'npm', ok: false, message: 'Cancelled by user', code: -1 });
			const res = { status: 'cancelled', source: null, executable: null, attempts, diagnostics: diag };
			res.report = formatDiagnosticsReport(res, diag);
			return res;
		}
		if (npmRes.ok) {
			const verified = await checkExistingCat({ platform, env, workspaceRoot, python: pyRef, existsSync, which, extraDirs: extras, verifyExec });
			if (verified.found) {
				attempts.push({ source: 'npm', ok: true, message: `Installed & verified ${verified.command}`, code: 0 });
				const res = {
					status: 'success',
					source: 'npm',
					executable: verified.command,
					args: verified.args,
					versionOutput: verified.versionOutput,
					attempts,
					diagnostics: diag,
				};
				res.report = formatDiagnosticsReport(res, diag);
				return res;
			}
			attempts.push({ source: 'npm', ok: false, message: 'npm exited 0, but catx failed verification', code: npmRes.code, error: 'Post-install catx --version check failed.' });
		} else {
			attempts.push({ source: 'npm', ok: false, message: 'npm installation failed', code: npmRes.code, error: npmRes.stderr || npmRes.error });
		}
	} else {
		attempts.push({ source: 'npm', ok: false, message: 'npm not found', code: -1 });
	}

	if (isCancelled()) {
		const res = { status: 'cancelled', source: null, executable: null, attempts, diagnostics: diag };
		res.report = formatDiagnosticsReport(res, diag);
		return res;
	}

	// Level 3: GitHub Stable Release Fallback (into extension global storage cache — NEVER workspaceRoot!)
	if (!diag.git.available || !diag.git.path) {
		attempts.push({ source: 'GitHub', ok: false, message: 'git not found', code: -1 });
	} else if (!storageDir) {
		attempts.push({ source: 'GitHub', ok: false, message: 'Extension global storage path unavailable (refusing to clone into workspace).', code: -1 });
	} else if (platform !== 'win32') {
		attempts.push({ source: 'GitHub', ok: false, message: 'catSetup.exe fallback applies to Windows only.', code: -1 });
	} else {
		onProgress('Level 3/3: Trying official GitHub stable release cache...');
		const cacheRoot = path.join(storageDir, 'cat-recovery-cache');
		const repoDir = path.join(cacheRoot, 'CAT_v1.0');
		try {
			mkdirSync(cacheRoot, { recursive: true });
		} catch {
			// proceed to report error on clone if needed
		}

		let gitOk = false;
		if (existsSync(path.join(repoDir, '.git'))) {
			const fetchRes = await run(diag.git.path, ['-C', repoDir, 'fetch', '--tags', '--depth', '1', 'origin'], { timeoutMs: INSTALL_TIMEOUT_MS, platform, env });
			gitOk = fetchRes.ok;
			if (!gitOk) {
				attempts.push({ source: 'GitHub', ok: false, message: 'Failed updating cached repository', code: fetchRes.code, error: fetchRes.stderr || fetchRes.error });
			}
		} else {
			const cloneRes = await run(diag.git.path, ['clone', '--depth', '1', GITHUB_REPO, repoDir], { timeoutMs: INSTALL_TIMEOUT_MS, platform, env });
			gitOk = cloneRes.ok;
			if (!gitOk) {
				attempts.push({ source: 'GitHub', ok: false, message: 'git clone failed', code: cloneRes.code, error: cloneRes.stderr || cloneRes.error });
			}
		}

		if (gitOk && !isCancelled()) {
			// Locate stable release tag (if any) rather than blindly executing an arbitrary branch
			const tagRes = await run(diag.git.path, ['-C', repoDir, 'tag', '--sort=-v:refname'], { timeoutMs: 8000, platform, env });
			const latestTag = tagRes.ok ? tagRes.stdout.split(/\r?\n/).map((s) => s.trim()).find((s) => /^v?\d+\.\d+\.\d+/.test(s)) : '';
			if (latestTag) {
				await run(diag.git.path, ['-C', repoDir, 'checkout', '--detach', latestTag], { timeoutMs: 12000, platform, env });
			}

			const installerCandidates = [
				path.join(repoDir, 'catSetup.exe'),
				path.join(repoDir, 'installer', 'windows', 'catSetup.exe'),
				path.join(repoDir, 'release', 'catSetup.exe'),
			];
			const setupExe = installerCandidates.find((p) => existsSync(p));
			if (!setupExe) {
				attempts.push({
					source: 'GitHub',
					ok: false,
					message: 'Official catSetup.exe is not present in the cloned repository/release.',
					code: -1,
				});
			} else {
				const sec = await verifyInstaller(setupExe, { platform, env, existsSync, readFileSync, statSync, run });
				if (!sec.verified) {
					attempts.push({ source: 'GitHub', ok: false, message: sec.reason || 'catSetup.exe verification failed', code: -1 });
				} else if (!isCancelled()) {
					// Run verified installer without requesting silent elevation
					const runRes = await run(setupExe, [], { timeoutMs: INSTALL_TIMEOUT_MS, platform, env });
					if (!runRes.ok) {
						attempts.push({ source: 'GitHub', ok: false, message: 'catSetup.exe exited with an error', code: runRes.code, error: runRes.stderr || runRes.error });
					} else {
						const verified = await checkExistingCat({ platform, env, workspaceRoot, python: pyRef, existsSync, which, extraDirs: extras, verifyExec });
						if (verified.found) {
							attempts.push({ source: 'GitHub', ok: true, message: `Verified catSetup.exe (${sec.method}) & CAT CLI ${verified.command}`, code: 0 });
							const res = {
								status: 'success',
								source: 'GitHub installer',
								executable: verified.command,
								args: verified.args,
								versionOutput: verified.versionOutput,
								attempts,
								diagnostics: diag,
							};
							res.report = formatDiagnosticsReport(res, diag);
							return res;
						}
						attempts.push({ source: 'GitHub', ok: false, message: 'catSetup.exe finished, but CAT CLI executable could not be verified.', code: runRes.code });
					}
				}
			}
		}
	}

	const res = { status: 'failed', source: null, executable: null, attempts, diagnostics: diag };
	res.report = formatDiagnosticsReport(res, diag);
	return res;
}

module.exports = {
	PYPI_PACKAGE,
	NPM_PACKAGE,
	GITHUB_REPO,
	collectDiagnostics,
	checkExistingCat,
	formatDiagnosticsReport,
	runIntelligentInstall,
	sha256File,
	verifyInstallerSecurity,
};
