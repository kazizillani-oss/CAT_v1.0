'use strict';

/**
 * Unit tests for catInstaller.js covering all 12 recovery scenarios,
 * security validation, cancellation handling, unrefreshed PATHs, and
 * paths containing spaces. Runs cleanly in plain Node (no VS Code required).
 */

const assert = require('assert');
const crypto = require('crypto');
const path = require('path');
const {
	NPM_PACKAGE,
	PYPI_PACKAGE,
	runIntelligentInstall,
	verifyInstallerSecurity,
} = require('../catInstaller');

function makeMockEnv({
	hasPython = true,
	hasPip = true,
	hasNpm = true,
	hasGit = true,
	existingCat = null,
	pipOk = true,
	pipPostVerifyOk = true,
	npmOk = true,
	npmPostVerifyOk = true,
	gitCloneOk = true,
	hasSetupExe = false,
	setupVerified = true,
	setupOk = true,
	setupPostVerifyOk = true,
	cancelAt = null,
	installedBinDir = 'C:\\Users\\Test User\\AppData\\Roaming\\npm',
} = {}) {
	const calls = [];
	let installed = Boolean(existingCat);
	let installedSource = existingCat ? 'existing' : null;
	let cancelled = false;
	const storageDir = 'C:\\Users\\Test User\\AppData\\Roaming\\Code\\User\\globalStorage\\cat-cli';
	const setupPath = path.join(storageDir, 'cat-recovery-cache', 'CAT_v1.0', 'catSetup.exe');

	const which = (name) => {
		if (name === 'npm') {
			return hasNpm ? 'C:\\Program Files\\nodejs\\npm.cmd' : null;
		}
		if (name === 'git') {
			return hasGit ? 'C:\\Program Files\\Git\\cmd\\git.exe' : null;
		}
		if (name === 'catx' && installed) {
			return existingCat || path.join(installedBinDir, 'catx.cmd');
		}
		return null;
	};

	const existsSync = (p) => {
		if (p === setupPath) {
			return hasSetupExe;
		}
		if (installed && p === (existingCat || path.join(installedBinDir, 'catx.cmd'))) {
			return true;
		}
		return false;
	};

	const run = async (cmd, args) => {
		calls.push({ cmd, args: [...args] });
		if (args[0] === '--version' && /python|py/i.test(cmd)) {
			return hasPython ? { ok: true, code: 0, stdout: 'Python 3.12.10', stderr: '' } : { ok: false, code: 1, stdout: '', stderr: 'not found' };
		}
		if (args.includes('pip') && args.includes('--version')) {
			return hasPip ? { ok: true, code: 0, stdout: 'pip 25.0', stderr: '' } : { ok: false, code: 1, stdout: '', stderr: 'no pip' };
		}
		if (cmd.includes('npm') && args[0] === '--version') {
			return hasNpm ? { ok: true, code: 0, stdout: '11.0.0', stderr: '' } : { ok: false, code: 1, stdout: '', stderr: 'no npm' };
		}
		if (args.includes('pip') && args.includes(PYPI_PACKAGE)) {
			if (cancelAt === 'pypi') {
				cancelled = true;
			}
			if (pipOk) {
				installed = true;
				installedSource = 'pypi';
				return { ok: true, code: 0, stdout: 'Successfully installed cct-cli', stderr: '' };
			}
			return { ok: false, code: 1, stdout: '', stderr: 'pip network error' };
		}
		if (cmd.includes('npm') && args[0] === 'install' && args.includes(NPM_PACKAGE)) {
			if (cancelAt === 'npm') {
				cancelled = true;
			}
			if (npmOk) {
				installed = true;
				installedSource = 'npm';
				return { ok: true, code: 0, stdout: 'added 1 package', stderr: '' };
			}
			return { ok: false, code: 1, stdout: '', stderr: 'npm ERR!' };
		}
		if (cmd.includes('git') && args[0] === 'clone') {
			return gitCloneOk ? { ok: true, code: 0, stdout: '', stderr: '' } : { ok: false, code: 128, stdout: '', stderr: 'clone failed' };
		}
		if (cmd.includes('git') && args.includes('tag')) {
			return { ok: true, code: 0, stdout: 'v1.0.3\n', stderr: '' };
		}
		if (cmd.includes('git') && args.includes('checkout')) {
			return { ok: true, code: 0, stdout: '', stderr: '' };
		}
		if (cmd === setupPath) {
			if (setupOk) {
				installed = true;
				installedSource = 'github';
				return { ok: true, code: 0, stdout: 'done', stderr: '' };
			}
			return { ok: false, code: 1603, stdout: '', stderr: 'setup error' };
		}
		return { ok: false, code: 1, stdout: '', stderr: '' };
	};

	const verifyExec = async () => {
		if (!installed) {
			return { verified: false, versionOutput: '', probe: { ok: false, stderr: 'missing' } };
		}
		if (installedSource === 'pypi') {
			return { verified: pipPostVerifyOk, versionOutput: pipPostVerifyOk ? 'CAT CLI v1.0.3ab' : '', probe: { ok: pipPostVerifyOk } };
		}
		if (installedSource === 'npm') {
			return { verified: npmPostVerifyOk, versionOutput: npmPostVerifyOk ? 'CAT CLI v1.0.3ab' : '', probe: { ok: npmPostVerifyOk } };
		}
		if (installedSource === 'github') {
			return { verified: setupPostVerifyOk, versionOutput: setupPostVerifyOk ? 'CAT CLI v1.0.3ab' : '', probe: { ok: setupPostVerifyOk } };
		}
		return { verified: true, versionOutput: 'CAT CLI v1.0.3ab', probe: { ok: true } };
	};

	const verifyInstaller = async () => (setupVerified ? { verified: true, method: 'sha256' } : { verified: false, reason: 'SHA-256 mismatch' });

	return {
		storageDir,
		calls,
		opts: {
			storageDir,
			workspaceRoot: 'C:\\Projects\\My App',
			platform: 'win32',
			env: { PATH: '' }, // simulates unrefreshed PATH!
			extraDirs: [installedBinDir],
			existsSync,
			mkdirSync: () => {},
			which,
			run,
			verifyExec,
			verifyInstaller,
			isCancelled: () => cancelled,
		},
	};
}

suite('catInstaller (intelligent recovery)', () => {
	test('1. Python and npm both available -> prefers PyPI and verifies launch', async () => {
		const m = makeMockEnv({ hasPython: true, hasNpm: true });
		const res = await runIntelligentInstall(m.opts);
		assert.strictEqual(res.status, 'success');
		assert.strictEqual(res.source, 'PyPI');
		assert.ok(res.report.includes('Installation successful!'));
	});

	test('2. Python available, npm missing -> installs from PyPI', async () => {
		const m = makeMockEnv({ hasPython: true, hasNpm: false });
		const res = await runIntelligentInstall(m.opts);
		assert.strictEqual(res.status, 'success');
		assert.strictEqual(res.source, 'PyPI');
	});

	test('3. npm available, Python missing -> automatically falls back to npm', async () => {
		const m = makeMockEnv({ hasPython: false, hasNpm: true });
		const res = await runIntelligentInstall(m.opts);
		assert.strictEqual(res.status, 'success');
		assert.strictEqual(res.source, 'npm');
	});

	test('4. PyPI fails -> automatically falls back to npm', async () => {
		const m = makeMockEnv({ hasPython: true, hasNpm: true, pipOk: false, npmOk: true });
		const res = await runIntelligentInstall(m.opts);
		assert.strictEqual(res.status, 'success');
		assert.strictEqual(res.source, 'npm');
		assert.ok(res.attempts.some((a) => a.source === 'PyPI' && !a.ok));
	});

	test('4b. pip exits 0 but verification fails -> falls back to npm (no false success)', async () => {
		const m = makeMockEnv({ hasPython: true, hasNpm: true, pipOk: true, pipPostVerifyOk: false, npmOk: true });
		const res = await runIntelligentInstall(m.opts);
		assert.strictEqual(res.status, 'success');
		assert.strictEqual(res.source, 'npm');
	});

	test('5 & 6. Both PyPI & npm fail without catSetup.exe -> reports accurate failure diagnostics', async () => {
		const m = makeMockEnv({ hasPython: true, hasNpm: true, pipOk: false, npmOk: false, hasSetupExe: false });
		const res = await runIntelligentInstall(m.opts);
		assert.strictEqual(res.status, 'failed');
		assert.ok(res.report.includes('CAT CLI installation could not be completed.'));
		assert.ok(res.report.includes('not present'));
	});

	test('7. GitHub fallback succeeds with verified catSetup.exe in global storage cache', async () => {
		const m = makeMockEnv({ pipOk: false, npmOk: false, hasSetupExe: true, setupVerified: true, setupOk: true });
		const res = await runIntelligentInstall(m.opts);
		assert.strictEqual(res.status, 'success');
		assert.strictEqual(res.source, 'GitHub installer');
		// Must NEVER clone into workspaceRoot!
		const cloneCall = m.calls.find((c) => c.args[0] === 'clone');
		assert.ok(cloneCall && cloneCall.args.some((a) => a.includes('cat-recovery-cache')));
		assert.ok(!cloneCall.args.some((a) => a.includes('My App')));
	});

	test('8. GitHub fallback rejects unverified catSetup.exe (never executes)', async () => {
		const m = makeMockEnv({ pipOk: false, npmOk: false, hasSetupExe: true, setupVerified: false });
		const res = await runIntelligentInstall(m.opts);
		assert.strictEqual(res.status, 'failed');
		assert.ok(!m.calls.some((c) => String(c.cmd).endsWith('catSetup.exe')));
	});

	test('9. Already installed -> verified immediately without reinstalling', async () => {
		const existing = 'C:\\Users\\Test User\\Programs\\CAT\\bin\\catx.cmd';
		const m = makeMockEnv({ existingCat: existing });
		const res = await runIntelligentInstall(m.opts);
		assert.strictEqual(res.status, 'already_installed');
		assert.strictEqual(res.executable, existing);
		assert.ok(!m.calls.some((c) => c.args.includes('install')));
	});

	test('10 & 11. Unrefreshed PATH + directory containing spaces still verifies', async () => {
		const spaced = 'C:\\Program Files\\CAT CLI\\bin';
		const m = makeMockEnv({ pipOk: false, npmOk: true, installedBinDir: spaced });
		const res = await runIntelligentInstall(m.opts);
		assert.strictEqual(res.status, 'success');
		assert.ok(res.executable.includes('Program Files'));
	});

	test('12. User cancellation stops immediately and never triggers npm fallback', async () => {
		const m = makeMockEnv({ pipOk: false, npmOk: true, cancelAt: 'pypi' });
		const res = await runIntelligentInstall(m.opts);
		assert.strictEqual(res.status, 'cancelled');
		assert.ok(!m.calls.some((c) => c.cmd.includes('npm') && c.args[0] === 'install'));
	});

	test('verifyInstallerSecurity validates SHA-256 sidecar and rejects mismatch', async () => {
		const payload = Buffer.from('verified-installer-bytes');
		const goodHash = crypto.createHash('sha256').update(payload).digest('hex');
		const ok = await verifyInstallerSecurity('C:\\tmp\\catSetup.exe', {
			existsSync: () => true,
			statSync: () => ({ size: payload.length }),
			readFileSync: (p) => (p.endsWith('.sha256') ? `${goodHash}  catSetup.exe\n` : payload),
		});
		assert.strictEqual(ok.verified, true);
		assert.strictEqual(ok.method, 'sha256');

		const bad = await verifyInstallerSecurity('C:\\tmp\\catSetup.exe', {
			existsSync: () => true,
			statSync: () => ({ size: payload.length }),
			readFileSync: (p) => (p.endsWith('.sha256') ? `${'0'.repeat(64)}  catSetup.exe\n` : payload),
		});
		assert.strictEqual(bad.verified, false);
		assert.ok(/mismatch/i.test(bad.reason));
	});
});
