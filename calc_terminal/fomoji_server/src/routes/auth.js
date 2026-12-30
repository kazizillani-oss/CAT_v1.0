'use strict';

const crypto = require('crypto');
const express = require('express');
const db = require('../db');
const { randomFomojiId, randomInternalId } = require('../id');
const { hashSecret, verifySecret, sha256Hex, randomRecoveryCode } = require('../password');
const {
  loginRateLimiter,
  signupRateLimiter,
  passwordResetRateLimiter,
  getClientIp,
  hashIpForLookup,
  encryptIp,
  isIpBanned,
  banIp,
  recordIpEvent,
  countDistinctUsersForIp,
  countEventsForIp,
  DAY_MS,
} = require('../security');

const router = express.Router();

// A TEMPORARY identity past its expires_at is treated as signed out
// everywhere — checked here (every authenticated route) and in
// GET /session, so an expired guest never keeps acting on an identity
// the spec says must expire.
function isExpired(user) {
  return user.identity_type === 'TEMPORARY' && user.expires_at && new Date(user.expires_at).getTime() <= Date.now();
}

function purgeExpiredGuests() {
  try {
    const nowIso = new Date().toISOString();
    const res = db.prepare(
      `DELETE FROM users WHERE identity_type IN ('TEMPORARY', 'GUEST') AND expires_at IS NOT NULL AND expires_at <= ?`
    ).run(nowIso);
    return Number(res && res.changes) || 0;
  } catch (_) {
    return 0;
  }
}

function deleteGuestById(userId) {
  if (!userId) return 0;
  try {
    const res = db.prepare(
      `DELETE FROM users WHERE id = ? AND identity_type IN ('TEMPORARY', 'GUEST')`
    ).run(userId);
    return Number(res && res.changes) || 0;
  } catch (_) {
    return 0;
  }
}

function requireAuth(req, res, next) {
  purgeExpiredGuests();
  if (!req.session.userId) return res.status(401).json({ error: 'not_authenticated' });
  const user = db.prepare(`SELECT identity_type, expires_at FROM users WHERE id = ?`).get(req.session.userId);
  if (!user) {
    req.session.destroy(() => {});
    return res.status(401).json({ error: 'not_authenticated' });
  }
  if (isExpired(user)) {
    deleteGuestById(req.session.userId);
    req.session.destroy(() => {});
    return res.status(401).json({ error: 'expired' });
  }
  next();
}

function publicUser(user) {
  return {
    fomojiId: user.fomoji_id,
    name: user.name,
    username: user.username,
    email: user.email,
    hasPassword: !!user.password_hash,
    identityType: user.identity_type,
    expiresAt: user.expires_at || null,
  };
}

function logEvent(userId, kind, detail) {
  db.prepare(`INSERT INTO auth_events (user_id, kind, detail) VALUES (?, ?, ?)`)
    .run(userId, kind, detail || null);
}

// ---------------------------------------------------------------------
// Login-attempt lockout for password auth. In-memory and per-process —
// fine for a single dev/small deployment; resets on restart. A real
// multi-instance deployment should move this to the DB or a shared store
// (same caveat as express-session's MemoryStore in server.js).
// ---------------------------------------------------------------------
const LOCKOUT_THRESHOLD = 5;
const LOCKOUT_MS = 60 * 1000;
const loginAttempts = new Map();

function lockoutKey(identifier) {
  return identifier.trim().toLowerCase();
}

function checkLockout(identifier) {
  const rec = loginAttempts.get(lockoutKey(identifier));
  if (!rec) return { locked: false };
  if (rec.count >= LOCKOUT_THRESHOLD) {
    const remaining = rec.lockedAt + LOCKOUT_MS - Date.now();
    if (remaining > 0) return { locked: true };
    loginAttempts.delete(lockoutKey(identifier));
  }
  return { locked: false };
}

function recordFailure(identifier) {
  const key = lockoutKey(identifier);
  const rec = loginAttempts.get(key) || { count: 0, lockedAt: 0 };
  rec.count++;
  if (rec.count >= LOCKOUT_THRESHOLD) rec.lockedAt = Date.now();
  loginAttempts.set(key, rec);
}

function clearFailures(identifier) {
  loginAttempts.delete(lockoutKey(identifier));
}

function publicCredential(row) {
  return {
    id: row.credential_id,
    nickname: row.nickname || 'Passkey',
    deviceType: row.device_type,       // 'singleDevice' | 'multiDevice'
    backedUp: !!row.backed_up,
    createdAt: row.created_at,
    lastUsedAt: row.last_used_at,
  };
}

// Who am I, if anyone
router.get('/session', (req, res) => {
  purgeExpiredGuests();
  const cookieHeader = req.get('cookie') || '';
  const hasLogoutCookie = /(?:^|;\s*)fomoji_logged_out=1(?:;|$)/.test(cookieHeader);
  // 1. If not yet in session, check Bearer token, query token, or local CAT connector on loopback
  if (!req.session.userId && !req.session.loggedOut && !hasLogoutCookie) {
    let token = null;
    const authHeader = req.get('authorization') || '';
    const match = /^Bearer\s+(fct_[A-Za-z0-9_-]+)$/.exec(authHeader.trim());
    if (match) {
      token = match[1];
    } else if (req.query.token && typeof req.query.token === 'string' && req.query.token.startsWith('fct_')) {
      token = req.query.token;
    } else {
      // Check loopback local connector (~/.fomoji/connectors/cat.json)
      const clientIp = req.ip || req.socket?.remoteAddress || '';
      const host = (req.get('host') || '').toLowerCase();
      const isLoopback = clientIp === '127.0.0.1' || clientIp === '::1' || clientIp === '::ffff:127.0.0.1' || host.startsWith('localhost') || host.startsWith('127.0.0.1');
      if (isLoopback) {
        try {
          const os = require('os');
          const path = require('path');
          const fs = require('fs');
          const connectorDir = process.env.FOMOJI_CONNECTOR_DIR || path.join(os.homedir(), '.fomoji', 'connectors');
          const catPath = path.join(connectorDir, 'cat.json');
          if (fs.existsSync(catPath)) {
            const catData = JSON.parse(fs.readFileSync(catPath, 'utf8'));
            if (catData && catData.token && typeof catData.token === 'string') {
              token = catData.token;
            }
          }
        } catch (_) {}
      }
    }

    if (token) {
      const tokenHash = sha256Hex(token);
      const row = db.prepare(`SELECT * FROM connections WHERE connector_token_hash = ? AND status = 'connected'`).get(tokenHash);
      if (row && (!row.expires_at || new Date(row.expires_at).getTime() >= Date.now())) {
        req.session.userId = row.user_id;
        try {
          db.prepare(`UPDATE connections SET last_used_at = datetime('now') WHERE id = ?`).run(row.id);
        } catch (_) {}
      }
    }
  }

  if (!req.session.userId) return res.json({ user: null });
  const user = db.prepare(`SELECT * FROM users WHERE id = ?`).get(req.session.userId);
  if (!user || isExpired(user)) {
    if (user && isExpired(user)) deleteGuestById(user.id);
    req.session.destroy(() => {});
    return res.json({ user: null });
  }
  res.json({ user: publicUser(user), sessionExpiresAt: req.session.cookie.expires });
});

router.post('/logout', (req, res) => {
  let uid = req.session && req.session.userId ? req.session.userId : null;
  if (!uid) {
    const authHdr = String(req.headers.authorization || '').trim();
    const m = /^Bearer\s+(fct_[A-Za-z0-9_-]{16,})$/.exec(authHdr);
    if (m) {
      try {
        const tokHash = sha256Hex(m[1]);
        const conn = db
          .prepare(`SELECT user_id FROM connections WHERE connector_token_hash = ? LIMIT 1`)
          .get(tokHash);
        if (conn && conn.user_id) uid = conn.user_id;
      } catch (_) {}
    }
  }
  purgeExpiredGuests();
  if (uid) {
    // Cleanly remove a guest/temporary account on explicit sign-out so the user can
    // sign in normally or start a fresh guest session without hitting a false 24h IP ban
    // (persistent 24h signupRateLimiter still blocks guest-creation abuse).
    deleteGuestById(uid);
  }
  req.session.loggedOut = true;
  req.session.userId = null;
  req.session.destroy((err) => {
    res.clearCookie('fomoji.sid');
    res.cookie('fomoji_logged_out', '1', { httpOnly: true, sameSite: 'lax', path: '/' });
    try {
      const os = require('os');
      const path = require('path');
      const fs = require('fs');
      const connectorDir = process.env.FOMOJI_CONNECTOR_DIR || path.join(os.homedir(), '.fomoji', 'connectors');
      const catPath = path.join(connectorDir, 'cat.json');
      if (fs.existsSync(catPath)) {
        fs.unlinkSync(catPath);
      }
    } catch (_) {}
    if (err) return res.status(500).json({ error: 'server_error' });
    res.json({ ok: true });
  });
});

// ---------------------------------------------------------------------
// Password auth (spec section 1). Real, server-side, hashed with scrypt
// (src/password.js) — never plaintext, never sent anywhere but this
// request. This is a weaker recovery path than a passkey (a password can
// be phished/reused; a passkey can't), which is exactly why the account-
// linking rule below still requires *some* other method before either can
// be removed as your last one.
// ---------------------------------------------------------------------

router.post('/password/register', signupRateLimiter, (req, res) => {
  const { name, username, email, password } = req.body || {};
  if (!username || typeof username !== 'string' || !/^[a-zA-Z0-9._-]{3,50}$/.test(username)) {
    return res.status(400).json({ error: 'invalid_username', message: 'Username must be 3-50 alphanumeric characters, dots, underscores, or hyphens.' });
  }
  if (email && !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)) {
    return res.status(400).json({ error: 'invalid_email' });
  }
  if (!password || typeof password !== 'string' || password.length < 8) {
    return res.status(400).json({ error: 'invalid_password' });
  }
  if (db.prepare(`SELECT 1 FROM users WHERE username = ?`).get(username)) {
    return res.status(409).json({ error: 'username_taken' });
  }
  if (email && db.prepare(`SELECT 1 FROM users WHERE email = ?`).get(email)) {
    return res.status(409).json({ error: 'email_taken' });
  }

  let fomojiId;
  do {
    fomojiId = randomFomojiId();
  } while (db.prepare(`SELECT 1 FROM users WHERE fomoji_id = ?`).get(fomojiId));

  const internalId = randomInternalId();
  const passwordHash = hashSecret(password);
  const recoveryCode = randomRecoveryCode();
  const recoveryCodeHash = sha256Hex(recoveryCode);

  db.prepare(
    `INSERT INTO users (id, fomoji_id, name, username, email, password_hash, recovery_code_hash)
     VALUES (?, ?, ?, ?, ?, ?, ?)`
  ).run(internalId, fomojiId, (name || '').trim() || username, username, email || null, passwordHash, recoveryCodeHash);

  req.session.userId = internalId;
  res.clearCookie('fomoji_logged_out', { path: '/' });
  logEvent(internalId, 'account_created', 'password');

  const user = db.prepare(`SELECT * FROM users WHERE id = ?`).get(internalId);
  res.json({ user: publicUser(user), recoveryCode, sessionExpiresAt: req.session.cookie.expires });
});

// ---------------------------------------------------------------------
// Temporary / guest identities (spec sections 11-12). No email, no
// password — just a Fomoji ID and an expiration. Session-authenticated
// immediately, same as any other new identity, but every connector
// permission grant for a TEMPORARY identity is additionally capped
// server-side (see connectorPermissions.RESTRICTED_IDENTITY_TYPES) no
// matter what an application asks for, and the account itself expires.
// ---------------------------------------------------------------------
const TEMP_MAX_HOURS = 3; // strictly 3-hour maximum lifetime for temporary/guest accounts
const TEMP_DEFAULT_HOURS = 3;

function _checkBanResponse(res, ip) {
  const ban = isIpBanned(ip);
  if (ban.banned) {
    res.setHeader('Retry-After', String(ban.retryAfterSeconds));
    res.status(403).json({
      error: 'ip_banned',
      message: `This IP is blocked (${ban.reason}). Try again in ${Math.ceil(ban.retryAfterSeconds / 60)} min.`,
      retryAfterSeconds: ban.retryAfterSeconds,
    });
    return true;
  }
  return false;
}

router.post('/temporary/create', signupRateLimiter, (req, res) => {
  purgeExpiredGuests();
  const ip = getClientIp(req);
  if (_checkBanResponse(res, ip)) return;

  // Enforce max 1 active guest/temporary account per IP (blind-indexed lookup; encrypted at rest).
  const ipHash = hashIpForLookup(ip);
  const ipEnc = encryptIp(ip);
  const activeGuest = db.prepare(
    `SELECT id FROM users WHERE created_ip_hash = ? AND identity_type IN ('TEMPORARY', 'GUEST') AND (expires_at IS NULL OR expires_at > ?)`
  ).get(ipHash, new Date().toISOString());
  if (activeGuest) {
    banIp(ip, 'multiple_guest_accounts', DAY_MS);
    return res.status(403).json({
      error: 'ip_banned',
      message: 'Only 1 active guest account is allowed per IP. This IP has been blocked for 24 hours.',
      retryAfterSeconds: Math.ceil(DAY_MS / 1000),
    });
  }

  const { name, hours } = req.body || {};
  const ttlHours = Math.min(Math.max(Number(hours) || TEMP_DEFAULT_HOURS, 1), TEMP_MAX_HOURS);
  const expiresAt = new Date(Date.now() + ttlHours * 60 * 60 * 1000).toISOString();

  let fomojiId;
  do {
    fomojiId = randomFomojiId();
  } while (db.prepare(`SELECT 1 FROM users WHERE fomoji_id = ?`).get(fomojiId));

  const internalId = randomInternalId();
  db.prepare(
    `INSERT INTO users (id, fomoji_id, name, identity_type, expires_at, created_ip, created_ip_hash) VALUES (?, ?, ?, 'TEMPORARY', ?, ?, ?)`
  ).run(internalId, fomojiId, (name || '').trim() || 'Guest', expiresAt, ipEnc, ipHash);

  req.session.userId = internalId;
  logEvent(internalId, 'account_created', 'temporary');

  const user = db.prepare(`SELECT * FROM users WHERE id = ?`).get(internalId);
  res.json({ user: publicUser(user), sessionExpiresAt: req.session.cookie.expires });
});

// Upgrade the CURRENT session's temporary identity to a permanent
// password account. Keeps the same fomoji_id, connections and activity
// log — only identity_type/expires_at and the credential change.
router.post('/temporary/upgrade', requireAuth, signupRateLimiter, (req, res) => {
  const current = db.prepare(`SELECT * FROM users WHERE id = ?`).get(req.session.userId);
  if (!current || current.identity_type !== 'TEMPORARY') {
    return res.status(400).json({ error: 'not_a_temporary_identity' });
  }
  const { username, email, password } = req.body || {};
  if (!username || typeof username !== 'string' || !/^[a-zA-Z0-9._-]{3,50}$/.test(username)) {
    return res.status(400).json({ error: 'invalid_username', message: 'Username must be 3-50 alphanumeric characters, dots, underscores, or hyphens.' });
  }
  if (email && !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)) {
    return res.status(400).json({ error: 'invalid_email' });
  }
  if (!password || typeof password !== 'string' || password.length < 8) {
    return res.status(400).json({ error: 'invalid_password' });
  }
  if (db.prepare(`SELECT 1 FROM users WHERE username = ? AND id != ?`).get(username, current.id)) {
    return res.status(409).json({ error: 'username_taken' });
  }
  const passwordHash = hashSecret(password);
  const recoveryCode = randomRecoveryCode();
  const recoveryCodeHash = sha256Hex(recoveryCode);
  db.prepare(
    `UPDATE users SET username = ?, email = ?, password_hash = ?, recovery_code_hash = ?,
       identity_type = 'PERSON', expires_at = NULL WHERE id = ?`
  ).run(username, email || null, passwordHash, recoveryCodeHash, current.id);
  logEvent(current.id, 'account_upgraded', 'temporary_to_password');
  const user = db.prepare(`SELECT * FROM users WHERE id = ?`).get(current.id);
  res.json({ user: publicUser(user), recoveryCode });
});

router.post('/password/login', loginRateLimiter, (req, res) => {
  const ip = getClientIp(req);
  if (_checkBanResponse(res, ip)) return;

  const { identifier, password } = req.body || {};
  if (!identifier || !password) return res.status(400).json({ error: 'invalid_credentials' });

  if (checkLockout(identifier).locked) {
    return res.status(429).json({ error: 'locked' });
  }

  const id = identifier.trim().toLowerCase();
  const user = db.prepare(
    `SELECT * FROM users WHERE lower(username) = ? OR lower(email) = ?`
  ).get(id, id);

  // Deliberately generic on every failure path (spec section 15) — don't
  // reveal whether the account exists, or whether it just has no password
  // set (e.g. a passkey-only identity).
  if (!user || !verifySecret(password, user.password_hash)) {
    recordFailure(identifier);
    return res.status(401).json({ error: 'invalid_credentials' });
  }

  recordIpEvent(ip, 'login_user', user.id);
  if (countDistinctUsersForIp(ip, DAY_MS) >= 3) {
    banIp(ip, 'excessive_account_switching', DAY_MS);
    return res.status(403).json({
      error: 'ip_banned',
      message: 'Repeated account switching detected. Blocked for 24 hours.',
      retryAfterSeconds: Math.ceil(DAY_MS / 1000),
    });
  }

  clearFailures(identifier);
  req.session.userId = user.id;
  logEvent(user.id, 'login', 'password');
  res.json({ user: publicUser(user), sessionExpiresAt: req.session.cookie.expires });
});

router.post('/password/reset', passwordResetRateLimiter, (req, res) => {
  const ip = getClientIp(req);
  if (_checkBanResponse(res, ip)) return;

  const { identifier, recoveryCode, newPassword } = req.body || {};
  if (!identifier || !recoveryCode || !newPassword) {
    return res.status(400).json({ error: 'invalid_recovery' });
  }
  if (checkLockout(identifier).locked) {
    return res.status(429).json({ error: 'locked' });
  }
  if (newPassword.length < 8) return res.status(400).json({ error: 'invalid_password' });

  const id = identifier.trim().toLowerCase();
  const user = db.prepare(
    `SELECT * FROM users WHERE lower(username) = ? OR lower(email) = ?`
  ).get(id, id);

  const codeHash = sha256Hex(recoveryCode.trim().toUpperCase());
  const storedHash = user && user.recovery_code_hash ? user.recovery_code_hash : '';
  let match = false;
  try {
    const a = Buffer.from(codeHash, 'hex');
    const b = Buffer.from(storedHash || '00'.repeat(32), 'hex');
    match = a.length === b.length && crypto.timingSafeEqual(a, b);
  } catch (_) {
    match = false;
  }

  if (!user || !user.recovery_code_hash || !match) {
    recordFailure(identifier);
    return res.status(401).json({ error: 'invalid_recovery' });
  }

  recordIpEvent(ip, 'password_change', user.id);
  if (countEventsForIp(ip, 'password_change', DAY_MS) >= 3) {
    banIp(ip, 'excessive_password_changes', DAY_MS);
    return res.status(403).json({
      error: 'ip_banned',
      message: 'Too many password changes detected. Blocked for 24 hours.',
      retryAfterSeconds: Math.ceil(DAY_MS / 1000),
    });
  }

  clearFailures(identifier);
  const newPasswordHash = hashSecret(newPassword);
  const newRecoveryCode = randomRecoveryCode();
  const newRecoveryCodeHash = sha256Hex(newRecoveryCode);
  db.prepare(`UPDATE users SET password_hash = ?, recovery_code_hash = ? WHERE id = ?`)
    .run(newPasswordHash, newRecoveryCodeHash, user.id);
  logEvent(user.id, 'password_reset', null);

  res.json({ newRecoveryCode });
});

router.post('/password/change', requireAuth, passwordResetRateLimiter, (req, res) => {
  const ip = getClientIp(req);
  if (_checkBanResponse(res, ip)) return;

  const { currentPassword, newPassword } = req.body || {};
  const user = db.prepare(`SELECT * FROM users WHERE id = ?`).get(req.session.userId);
  if (!user) return res.status(401).json({ error: 'not_authenticated' });

  if (user.password_hash) {
    if (!currentPassword || !verifySecret(currentPassword, user.password_hash)) {
      return res.status(401).json({ error: 'invalid_credentials' });
    }
  }
  if (!newPassword || newPassword.length < 8) {
    return res.status(400).json({ error: 'invalid_password' });
  }

  recordIpEvent(ip, 'password_change', user.id);
  if (countEventsForIp(ip, 'password_change', DAY_MS) >= 3) {
    banIp(ip, 'excessive_password_changes', DAY_MS);
    return res.status(403).json({
      error: 'ip_banned',
      message: 'Too many password changes detected. Blocked for 24 hours.',
      retryAfterSeconds: Math.ceil(DAY_MS / 1000),
    });
  }

  const newPasswordHash = hashSecret(newPassword);
  // First password ever set on a passkey-only identity also needs a
  // recovery code, same as registration — there's otherwise no backup
  // door for a password this account never had one for.
  let newRecoveryCode = null;
  if (!user.recovery_code_hash) {
    newRecoveryCode = randomRecoveryCode();
    db.prepare(`UPDATE users SET password_hash = ?, recovery_code_hash = ? WHERE id = ?`)
      .run(newPasswordHash, sha256Hex(newRecoveryCode), user.id);
  } else {
    db.prepare(`UPDATE users SET password_hash = ? WHERE id = ?`).run(newPasswordHash, user.id);
  }
  logEvent(user.id, 'password_changed', null);
  res.json({ ok: true, recoveryCode: newRecoveryCode });
});

router.patch('/profile', requireAuth, (req, res) => {
  const { name } = req.body || {};
  if (!name || typeof name !== 'string' || name.trim().length < 2) {
    return res.status(400).json({ error: 'invalid_name' });
  }
  db.prepare(`UPDATE users SET name = ? WHERE id = ?`).run(name.trim(), req.session.userId);
  const user = db.prepare(`SELECT * FROM users WHERE id = ?`).get(req.session.userId);
  res.json({ user: publicUser(user) });
});

// ---- Account Linking Center: list / rename / remove passkeys ----

router.get('/credentials', requireAuth, (req, res) => {
  const rows = db.prepare(`SELECT * FROM credentials WHERE user_id = ? ORDER BY created_at ASC`).all(req.session.userId);
  res.json({ credentials: rows.map(publicCredential) });
});

router.patch('/credentials/:id', requireAuth, (req, res) => {
  const { nickname } = req.body || {};
  if (!nickname || typeof nickname !== 'string' || nickname.length > 60) {
    return res.status(400).json({ error: 'invalid_nickname' });
  }
  const row = db.prepare(`SELECT * FROM credentials WHERE credential_id = ? AND user_id = ?`)
    .get(req.params.id, req.session.userId);
  if (!row) return res.status(404).json({ error: 'not_found' });

  db.prepare(`UPDATE credentials SET nickname = ? WHERE credential_id = ?`).run(nickname, req.params.id);
  res.json({ ok: true });
});

router.delete('/credentials/:id', requireAuth, (req, res) => {
  const all = db.prepare(`SELECT * FROM credentials WHERE user_id = ?`).all(req.session.userId);
  const target = all.find((c) => c.credential_id === req.params.id);
  if (!target) return res.status(404).json({ error: 'not_found' });

  // Spec section 3: never let this be the user's last authentication
  // method. A password now counts as "another method" too — only block
  // the removal if this passkey is both the last one AND there's no
  // password set on the account. Once OAuth providers exist, they should
  // widen this same check further.
  const user = db.prepare(`SELECT password_hash FROM users WHERE id = ?`).get(req.session.userId);
  if (all.length <= 1 && !user.password_hash) {
    return res.status(409).json({
      error: 'last_method',
      message: 'This is your only sign-in method. Add another before removing it.',
    });
  }

  db.prepare(`DELETE FROM credentials WHERE credential_id = ? AND user_id = ?`).run(req.params.id, req.session.userId);
  logEvent(req.session.userId, 'passkey_removed', target.nickname);
  res.json({ ok: true });
});

// ---- Authentication Activity (spec section 24) ----

router.get('/activity', requireAuth, (req, res) => {
  const rows = db.prepare(
    `SELECT kind, detail, created_at FROM auth_events WHERE user_id = ? ORDER BY created_at DESC LIMIT 50`
  ).all(req.session.userId);
  res.json({ events: rows });
});

// ---- Account Deletion Flow (Data Privacy & Right to Erasure) ----

function resolveAuth(req) {
  if (req.session && req.session.userId) {
    return req.session.userId;
  }
  const authHeader = req.get('authorization') || '';
  const match = /^Bearer\s+(fct_[A-Za-z0-9_-]+)$/.exec(authHeader.trim());
  if (match) {
    const tokenHash = sha256Hex(match[1]);
    const row = db
      .prepare(`SELECT user_id, expires_at FROM connections WHERE connector_token_hash = ? AND status = 'connected'`)
      .get(tokenHash);
    if (row) {
      if (row.expires_at && new Date(row.expires_at).getTime() < Date.now()) {
        return null;
      }
      return row.user_id;
    }
  }
  return null;
}

function handleAccountDeletion(req, res) {
  const userId = resolveAuth(req);
  if (!userId) return res.status(401).json({ error: 'not_authenticated' });

  const user = db.prepare(`SELECT * FROM users WHERE id = ?`).get(userId);
  if (!user) return res.status(404).json({ error: 'user_not_found' });

  // Delete all user personal data atomically across all tables
  const tx = db.transaction(() => {
    db.prepare(`DELETE FROM credentials WHERE user_id = ?`).run(userId);
    db.prepare(`DELETE FROM challenges WHERE user_id = ?`).run(userId);
    db.prepare(`DELETE FROM auth_events WHERE user_id = ?`).run(userId);
    db.prepare(`DELETE FROM oauth_accounts WHERE user_id = ?`).run(userId);
    db.prepare(`DELETE FROM auth_cards WHERE user_id = ?`).run(userId);
    db.prepare(`DELETE FROM connections WHERE user_id = ?`).run(userId);
    db.prepare(`DELETE FROM device_codes WHERE user_id = ?`).run(userId);
    db.prepare(`DELETE FROM group_members WHERE member_id = ? OR group_id = ?`).run(userId, userId);
    db.prepare(`DELETE FROM oauth_states WHERE user_id = ?`).run(userId);
    db.prepare(`DELETE FROM users WHERE id = ?`).run(userId);
  });
  tx();

  // If local CAT connector file belongs to this user, unlink it
  try {
    const os = require('os');
    const path = require('path');
    const fs = require('fs');
    const connectorDir = process.env.FOMOJI_CONNECTOR_DIR || path.join(os.homedir(), '.fomoji', 'connectors');
    const catPath = path.join(connectorDir, 'cat.json');
    if (fs.existsSync(catPath)) {
      const data = JSON.parse(fs.readFileSync(catPath, 'utf8'));
      if (data && data.identity && data.identity.fomojiId === user.fomoji_id) {
        fs.unlinkSync(catPath);
      }
    }
  } catch (_) {}

  // Destroy session and clear session cookie
  if (req.session) {
    req.session.destroy(() => {
      res.clearCookie('fomoji.sid');
      res.json({ ok: true, message: 'Account and personal data permanently deleted.' });
    });
  } else {
    res.json({ ok: true, message: 'Account and personal data permanently deleted.' });
  }
}

router.delete('/account', handleAccountDeletion);
router.post('/account/delete', handleAccountDeletion);

module.exports = { router, requireAuth, purgeExpiredGuests, deleteGuestById };
