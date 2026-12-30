'use strict';

const crypto = require('crypto');

const _jwksCache = new Map(); // url -> { keys, expiresAt }

function b64url(buf) {
  return Buffer.from(buf).toString('base64').replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '');
}

function timingSafeEqualStr(a, b) {
  if (typeof a !== 'string' || typeof b !== 'string') return false;
  const ba = Buffer.from(a, 'utf8');
  const bb = Buffer.from(b, 'utf8');
  if (ba.length !== bb.length) return false;
  return crypto.timingSafeEqual(ba, bb);
}

function decodeJwt(jwt) {
  if (typeof jwt !== 'string') throw new Error('malformed_id_token');
  const parts = jwt.split('.');
  if (parts.length !== 3) throw new Error('malformed_id_token');
  const header = JSON.parse(Buffer.from(parts[0], 'base64url').toString('utf8'));
  const payload = JSON.parse(Buffer.from(parts[1], 'base64url').toString('utf8'));
  const signature = Buffer.from(parts[2], 'base64url');
  return { header, payload, signature, signingInput: `${parts[0]}.${parts[1]}` };
}

function parseMaxAgeSeconds(cacheControl) {
  if (!cacheControl) return 3600;
  const m = /max-age=(\d+)/i.exec(String(cacheControl));
  if (!m) return 3600;
  return Math.max(60, Math.min(86400, Number(m[1]) || 3600));
}

async function fetchJwks(jwksUrl, { fetchImpl = global.fetch, jwksOverride = null } = {}) {
  if (jwksOverride) return Array.isArray(jwksOverride.keys) ? jwksOverride.keys : jwksOverride;
  const cached = _jwksCache.get(jwksUrl);
  if (cached && cached.expiresAt > Date.now()) return cached.keys;

  const res = await fetchImpl(jwksUrl, { headers: { Accept: 'application/json' } });
  if (!res.ok) throw new Error(`jwks_fetch_failed:${res.status}`);
  const body = await res.json();
  if (!body || !Array.isArray(body.keys)) throw new Error('invalid_jwks_payload');
  const ttlMs = parseMaxAgeSeconds(res.headers && res.headers.get ? res.headers.get('cache-control') : null) * 1000;
  _jwksCache.set(jwksUrl, { keys: body.keys, expiresAt: Date.now() + ttlMs });
  return body.keys;
}

function clearJwksCache() {
  _jwksCache.clear();
}

/**
 * Cryptographically verify an OIDC ID token (RS256 or ES256) against a JWKS
 * endpoint and validate iss, aud, exp, and nonce claims.
 */
async function verifyOidcIdToken(
  idToken,
  {
    jwksUrl,
    issuer,        // string | RegExp | (iss) => bool
    audience,
    nonce = null,
    nowSeconds = Math.floor(Date.now() / 1000),
    clockSkewSeconds = 60,
    fetchImpl = global.fetch,
    jwksOverride = null,
  }
) {
  const { header, payload, signature, signingInput } = decodeJwt(idToken);
  const alg = header.alg;
  if (alg !== 'RS256' && alg !== 'ES256') {
    throw new Error(`unsupported_jwt_alg:${alg}`);
  }

  let keys = await fetchJwks(jwksUrl, { fetchImpl, jwksOverride });
  let jwk = keys.find((k) => (!header.kid || k.kid === header.kid) && (!k.use || k.use === 'sig'));
  if (!jwk && !jwksOverride) {
    // One-shot refresh on key rotation (unknown kid)
    _jwksCache.delete(jwksUrl);
    keys = await fetchJwks(jwksUrl, { fetchImpl });
    jwk = keys.find((k) => (!header.kid || k.kid === header.kid) && (!k.use || k.use === 'sig'));
  }
  if (!jwk) throw new Error('jwks_key_not_found');

  const keyObj = crypto.createPublicKey({ key: jwk, format: 'jwk' });
  const verifyOpts = alg === 'ES256' ? { dsaEncoding: 'ieee-p1363' } : undefined;
  const sigOk = crypto.verify(
    'sha256',
    Buffer.from(signingInput, 'utf8'),
    verifyOpts ? { key: keyObj, ...verifyOpts } : keyObj,
    signature
  );
  if (!sigOk) throw new Error('invalid_id_token_signature');

  // Verify issuer
  const iss = String(payload.iss || '');
  let issOk = false;
  if (typeof issuer === 'function') issOk = Boolean(issuer(iss));
  else if (issuer instanceof RegExp) issOk = issuer.test(iss);
  else if (Array.isArray(issuer)) issOk = issuer.includes(iss);
  else issOk = iss === String(issuer);
  if (!issOk) throw new Error('invalid_id_token_issuer');

  // Verify audience
  const aud = payload.aud;
  const audOk = Array.isArray(aud) ? aud.includes(audience) : aud === audience;
  if (!audOk) throw new Error('invalid_id_token_audience');

  // Verify exp / nbf with small clock skew
  if (typeof payload.exp !== 'number' || payload.exp + clockSkewSeconds < nowSeconds) {
    throw new Error('id_token_expired');
  }
  if (typeof payload.nbf === 'number' && payload.nbf - clockSkewSeconds > nowSeconds) {
    throw new Error('id_token_not_yet_valid');
  }

  // Verify nonce for OIDC replay protection
  if (nonce !== null) {
    if (!payload.nonce || !timingSafeEqualStr(String(payload.nonce), String(nonce))) {
      throw new Error('invalid_id_token_nonce');
    }
  }

  return payload;
}

/**
 * Sign Apple's ES256 client_secret JWT from Team ID, Key ID, Services ID,
 * and PEM-encoded P-256 private key (.p8). Max TTL allowed by Apple is 180 days.
 */
function signAppleClientSecret({
  teamId,
  keyId,
  clientId,
  privateKeyPem,
  ttlSeconds = 60 * 60 * 24 * 180,
  nowSeconds = Math.floor(Date.now() / 1000),
}) {
  if (!teamId || !keyId || !clientId || !privateKeyPem) {
    throw new Error('apple_credentials_incomplete');
  }
  const normalizedPem = String(privateKeyPem).replace(/\\n/g, '\n');
  const header = { alg: 'ES256', kid: String(keyId), typ: 'JWT' };
  const payload = {
    iss: String(teamId),
    iat: nowSeconds,
    exp: nowSeconds + Math.min(Math.max(60, Number(ttlSeconds) || 3600), 60 * 60 * 24 * 180),
    aud: 'https://appleid.apple.com',
    sub: String(clientId),
  };
  const encHeader = b64url(Buffer.from(JSON.stringify(header), 'utf8'));
  const encPayload = b64url(Buffer.from(JSON.stringify(payload), 'utf8'));
  const signingInput = `${encHeader}.${encPayload}`;
  const sig = crypto.sign(
    'sha256',
    Buffer.from(signingInput, 'utf8'),
    { key: normalizedPem, dsaEncoding: 'ieee-p1363' }
  );
  return `${signingInput}.${b64url(sig)}`;
}

/**
 * Compute Meta Graph API `appsecret_proof` = HMAC-SHA256(access_token, app_secret).
 */
function metaAppSecretProof(accessToken, appSecret) {
  return crypto.createHmac('sha256', String(appSecret)).update(String(accessToken)).digest('hex');
}

module.exports = {
  b64url,
  timingSafeEqualStr,
  decodeJwt,
  fetchJwks,
  clearJwksCache,
  verifyOidcIdToken,
  signAppleClientSecret,
  metaAppSecretProof,
};
