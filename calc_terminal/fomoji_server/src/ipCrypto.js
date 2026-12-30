'use strict';

const crypto = require('crypto');
const { IP_ENCRYPTION_KEY } = require('./config');

// Domain-separated subkeys derived from the 256-bit master IP key (never hardcoded).
const _masterKeyBuf = Buffer.from(
  crypto.createHash('sha256').update(String(IP_ENCRYPTION_KEY || '')).digest()
);
const _encKey = crypto.createHmac('sha256', _masterKeyBuf).update('fomoji-ip-enc-v1').digest();
const _idxKey = crypto.createHmac('sha256', _masterKeyBuf).update('fomoji-ip-index-v1').digest();

const ENC_PREFIX = 'enc:v1:';
const HASH_PREFIX = 'h1:';

function normalizeIp(ip) {
  let s = String(ip || '').trim().toLowerCase();
  if (!s) return 'unknown';
  // Canonicalize IPv4-mapped IPv6 addresses so ::ffff:127.0.0.1 === 127.0.0.1
  if (s.startsWith('::ffff:')) {
    const tail = s.slice(7);
    if (/^\d{1,3}(\.\d{1,3}){3}$/.test(tail)) s = tail;
  }
  return s;
}

function isEncryptedIp(value) {
  return typeof value === 'string' && value.startsWith(ENC_PREFIX);
}

function isHashedIp(value) {
  return typeof value === 'string' && value.startsWith(HASH_PREFIX);
}

/**
 * Deterministic HMAC-SHA256 blind index for exact-match IP lookups (bans,
 * rate-limits, 1-guest-per-IP) without storing plaintext IPs in SQLite.
 */
function hashIpForLookup(ip) {
  if (isHashedIp(ip)) return ip;
  const norm = normalizeIp(ip);
  return HASH_PREFIX + crypto.createHmac('sha256', _idxKey).update(norm).digest('hex');
}

/**
 * Authenticated AES-256-GCM encryption at rest with a fresh 96-bit IV per write.
 */
function encryptIp(ip) {
  if (isEncryptedIp(ip)) return ip;
  const norm = normalizeIp(ip);
  const iv = crypto.randomBytes(12);
  const cipher = crypto.createCipheriv('aes-256-gcm', _encKey, iv);
  const ct = Buffer.concat([cipher.update(norm, 'utf8'), cipher.final()]);
  const tag = cipher.getAuthTag();
  return `${ENC_PREFIX}${iv.toString('base64url')}:${tag.toString('base64url')}:${ct.toString('base64url')}`;
}

/**
 * Decrypt an AES-256-GCM encrypted IP value strictly in server memory.
 * Returns null if invalid or tampered.
 */
function decryptIp(value) {
  if (!isEncryptedIp(value)) return null;
  try {
    const parts = value.slice(ENC_PREFIX.length).split(':');
    if (parts.length !== 3) return null;
    const iv = Buffer.from(parts[0], 'base64url');
    const tag = Buffer.from(parts[1], 'base64url');
    const ct = Buffer.from(parts[2], 'base64url');
    const decipher = crypto.createDecipheriv('aes-256-gcm', _encKey, iv);
    decipher.setAuthTag(tag);
    return Buffer.concat([decipher.update(ct), decipher.final()]).toString('utf8');
  } catch (_) {
    return null;
  }
}

module.exports = {
  ENC_PREFIX,
  HASH_PREFIX,
  normalizeIp,
  isEncryptedIp,
  isHashedIp,
  hashIpForLookup,
  encryptIp,
  decryptIp,
};
