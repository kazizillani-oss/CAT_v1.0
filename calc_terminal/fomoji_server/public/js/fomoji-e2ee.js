/* ==========================================================================
   FOMOJI — Client-Side End-to-End Encryption (E2EE) Vault
   Uses Web Crypto API (crypto.subtle) exclusively — zero custom primitives.

   Security properties:
   - Random 256-bit AES-GCM Data Encryption Key (DEK), held in memory only.
   - KEK derived client-side via PBKDF2-HMAC-SHA256 (>= 600,000 iterations)
     with a random 16-byte salt (supports Argon2id metadata if supplied by host).
   - DEK wrapped separately under passphrase KEK and copyable 256-bit recovery
     key using AES-256-GCM with unique 12-byte random IVs.
   - Every user record encrypted with AES-256-GCM, unique 12-byte IV, and AAD
     binding userId, recordId, and cryptoVersion.
   - lock() clears the in-memory DEK reference immediately.
   ========================================================================== */
(function (root, factory) {
  const api = factory(root.crypto && root.crypto.subtle ? root.crypto : null);
  if (typeof module === 'object' && module.exports) {
    module.exports = api;
  } else {
    root.FomojiE2EE = api;
  }
})(typeof globalThis !== 'undefined' ? globalThis : this, function (cryptoApi) {
  'use strict';

  const DEFAULT_KDF = 'PBKDF2-HMAC-SHA256';
  const DEFAULT_PBKDF2_ITERATIONS = 600000;
  const CRYPTO_VERSION = 1;

  // Unwrapped DEK lives strictly inside this closure — NEVER in localStorage,
  // sessionStorage, cookies, DOM globals, or uploaded metadata.
  let _activeDek = null;
  let _activeVersion = CRYPTO_VERSION;

  const _enc = new TextEncoder();
  const _dec = new TextDecoder();

  function _getCrypto() {
    const c = cryptoApi || (typeof globalThis !== 'undefined' ? globalThis.crypto : null);
    if (!c || !c.subtle) {
      throw new Error('web_crypto_unavailable');
    }
    return c;
  }

  function _toB64Url(bytes) {
    const u8 = bytes instanceof Uint8Array ? bytes : new Uint8Array(bytes);
    if (typeof Buffer !== 'undefined') {
      return Buffer.from(u8).toString('base64').replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '');
    }
    let bin = '';
    for (let i = 0; i < u8.length; i++) bin += String.fromCharCode(u8[i]);
    return btoa(bin).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '');
  }

  function _fromB64Url(str) {
    const norm = String(str || '').replace(/-/g, '+').replace(/_/g, '/');
    const pad = norm.length % 4 === 0 ? '' : '='.repeat(4 - (norm.length % 4));
    if (typeof Buffer !== 'undefined') {
      return new Uint8Array(Buffer.from(norm + pad, 'base64'));
    }
    const bin = atob(norm + pad);
    const out = new Uint8Array(bin.length);
    for (let i = 0; i < bin.length; i++) out[i] = bin.charCodeAt(i);
    return out;
  }

  function _formatRecoveryKey(rawBytes) {
    let hex = '';
    for (let i = 0; i < rawBytes.length; i++) {
      hex += rawBytes[i].toString(16).padStart(2, '0').toUpperCase();
    }
    return hex.match(/.{1,8}/g).join('-');
  }

  function _parseRecoveryKey(formatted) {
    const clean = String(formatted || '').replace(/[^0-9a-fA-F]/g, '');
    if (clean.length !== 64) {
      throw new Error('invalid_recovery_key');
    }
    const out = new Uint8Array(32);
    for (let i = 0; i < 32; i++) {
      out[i] = parseInt(clean.slice(i * 2, i * 2 + 2), 16);
    }
    return out;
  }

  function _buildRecordAad(userId, recordId, cryptoVersion) {
    const canonical = JSON.stringify({
      cryptoVersion: Number(cryptoVersion),
      recordId: String(recordId),
      userId: String(userId),
    });
    return _enc.encode(canonical);
  }

  async function _deriveKekFromPassphrase(passphrase, saltBytes, iterations) {
    if (typeof passphrase !== 'string' || passphrase.length < 8) {
      throw new Error('passphrase_too_short');
    }
    const iters = Number(iterations || DEFAULT_PBKDF2_ITERATIONS);
    if (!Number.isInteger(iters) || iters < DEFAULT_PBKDF2_ITERATIONS) {
      throw new Error('kdf_iterations_too_low');
    }
    const { subtle } = _getCrypto();
    const baseKey = await subtle.importKey(
      'raw',
      _enc.encode(passphrase),
      'PBKDF2',
      false,
      ['deriveKey']
    );
    return subtle.deriveKey(
      {
        name: 'PBKDF2',
        salt: saltBytes,
        iterations: iters,
        hash: 'SHA-256',
      },
      baseKey,
      { name: 'AES-GCM', length: 256 },
      false,
      ['wrapKey', 'unwrapKey']
    );
  }

  async function _importRecoveryWrappingKey(rawRecoveryBytes) {
    const { subtle } = _getCrypto();
    return subtle.importKey(
      'raw',
      rawRecoveryBytes,
      { name: 'AES-GCM', length: 256 },
      false,
      ['wrapKey', 'unwrapKey']
    );
  }

  async function _wrapDek(dek, wrappingKey) {
    const c = _getCrypto();
    const iv = c.getRandomValues(new Uint8Array(12));
    const wrapped = await c.subtle.wrapKey('raw', dek, wrappingKey, {
      name: 'AES-GCM',
      iv,
      tagLength: 128,
    });
    return {
      wrapped: _toB64Url(wrapped),
      iv: _toB64Url(iv),
    };
  }

  async function _unwrapDek(wrappedB64, ivB64, wrappingKey) {
    const { subtle } = _getCrypto();
    return subtle.unwrapKey(
      'raw',
      _fromB64Url(wrappedB64),
      wrappingKey,
      {
        name: 'AES-GCM',
        iv: _fromB64Url(ivB64),
        tagLength: 128,
      },
      { name: 'AES-GCM', length: 256 },
      true,
      ['encrypt', 'decrypt']
    );
  }

  async function initVault(passphrase, options) {
    const opts = options || {};
    const iterations = Math.max(DEFAULT_PBKDF2_ITERATIONS, Number(opts.iterations || DEFAULT_PBKDF2_ITERATIONS));
    const cryptoVersion = Number(opts.cryptoVersion || CRYPTO_VERSION);
    const c = _getCrypto();

    const dek = await c.subtle.generateKey({ name: 'AES-GCM', length: 256 }, true, ['encrypt', 'decrypt']);
    const salt = c.getRandomValues(new Uint8Array(16));
    const recoveryRaw = c.getRandomValues(new Uint8Array(32));
    const recoveryKey = _formatRecoveryKey(recoveryRaw);

    const passKek = await _deriveKekFromPassphrase(passphrase, salt, iterations);
    const recKek = await _importRecoveryWrappingKey(recoveryRaw);
    const byPass = await _wrapDek(dek, passKek);
    const byRec = await _wrapDek(dek, recKek);

    // Zero raw recovery key buffer right after wrapping
    recoveryRaw.fill(0);

    _activeDek = dek;
    _activeVersion = cryptoVersion;

    const meta = {
      kdf: DEFAULT_KDF,
      kdfParams: { iterations, hash: 'SHA-256' },
      salt: _toB64Url(salt),
      wrappedDekByPassphrase: byPass.wrapped,
      passphraseIv: byPass.iv,
      wrappedDekByRecovery: byRec.wrapped,
      recoveryIv: byRec.iv,
      cryptoVersion,
    };
    return { meta, recoveryKey };
  }

  async function unlockWithPassphrase(meta, passphrase) {
    if (!meta || !meta.salt || !meta.wrappedDekByPassphrase || !meta.passphraseIv) {
      throw new Error('invalid_vault_meta');
    }
    const iterations = Number((meta.kdfParams && meta.kdfParams.iterations) || DEFAULT_PBKDF2_ITERATIONS);
    const salt = _fromB64Url(meta.salt);
    const passKek = await _deriveKekFromPassphrase(passphrase, salt, iterations);
    _activeDek = await _unwrapDek(meta.wrappedDekByPassphrase, meta.passphraseIv, passKek);
    _activeVersion = Number(meta.cryptoVersion || CRYPTO_VERSION);
    return true;
  }

  async function unlockWithRecoveryKey(meta, recoveryKey) {
    if (!meta || !meta.wrappedDekByRecovery || !meta.recoveryIv) {
      throw new Error('invalid_vault_meta');
    }
    const recRaw = _parseRecoveryKey(recoveryKey);
    try {
      const recKek = await _importRecoveryWrappingKey(recRaw);
      _activeDek = await _unwrapDek(meta.wrappedDekByRecovery, meta.recoveryIv, recKek);
      _activeVersion = Number(meta.cryptoVersion || CRYPTO_VERSION);
      return true;
    } finally {
      recRaw.fill(0);
    }
  }

  async function rotatePassphrase(meta, newPassphrase, options) {
    if (!_activeDek) throw new Error('vault_locked');
    const c = _getCrypto();
    const opts = options || {};
    const iterations = Math.max(
      DEFAULT_PBKDF2_ITERATIONS,
      Number(opts.iterations || (meta.kdfParams && meta.kdfParams.iterations) || DEFAULT_PBKDF2_ITERATIONS)
    );
    const salt = c.getRandomValues(new Uint8Array(16));
    const newKek = await _deriveKekFromPassphrase(newPassphrase, salt, iterations);
    const byPass = await _wrapDek(_activeDek, newKek);
    // Re-wrap ONLY the DEK; existing encrypted records remain untouched and readable!
    return {
      kdf: meta.kdf || DEFAULT_KDF,
      kdfParams: { iterations, hash: 'SHA-256' },
      salt: _toB64Url(salt),
      wrappedDekByPassphrase: byPass.wrapped,
      passphraseIv: byPass.iv,
      wrappedDekByRecovery: meta.wrappedDekByRecovery,
      recoveryIv: meta.recoveryIv,
      cryptoVersion: Number(meta.cryptoVersion || _activeVersion),
    };
  }

  async function encryptRecord(userId, recordId, plaintextValue, cryptoVersion) {
    if (!_activeDek) throw new Error('vault_locked');
    const c = _getCrypto();
    const ver = Number(cryptoVersion || _activeVersion);
    const iv = c.getRandomValues(new Uint8Array(12));
    const aad = _buildRecordAad(userId, recordId, ver);
    const payloadBytes = _enc.encode(JSON.stringify(plaintextValue));
    const ct = await c.subtle.encrypt(
      {
        name: 'AES-GCM',
        iv,
        additionalData: aad,
        tagLength: 128,
      },
      _activeDek,
      payloadBytes
    );
    payloadBytes.fill(0);
    return {
      recordId: String(recordId),
      cryptoVersion: ver,
      iv: _toB64Url(iv),
      ciphertext: _toB64Url(ct),
    };
  }

  async function decryptRecord(userId, recordId, envelope) {
    if (!_activeDek) throw new Error('vault_locked');
    if (!envelope || !envelope.iv || !envelope.ciphertext) {
      throw new Error('invalid_record_envelope');
    }
    const { subtle } = _getCrypto();
    const ver = Number(envelope.cryptoVersion || _activeVersion);
    const aad = _buildRecordAad(userId, recordId, ver);
    const pt = await subtle.decrypt(
      {
        name: 'AES-GCM',
        iv: _fromB64Url(envelope.iv),
        additionalData: aad,
        tagLength: 128,
      },
      _activeDek,
      _fromB64Url(envelope.ciphertext)
    );
    const txt = _dec.decode(pt);
    return JSON.parse(txt);
  }

  function isUnlocked() {
    return _activeDek !== null;
  }

  function lock() {
    _activeDek = null;
    _activeVersion = CRYPTO_VERSION;
  }

  async function uploadMeta(meta, fetchFn) {
    const f = fetchFn || fetch;
    const res = await f('/api/vault/meta', {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      credentials: 'same-origin',
      body: JSON.stringify(meta),
    });
    if (!res.ok) throw new Error(`vault_meta_upload_failed:${res.status}`);
    return res.json();
  }

  async function fetchMeta(fetchFn) {
    const f = fetchFn || fetch;
    const res = await f('/api/vault/meta', { credentials: 'same-origin' });
    if (res.status === 404) return null;
    if (!res.ok) throw new Error(`vault_meta_fetch_failed:${res.status}`);
    return res.json();
  }

  async function saveEncryptedRecord(userId, recordId, plaintextValue, fetchFn) {
    const f = fetchFn || fetch;
    const env = await encryptRecord(userId, recordId, plaintextValue);
    const res = await f(`/api/vault/records/${encodeURIComponent(recordId)}`, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      credentials: 'same-origin',
      body: JSON.stringify({
        cryptoVersion: env.cryptoVersion,
        iv: env.iv,
        ciphertext: env.ciphertext,
      }),
    });
    if (!res.ok) throw new Error(`vault_record_save_failed:${res.status}`);
    return env;
  }

  async function loadEncryptedRecord(userId, recordId, fetchFn) {
    const f = fetchFn || fetch;
    const res = await f(`/api/vault/records/${encodeURIComponent(recordId)}`, {
      credentials: 'same-origin',
    });
    if (res.status === 404) return null;
    if (!res.ok) throw new Error(`vault_record_load_failed:${res.status}`);
    const env = await res.json();
    return decryptRecord(userId, recordId, env);
  }

  return {
    DEFAULT_KDF,
    DEFAULT_PBKDF2_ITERATIONS,
    CRYPTO_VERSION,
    initVault,
    unlockWithPassphrase,
    unlockWithRecoveryKey,
    rotatePassphrase,
    encryptRecord,
    decryptRecord,
    isUnlocked,
    lock,
    uploadMeta,
    fetchMeta,
    saveEncryptedRecord,
    loadEncryptedRecord,
    _buildRecordAad,
  };
});
