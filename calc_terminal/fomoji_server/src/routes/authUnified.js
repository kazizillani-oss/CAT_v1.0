'use strict';

const crypto = require('crypto');
const express = require('express');

const db = require('../db');
const { randomFomojiId, randomInternalId } = require('../id');
const { APP_BASE_URL, IS_PRODUCTION } = require('../config');
const {
  PROVIDERS,
  CANONICAL_PROVIDER_KEYS,
  normalizeProviderKey,
  isConfigured,
  credentials,
} = require('../oauthProviders');
const {
  b64url,
  verifyOidcIdToken,
  metaAppSecretProof,
} = require('../oidcVerify');
const {
  getClientIp,
  isIpBanned,
  banIp,
  recordIpEvent,
  countDistinctUsersForIp,
  login24hRateLimiter,
  DAY_MS,
} = require('../security');

const STATE_TTL_MS = 10 * 60 * 1000;

function defaultRedirectUri(providerKey, baseUrl = APP_BASE_URL) {
  return `${String(baseUrl || APP_BASE_URL).replace(/\/+$/, '')}/api/auth/${providerKey}/callback`;
}

function purgeExpiredStates() {
  try {
    db.prepare(`DELETE FROM oauth_states WHERE expires_at < datetime('now')`).run();
  } catch (_) {}
}

function logEvent(userId, kind, detail) {
  if (!userId) return;
  try {
    db.prepare(`INSERT INTO auth_events (user_id, kind, detail) VALUES (?, ?, ?)`).run(userId, kind, detail || null);
  } catch (_) {}
}

function parseAppleUserField(rawUser) {
  if (!rawUser) return null;
  try {
    const obj = typeof rawUser === 'string' ? JSON.parse(rawUser) : rawUser;
    if (!obj || typeof obj !== 'object') return null;
    const first = obj.name && typeof obj.name.firstName === 'string' ? obj.name.firstName.trim() : '';
    const last = obj.name && typeof obj.name.lastName === 'string' ? obj.name.lastName.trim() : '';
    const full = `${first} ${last}`.trim();
    return {
      name: full || null,
      email: typeof obj.email === 'string' && obj.email.includes('@') ? obj.email.trim().toLowerCase() : null,
    };
  } catch (_) {
    return null;
  }
}

function _isSecureCookie(baseUrl) {
  return Boolean(IS_PRODUCTION || String(baseUrl || '').startsWith('https://'));
}

function _clearAuthCookies(res, baseUrl) {
  const secure = _isSecureCookie(baseUrl);
  res.clearCookie('fomoji.sid', { httpOnly: true, sameSite: 'lax', secure, path: '/' });
  res.cookie('fomoji_logged_out', '1', { httpOnly: true, sameSite: 'lax', secure, path: '/' });
}

function _sanitizeDisplayHandle(user) {
  if (!user) return null;
  if (user.username) return `@${user.username}`;
  if (user.name) return String(user.name);
  return String(user.fomoji_id || 'User');
}

/**
 * Factory allowing deterministic unit tests with mocked fetch/JWKS while
 * running real crypto verification, DB state checks, and cookie logic.
 */
function createAuthUnifiedRouter({
  fetchImpl = (...args) => global.fetch(...args),
  jwksOverrideByProvider = {},
  baseUrl = APP_BASE_URL,
  credentialsFn = credentials,
  isConfiguredFn = isConfigured,
} = {}) {
  const router = express.Router();

  // GET /api/auth/providers
  router.get('/providers', (req, res) => {
    const providers = {};
    for (const key of CANONICAL_PROVIDER_KEYS) {
      providers[key] = {
        label: PROVIDERS[key].label,
        configured: isConfiguredFn(key),
        oidc: Boolean(PROVIDERS[key].oidc),
      };
    }
    res.json({ providers });
  });

  // GET /api/auth/me — returns ONLY opaque session status & non-sensitive display handle
  router.get('/me', (req, res) => {
    if (!req.session || !req.session.userId) {
      return res.json({ authenticated: false, user: null });
    }
    const user = db.prepare(`SELECT id, fomoji_id, name, username, identity_type, expires_at FROM users WHERE id = ?`).get(req.session.userId);
    if (!user) {
      return res.json({ authenticated: false, user: null });
    }
    if (user.identity_type === 'TEMPORARY' && user.expires_at && new Date(user.expires_at).getTime() < Date.now()) {
      return res.json({ authenticated: false, user: null });
    }
    const linked = db.prepare(`SELECT provider, email_verified FROM auth_identities WHERE user_id = ?`).all(user.id);
    const activeProvider = req.session.authProvider || (linked[0] && linked[0].provider) || null;
    res.json({
      authenticated: true,
      user: {
        id: user.fomoji_id,
        displayHandle: _sanitizeDisplayHandle(user),
        identityType: user.identity_type,
        provider: activeProvider,
        providersLinked: linked.map((r) => r.provider),
      },
    });
  });

  // POST /api/auth/logout
  router.post('/logout', (req, res) => {
    if (req.session) {
      req.session.loggedOut = true;
      req.session.userId = null;
      req.session.authProvider = null;
      req.session.destroy(() => {
        _clearAuthCookies(res, baseUrl);
        res.json({ ok: true });
      });
      return;
    }
    _clearAuthCookies(res, baseUrl);
    res.json({ ok: true });
  });

  // GET /api/auth/:provider/start
  router.get('/:provider/start', login24hRateLimiter, (req, res) => {
    purgeExpiredStates();
    const providerKey = normalizeProviderKey(req.params.provider);
    if (!providerKey) return res.status(404).json({ error: 'unknown_provider' });
    if (!isConfiguredFn(providerKey)) return res.status(503).json({ error: 'provider_not_configured' });

    const provider = PROVIDERS[providerKey];
    const { clientId } = credentialsFn(providerKey);
    const state = b64url(crypto.randomBytes(24));
    const codeVerifier = b64url(crypto.randomBytes(32));
    const codeChallenge = b64url(crypto.createHash('sha256').update(codeVerifier).digest());
    const nonce = provider.oidc ? b64url(crypto.randomBytes(24)) : null;

    const mode = req.session && req.session.userId ? 'link' : 'login';
    const expiresAt = new Date(Date.now() + STATE_TTL_MS).toISOString();
    db.prepare(
      `INSERT INTO oauth_states (state, provider, code_verifier, nonce, mode, user_id, expires_at)
       VALUES (?, ?, ?, ?, ?, ?, ?)`
    ).run(state, providerKey, codeVerifier, nonce, mode, mode === 'link' ? req.session.userId : null, expiresAt);

    const params = new URLSearchParams({
      client_id: clientId,
      redirect_uri: defaultRedirectUri(providerKey, baseUrl),
      response_type: 'code',
      scope: provider.scope,
      state,
      code_challenge: codeChallenge,
      code_challenge_method: 'S256',
    });
    if (nonce) params.set('nonce', nonce);
    if (provider.responseMode) params.set('response_mode', provider.responseMode);

    const authorizeUrl = `${provider.authorizeUrl}?${params.toString()}`;
    if (req.query.format === 'json') {
      return res.json({ authorizeUrl, state, provider: providerKey });
    }
    res.redirect(302, authorizeUrl);
  });

  // GET | POST /api/auth/:provider/callback (Apple uses POST response_mode=form_post; always redirects 303)
  router.all('/:provider/callback', async (req, res) => {
    purgeExpiredStates();
    const providerKey = normalizeProviderKey(req.params.provider);
    if (!providerKey) return res.status(404).json({ error: 'unknown_provider' });
    const provider = PROVIDERS[providerKey];

    const params = req.method === 'POST' ? (req.body || {}) : (req.query || {});
    const { code, state, error: providerError } = params;

    if (providerError) {
      return res.redirect(303, `/index.html?oauthError=${encodeURIComponent(providerKey)}`);
    }
    if (!code || !state || typeof state !== 'string') {
      return res.status(400).json({ error: 'missing_code_or_state' });
    }

    // One-time atomic state lookup & consume (prevents CSRF & replay attacks)
    const stateRow = db
      .prepare(`SELECT * FROM oauth_states WHERE state = ? AND provider = ?`)
      .get(state, providerKey);
    if (stateRow) {
      db.prepare(`DELETE FROM oauth_states WHERE state = ?`).run(state);
    }
    if (!stateRow || (stateRow.expires_at && new Date(stateRow.expires_at).getTime() < Date.now())) {
      return res.status(400).json({ error: 'invalid_or_expired_state' });
    }

    let creds;
    try {
      creds = credentialsFn(providerKey);
    } catch (err) {
      return res.status(503).json({ error: 'provider_credentials_error' });
    }
    const { clientId, clientSecret } = creds;
    if (!clientId || !clientSecret) {
      return res.status(503).json({ error: 'provider_not_configured' });
    }

    // Exchange authorization code with PKCE code_verifier
    let tokenRes, tokenBody;
    try {
      tokenRes = await fetchImpl(provider.tokenUrl, {
        method: 'POST',
        headers: { 'Content-Type': 'application/x-www-form-urlencoded', Accept: 'application/json' },
        body: new URLSearchParams({
          client_id: clientId,
          client_secret: clientSecret,
          grant_type: 'authorization_code',
          code: String(code),
          redirect_uri: defaultRedirectUri(providerKey, baseUrl),
          code_verifier: stateRow.code_verifier,
        }),
      });
      tokenBody = await tokenRes.json();
    } catch (err) {
      return res.status(502).json({ error: 'token_exchange_failed' });
    }

    if (!tokenRes.ok || (!tokenBody.access_token && !tokenBody.id_token)) {
      return res.status(400).json({ error: 'token_exchange_rejected' });
    }

    // Provider-specific verification & profile extraction
    let profile;
    try {
      if (provider.oidc) {
        if (!tokenBody.id_token) throw new Error('missing_id_token');
        const claims = await verifyOidcIdToken(tokenBody.id_token, {
          jwksUrl: provider.jwksUrl,
          issuer: provider.issuer,
          audience: clientId,
          nonce: stateRow.nonce || null,
          fetchImpl,
          jwksOverride: jwksOverrideByProvider[providerKey] || null,
        });
        profile = provider.map(claims);

        // Google strictly requires email_verified === true
        if (providerKey === 'google' && !profile.emailVerified) {
          return res.status(403).json({ error: 'email_not_verified' });
        }
        // Apple sends name JSON ONLY on first login inside POST body `user`
        if (providerKey === 'apple' && params.user) {
          const appleUser = parseAppleUserField(params.user);
          if (appleUser && appleUser.name) profile.name = appleUser.name;
          if (appleUser && !profile.email && appleUser.email && profile.emailVerified) {
            profile.email = appleUser.email;
          }
        }
      } else if (providerKey === 'github') {
        const userRes = await fetchImpl(provider.userinfoUrl, {
          headers: {
            Authorization: `Bearer ${tokenBody.access_token}`,
            Accept: 'application/json',
            'User-Agent': 'fomoji-server',
          },
        });
        const userBody = await userRes.json();
        if (!userRes.ok) throw new Error(`github_user_failed:${userRes.status}`);
        profile = provider.map(userBody);

        const emailsRes = await fetchImpl('https://api.github.com/user/emails', {
          headers: {
            Authorization: `Bearer ${tokenBody.access_token}`,
            Accept: 'application/json',
            'User-Agent': 'fomoji-server',
          },
        });
        const emails = await emailsRes.json().catch(() => []);
        const verifiedPrimary = Array.isArray(emails)
          ? emails.find((e) => e && e.verified === true && e.primary === true && e.email)
          : null;
        const verifiedAny = Array.isArray(emails)
          ? emails.find((e) => e && e.verified === true && e.email)
          : null;
        const chosen = verifiedPrimary || verifiedAny;
        if (!chosen) {
          return res.status(403).json({ error: 'email_not_verified' });
        }
        profile.email = String(chosen.email).trim().toLowerCase();
        profile.emailVerified = true;
      } else if (providerKey === 'meta') {
        const url = new URL(provider.userinfoUrl);
        url.searchParams.set('fields', 'id,name,email');
        url.searchParams.set('access_token', String(tokenBody.access_token));
        url.searchParams.set('appsecret_proof', metaAppSecretProof(tokenBody.access_token, clientSecret));
        const infoRes = await fetchImpl(url.toString(), { headers: { Accept: 'application/json' } });
        const infoBody = await infoRes.json();
        if (!infoRes.ok) throw new Error(`meta_graph_failed:${infoRes.status}`);
        profile = provider.map(infoBody);
      } else {
        throw new Error('unsupported_provider');
      }
    } catch (err) {
      return res.status(401).json({ error: 'identity_verification_failed', detail: err && err.message ? err.message : 'invalid' });
    }

    if (!profile || !profile.providerUserId) {
      return res.status(502).json({ error: 'missing_provider_subject' });
    }

    const existing = db
      .prepare(`SELECT * FROM auth_identities WHERE provider = ? AND provider_user_id = ?`)
      .get(providerKey, profile.providerUserId);

    // ---- Explicit account linking (requires active authenticated session) ----
    if (stateRow.mode === 'link') {
      if (!stateRow.user_id || !req.session || req.session.userId !== stateRow.user_id) {
        return res.status(401).json({ error: 'session_required_to_link' });
      }
      if (existing && existing.user_id !== stateRow.user_id) {
        return res.redirect(303, `/security.html?linkError=${encodeURIComponent(providerKey)}_in_use`);
      }
      if (!existing) {
        db.transaction(() => {
          db.prepare(
            `INSERT INTO auth_identities (provider, provider_user_id, user_id, email, email_verified, display_name, last_login_at)
             VALUES (?, ?, ?, ?, ?, ?, datetime('now'))`
          ).run(
            providerKey,
            profile.providerUserId,
            stateRow.user_id,
            profile.email || null,
            profile.emailVerified ? 1 : 0,
            profile.name || null
          );
          db.prepare(
            `INSERT OR IGNORE INTO oauth_accounts (provider, provider_user_id, user_id, email)
             VALUES (?, ?, ?, ?)`
          ).run(providerKey === 'meta' ? 'facebook' : providerKey, profile.providerUserId, stateRow.user_id, profile.email || null);
          logEvent(stateRow.user_id, 'provider_linked', providerKey);
        })();
      }
      return res.redirect(303, `/security.html?linked=${encodeURIComponent(providerKey)}`);
    }

    // ---- Sign in with existing linked identity ----
    if (existing) {
      const ip = getClientIp(req);
      if (isIpBanned(ip).banned) {
        return res.redirect(303, '/index.html?error=ip_banned');
      }
      recordIpEvent(ip, 'login_user', existing.user_id);
      if (countDistinctUsersForIp(ip, DAY_MS) >= 3) {
        banIp(ip, 'excessive_account_switching', DAY_MS);
        return res.redirect(303, '/index.html?error=ip_banned');
      }
      db.prepare(`UPDATE auth_identities SET last_login_at = datetime('now'), display_name = COALESCE(?, display_name) WHERE provider = ? AND provider_user_id = ?`)
        .run(profile.name || null, providerKey, profile.providerUserId);
      req.session.userId = existing.user_id;
      req.session.authProvider = providerKey;
      req.session.loggedOut = false;
      res.clearCookie('fomoji_logged_out', { path: '/' });
      logEvent(existing.user_id, 'login', providerKey);
      return res.redirect(303, '/home.html');
    }

    // ---- Cross-provider account takeover prevention ----
    // Never silently merge onto an existing account based on email alone.
    // Require the user to sign in with their existing method first, then explicitly link.
    if (profile.email) {
      const owner = db.prepare(`SELECT id FROM users WHERE lower(email) = ?`).get(profile.email.toLowerCase());
      if (owner) {
        return res.redirect(303, `/index.html?linkNeeded=${encodeURIComponent(providerKey)}`);
      }
    }

    // Create brand-new user + auth_identities link atomically
    let fomojiId;
    do {
      fomojiId = randomFomojiId();
    } while (db.prepare(`SELECT 1 FROM users WHERE fomoji_id = ?`).get(fomojiId));
    const internalId = randomInternalId();
    const displayName = profile.name || `${provider.label} user`;

    db.transaction(() => {
      db.prepare(
        `INSERT INTO users (id, fomoji_id, name, username, email) VALUES (?, ?, ?, NULL, ?)`
      ).run(internalId, fomojiId, displayName, profile.emailVerified ? profile.email : null);
      db.prepare(
        `INSERT INTO auth_identities (provider, provider_user_id, user_id, email, email_verified, display_name, last_login_at)
         VALUES (?, ?, ?, ?, ?, ?, datetime('now'))`
      ).run(
        providerKey,
        profile.providerUserId,
        internalId,
        profile.email || null,
        profile.emailVerified ? 1 : 0,
        displayName
      );
      db.prepare(
        `INSERT OR IGNORE INTO oauth_accounts (provider, provider_user_id, user_id, email)
         VALUES (?, ?, ?, ?)`
      ).run(providerKey === 'meta' ? 'facebook' : providerKey, profile.providerUserId, internalId, profile.email || null);
      logEvent(internalId, 'account_created', providerKey);
    })();

    req.session.userId = internalId;
    req.session.authProvider = providerKey;
    req.session.loggedOut = false;
    res.clearCookie('fomoji_logged_out', { path: '/' });
    return res.redirect(303, '/home.html');
  });

  return router;
}

module.exports = createAuthUnifiedRouter();
module.exports.createAuthUnifiedRouter = createAuthUnifiedRouter;
module.exports.defaultRedirectUri = defaultRedirectUri;
module.exports.parseAppleUserField = parseAppleUserField;
