'use strict';
require('dotenv').config();

// WebAuthn ties every credential to an exact Relying Party ID + origin.
// "localhost" is a browser-recognized secure context on its own, so this
// runs with real passkeys with zero extra setup in dev. In production,
// RP_ID must be your real domain (e.g. "fomoji.app") and ORIGIN must be
// the exact https:// URL users load the site from — get either wrong and
// every ceremony will correctly fail (that's WebAuthn doing its job, not
// a bug).
const crypto = require('crypto');
const fs = require('fs');
const os = require('os');
const path = require('path');

const IS_PRODUCTION = process.env.NODE_ENV === 'production';
const PORT = parseInt(process.env.PORT, 10) || 3000;
const RP_ID = process.env.RP_ID || (IS_PRODUCTION ? '' : 'localhost');
const RP_NAME = process.env.RP_NAME || 'Fomoji';
const ORIGIN = process.env.ORIGIN || (IS_PRODUCTION ? '' : `http://localhost:${PORT}`);
const APP_BASE_URL = (process.env.APP_BASE_URL || ORIGIN).replace(/\/+$/, '');

// Production validation: Refuse to start if critical environment variables are missing
if (IS_PRODUCTION) {
  const missingVars = [];
  if (!process.env.SESSION_SECRET || process.env.SESSION_SECRET.length < 32) {
    missingVars.push('SESSION_SECRET (must be >= 32 characters)');
  }
  if (!process.env.RP_ID || process.env.RP_ID === 'localhost') {
    missingVars.push('RP_ID (cannot be localhost in production; must be your domain e.g. fomoji.app)');
  }
  if (!process.env.ORIGIN || !process.env.ORIGIN.startsWith('https://') || process.env.ORIGIN.includes('localhost')) {
    missingVars.push('ORIGIN (must be a secure https:// URL e.g. https://fomoji.app)');
  }
  if (missingVars.length > 0) {
    console.error('FATAL: Missing or invalid critical production environment variables:');
    missingVars.forEach((v) => console.error(`  - ${v}`));
    throw new Error(`Production startup aborted: missing required configuration: ${missingVars.join(', ')}`);
  }
}

// In development, persist a cryptographically secure random key under the user's
// shared Fomoji data directory so browser session cookies remain valid across restarts.
let sessionSecret = process.env.SESSION_SECRET;
if (!sessionSecret) {
  try {
    const dataDir = process.env.FOMOJI_DATA_DIR || path.join(os.homedir(), '.fomoji', 'data');
    if (!fs.existsSync(dataDir)) fs.mkdirSync(dataDir, { recursive: true });
    const secretFile = path.join(dataDir, 'session.secret');
    if (fs.existsSync(secretFile)) {
      const saved = fs.readFileSync(secretFile, 'utf8').trim();
      if (saved.length >= 32) sessionSecret = saved;
    }
    if (!sessionSecret) {
      sessionSecret = crypto.randomBytes(32).toString('hex');
      fs.writeFileSync(secretFile, sessionSecret, { encoding: 'utf8', mode: 0o600 });
    }
  } catch (_) {
    sessionSecret = crypto.randomBytes(32).toString('hex');
  }
}
const SESSION_SECRET = sessionSecret;

// Signs Fomoji Authentication Cards (src/routes/authCard.js)
const CARD_SECRET = process.env.CARD_SECRET || SESSION_SECRET;

// Gates POST /api/connector/applications/register — a server-to-server secret
const CONNECTOR_REGISTRATION_SECRET = process.env.CONNECTOR_REGISTRATION_SECRET || '';

// 256-bit secret locking Fomoji exclusively to CAT Browser & CAT CLI.
// Stored under ~/.fomoji/data/enclave.secret (0600); never exposed in client code.
let enclaveSecret = process.env.CAT_ENCLAVE_SECRET || '';
if (enclaveSecret.length < 32) {
  try {
    const dataDir = process.env.FOMOJI_DATA_DIR || path.join(os.homedir(), '.fomoji', 'data');
    if (!fs.existsSync(dataDir)) fs.mkdirSync(dataDir, { recursive: true });
    const enclaveFile = path.join(dataDir, 'enclave.secret');
    if (fs.existsSync(enclaveFile)) {
      const saved = fs.readFileSync(enclaveFile, 'utf8').trim();
      if (saved.length >= 32) enclaveSecret = saved;
    }
    if (enclaveSecret.length < 32) {
      enclaveSecret = crypto.randomBytes(32).toString('hex');
      fs.writeFileSync(enclaveFile, enclaveSecret, { encoding: 'utf8', mode: 0o600 });
    }
  } catch (_) {
    enclaveSecret = crypto.randomBytes(32).toString('hex');
  }
}
const ENCLAVE_SECRET = enclaveSecret;

// 256-bit key for AES-256-GCM IP encryption at rest + HMAC-SHA256 blind indexing.
// Loaded from FOMOJI_IP_KEY env or ~/.fomoji/data/ip.key (0600); never hardcoded.
let ipEncryptionKey = process.env.FOMOJI_IP_KEY || '';
if (ipEncryptionKey.length < 32) {
  try {
    const dataDir = process.env.FOMOJI_DATA_DIR || path.join(os.homedir(), '.fomoji', 'data');
    if (!fs.existsSync(dataDir)) fs.mkdirSync(dataDir, { recursive: true });
    const ipKeyFile = path.join(dataDir, 'ip.key');
    if (fs.existsSync(ipKeyFile)) {
      const saved = fs.readFileSync(ipKeyFile, 'utf8').trim();
      if (saved.length >= 32) ipEncryptionKey = saved;
    }
    if (ipEncryptionKey.length < 32) {
      ipEncryptionKey = crypto.randomBytes(32).toString('hex');
      fs.writeFileSync(ipKeyFile, ipEncryptionKey, { encoding: 'utf8', mode: 0o600 });
    }
  } catch (_) {
    ipEncryptionKey = crypto.randomBytes(32).toString('hex');
  }
}
const IP_ENCRYPTION_KEY = ipEncryptionKey;

module.exports = {
  IS_PRODUCTION,
  PORT,
  RP_ID,
  RP_NAME,
  ORIGIN,
  APP_BASE_URL,
  SESSION_SECRET,
  CARD_SECRET,
  CONNECTOR_REGISTRATION_SECRET,
  ENCLAVE_SECRET,
  IP_ENCRYPTION_KEY,
};

