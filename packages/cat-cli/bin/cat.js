#!/usr/bin/env node
/**
 * @fomojiauth/catcli — Safe cross-platform launcher for CAT (Coding Agent Terminal)
 * Compatible with Node.js 18+ and Bun 1.0+.
 */

const { spawn, execFileSync } = require('child_process');
const path = require('path');
const fs = require('fs');

function findPython() {
  if (process.env.CAT_PYTHON && fs.existsSync(process.env.CAT_PYTHON)) {
    return process.env.CAT_PYTHON;
  }

  const candidates = process.platform === 'win32'
    ? ['python', 'py', 'python3']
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

function isCatInstalled(pythonCmd) {
  try {
    execFileSync(pythonCmd, ['-c', 'import calc_terminal'], {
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

function runPip(pythonCmd, extraArgs) {
  try {
    execFileSync(pythonCmd, ['-m', 'pip', 'install', '--upgrade', '--pre', ...extraArgs, 'cct-cli'], {
      stdio: 'inherit',
      shell: false,
    });
    return true;
  } catch {
    return false;
  }
}

function installCat(pythonCmd) {
  console.log('\x1b[36m🐾 @fomojiauth/catcli: Installing core CAT terminal runtime (cct-cli)...\x1b[0m');
  if (runPip(pythonCmd, [])) {
    return true;
  }
  // Retry with --user for restricted/managed environments (PEP 668 / non-admin Windows)
  console.log('\x1b[33m↻ Retrying installation with --user...\x1b[0m');
  if (runPip(pythonCmd, ['--user'])) {
    return true;
  }
  console.error('\x1b[31m❌ Failed to automatically install cct-cli via pip.\x1b[0m');
  console.error('Try one of:');
  console.error(`  ${pythonCmd} -m pip install --user cct-cli`);
  console.error('  pipx install cct-cli');
  if (process.platform !== 'win32') {
    console.error(`  ${pythonCmd} -m pip install --break-system-packages cct-cli`);
  }
  return false;
}

function printMissingPythonHelp() {
  console.error('\x1b[31m❌ Python 3.10+ was not found on your system PATH.\x1b[0m');
  console.error('CAT CLI requires Python 3.10+:');
  if (process.platform === 'win32') {
    console.error('  winget install Python.Python.3.12');
  } else if (process.platform === 'darwin') {
    console.error('  brew install python@3.12');
  } else {
    console.error('  sudo apt install python3 python3-pip   # Debian/Ubuntu');
  }
  console.error('Or download from https://www.python.org/downloads/');
}

function main() {
  const pythonCmd = findPython();
  if (!pythonCmd) {
    printMissingPythonHelp();
    process.exit(1);
  }

  // Prefer the synced %LOCALAPPDATA%\Programs\CAT\lib runtime when present on Windows
  // so npm `cat` always runs the exact same updated code as `cat.cmd` and CATBrowser.exe.
  if (process.platform === 'win32') {
    const localApp = process.env.LOCALAPPDATA || path.join(require('os').homedir(), 'AppData', 'Local');
    const syncedLib = path.join(localApp, 'Programs', 'CAT', 'lib');
    if (fs.existsSync(path.join(syncedLib, 'calc_terminal', '__init__.py'))) {
      process.env.PYTHONPATH = syncedLib + (process.env.PYTHONPATH ? path.delimiter + process.env.PYTHONPATH : '');
    }
  }

  if (!isCatInstalled(pythonCmd)) {
    const localDir = path.resolve(__dirname, '../../../');
    const hasLocal = fs.existsSync(path.join(localDir, 'calc_terminal', '__init__.py'));
    if (hasLocal) {
      process.env.PYTHONPATH = localDir + (process.env.PYTHONPATH ? path.delimiter + process.env.PYTHONPATH : '');
    } else if (!installCat(pythonCmd)) {
      process.exit(1);
    }
  }

  const args = ['-m', 'calc_terminal', ...process.argv.slice(2)];
  const child = spawn(pythonCmd, args, {
    stdio: 'inherit',
    env: process.env,
    shell: false,
  });

  const forwardSignal = (signal) => {
    if (child && !child.killed) {
      try {
        child.kill(signal);
      } catch {
        // Ignore already-exited child
      }
    }
  };

  process.on('SIGINT', () => forwardSignal('SIGINT'));
  process.on('SIGTERM', () => forwardSignal('SIGTERM'));

  child.on('error', (err) => {
    console.error(`\x1b[31m❌ Failed to launch CAT process: ${err.message}\x1b[0m`);
    process.exit(1);
  });

  child.on('close', (code) => {
    process.exit(code ?? 0);
  });
}

main();
