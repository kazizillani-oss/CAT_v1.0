'use strict';

const db = require('./db');
const { signAppleClientSecret } = require('./oidcVerify');

function _microsoftTenant() {
  const t = String(process.env.MICROSOFT_TENANT_ID || 'common').trim();
  return t || 'common';
}

// One entry per identity provider. Every endpoint is an official documented
// OAuth 2.0 / OIDC endpoint. `meta` is the canonical key for Meta (Facebook),
// with `facebook` retained as a legacy alias for existing routes.
const PROVIDERS = {
  google: {
    label: 'Google',
    oidc: true,
    authorizeUrl: 'https://accounts.google.com/o/oauth2/v2/auth',
    tokenUrl: 'https://oauth2.googleapis.com/token',
    jwksUrl: 'https://www.googleapis.com/oauth2/v3/certs',
    issuer: ['https://accounts.google.com', 'accounts.google.com'],
    userinfoUrl: 'https://openidconnect.googleapis.com/v1/userinfo',
    scope: 'openid email profile',
    clientIdEnv: 'GOOGLE_CLIENT_ID',
    clientSecretEnv: 'GOOGLE_CLIENT_SECRET',
    userinfoAuth: 'bearer',
    map: (u) => ({
      providerUserId: u.sub ? String(u.sub) : '',
      email: u.email ? String(u.email).toLowerCase() : null,
      emailVerified: u.email_verified === true,
      name: u.name || null,
    }),
  },
  github: {
    label: 'GitHub',
    oidc: false,
    authorizeUrl: 'https://github.com/login/oauth/authorize',
    tokenUrl: 'https://github.com/login/oauth/access_token',
    userinfoUrl: 'https://api.github.com/user',
    scope: 'read:user user:email',
    clientIdEnv: 'GITHUB_CLIENT_ID',
    clientSecretEnv: 'GITHUB_CLIENT_SECRET',
    userinfoAuth: 'bearer',
    extraHeaders: { 'User-Agent': 'fomoji-server' },
    map: (u) => ({
      providerUserId: u.id != null ? String(u.id) : '',
      email: null, // Strictly populated only from verified /user/emails
      emailVerified: false,
      name: u.name || u.login || null,
    }),
  },
  microsoft: {
    label: 'Microsoft',
    oidc: true,
    get authorizeUrl() {
      return `https://login.microsoftonline.com/${encodeURIComponent(_microsoftTenant())}/oauth2/v2.0/authorize`;
    },
    get tokenUrl() {
      return `https://login.microsoftonline.com/${encodeURIComponent(_microsoftTenant())}/oauth2/v2.0/token`;
    },
    get jwksUrl() {
      return `https://login.microsoftonline.com/${encodeURIComponent(_microsoftTenant())}/discovery/v2.0/keys`;
    },
    issuer: (iss) => /^https:\/\/login\.microsoftonline\.com\/[0-9a-f-]+\/v2\.0$/i.test(iss),
    userinfoUrl: 'https://graph.microsoft.com/oidc/userinfo',
    scope: 'openid email profile',
    clientIdEnv: 'MICROSOFT_CLIENT_ID',
    clientSecretEnv: 'MICROSOFT_CLIENT_SECRET',
    userinfoAuth: 'bearer',
    map: (u) => ({
      providerUserId: u.oid || u.sub ? String(u.oid || u.sub) : '',
      email: u.email || u.preferred_username ? String(u.email || u.preferred_username).toLowerCase() : null,
      emailVerified: Boolean(u.email_verified === true || (u.email && u.xms_edov !== false)),
      name: u.name || null,
    }),
  },
  apple: {
    label: 'Apple',
    oidc: true,
    authorizeUrl: 'https://appleid.apple.com/auth/authorize',
    tokenUrl: 'https://appleid.apple.com/auth/token',
    jwksUrl: 'https://appleid.apple.com/auth/keys',
    issuer: 'https://appleid.apple.com',
    scope: 'name email',
    clientIdEnv: 'APPLE_CLIENT_ID',
    clientSecretEnv: 'APPLE_CLIENT_SECRET',
    responseMode: 'form_post',
    idTokenOnly: true,
    map: (u) => ({
      providerUserId: u.sub ? String(u.sub) : '',
      email: u.email ? String(u.email).toLowerCase() : null,
      emailVerified: u.email_verified === true || u.email_verified === 'true',
      name: null, // First-login name arrives in POST body `user` JSON
    }),
  },
  meta: {
    label: 'Meta',
    oidc: false,
    authorizeUrl: 'https://www.facebook.com/v20.0/dialog/oauth',
    tokenUrl: 'https://graph.facebook.com/v20.0/oauth/access_token',
    userinfoUrl: 'https://graph.facebook.com/v20.0/me',
    userinfoQuery: { fields: 'id,name,email' },
    scope: 'email public_profile',
    clientIdEnv: 'META_APP_ID',
    clientSecretEnv: 'META_APP_SECRET',
    clientIdAltEnv: 'FACEBOOK_CLIENT_ID',
    clientSecretAltEnv: 'FACEBOOK_CLIENT_SECRET',
    userinfoAuth: 'query_with_proof',
    map: (u) => ({
      providerUserId: u.id != null ? String(u.id) : '',
      email: u.email ? String(u.email).toLowerCase() : null,
      emailVerified: Boolean(u.email), // Graph API only returns confirmed account email
      name: u.name || null,
    }),
  },
};

const CANONICAL_PROVIDER_KEYS = Object.freeze(['google', 'github', 'microsoft', 'apple', 'meta']);

function normalizeProviderKey(raw) {
  const k = String(raw || '').trim().toLowerCase();
  if (k === 'facebook') return 'meta';
  return CANONICAL_PROVIDER_KEYS.includes(k) ? k : null;
}

function dbSetting(key) {
  const row = db.prepare(`SELECT value FROM app_settings WHERE key = ?`).get(key);
  return row ? row.value : null;
}

function settingKey(providerKey, field) {
  return `oauth:${providerKey}:${field}`;
}

function _resolveAppleClientSecret(clientId) {
  const teamId = process.env.APPLE_TEAM_ID || dbSetting(settingKey('apple', 'teamId'));
  const keyId = process.env.APPLE_KEY_ID || dbSetting(settingKey('apple', 'keyId'));
  const privKey = process.env.APPLE_PRIVATE_KEY || dbSetting(settingKey('apple', 'privateKey'));
  if (teamId && keyId && clientId && privKey) {
    return signAppleClientSecret({
      teamId,
      keyId,
      clientId,
      privateKeyPem: privKey,
    });
  }
  return process.env.APPLE_CLIENT_SECRET || dbSetting(settingKey('apple', 'clientSecret')) || null;
}

function credentials(providerKey) {
  const key = normalizeProviderKey(providerKey);
  if (!key) return { clientId: null, clientSecret: null };
  const p = PROVIDERS[key];
  const clientId =
    process.env[p.clientIdEnv] ||
    (p.clientIdAltEnv ? process.env[p.clientIdAltEnv] : null) ||
    dbSetting(settingKey(key, 'clientId')) ||
    (key === 'meta' ? dbSetting(settingKey('facebook', 'clientId')) : null) ||
    null;

  let clientSecret = null;
  if (key === 'apple') {
    clientSecret = _resolveAppleClientSecret(clientId);
  } else {
    clientSecret =
      process.env[p.clientSecretEnv] ||
      (p.clientSecretAltEnv ? process.env[p.clientSecretAltEnv] : null) ||
      dbSetting(settingKey(key, 'clientSecret')) ||
      (key === 'meta' ? dbSetting(settingKey('facebook', 'clientSecret')) : null) ||
      null;
  }
  return { clientId, clientSecret };
}

function credentialSource(providerKey) {
  const key = normalizeProviderKey(providerKey);
  if (!key) return 'none';
  const p = PROVIDERS[key];
  const hasEnvId = Boolean(process.env[p.clientIdEnv] || (p.clientIdAltEnv && process.env[p.clientIdAltEnv]));
  const hasEnvSecret =
    key === 'apple'
      ? Boolean(
          (process.env.APPLE_TEAM_ID && process.env.APPLE_KEY_ID && process.env.APPLE_PRIVATE_KEY) ||
          process.env.APPLE_CLIENT_SECRET
        )
      : Boolean(process.env[p.clientSecretEnv] || (p.clientSecretAltEnv && process.env[p.clientSecretAltEnv]));
  if (hasEnvId && hasEnvSecret) return 'env';
  if (dbSetting(settingKey(key, 'clientId')) && (dbSetting(settingKey(key, 'clientSecret')) || dbSetting(settingKey(key, 'privateKey')))) {
    return 'registry';
  }
  return 'none';
}

function isConfigured(providerKey) {
  try {
    const { clientId, clientSecret } = credentials(providerKey);
    return Boolean(clientId && clientSecret);
  } catch (_) {
    return false;
  }
}

function setRegistryCredentials(providerKey, clientId, clientSecret) {
  const key = normalizeProviderKey(providerKey);
  if (!key) return;
  const now = new Date().toISOString();
  const upsert = db.prepare(
    `INSERT INTO app_settings (key, value, updated_at) VALUES (?, ?, ?)
     ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = excluded.updated_at`
  );
  upsert.run(settingKey(key, 'clientId'), clientId, now);
  upsert.run(settingKey(key, 'clientSecret'), clientSecret, now);
}

function clearRegistryCredentials(providerKey) {
  const key = normalizeProviderKey(providerKey);
  if (!key) return;
  db.prepare(`DELETE FROM app_settings WHERE key IN (?, ?)`).run(
    settingKey(key, 'clientId'),
    settingKey(key, 'clientSecret')
  );
}

module.exports = {
  PROVIDERS,
  CANONICAL_PROVIDER_KEYS,
  normalizeProviderKey,
  isConfigured,
  credentials,
  credentialSource,
  setRegistryCredentials,
  clearRegistryCredentials,
};
