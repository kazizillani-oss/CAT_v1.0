'use strict';

/**
 * CAT — Coding Agent Terminal — VS Code extension entry point.
 *
 * This extension is a LAUNCHER/INTEGRATION BRIDGE only. The real CAT
 * application is the existing Python/Textual CLI (calc_terminal), which
 * runs inside the VS Code integrated terminal. Nothing here reimplements
 * CAT, opens a fake webview UI, or executes anything without user action.
 *
 * Commands:
 *   - CAT: Open      — Opens CAT in a real VS Code integrated terminal
 *   - CAT: Restart   — Closes and reopens CAT terminal
 *   - CAT: Close     — Closes the CAT terminal
 *   - CAT: Check Installation — Verifies CAT is properly installed
 */

const { spawn } = require('child_process');
const fs = require('fs');
const os = require('os');
const path = require('path');
const vscode = require('vscode');
const { CatTerminalManager } = require('./catTerminal');
const {
	CatCliRunner,
	CheckpointsDiffsTreeProvider,
	CommandCenterTreeProvider,
	DiagnosticsWorkflowsTreeProvider,
	openProjectGraphWebview,
	runDoctorCommand,
	runWorkflowsCommand,
} = require('./catViews');

/** @param {vscode.ExtensionContext} context */
function activate(context) {
	const output = vscode.window.createOutputChannel('CAT — Coding Agent Terminal');
	output.appendLine('CAT — Coding Agent Terminal extension activating…');

	const manager = new CatTerminalManager(context, output);
	const runner = new CatCliRunner(manager, output);
	const commandCenterProvider = new CommandCenterTreeProvider(runner);
	const checkpointsProvider = new CheckpointsDiffsTreeProvider(runner);
	const diagnosticsProvider = new DiagnosticsWorkflowsTreeProvider(runner);

	const refreshAll = () => {
		commandCenterProvider.refresh();
		checkpointsProvider.refresh();
		diagnosticsProvider.refresh();
	};

	const disposable = vscode.Disposable.from(
		// Activity Bar views backed by real Python CAT CLI --json output
		vscode.window.registerTreeDataProvider('catCommandCenter', commandCenterProvider),
		vscode.window.registerTreeDataProvider('catCheckpointsDiffs', checkpointsProvider),
		vscode.window.registerTreeDataProvider('catDiagnosticsWorkflows', diagnosticsProvider),
		commandCenterProvider,
		checkpointsProvider,
		diagnosticsProvider,

		// CAT: Open — reuse the CAT terminal if one exists.
		vscode.commands.registerCommand('kazizillani.cat.open', async () => {
			const result = await manager.launch();
			if (result === 'failed') {
				vscode.window.showErrorMessage('Failed to start CAT — Coding Agent Terminal. Check the output for details.');
			}
		}),

		// CAT: Open CAT Browser — launches the native CAT Browser app (or module fallback).
		vscode.commands.registerCommand('kazizillani.cat.openBrowser', () => {
			const localApp = process.env.LOCALAPPDATA || path.join(os.homedir(), 'AppData', 'Local');
			const nativeExe = path.join(localApp, 'Programs', 'CAT', 'CATBrowser.exe');
			const launchDetached = (cmd, args) => {
				try {
					const child = spawn(cmd, args, {
						detached: true,
						stdio: 'ignore',
						shell: false,
						windowsHide: true,
					});
					child.on('error', (err) => {
						output.appendLine(`CAT Browser launch error (${cmd}): ${err.message}`);
					});
					child.unref();
					return true;
				} catch (err) {
					output.appendLine(`CAT Browser spawn failed (${cmd}): ${err.message}`);
					return false;
				}
			};
			if (process.platform === 'win32' && fs.existsSync(nativeExe)) {
				launchDetached(nativeExe, []);
				return;
			}
			const py = process.platform === 'win32' ? 'pythonw' : 'python3';
			if (!launchDetached(py, ['-m', 'calc_terminal.browser_gui'])) {
				vscode.window.showErrorMessage('Failed to launch CAT Browser. Install with: pip install "cct-cli[browser]"');
			}
		}),

		// CAT: Restart — force close and reopen CAT terminal.
		vscode.commands.registerCommand('kazizillani.cat.restart', async () => {
			await manager.closeTerminal();
			const result = await manager.launch({ forceNew: true });
			if (result === 'failed') {
				vscode.window.showErrorMessage('Failed to restart CAT — Coding Agent Terminal. Check the output for details.');
			}
		}),

		// CAT: Close — close the CAT terminal.
		vscode.commands.registerCommand('kazizillani.cat.close', async () => {
			await manager.closeTerminal();
		}),

		// CAT: Check Installation — verify CAT is properly installed.
		vscode.commands.registerCommand('kazizillani.cat.checkInstallation', async () => {
			await manager.checkInstallation();
		}),

		// CAT: Command Center — focus the CAT Activity Bar sidebar & refresh views.
		vscode.commands.registerCommand('kazizillani.cat.commandCenter', async () => {
			refreshAll();
			await vscode.commands.executeCommand('workbench.view.extension.catDevEnv');
		}),

		// CAT: Doctor Diagnostics — run Python CAT Doctor and show results.
		vscode.commands.registerCommand('kazizillani.cat.doctor', async () => {
			await runDoctorCommand(runner, output);
		}),

		// CAT: Project Graph — open interactive project intelligence Webview.
		vscode.commands.registerCommand('kazizillani.cat.projectGraph', async () => {
			await openProjectGraphWebview(runner);
		}),

		// CAT: Workflows — list and run workflows via Python CAT CLI.
		vscode.commands.registerCommand('kazizillani.cat.workflows', async () => {
			await runWorkflowsCommand(runner, output);
		}),

		// CAT: Refresh Views — refresh all CAT Activity Bar TreeViews.
		vscode.commands.registerCommand('kazizillani.cat.refreshViews', () => {
			refreshAll();
		}),

		// Status bar: one native item that opens CAT.
		(() => {
			const status = vscode.window.createStatusBarItem(vscode.StatusBarAlignment.Right, 90);
			status.command = 'kazizillani.cat.open';
			status.text = '$(terminal) CAT';
			status.tooltip = 'Open CAT — Coding Agent Terminal in the integrated terminal';
			status.show();
			return status;
		})()
	);

	context.subscriptions.push(disposable);
	output.appendLine('CAT — Coding Agent Terminal extension activated (launcher bridge; real CAT runs in the integrated terminal).');
}

function deactivate() {
	// CAT runs in the user's terminal; nothing to tear down.
}

module.exports = {
	activate,
	deactivate,
};
