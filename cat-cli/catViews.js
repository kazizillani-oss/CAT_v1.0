'use strict';

/**
 * Live VS Code Dev Environment views backed by the real Python CAT CLI (`--json`).
 * Zero mock data: every tree item and graph node reflects real CLI subprocess output.
 */

const { execFile } = require('child_process');
const vscode = require('vscode');
const {
	findVerifiedPython,
	pythonCandidates,
	resolveCatLauncher,
} = require('./catLauncher');

const CLI_TIMEOUT_MS = 15000;

function escapeHtml(text) {
	return String(text || '')
		.replace(/&/g, '&amp;')
		.replace(/</g, '&lt;')
		.replace(/>/g, '&gt;')
		.replace(/"/g, '&quot;')
		.replace(/'/g, '&#39;');
}

class CatCliRunner {
	/**
	 * @param {import('./catTerminal').CatTerminalManager} manager
	 * @param {import('vscode').OutputChannel} output
	 */
	constructor(manager, output) {
		this.manager = manager;
		this.output = output;
		this._cachedExec = null;
	}

	async resolveCommand() {
		if (this._cachedExec) {
			return this._cachedExec;
		}
		const config = this.manager.getConfig();
		const workspaceRoot = this.manager.resolveCwd();
		const candidates = pythonCandidates({
			platform: process.platform,
			pythonPath: config.pythonPath,
			vscodePython: this.manager.getVscodePython(),
			workspaceRoot,
			autoDetect: config.autoDetectPython,
		});
		const python = await findVerifiedPython(candidates);
		if (!python) {
			return null;
		}
		const launcher = resolveCatLauncher({
			command: config.executable,
			workspaceRoot,
			python,
			platform: process.platform,
		});
		if (launcher && launcher.tokens && launcher.tokens.length) {
			this._cachedExec = { cmd: launcher.tokens[0], baseArgs: launcher.tokens.slice(1) };
		} else {
			this._cachedExec = {
				cmd: python.candidate.command,
				baseArgs: [...python.candidate.args, '-m', 'calc_terminal'],
			};
		}
		return this._cachedExec;
	}

	async runJson(cliArgs) {
		const spec = await this.resolveCommand();
		if (!spec) {
			return { ok: false, error: 'CAT CLI Python environment not found.' };
		}
		const cwd = this.manager.resolveCwd() || process.cwd();
		const fullArgs = [...spec.baseArgs, ...cliArgs, '--json'];
		let execCmd = spec.cmd;
		let execArgs = fullArgs;
		let verbatim = false;
		if (process.platform === 'win32' && /\.(cmd|bat)$/i.test(String(execCmd))) {
			const allTokens = [execCmd, ...execArgs];
			if (allTokens.some((t) => /[&|<>^%\r\n`"]/.test(String(t)))) {
				return { ok: false, error: 'Rejected unsafe shell characters in batch command.' };
			}
			const quoted = allTokens.map((t) => (/\s/.test(t) ? `"${t}"` : t)).join(' ');
			execCmd = process.env.ComSpec || 'cmd.exe';
			execArgs = ['/d', '/s', '/c', `"${quoted}"`];
			verbatim = true;
		}
		return new Promise((resolve) => {
			execFile(
				execCmd,
				execArgs,
				{
					cwd,
					timeout: CLI_TIMEOUT_MS,
					windowsHide: true,
					shell: false,
					windowsVerbatimArguments: verbatim,
					maxBuffer: 2 * 1024 * 1024,
				},
				(err, stdout, stderr) => {
					const raw = String(stdout || '').trim();
					if (!raw) {
						resolve({
							ok: false,
							error: err ? err.message : (String(stderr || '').trim() || 'Empty CLI response'),
						});
						return;
					}
					try {
						const startIdx = raw.indexOf('{');
						const jsonText = startIdx > 0 ? raw.slice(startIdx) : raw;
						resolve({ ok: true, data: JSON.parse(jsonText) });
					} catch (parseErr) {
						resolve({ ok: false, error: `Invalid JSON output: ${parseErr.message}` });
					}
				}
			);
		});
	}
}

class CatTreeNode extends vscode.TreeItem {
	constructor(label, { description = '', tooltip = '', icon = 'circle-outline', children = null, command = null } = {}) {
		const collapsible = children && children.length
			? vscode.TreeItemCollapsibleState.Expanded
			: vscode.TreeItemCollapsibleState.None;
		super(label, collapsible);
		if (description) {
			this.description = description;
		}
		if (tooltip) {
			this.tooltip = tooltip;
		}
		if (icon) {
			this.iconPath = new vscode.ThemeIcon(icon);
		}
		if (command) {
			this.command = command;
		}
		this.children = children || [];
	}
}

class BaseCatTreeProvider {
	constructor(runner) {
		this.runner = runner;
		this._onDidChangeTreeData = new vscode.EventEmitter();
		this.onDidChangeTreeData = this._onDidChangeTreeData.event;
	}

	refresh() {
		this._onDidChangeTreeData.fire();
	}

	getTreeItem(element) {
		return element;
	}

	async getChildren(element) {
		if (element) {
			return element.children || [];
		}
		return this.buildRootNodes();
	}

	async buildRootNodes() {
		return [];
	}

	dispose() {
		this._onDidChangeTreeData.dispose();
	}
}

class CommandCenterTreeProvider extends BaseCatTreeProvider {
	async buildRootNodes() {
		const res = await this.runner.runJson(['command-center']);
		if (!res.ok) {
			return [
				new CatTreeNode('CAT CLI unavailable', {
					description: res.error,
					icon: 'warning',
					command: { command: 'kazizillani.cat.checkInstallation', title: 'Check Installation' },
				}),
			];
		}
		const snap = res.data || {};
		const agents = Array.isArray(snap.agents) ? snap.agents : [];
		const swarms = Array.isArray(snap.swarms) ? snap.swarms : [];
		const procs = Array.isArray(snap.processes) ? snap.processes : [];
		const cost = snap.cost || {};
		const totalCost = typeof cost.total_cost_usd === 'number' ? `$${cost.total_cost_usd.toFixed(4)}` : '$0.0000';

		const agentChildren = agents.slice(0, 12).map((a) =>
			new CatTreeNode(a.name || a.id, {
				description: `${a.mode || 'build'} · ${a.status || 'idle'}`,
				icon: 'hubot',
			})
		);
		const swarmChildren = swarms.slice(0, 8).map((s) =>
			new CatTreeNode(s.id || 'swarm', {
				description: `${s.status || 'unknown'} (${s.objective ? String(s.objective).slice(0, 32) : ''})`,
				icon: 'sparkle',
			})
		);
		const procChildren = procs.slice(0, 10).map((p) =>
			new CatTreeNode(p.name || p.command || String(p.id), {
				description: `${p.status || 'running'} (pid ${p.pid || '-'})`,
				icon: 'terminal',
			})
		);

		return [
			new CatTreeNode('Launch / Focus CAT Terminal', {
				description: 'Ctrl+Alt+C',
				icon: 'terminal',
				command: { command: 'kazizillani.cat.open', title: 'Open CAT' },
			}),
			new CatTreeNode(`AI Agents (${agents.length})`, {
				icon: 'organization',
				children: agentChildren.length ? agentChildren : [new CatTreeNode('No registered agents', { icon: 'info' })],
			}),
			new CatTreeNode(`Swarms (${swarms.length})`, {
				icon: 'sparkle',
				children: swarmChildren.length ? swarmChildren : [new CatTreeNode('No active swarms', { icon: 'info' })],
			}),
			new CatTreeNode(`Processes (${procs.length})`, {
				icon: 'server-process',
				children: procChildren.length ? procChildren : [new CatTreeNode('No managed processes', { icon: 'info' })],
			}),
			new CatTreeNode('Estimated AI Cost', {
				description: `${totalCost} · ${cost.total_tokens || 0} tokens`,
				icon: 'credit-card',
			}),
		];
	}
}

class CheckpointsDiffsTreeProvider extends BaseCatTreeProvider {
	async buildRootNodes() {
		const [ccRes, wtRes] = await Promise.all([
			this.runner.runJson(['command-center']),
			this.runner.runJson(['worktrees', 'list']),
		]);
		if (!ccRes.ok) {
			return [
				new CatTreeNode('Checkpoints unavailable', {
					description: ccRes.error,
					icon: 'warning',
				}),
			];
		}
		const snap = ccRes.data || {};
		const checkpoints = Array.isArray(snap.checkpoints) ? snap.checkpoints : [];
		const audit = Array.isArray(snap.audit_events) ? snap.audit_events : [];
		const worktrees = (wtRes.ok && wtRes.data && Array.isArray(wtRes.data.worktrees)) ? wtRes.data.worktrees : [];

		const cpChildren = checkpoints.slice(0, 10).map((c) =>
			new CatTreeNode(c.description || c.id || 'Checkpoint', {
				description: c.id || '',
				icon: 'history',
			})
		);
		const wtChildren = worktrees.slice(0, 10).map((w) =>
			new CatTreeNode(w.branch || w.path || 'worktree', {
				description: w.kitty_id ? `kitty:${w.kitty_id}` : (w.is_main ? 'main' : 'isolated'),
				tooltip: w.path || '',
				icon: 'git-branch',
			})
		);
		const auditChildren = audit.slice(-8).reverse().map((ev) =>
			new CatTreeNode(`${ev.operation || 'op'}: ${ev.target || ''}`, {
				description: ev.details || '',
				icon: 'diff',
			})
		);

		return [
			new CatTreeNode(`Checkpoints (${checkpoints.length})`, {
				icon: 'history',
				children: cpChildren.length ? cpChildren : [new CatTreeNode('No checkpoints recorded yet', { icon: 'info' })],
			}),
			new CatTreeNode(`Git Worktrees (${worktrees.length})`, {
				icon: 'git-branch',
				children: wtChildren.length ? wtChildren : [new CatTreeNode('Not a Git repo or single tree', { icon: 'info' })],
			}),
			new CatTreeNode(`Recovery Audit (${audit.length})`, {
				icon: 'file-diff',
				children: auditChildren.length ? auditChildren : [new CatTreeNode('No recent file operations', { icon: 'info' })],
			}),
		];
	}
}

class DiagnosticsWorkflowsTreeProvider extends BaseCatTreeProvider {
	async buildRootNodes() {
		const [docRes, wfRes, rulesRes] = await Promise.all([
			this.runner.runJson(['--doctor']),
			this.runner.runJson(['workflows', 'list']),
			this.runner.runJson(['rules']),
		]);

		const nodes = [];
		if (docRes.ok && docRes.data) {
			const checks = Array.isArray(docRes.data.dimensions)
				? docRes.data.dimensions
				: (Array.isArray(docRes.data.checks) ? docRes.data.checks : []);
			const isFail = (s) => ['fail', 'error', 'critical'].includes(String(s || '').toLowerCase());
			const isWarn = (s) => ['warn', 'warning', 'degraded'].includes(String(s || '').toLowerCase());
			const fails = checks.filter((c) => isFail(c.status)).length;
			const warns = checks.filter((c) => isWarn(c.status)).length;
			const checkChildren = checks.slice(0, 12).map((c) =>
				new CatTreeNode(c.name || c.dimension_id || c.id || 'Check', {
					description: `${c.status || 'ok'}${c.summary ? ' · ' + c.summary : ''}`,
					icon: isFail(c.status) ? 'error' : (isWarn(c.status) ? 'warning' : 'pass'),
				})
			);
			const overall = docRes.data.overall_status ? ` (${docRes.data.overall_status})` : '';
			nodes.push(new CatTreeNode(`Doctor${overall} (${checks.length}: ${fails} fail, ${warns} warn)`, {
				icon: 'pulse',
				children: checkChildren,
				command: { command: 'kazizillani.cat.doctor', title: 'Run Doctor Diagnostics' },
			}));
		} else {
			nodes.push(new CatTreeNode('Doctor Diagnostics', {
				description: 'Click to inspect health',
				icon: 'pulse',
				command: { command: 'kazizillani.cat.doctor', title: 'Run Doctor Diagnostics' },
			}));
		}

		const workflows = (wfRes.ok && wfRes.data && Array.isArray(wfRes.data.workflows)) ? wfRes.data.workflows : [];
		const wfChildren = workflows.slice(0, 12).map((wf) =>
			new CatTreeNode(wf.name || wf.id, {
				description: `${Array.isArray(wf.nodes) ? wf.nodes.length : 0} nodes`,
				tooltip: wf.description || '',
				icon: 'run-all',
				command: { command: 'kazizillani.cat.workflows', title: 'Open Workflows' },
			})
		);
		nodes.push(new CatTreeNode(`Workflow Studio (${workflows.length})`, {
			icon: 'workflow',
			children: wfChildren.length ? wfChildren : [new CatTreeNode('No saved workflows', { icon: 'info' })],
		}));

		const rules = (rulesRes.ok && rulesRes.data && Array.isArray(rulesRes.data.rules)) ? rulesRes.data.rules : [];
		const ruleChildren = rules.slice(0, 8).map((r) =>
			new CatTreeNode(r.scope || 'rule', {
				description: r.path || '',
				tooltip: `${r.sanitized_length || 0} chars (${r.flagged_count || 0} neutralized)`,
				icon: 'law',
			})
		);
		nodes.push(new CatTreeNode(`Project Rules (${rules.length})`, {
			icon: 'book',
			children: ruleChildren.length ? ruleChildren : [new CatTreeNode('No AGENTS.md / CAT.md found', { icon: 'info' })],
		}));

		nodes.push(new CatTreeNode('Open Project Intelligence Graph', {
			description: 'Interactive Dependency Explorer',
			icon: 'type-hierarchy',
			command: { command: 'kazizillani.cat.projectGraph', title: 'Open Project Graph' },
		}));

		return nodes;
	}
}

function renderGraphHtml(summary, nodes) {
	const safeSummary = {
		files: Number(summary.total_files_indexed || 0),
		symbols: Number(summary.total_symbols || 0),
		edges: Number(summary.edge_count || 0),
		tests: Number(summary.test_files_count || 0),
	};
	const rows = (Array.isArray(nodes) ? nodes : []).slice(0, 120).map((n) => {
		const badge = n.is_test ? 'TEST' : escapeHtml(n.language || 'file');
		const syms = Array.isArray(n.symbols) ? n.symbols.slice(0, 6).map(escapeHtml).join(', ') : '';
		return `<tr data-search="${escapeHtml((n.relative_path || '') + ' ' + syms).toLowerCase()}">
			<td><span class="badge">${badge}</span></td>
			<td>${escapeHtml(n.relative_path || n.path)}</td>
			<td>${Number(n.symbol_count || 0)}</td>
			<td class="muted">${syms || '—'}</td>
		</tr>`;
	}).join('');

	return `<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline';">
<style>
body { font-family: var(--vscode-font-family, sans-serif); background: #0c0d14; color: #e6edf3; padding: 16px; }
h1 { font-size: 18px; color: #e0af68; margin: 0 0 8px 0; }
.stats { display: flex; gap: 12px; margin-bottom: 14px; flex-wrap: wrap; }
.stat { background: #161824; border: 1px solid #d4af3744; border-radius: 6px; padding: 8px 12px; font-size: 12px; }
input { width: 100%; box-sizing: border-box; padding: 8px; margin-bottom: 12px; background: #161824; border: 1px solid #3b4261; color: #fff; border-radius: 6px; }
table { width: 100%; border-collapse: collapse; font-size: 12px; }
th, td { text-align: left; padding: 6px 8px; border-bottom: 1px solid #1f2335; }
th { color: #e0af68; }
.badge { background: #1f2335; color: #9ece6a; padding: 2px 6px; border-radius: 4px; font-size: 10px; }
.muted { color: #9aa5ce; }
</style>
</head>
<body>
	<h1>CAT Project Intelligence Graph</h1>
	<div class="stats">
		<div class="stat">Files: <strong>${safeSummary.files}</strong></div>
		<div class="stat">Symbols: <strong>${safeSummary.symbols}</strong></div>
		<div class="stat">Edges: <strong>${safeSummary.edges}</strong></div>
		<div class="stat">Tests: <strong>${safeSummary.tests}</strong></div>
	</div>
	<input id="filter" placeholder="Filter workspace files or symbols...">
	<table>
		<thead><tr><th>Type</th><th>Path</th><th>Symbols</th><th>Key Symbols</th></tr></thead>
		<tbody id="rows">${rows || '<tr><td colspan="4" class="muted">No indexed source files in current workspace.</td></tr>'}</tbody>
	</table>
	<script>
		const inp = document.getElementById('filter');
		const rows = Array.from(document.querySelectorAll('#rows tr[data-search]'));
		inp.addEventListener('input', () => {
			const q = inp.value.trim().toLowerCase();
			rows.forEach((r) => { r.style.display = !q || r.dataset.search.includes(q) ? '' : 'none'; });
		});
	</script>
</body>
</html>`;
}

async function openProjectGraphWebview(runner) {
	const res = await runner.runJson(['graph', 'tree']);
	if (!res.ok) {
		vscode.window.showErrorMessage(`CAT Project Graph failed: ${res.error}`);
		return;
	}
	const data = res.data || {};
	const panel = vscode.window.createWebviewPanel(
		'catProjectGraph',
		'CAT: Project Intelligence Graph',
		vscode.ViewColumn.One,
		{ enableScripts: true }
	);
	panel.webview.html = renderGraphHtml(data.summary || {}, data.nodes || []);
}

async function runDoctorCommand(runner, output) {
	const res = await runner.runJson(['--doctor']);
	if (!res.ok) {
		vscode.window.showErrorMessage(`CAT Doctor failed: ${res.error}`);
		return;
	}
	const checks = Array.isArray(res.data && res.data.dimensions)
		? res.data.dimensions
		: (Array.isArray(res.data && res.data.checks) ? res.data.checks : []);
	output.appendLine(`=== CAT Doctor Diagnostics (${(res.data && res.data.overall_status) || 'DONE'}) ===`);
	for (const c of checks) {
		output.appendLine(`[${String(c.status || 'ok').toUpperCase()}] ${c.name || c.dimension_id || c.id}: ${c.summary || ''}`);
	}
	const action = await vscode.window.showInformationMessage(
		`CAT Doctor: ${(res.data && res.data.overall_status) || 'complete'} (${checks.length} dimensions).`,
		'Show Output'
	);
	if (action === 'Show Output') {
		output.show(true);
	}
}

async function runWorkflowsCommand(runner, output) {
	const res = await runner.runJson(['workflows', 'list']);
	if (!res.ok) {
		vscode.window.showErrorMessage(`CAT Workflows unavailable: ${res.error}`);
		return;
	}
	const workflows = (res.data && Array.isArray(res.data.workflows)) ? res.data.workflows : [];
	if (!workflows.length) {
		vscode.window.showInformationMessage('No saved CAT workflows found in this environment.');
		return;
	}
	const pick = await vscode.window.showQuickPick(
		workflows.map((w) => ({
			label: w.name || w.id,
			description: `${w.id} (${Array.isArray(w.nodes) ? w.nodes.length : 0} nodes)`,
			detail: w.description || '',
			wfId: w.id,
		})),
		{ placeHolder: 'Select a CAT workflow to run' }
	);
	if (!pick) {
		return;
	}
	const runRes = await runner.runJson(['workflows', 'run', pick.wfId]);
	output.appendLine(`=== Workflow Run: ${pick.label} ===`);
	output.appendLine(JSON.stringify(runRes.data || runRes, null, 2));
	if (runRes.ok && runRes.data && runRes.data.success) {
		vscode.window.showInformationMessage(`Workflow '${pick.label}' completed successfully.`, 'Show Output').then((a) => {
			if (a === 'Show Output') {
				output.show(true);
			}
		});
	} else {
		vscode.window.showWarningMessage(`Workflow '${pick.label}' finished with issues.`, 'Show Output').then((a) => {
			if (a === 'Show Output') {
				output.show(true);
			}
		});
	}
}

module.exports = {
	CatCliRunner,
	CommandCenterTreeProvider,
	CheckpointsDiffsTreeProvider,
	DiagnosticsWorkflowsTreeProvider,
	openProjectGraphWebview,
	runDoctorCommand,
	runWorkflowsCommand,
};
