'use strict';

const crypto = require('crypto');
const { ORIGIN, IS_PRODUCTION, ENCLAVE_SECRET } = require('./config');

/**
 * 1. Correlation ID Middleware
 * Assigns a unique trace ID to every request for audit and error tracking.
 */
function correlationIdMiddleware(req, res, next) {
  req.correlationId = req.headers['x-correlation-id'] || crypto.randomUUID();
  res.setHeader('X-Correlation-ID', req.correlationId);
  next();
}

/**
 * 2. Security Headers Middleware
 * Enforces strict browser-level protections across all HTTP responses.
 */
function securityHeadersMiddleware(req, res, next) {
  // Prevent MIME-sniffing
  res.setHeader('X-Content-Type-Options', 'nosniff');

  // Prevent clickjacking via iframes
  res.setHeader('X-Frame-Options', 'DENY');

  // Legacy XSS filter protection
  res.setHeader('X-XSS-Protection', '1; mode=block');

  // Privacy: zero referrer leakage & block indexing/caching of auth pages
  res.setHeader('Referrer-Policy', 'no-referrer');
  res.setHeader('Cache-Control', 'no-store, no-cache, must-revalidate, private');
  res.setHeader('Pragma', 'no-cache');
  res.setHeader('Expires', '0');
  res.setHeader('X-Robots-Tag', 'noindex, nofollow, noarchive, nosnippet');
  res.setHeader('Cross-Origin-Resource-Policy', 'same-origin');
  res.setHeader('Cross-Origin-Opener-Policy', 'same-origin');

  // Restrict sensitive hardware features
  res.setHeader('Permissions-Policy', 'camera=(), microphone=(), geolocation=()');

  // Strict-Transport-Security (1 year) when deployed over HTTPS or in production
  if (IS_PRODUCTION || (ORIGIN && ORIGIN.startsWith('https://'))) {
    res.setHeader('Strict-Transport-Security', 'max-age=31536000; includeSubDomains; preload');
  }

  // Content-Security-Policy: restrict script execution to self and authorized CDN for 3D card
  res.setHeader(
    'Content-Security-Policy',
    [
      "default-src 'self'",
      "script-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net",
      "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com",
      "style-src-elem 'self' 'unsafe-inline' https://fonts.googleapis.com",
      "img-src 'self' data: https:",
      "connect-src 'self' https:",
      "font-src 'self' data: https://fonts.gstatic.com",
      "object-src 'none'",
      "frame-ancestors 'none'",
      "base-uri 'self'",
      "form-action 'self'",
    ].join('; ')
  );

  next();
}

/**
 * 3. Strict CORS Middleware
 * Restricts cross-origin resource sharing to the trusted application domain.
 */
function corsMiddleware(req, res, next) {
  const reqOrigin = req.headers.origin;

  if (reqOrigin) {
    let allowed = false;

    if (reqOrigin === ORIGIN) {
      allowed = true;
    } else if (!IS_PRODUCTION) {
      // In local dev, allow localhost variants
      const isLocal = /^http:\/\/(localhost|127\.0\.0\.1)(:\d+)?$/.test(reqOrigin);
      if (isLocal) allowed = true;
    }

    if (allowed) {
      res.setHeader('Access-Control-Allow-Origin', reqOrigin);
      res.setHeader('Access-Control-Allow-Credentials', 'true');
      res.setHeader('Access-Control-Allow-Methods', 'GET, POST, PATCH, PUT, DELETE, OPTIONS');
      res.setHeader(
        'Access-Control-Allow-Headers',
        'Content-Type, Authorization, X-Correlation-ID, X-Connector-Registration-Secret'
      );
    } else {
      // Untrusted external origin attempting access
      if (req.method === 'OPTIONS') {
        return res.status(403).json({ error: 'cors_forbidden', correlationId: req.correlationId });
      }
    }
  }

  if (req.method === 'OPTIONS') {
    return res.status(204).end();
  }

  next();
}

/**
 * 4. In-Memory Sliding Window Rate Limiter
 */
function getClientIp(req) {
  if (process.env.FOMOJI_TRUST_PROXY === '1') {
    const forwarded = req.headers['x-forwarded-for'];
    if (forwarded && typeof forwarded === 'string') {
      return forwarded.split(',')[0].trim();
    }
  }
  return req.socket?.remoteAddress || req.ip || 'unknown';
}

const DAY_MS = 24 * 60 * 60 * 1000;

const { hashIpForLookup, encryptIp, decryptIp } = require('./ipCrypto');

function isIpBanned(ip) {
  if (!ip) return { banned: false };
  try {
    const db = require('./db');
    const ipHash = hashIpForLookup(ip);
    const row = db.prepare(`SELECT reason, banned_until FROM ip_bans WHERE ip = ?`).get(ipHash);
    if (!row) return { banned: false };
    const now = Date.now();
    if (Number(row.banned_until) <= now) {
      db.prepare(`DELETE FROM ip_bans WHERE ip = ?`).run(ipHash);
      return { banned: false };
    }
    return {
      banned: true,
      reason: row.reason || 'policy_violation',
      bannedUntil: Number(row.banned_until),
      retryAfterSeconds: Math.max(1, Math.ceil((Number(row.banned_until) - now) / 1000)),
    };
  } catch (_) {
    return { banned: false };
  }
}

function banIp(ip, reason, durationMs = DAY_MS) {
  if (!ip) return;
  try {
    const db = require('./db');
    const ipHash = hashIpForLookup(ip);
    const ipEnc = encryptIp(ip);
    const until = Date.now() + Number(durationMs || DAY_MS);
    db.prepare(`
      INSERT INTO ip_bans (ip, ip_enc, reason, banned_until, updated_at)
      VALUES (?, ?, ?, ?, datetime('now'))
      ON CONFLICT(ip) DO UPDATE SET
        ip_enc = excluded.ip_enc,
        reason = excluded.reason,
        banned_until = MAX(ip_bans.banned_until, excluded.banned_until),
        updated_at = datetime('now')
    `).run(ipHash, ipEnc, String(reason || 'abuse'), until);
  } catch (_) {}
}

function recordIpEvent(ip, eventType, userId = null) {
  if (!ip || !eventType) return;
  try {
    const db = require('./db');
    const ipHash = hashIpForLookup(ip);
    const ipEnc = encryptIp(ip);
    db.prepare(`
      INSERT INTO ip_events (ip, ip_enc, event_type, user_id, created_at)
      VALUES (?, ?, ?, ?, ?)
    `).run(ipHash, ipEnc, String(eventType), userId ? String(userId) : null, Date.now());
  } catch (_) {}
}

function countDistinctUsersForIp(ip, windowMs = DAY_MS) {
  if (!ip) return 0;
  try {
    const db = require('./db');
    const ipHash = hashIpForLookup(ip);
    const since = Date.now() - Number(windowMs || DAY_MS);
    const row = db.prepare(`
      SELECT COUNT(DISTINCT user_id) AS c FROM ip_events
      WHERE ip = ? AND event_type = 'login_user' AND user_id IS NOT NULL AND created_at >= ?
    `).get(ipHash, since);
    return Number(row && row.c) || 0;
  } catch (_) {
    return 0;
  }
}

function countEventsForIp(ip, eventType, windowMs = DAY_MS) {
  if (!ip || !eventType) return 0;
  try {
    const db = require('./db');
    const ipHash = hashIpForLookup(ip);
    const since = Date.now() - Number(windowMs || DAY_MS);
    const row = db.prepare(`
      SELECT COUNT(*) AS c FROM ip_events
      WHERE ip = ? AND event_type = ? AND created_at >= ?
    `).get(ipHash, String(eventType), since);
    return Number(row && row.c) || 0;
  } catch (_) {
    return 0;
  }
}

function createRateLimiter({ windowMs, max, message, keyGenerator }) {
  const hits = new Map(); // key -> [timestamps]

  // Periodic cleanup every 2 minutes
  const cleanupTimer = setInterval(() => {
    const now = Date.now();
    for (const [key, timestamps] of hits.entries()) {
      const active = timestamps.filter((t) => now - t < windowMs);
      if (active.length === 0) {
        hits.delete(key);
      } else {
        hits.set(key, active);
      }
    }
  }, 120 * 1000);
  if (cleanupTimer.unref) cleanupTimer.unref();

  return function rateLimiter(req, res, next) {
    const key = keyGenerator ? keyGenerator(req) : hashIpForLookup(getClientIp(req));
    const now = Date.now();
    const timestamps = (hits.get(key) || []).filter((t) => now - t < windowMs);

    if (timestamps.length >= max) {
      const oldest = timestamps[0];
      const retryAfter = Math.ceil((oldest + windowMs - now) / 1000);
      res.setHeader('Retry-After', Math.max(1, retryAfter));
      return res.status(429).json({
        error: 'too_many_requests',
        message: message || 'Too many requests. Please try again later.',
        retryAfterSeconds: Math.max(1, retryAfter),
        correlationId: req.correlationId,
      });
    }

    timestamps.push(now);
    hits.set(key, timestamps);
    next();
  };
}

function getOldestEventTimeForIp(ip, eventType, windowMs = DAY_MS) {
  if (!ip || !eventType) return null;
  try {
    const db = require('./db');
    const ipHash = hashIpForLookup(ip);
    const since = Date.now() - Number(windowMs || DAY_MS);
    const row = db.prepare(`
      SELECT MIN(created_at) AS t FROM ip_events
      WHERE ip = ? AND event_type = ? AND created_at >= ?
    `).get(ipHash, String(eventType), since);
    return row && row.t ? Number(row.t) : null;
  } catch (_) {
    return null;
  }
}

/**
 * Persistent SQLite-backed sliding-window rate limiter keyed by HMAC blind-indexed IP.
 * Survives server restarts and stores ZERO plaintext IPs.
 */
function createPersistentRateLimiter({ eventType, windowMs = DAY_MS, max = 20, message }) {
  return function persistentRateLimiter(req, res, next) {
    const ip = getClientIp(req);
    const limit = Math.max(1, Number(max) || 1);
    const count = countEventsForIp(ip, eventType, windowMs);
    if (count >= limit) {
      const oldest = getOldestEventTimeForIp(ip, eventType, windowMs) || Date.now();
      const retryAfter = Math.max(1, Math.ceil((oldest + windowMs - Date.now()) / 1000));
      res.setHeader('Retry-After', String(retryAfter));
      res.setHeader('X-RateLimit-Limit', String(limit));
      res.setHeader('X-RateLimit-Remaining', '0');
      res.setHeader('X-RateLimit-Window', '86400');
      return res.status(429).json({
        error: 'rate_limit_exceeded',
        window: '24h',
        limit,
        retryAfterSeconds: retryAfter,
        message: message || `24-hour limit (${limit}) reached. Please try again in ${Math.ceil(retryAfter / 60)} min.`,
        correlationId: req.correlationId,
      });
    }
    recordIpEvent(ip, eventType);
    res.setHeader('X-RateLimit-Limit', String(limit));
    res.setHeader('X-RateLimit-Remaining', String(Math.max(0, limit - count - 1)));
    res.setHeader('X-RateLimit-Window', '86400');
    next();
  };
}

function chainLimiters(...limiters) {
  return function chainedLimiter(req, res, next) {
    let idx = 0;
    const step = (err) => {
      if (err) return next(err);
      if (idx >= limiters.length) return next();
      const fn = limiters[idx++];
      fn(req, res, step);
    };
    step();
  };
}

const LOGIN_24H_MAX = Math.max(1, parseInt(process.env.FOMOJI_LOGIN_24H_MAX || '20', 10) || 20);
const SIGNUP_24H_MAX = Math.max(1, parseInt(process.env.FOMOJI_SIGNUP_24H_MAX || '5', 10) || 5);

// Burst (5/min in-memory) + Persistent 24-hour cap (SQLite, encrypted/blind-indexed IP)
const _loginBurstLimiter = createRateLimiter({
  windowMs: 60 * 1000,
  max: 5,
  message: 'Too many sign-in attempts. Please wait 1 minute before trying again.',
});
const login24hRateLimiter = createPersistentRateLimiter({
  eventType: 'login_attempt_24h',
  windowMs: DAY_MS,
  max: LOGIN_24H_MAX,
  message: `Sign-in limit reached (max ${LOGIN_24H_MAX} attempts per 24 hours). Please try again later.`,
});
const loginRateLimiter = chainLimiters(_loginBurstLimiter, login24hRateLimiter);

const _signupBurstLimiter = createRateLimiter({
  windowMs: 60 * 1000,
  max: 5,
  message: 'Too many sign-up attempts. Please wait 1 minute before trying again.',
});
const signup24hRateLimiter = createPersistentRateLimiter({
  eventType: 'signup_attempt_24h',
  windowMs: DAY_MS,
  max: SIGNUP_24H_MAX,
  message: `Sign-up limit reached (max ${SIGNUP_24H_MAX} accounts/attempts per 24 hours). Please try again later.`,
});
const signupRateLimiter = chainLimiters(_signupBurstLimiter, signup24hRateLimiter);

// 3 attempts per hour (3600s) per IP for password reset
const passwordResetRateLimiter = createRateLimiter({
  windowMs: 60 * 60 * 1000,
  max: 3,
  message: 'Too many password reset attempts. Please wait 1 hour before trying again.',
});

/**
 * 5. Production-Grade Centralized Error Handler
 * Sanitizes errors: internal details, stack traces, and database schemas are logged
 * to server logs with correlation ID, and never leaked to the client.
 */
function errorHandler(err, req, res, next) {
  const correlationId = req.correlationId || crypto.randomUUID();
  console.error(`[ERROR correlationId=${correlationId}] unhandled exception on ${req.method} ${req.originalUrl}:`, err);

  if (res.headersSent) {
    return next(err);
  }

  res.status(500).json({
    error: 'server_error',
    message: 'An unexpected internal error occurred. Please contact support with the correlation ID.',
    correlationId,
  });
}

/**
 * 6. CAT Browser Exclusive Cryptographic Enclave Gate
 * Locks ALL Fomoji HTML, JS, CSS, assets, and APIs strictly to CAT Browser & CAT CLI.
 * Removes loopback, query-param (?cat=1), UA-sniffing, and static-token bypasses.
 * Uses constant-time verification against ~/.fomoji/data/enclave.secret and mints an
 * HttpOnly, SameSite=Strict HMAC cookie so subresources inside CAT Browser work without
 * exposing any secret to frontend JS or external browsers (Chrome, Edge, Firefox, Safari).
 */
const ENCLAVE_COOKIE_NAME = 'cat_enclave_sig';
const ENCLAVE_COOKIE_TTL_MS = 12 * 60 * 60 * 1000;
const BLOCKED_ASSET_EXT_RE = /\.(map|bak|env|sqlite|sqlite-wal|sqlite-shm|secret|log|ts|sh|ps1)$/i;

function _timingSafeEqualStr(a, b) {
  if (typeof a !== 'string' || typeof b !== 'string' || !a || !b) return false;
  const bufA = Buffer.from(a, 'utf8');
  const bufB = Buffer.from(b, 'utf8');
  if (bufA.length !== bufB.length) return false;
  return crypto.timingSafeEqual(bufA, bufB);
}

function _signEnclaveCookie(issuedMs) {
  const hmac = crypto
    .createHmac('sha256', ENCLAVE_SECRET)
    .update(`cat-browser-enclave-v2:${issuedMs}`)
    .digest('hex');
  return `${issuedMs}.${hmac}`;
}

function _parseCookieHeader(header) {
  const out = {};
  if (!header || typeof header !== 'string') return out;
  for (const part of header.split(';')) {
    const idx = part.indexOf('=');
    if (idx <= 0) continue;
    const k = part.slice(0, idx).trim();
    const v = part.slice(idx + 1).trim();
    out[k] = v;
  }
  return out;
}

function _hasValidEnclaveHeader(req) {
  const provided = req.headers['x-cat-enclave-secret'];
  return _timingSafeEqualStr(String(provided || ''), ENCLAVE_SECRET);
}

function _hasValidEnclaveCookie(req) {
  const cookies = _parseCookieHeader(req.headers.cookie);
  const raw = cookies[ENCLAVE_COOKIE_NAME];
  if (!raw || typeof raw !== 'string') return false;
  const dot = raw.indexOf('.');
  if (dot <= 0) return false;
  const tsStr = raw.slice(0, dot);
  const sig = raw.slice(dot + 1);
  if (!/^\d+$/.test(tsStr) || !/^[0-9a-f]{64}$/i.test(sig)) return false;
  const ts = Number(tsStr);
  const age = Date.now() - ts;
  if (!Number.isFinite(ts) || age > ENCLAVE_COOKIE_TTL_MS || age < -60000) return false;
  const expected = _signEnclaveCookie(tsStr).split('.')[1];
  return _timingSafeEqualStr(sig.toLowerCase(), expected.toLowerCase());
}

function _isBlockedPath(rawPath) {
  let p = String(rawPath || '/');
  try {
    p = decodeURIComponent(p);
  } catch (_) {
    return true;
  }
  if (p.includes('\0') || p.includes('\\') || p.includes('..')) return true;
  const low = p.toLowerCase();
  if (low.startsWith('/src') || low.startsWith('/data') || low.startsWith('/node_modules')) return true;
  if (low.includes('/.')) return true;
  if (BLOCKED_ASSET_EXT_RE.test(low)) return true;
  return false;
}

function catBrowserExclusivityMiddleware(req, res, next) {
  if (_isBlockedPath(req.path)) {
    return res.status(404).json({ error: 'not_found' });
  }

  const validHeader = _hasValidEnclaveHeader(req);
  const validCookie = _hasValidEnclaveCookie(req);

  if (validHeader || validCookie) {
    // Mint/refresh an HttpOnly, SameSite=Strict HMAC cookie when authenticated via header
    // so subsequent <script>, <link>, <img>, and fetch('/api/*') requests inside CAT Browser
    // remain locked to this verified WebView without exposing any secret to page JS.
    if (validHeader && !validCookie) {
      const issued = String(Date.now());
      const cookieVal = _signEnclaveCookie(issued);
      const secureFlag = IS_PRODUCTION || (ORIGIN && ORIGIN.startsWith('https://')) ? '; Secure' : '';
      res.append(
        'Set-Cookie',
        `${ENCLAVE_COOKIE_NAME}=${cookieVal}; Path=/; HttpOnly; SameSite=Strict; Max-Age=${Math.floor(ENCLAVE_COOKIE_TTL_MS / 1000)}${secureFlag}`
      );
    }
    return next();
  }

  // Allow OAuth provider callbacks ONLY when they carry a valid non-expired one-time DB state
  // (enables isolated system-browser loopback auth callbacks without opening the rest of Fomoji).
  const oauthCbMatch = /^\/api\/auth\/(google|github|microsoft|apple|meta|facebook)\/callback$/i.exec(req.path || '');
  if (oauthCbMatch) {
    const p = req.method === 'POST' ? (req.body || {}) : (req.query || {});
    const st = typeof p.state === 'string' ? p.state : '';
    const provKey = oauthCbMatch[1].toLowerCase() === 'facebook' ? 'meta' : oauthCbMatch[1].toLowerCase();
    if (st) {
      try {
        const db = require('./db');
        const row = db
          .prepare(`SELECT state FROM oauth_states WHERE state = ? AND provider = ? AND expires_at >= datetime('now')`)
          .get(st, provKey);
        if (row) return next();
      } catch (_) {}
    }
  }

  // Allow strictly bearer-token API status/session calls for already-paired CLI tokens.
  // Never serves HTML, JS, CSS, or static files.
  const isConnectorBearerApi =
    req.path === '/api/connector/status' || req.path === '/api/session';
  if (isConnectorBearerApi) {
    const authHeader = String(req.headers.authorization || '').trim();
    if (/^Bearer\s+fct_[A-Za-z0-9_-]{16,}$/.test(authHeader)) {
      return next();
    }
  }

  // Reject all external browsers (Chrome, Edge, Firefox, Safari, curl, etc.) and source requests.
  const wantsHtml =
    req.method === 'GET' &&
    !req.path.startsWith('/api/') &&
    (req.path === '/' ||
      req.path.endsWith('.html') ||
      String(req.headers.accept || '').includes('text/html'));

  res.status(403);
  if (!wantsHtml) {
    return res.json({ error: 'forbidden' });
  }

  res.setHeader('Content-Type', 'text/html; charset=utf-8');
  return res.send(`<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width,initial-scale=1">
  <meta name="robots" content="noindex,nofollow">
  <title>Access Denied</title>
  <style>
    *{box-sizing:border-box;margin:0;padding:0}
    body{min-height:100vh;display:flex;align-items:center;justify-content:center;padding:24px;
      background:#090b10;color:#eef1f6;font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif}
    .box{max-width:440px;width:100%;padding:34px 28px;text-align:center;border-radius:20px;
      background:rgba(20,24,34,.92);border:1px solid rgba(255,255,255,.14);
      box-shadow:0 24px 60px rgba(0,0,0,.65),inset 0 1px 0 rgba(255,255,255,.16)}
    h1{font-size:20px;font-weight:800;letter-spacing:.4px;margin-bottom:10px}
    p{font-size:13px;line-height:1.55;color:rgba(238,241,246,.68)}
    .tag{display:inline-block;margin-bottom:14px;padding:4px 12px;border-radius:999px;font-size:10px;
      font-weight:700;letter-spacing:1.1px;text-transform:uppercase;color:#93c5fd;
      background:rgba(59,130,246,.16);border:1px solid rgba(96,165,250,.38)}
  </style>
</head>
<body>
  <div class="box">
    <div class="tag">CAT Browser Enclave</div>
    <h1>Access Restricted</h1>
    <p>FOMOJI authentication is locked exclusively to CAT Browser. External browsers and direct requests are blocked.</p>
  </div>
</body>
</html>`);
}

module.exports = {
  correlationIdMiddleware,
  securityHeadersMiddleware,
  corsMiddleware,
  getClientIp,
  hashIpForLookup,
  encryptIp,
  decryptIp,
  isIpBanned,
  banIp,
  recordIpEvent,
  countDistinctUsersForIp,
  countEventsForIp,
  getOldestEventTimeForIp,
  DAY_MS,
  LOGIN_24H_MAX,
  SIGNUP_24H_MAX,
  createRateLimiter,
  createPersistentRateLimiter,
  login24hRateLimiter,
  signup24hRateLimiter,
  loginRateLimiter,
  signupRateLimiter,
  passwordResetRateLimiter,
  errorHandler,
  catBrowserExclusivityMiddleware,
};
