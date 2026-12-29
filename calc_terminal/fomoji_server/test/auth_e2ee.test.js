'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const crypto = require('node:crypto');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const http = require('node:http');
const express = require('express');
const session = require('express-session');

// Isolated temp DB BEFORE loading db.js / routes
const TMP_DIR = fs.mkdtempSync(path.join(os.tmpdir(), 'fomoji-auth-e2ee-test-'));
process.env.FOMOJI_DATA_DIR = TMP_DIR;
process.env.SESSION_SECRET = 'test-session-secret-' + 'x'.repeat(40);
process.env.APP_BASE_URL = 'http://localhost:3000';

const db = require('../src/db');
const { b64url, signAppleClientSecret, metaAppSecretProof } = require('../src/oidcVerify');
const { createAuthUnifiedRouter } = require('../src/routes/authUnified');
const { validateVaultMeta } = require('../src/routes/e2eeVault');
const E2EE = require('../public/js/fomoji-e2ee.js');

// Deterministic RSA & EC keypairs for offline JWKS verification tests
const rsaPair = crypto.generateKeyPairSync('rsa', { modulusLength: 2048 });
const rsaPubJwk = { ...rsaPair.publicKey.export({ format: 'jwk' }), kid: 'rsa-test-1', use: 'sig', alg: 'RS256' };

const ecPair = crypto.generateKeyPairSync('ec', { namedCurve: 'P-256' });
const ecPubJwk = { ...ecPair.publicKey.export({ format: 'jwk' }), kid: 'ec-test-1', use: 'sig', alg: 'ES256' };
const ecPrivPem = ecPair.privateKey.export({ type: 'pkcs8', format: 'pem' });

function signJwtRs256(payload, kid = 'rsa-test-1') {
  const hdr = b64url(JSON.stringify({ alg: 'RS256', typ: 'JWT', kid }));
  const body = b64url(JSON.stringify(payload));
  const input = `${hdr}.${body}`;
  const sig = crypto.sign('sha256', Buffer.from(input, 'utf8'), rsaPair.privateKey);
  return `${input}.${b64url(sig)}`;
}

function signJwtEs256(payload, kid = 'ec-test-1') {
  const hdr = b64url(JSON.stringify({ alg: 'ES256', typ: 'JWT', kid }));
  const body = b64url(JSON.stringify(payload));
  const input = `${hdr}.${body}`;
  const sig = crypto.sign('sha256', Buffer.from(input, 'utf8'), { key: ecPair.privateKey, dsaEncoding: 'ieee-p1363' });
  return `${input}.${b64url(sig)}`;
}

async function withServer(router, fn) {
  const app = express();
  app.use(express.json());
  app.use(express.urlencoded({ extended: false }));
  app.use(session({ secret: process.env.SESSION_SECRET, resave: false, saveUninitialized: false }));
  app.use('/api/auth', router);
  const srv = http.createServer(app);
  await new Promise((resolve) => srv.listen(0, '127.0.0.1', resolve));
  const base = `http://127.0.0.1:${srv.address().port}`;
  try {
    await fn(base);
  } finally {
    await new Promise((resolve) => srv.close(resolve));
  }
}

function makeTestCreds(prov) {
  if (prov === 'apple') {
    return {
      clientId: 'com.cat.test',
      clientSecret: signAppleClientSecret({
        teamId: 'TEAM123456',
        keyId: 'ec-test-1',
        clientId: 'com.cat.test',
        privateKeyPem: ecPrivPem,
      }),
    };
  }
  return { clientId: `${prov}-client-id`, clientSecret: `${prov}-secret-xyz` };
}

test('OAuth state validation, PKCE S256 check, and replay protection', async () => {
  let capturedVerifier = null;
  const mockFetch = async (url, opts) => {
    if (String(url).includes('oauth2.googleapis.com/token')) {
      const form = new URLSearchParams(opts.body.toString());
      capturedVerifier = form.get('code_verifier');
      const stateRow = db.prepare(`SELECT * FROM oauth_states`).get();
      void stateRow;
      return {
        ok: true,
        status: 200,
        json: async () => ({
          access_token: 'mock-g-tok',
          id_token: signJwtRs256({
            iss: 'https://accounts.google.com',
            aud: 'google-client-id',
            sub: 'g_sub_1001',
            email: 'alice@example.com',
            email_verified: true,
            name: 'Alice',
            nonce: global.__lastNonce,
            exp: Math.floor(Date.now() / 1000) + 300,
          }),
        }),
      };
    }
    throw new Error('unexpected fetch: ' + url);
  };

  const router = createAuthUnifiedRouter({
    fetchImpl: mockFetch,
    jwksOverrideByProvider: { google: { keys: [rsaPubJwk] } },
    credentialsFn: makeTestCreds,
    isConfiguredFn: () => true,
  });

  await withServer(router, async (base) => {
    // 1. Missing/forged state rejected
    const bad = await fetch(`${base}/api/auth/google/callback?code=abc&state=forged_state`);
    assert.equal(bad.status, 400);

    // 2. Start generates PKCE S256 challenge + random state + nonce
    const startRes = await fetch(`${base}/api/auth/google/start?format=json`);
    const { authorizeUrl, state } = await startRes.json();
    const u = new URL(authorizeUrl);
    assert.equal(u.searchParams.get('code_challenge_method'), 'S256');
    const stRow = db.prepare(`SELECT * FROM oauth_states WHERE state = ?`).get(state);
    assert.ok(stRow && stRow.code_verifier && stRow.nonce);
    global.__lastNonce = stRow.nonce;
    const expectedChallenge = b64url(crypto.createHash('sha256').update(stRow.code_verifier).digest());
    assert.equal(u.searchParams.get('code_challenge'), expectedChallenge);

    // 3. Valid callback redirects 303 & sent exact PKCE verifier
    const okRes = await fetch(`${base}/api/auth/google/callback?code=g_code_1&state=${state}`, { redirect: 'manual' });
    assert.equal(okRes.status, 303);
    assert.equal(okRes.headers.get('location'), '/home.html');
    assert.equal(capturedVerifier, stRow.code_verifier);

    // 4. Replay of same state is rejected
    const replayRes = await fetch(`${base}/api/auth/google/callback?code=g_code_1&state=${state}`);
    assert.equal(replayRes.status, 400);
  });
});

test('Rejects unverified email for Google and GitHub', async () => {
  const mockFetch = async (url) => {
    const s = String(url);
    if (s.includes('oauth2.googleapis.com/token')) {
      return {
        ok: true,
        status: 200,
        json: async () => ({
          access_token: 'tok',
          id_token: signJwtRs256({
            iss: 'https://accounts.google.com',
            aud: 'google-client-id',
            sub: 'g_unverified',
            email: 'unver@example.com',
            email_verified: false,
            nonce: global.__gNonce,
            exp: Math.floor(Date.now() / 1000) + 300,
          }),
        }),
      };
    }
    if (s.includes('github.com/login/oauth/access_token')) {
      return { ok: true, status: 200, json: async () => ({ access_token: 'gh_tok' }) };
    }
    if (s.endsWith('api.github.com/user')) {
      return { ok: true, status: 200, json: async () => ({ id: 99999, login: 'octounv', email: 'gh@example.com' }) };
    }
    if (s.endsWith('api.github.com/user/emails')) {
      return { ok: true, status: 200, json: async () => ([{ email: 'gh@example.com', primary: true, verified: false }]) };
    }
    throw new Error('unexpected fetch: ' + s);
  };

  const router = createAuthUnifiedRouter({
    fetchImpl: mockFetch,
    jwksOverrideByProvider: { google: { keys: [rsaPubJwk] } },
    credentialsFn: makeTestCreds,
    isConfiguredFn: () => true,
  });

  await withServer(router, async (base) => {
    const gs = await (await fetch(`${base}/api/auth/google/start?format=json`)).json();
    global.__gNonce = db.prepare(`SELECT nonce FROM oauth_states WHERE state = ?`).get(gs.state).nonce;
    const gcb = await fetch(`${base}/api/auth/google/callback?code=c1&state=${gs.state}`);
    assert.equal(gcb.status, 403);

    const hs = await (await fetch(`${base}/api/auth/github/start?format=json`)).json();
    const hcb = await fetch(`${base}/api/auth/github/callback?code=c2&state=${hs.state}`);
    assert.equal(hcb.status, 403);
  });
});

test('Prevents cross-provider account takeover by matching email', async () => {
  // alice@example.com already exists (from Google test above). Attempting GitHub login with same email MUST NOT merge!
  const mockFetch = async (url) => {
    const s = String(url);
    if (s.includes('github.com/login/oauth/access_token')) {
      return { ok: true, status: 200, json: async () => ({ access_token: 'gh_tok_2' }) };
    }
    if (s.endsWith('api.github.com/user')) {
      return { ok: true, status: 200, json: async () => ({ id: 55555, login: 'alicegh', name: 'Alice GH' }) };
    }
    if (s.endsWith('api.github.com/user/emails')) {
      return { ok: true, status: 200, json: async () => ([{ email: 'alice@example.com', primary: true, verified: true }]) };
    }
    throw new Error('unexpected fetch: ' + s);
  };
  const router = createAuthUnifiedRouter({
    fetchImpl: mockFetch,
    credentialsFn: makeTestCreds,
    isConfiguredFn: () => true,
  });
  await withServer(router, async (base) => {
    const hs = await (await fetch(`${base}/api/auth/github/start?format=json`)).json();
    const cb = await fetch(`${base}/api/auth/github/callback?code=c3&state=${hs.state}`, { redirect: 'manual' });
    assert.equal(cb.status, 303);
    assert.equal(cb.headers.get('location'), '/index.html?linkNeeded=github');
    const link = db.prepare(`SELECT * FROM auth_identities WHERE provider = 'github' AND provider_user_id = '55555'`).get();
    assert.equal(link, undefined);
  });
});

test('Apple ES256 client_secret + form_post, Microsoft nonce check, and Meta appsecret_proof', async () => {
  let seenMetaProof = null;
  const mockFetch = async (url) => {
    const s = String(url);
    if (s.includes('appleid.apple.com/auth/token')) {
      return {
        ok: true,
        status: 200,
        json: async () => ({
          id_token: signJwtEs256({
            iss: 'https://appleid.apple.com',
            aud: 'com.cat.test',
            sub: 'apple_sub_7',
            email: 'appleuser@example.com',
            email_verified: true,
            nonce: global.__aNonce,
            exp: Math.floor(Date.now() / 1000) + 300,
          }),
        }),
      };
    }
    if (s.includes('login.microsoftonline.com')) {
      return {
        ok: true,
        status: 200,
        json: async () => ({
          id_token: signJwtRs256({
            iss: 'https://login.microsoftonline.com/9188040d-6c67-4c5b-b112-36a304b66dad/v2.0',
            aud: 'microsoft-client-id',
            sub: 'ms_sub_8',
            email: 'ms@example.com',
            email_verified: true,
            nonce: 'WRONG_NONCE',
            exp: Math.floor(Date.now() / 1000) + 300,
          }),
        }),
      };
    }
    if (s.includes('graph.facebook.com/v20.0/oauth/access_token')) {
      return { ok: true, status: 200, json: async () => ({ access_token: 'meta_tok_99' }) };
    }
    if (s.includes('graph.facebook.com/v20.0/me')) {
      seenMetaProof = new URL(s).searchParams.get('appsecret_proof');
      return { ok: true, status: 200, json: async () => ({ id: 'meta_42', name: 'Meta User', email: 'meta@example.com' }) };
    }
    throw new Error('unexpected fetch: ' + s);
  };

  const router = createAuthUnifiedRouter({
    fetchImpl: mockFetch,
    jwksOverrideByProvider: {
      apple: { keys: [ecPubJwk] },
      microsoft: { keys: [rsaPubJwk] },
    },
    credentialsFn: makeTestCreds,
    isConfiguredFn: () => true,
  });

  await withServer(router, async (base) => {
    // Apple form_post with first-login `user` JSON
    const as = await (await fetch(`${base}/api/auth/apple/start?format=json`)).json();
    global.__aNonce = db.prepare(`SELECT nonce FROM oauth_states WHERE state = ?`).get(as.state).nonce;
    const acb = await fetch(`${base}/api/auth/apple/callback`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
      redirect: 'manual',
      body: new URLSearchParams({
        code: 'a_code',
        state: as.state,
        user: JSON.stringify({ name: { firstName: 'Ada', lastName: 'Lovelace' }, email: 'appleuser@example.com' }),
      }),
    });
    assert.equal(acb.status, 303);
    const appleRow = db.prepare(`SELECT * FROM auth_identities WHERE provider = 'apple' AND provider_user_id = 'apple_sub_7'`).get();
    assert.equal(appleRow.display_name, 'Ada Lovelace');

    // Microsoft nonce mismatch rejected
    const ms = await (await fetch(`${base}/api/auth/microsoft/start?format=json`)).json();
    const mcb = await fetch(`${base}/api/auth/microsoft/callback?code=m_code&state=${ms.state}`);
    assert.equal(mcb.status, 401);

    // Meta appsecret_proof verified
    const mts = await (await fetch(`${base}/api/auth/meta/start?format=json`)).json();
    const mtcb = await fetch(`${base}/api/auth/meta/callback?code=mt_code&state=${mts.state}`, { redirect: 'manual' });
    assert.equal(mtcb.status, 303);
    assert.equal(seenMetaProof, metaAppSecretProof('meta_tok_99', 'meta-secret-xyz'));
  });
});

test('E2EE Web Crypto vault: round-trip, tampered AAD rejection, recovery unwrap, rotation, lock', async () => {
  const { meta, recoveryKey } = await E2EE.initVault('correct horse battery staple');
  assert.equal(meta.kdf, 'PBKDF2-HMAC-SHA256');
  assert.ok(meta.kdfParams.iterations >= 600000);
  assert.equal(validateVaultMeta(meta), null);
  assert.equal(validateVaultMeta({ ...meta, dek: 'leaked' }), 'unexpected_field:dek');
  assert.equal(validateVaultMeta({ ...meta, kdfParams: { iterations: 1000 } }), 'weak_kdf_iterations');

  const env = await E2EE.encryptRecord('user-1', 'rec-42', { secret: 'quantum-42' });
  const roundTrip = await E2EE.decryptRecord('user-1', 'rec-42', env);
  assert.deepEqual(roundTrip, { secret: 'quantum-42' });

  // Tampered AAD checks (swapped userId, recordId, or cryptoVersion MUST reject)
  await assert.rejects(() => E2EE.decryptRecord('user-2', 'rec-42', env));
  await assert.rejects(() => E2EE.decryptRecord('user-1', 'rec-99', env));
  await assert.rejects(() => E2EE.decryptRecord('user-1', 'rec-42', { ...env, cryptoVersion: 2 }));

  // Lock wipes DEK from memory
  E2EE.lock();
  assert.equal(E2EE.isUnlocked(), false);
  await assert.rejects(() => E2EE.encryptRecord('user-1', 'rec-2', { x: 1 }), /vault_locked/);

  // Recovery-key unwrap restores access to existing records
  await E2EE.unlockWithRecoveryKey(meta, recoveryKey);
  assert.deepEqual(await E2EE.decryptRecord('user-1', 'rec-42', env), { secret: 'quantum-42' });

  // Passphrase rotation re-wraps ONLY the DEK; old passphrase fails, new passphrase decrypts same record
  const rotatedMeta = await E2EE.rotatePassphrase(meta, 'brand new ultra passphrase 99');
  E2EE.lock();
  await assert.rejects(() => E2EE.unlockWithPassphrase(rotatedMeta, 'correct horse battery staple'));
  await E2EE.unlockWithPassphrase(rotatedMeta, 'brand new ultra passphrase 99');
  assert.deepEqual(await E2EE.decryptRecord('user-1', 'rec-42', env), { secret: 'quantum-42' });
  E2EE.lock();
});

test('Expired 3-hour guest account is permanently deleted with cascading records', () => {
  const { purgeExpiredGuests } = require('../src/routes/auth');
  const pastIso = new Date(Date.now() - 3 * 60 * 60 * 1000 - 1000).toISOString();
  const futureIso = new Date(Date.now() + 2 * 60 * 60 * 1000).toISOString();

  db.prepare(
    `INSERT INTO users (id, fomoji_id, name, identity_type, expires_at) VALUES (?, ?, 'Expired Guest', 'TEMPORARY', ?)`
  ).run('gst_exp_1', 'gst_e1', pastIso);
  db.prepare(
    `INSERT INTO connections (id, user_id, application_id, permissions_granted, connection_type, environment, status, connector_token_hash, expires_at)
     VALUES ('conn_exp_1', 'gst_exp_1', 'cat', '["IDENTITY"]', 'guest', 'production', 'connected', 'hash_exp_1', ?)`
  ).run(pastIso);
  db.prepare(
    `INSERT INTO users (id, fomoji_id, name, identity_type, expires_at) VALUES (?, ?, 'Active Guest', 'TEMPORARY', ?)`
  ).run('gst_act_1', 'gst_a1', futureIso);

  const deleted = purgeExpiredGuests();
  assert.ok(deleted >= 1);
  assert.equal(db.prepare(`SELECT 1 FROM users WHERE id = 'gst_exp_1'`).get(), undefined);
  assert.equal(db.prepare(`SELECT 1 FROM connections WHERE id = 'conn_exp_1'`).get(), undefined);
  assert.ok(db.prepare(`SELECT 1 FROM users WHERE id = 'gst_act_1'`).get());
  db.prepare(`DELETE FROM users WHERE id = 'gst_act_1'`).run();
});

test('Persistent 24-hour rate-limiting cap enforces HTTP 429 across instances', () => {
  const { createPersistentRateLimiter, DAY_MS } = require('../src/security');
  const makeReq = (ip) => ({ socket: { remoteAddress: ip }, headers: {}, correlationId: 'cid-test' });
  const runMiddleware = (mw, ip) => new Promise((resolve) => {
    const hdrs = {};
    let statusCode = 200;
    let body = null;
    const res = {
      setHeader: (k, v) => { hdrs[k] = v; },
      status: (s) => { statusCode = s; return res; },
      json: (obj) => { body = obj; resolve({ allowed: false, statusCode, hdrs, body }); },
    };
    mw(makeReq(ip), res, () => resolve({ allowed: true, statusCode, hdrs }));
  });

  return (async () => {
    const ip = '198.51.100.77';
    const mw1 = createPersistentRateLimiter({ eventType: 'test_signup_cap_24h', windowMs: DAY_MS, max: 2 });
    const r1 = await runMiddleware(mw1, ip);
    const r2 = await runMiddleware(mw1, ip);
    assert.equal(r1.allowed, true);
    assert.equal(r2.allowed, true);
    assert.equal(r2.hdrs['X-RateLimit-Remaining'], '0');

    // Fresh middleware instance simulating server restart MUST still enforce 24h cap from SQLite!
    const mw2 = createPersistentRateLimiter({ eventType: 'test_signup_cap_24h', windowMs: DAY_MS, max: 2 });
    const r3 = await runMiddleware(mw2, ip);
    assert.equal(r3.allowed, false);
    assert.equal(r3.statusCode, 429);
    assert.equal(r3.body.window, '24h');
    assert.equal(r3.body.limit, 2);
    assert.ok(Number(r3.hdrs['Retry-After']) > 80000);
  })();
});
