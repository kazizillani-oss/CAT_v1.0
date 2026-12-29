'use strict';

const express = require('express');
const db = require('../db');
const { requireAuth } = require('./auth');

const router = express.Router();

const ALLOWED_META_KEYS = new Set([
  'kdf',
  'kdfParams',
  'salt',
  'wrappedDekByPassphrase',
  'passphraseIv',
  'wrappedDekByRecovery',
  'recoveryIv',
  'cryptoVersion',
]);

const B64URL_RE = /^[A-Za-z0-9_-]+$/;
const RECORD_ID_RE = /^[A-Za-z0-9._:-]{1,128}$/;

function validateVaultMeta(body) {
  if (!body || typeof body !== 'object' || Array.isArray(body)) {
    return 'invalid_vault_meta';
  }
  for (const key of Object.keys(body)) {
    if (!ALLOWED_META_KEYS.has(key)) {
      return `unexpected_field:${key}`;
    }
  }
  const {
    kdf,
    kdfParams,
    salt,
    wrappedDekByPassphrase,
    passphraseIv,
    wrappedDekByRecovery,
    recoveryIv,
    cryptoVersion,
  } = body;

  if (kdf === 'PBKDF2-HMAC-SHA256') {
    if (!kdfParams || typeof kdfParams !== 'object' || Number(kdfParams.iterations) < 600000) {
      return 'weak_kdf_iterations';
    }
  } else if (kdf === 'Argon2id') {
    if (!kdfParams || typeof kdfParams !== 'object') return 'invalid_kdf_params';
  } else {
    return 'unsupported_kdf';
  }

  for (const [label, val, minLen] of [
    ['salt', salt, 16],
    ['wrappedDekByPassphrase', wrappedDekByPassphrase, 32],
    ['passphraseIv', passphraseIv, 12],
    ['wrappedDekByRecovery', wrappedDekByRecovery, 32],
    ['recoveryIv', recoveryIv, 12],
  ]) {
    if (typeof val !== 'string' || val.length < minLen || !B64URL_RE.test(val)) {
      return `invalid_${label}`;
    }
  }

  const ver = Number(cryptoVersion);
  if (!Number.isInteger(ver) || ver < 1) return 'invalid_crypto_version';
  return null;
}

// GET /api/vault/meta — return wrapped DEK metadata ONLY (server never has plaintext DEK)
router.get('/meta', requireAuth, (req, res) => {
  const row = db.prepare(`SELECT * FROM user_vault_meta WHERE user_id = ?`).get(req.session.userId);
  if (!row) return res.status(404).json({ error: 'vault_not_initialized' });
  res.json({
    kdf: row.kdf,
    kdfParams: JSON.parse(row.kdf_params || '{}'),
    salt: row.salt,
    wrappedDekByPassphrase: row.wrapped_dek_by_passphrase,
    passphraseIv: row.passphrase_iv,
    wrappedDekByRecovery: row.wrapped_dek_by_recovery,
    recoveryIv: row.recovery_iv,
    cryptoVersion: Number(row.crypto_version),
    updatedAt: row.updated_at,
  });
});

// PUT /api/vault/meta — initialize or rotate wrapped DEK metadata
router.put('/meta', requireAuth, (req, res) => {
  const err = validateVaultMeta(req.body);
  if (err) return res.status(400).json({ error: err });

  const {
    kdf,
    kdfParams,
    salt,
    wrappedDekByPassphrase,
    passphraseIv,
    wrappedDekByRecovery,
    recoveryIv,
    cryptoVersion,
  } = req.body;

  db.prepare(`
    INSERT INTO user_vault_meta (
      user_id, kdf, kdf_params, salt,
      wrapped_dek_by_passphrase, passphrase_iv,
      wrapped_dek_by_recovery, recovery_iv,
      crypto_version, updated_at
    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, datetime('now'))
    ON CONFLICT(user_id) DO UPDATE SET
      kdf = excluded.kdf,
      kdf_params = excluded.kdf_params,
      salt = excluded.salt,
      wrapped_dek_by_passphrase = excluded.wrapped_dek_by_passphrase,
      passphrase_iv = excluded.passphrase_iv,
      wrapped_dek_by_recovery = excluded.wrapped_dek_by_recovery,
      recovery_iv = excluded.recovery_iv,
      crypto_version = excluded.crypto_version,
      updated_at = datetime('now')
  `).run(
    req.session.userId,
    kdf,
    JSON.stringify(kdfParams),
    salt,
    wrappedDekByPassphrase,
    passphraseIv,
    wrappedDekByRecovery,
    recoveryIv,
    Number(cryptoVersion)
  );

  res.json({ ok: true, cryptoVersion: Number(cryptoVersion) });
});

// GET /api/vault/records — list encrypted record envelopes for current user
router.get('/records', requireAuth, (req, res) => {
  const rows = db
    .prepare(`SELECT record_id, crypto_version, iv, ciphertext, updated_at FROM encrypted_records WHERE user_id = ? ORDER BY updated_at DESC`)
    .all(req.session.userId);
  res.json({
    records: rows.map((r) => ({
      recordId: r.record_id,
      cryptoVersion: Number(r.crypto_version),
      iv: r.iv,
      ciphertext: r.ciphertext,
      updatedAt: r.updated_at,
    })),
  });
});

// GET /api/vault/records/:recordId
router.get('/records/:recordId', requireAuth, (req, res) => {
  const recordId = String(req.params.recordId || '');
  if (!RECORD_ID_RE.test(recordId)) return res.status(400).json({ error: 'invalid_record_id' });
  const row = db
    .prepare(`SELECT record_id, crypto_version, iv, ciphertext, updated_at FROM encrypted_records WHERE user_id = ? AND record_id = ?`)
    .get(req.session.userId, recordId);
  if (!row) return res.status(404).json({ error: 'not_found' });
  res.json({
    recordId: row.record_id,
    cryptoVersion: Number(row.crypto_version),
    iv: row.iv,
    ciphertext: row.ciphertext,
    updatedAt: row.updated_at,
  });
});

// PUT /api/vault/records/:recordId — upsert ciphertext envelope ONLY
router.put('/records/:recordId', requireAuth, (req, res) => {
  const recordId = String(req.params.recordId || '');
  if (!RECORD_ID_RE.test(recordId)) return res.status(400).json({ error: 'invalid_record_id' });
  const { cryptoVersion, iv, ciphertext } = req.body || {};
  const ver = Number(cryptoVersion);
  if (!Number.isInteger(ver) || ver < 1) return res.status(400).json({ error: 'invalid_crypto_version' });
  if (typeof iv !== 'string' || iv.length < 12 || !B64URL_RE.test(iv)) return res.status(400).json({ error: 'invalid_iv' });
  if (typeof ciphertext !== 'string' || ciphertext.length < 22 || !B64URL_RE.test(ciphertext)) return res.status(400).json({ error: 'invalid_ciphertext' });

  db.prepare(`
    INSERT INTO encrypted_records (user_id, record_id, crypto_version, iv, ciphertext, updated_at)
    VALUES (?, ?, ?, ?, ?, datetime('now'))
    ON CONFLICT(user_id, record_id) DO UPDATE SET
      crypto_version = excluded.crypto_version,
      iv = excluded.iv,
      ciphertext = excluded.ciphertext,
      updated_at = datetime('now')
  `).run(req.session.userId, recordId, ver, iv, ciphertext);

  res.json({ ok: true, recordId, cryptoVersion: ver });
});

// DELETE /api/vault/records/:recordId
router.delete('/records/:recordId', requireAuth, (req, res) => {
  const recordId = String(req.params.recordId || '');
  if (!RECORD_ID_RE.test(recordId)) return res.status(400).json({ error: 'invalid_record_id' });
  const out = db
    .prepare(`DELETE FROM encrypted_records WHERE user_id = ? AND record_id = ?`)
    .run(req.session.userId, recordId);
  if (out.changes === 0) return res.status(404).json({ error: 'not_found' });
  res.json({ ok: true });
});

module.exports = router;
module.exports.validateVaultMeta = validateVaultMeta;
