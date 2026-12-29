#!/usr/bin/env node
/**
 * @fomojiauth/catcli — Cross-platform launcher for CAT Browser.
 * Prefers the native Windows app (CATBrowser.exe) when installed,
 * otherwise launches `python -m calc_terminal.browser_gui`.
 */

const { spawn, execFileSync } = require('child_process');
const path = require('path');
const fs = require('fs');
const os = require('os');

function findNativeBrowserExe() {
  if (process.platform !== 'win32') {
    return null;
  }
  const localApp = process.env.LOCALAPPDATA || path.join(os.homedir(), 'AppData', 'Local');
  const candidate = path.join(localApp, 'Programs', 'CAT', 'CATBrowser.exe');
  return fs.existsSync(candidate) ? candidate : null;
}

function findPython() {
  if (process.env.CAT_PYTHON && fs.existsSync(process.env.CAT_PYTHON)) {
    return process.env.CAT_PYTHON;
  }
  const candidates = process.platform === 'win32'
    ? ['pythonw', 'python', 'py', 'python3']
    : ['python3', 'python'];
  for (const cmd of candidates) {
    try {
      const ver = execFileSync(cmd, ['-c', 'import sys; print(int(sys.version_info >= (3, 10)))'], {
        stdio: ['ignore', 'pipe', 'ignore'],
        encoding: 'utf-8',
        shell: false,
        windowsHide: true,
        timeout: 8000,
      }).trim();
      if (ver === '1') {
        return cmd;
      }
    } catch {
      // Try next candidate
    }
  }
  return null;
}

function hasBrowserRuntime(pythonCmd) {
  try {
    execFileSync(pythonCmd, ['-c', 'import calc_terminal.browser_gui.wry_browser, wryview'], {
      stdio: ['ignore', 'ignore', 'ignore'],
      shell: false,
      windowsHide: true,
      timeout: 8000,
    });
    return true;
  } catch {
    return false;
  }
}

function main() {
  const args = process.argv.slice(2);
  const nativeExe = findNativeBrowserExe();
  if (nativeExe) {
    const child = spawn(nativeExe, args, {
      detached: true,
      stdio: 'ignore',
      shell: false,
    });
    child.unref();
    return;
  }

  const pythonCmd = findPython();
  if (!pythonCmd) {
    console.error('Python 3.10+ is required to run CAT Browser (pip install "cct-cli[browser]").');
    process.exit(1);
  }

  // Prefer the synced %LOCALAPPDATA%\Programs\CAT\lib runtime on Windows
  // so npm `cat-browser` always matches PyPI/Windows install builds.
  if (process.platform === 'win32') {
    const localApp = process.env.LOCALAPPDATA || path.join(os.homedir(), 'AppData', 'Local');
    const syncedLib = path.join(localApp, 'Programs', 'CAT', 'lib');
    if (fs.existsSync(path.join(syncedLib, 'calc_terminal', '__init__.py'))) {
      process.env.PYTHONPATH = syncedLib + (process.env.PYTHONPATH ? path.delimiter + process.env.PYTHONPATH : '');
    }
  }
  const localDir = path.resolve(__dirname, '../../../');
  if (fs.existsSync(path.join(localDir, 'calc_terminal', '__init__.py'))) {
    process.env.PYTHONPATH = localDir + (process.env.PYTHONPATH ? path.delimiter + process.env.PYTHONPATH : '');
  }

  if (!hasBrowserRuntime(pythonCmd)) {
    console.error('CAT Browser runtime missing. Install with: pip install "cct-cli[browser]"');
    process.exit(1);
  }

  const child = spawn(pythonCmd, ['-m', 'calc_terminal.browser_gui', ...args], {
    stdio: 'inherit',
    env: process.env,
    shell: false,
  });
  child.on('error', (err) => {
    console.error(`Failed to launch CAT Browser: ${err.message}`);
    process.exit(1);
  });
  child.on('close', (code) => {
    process.exit(code ?? 0);
  });
}

main();
