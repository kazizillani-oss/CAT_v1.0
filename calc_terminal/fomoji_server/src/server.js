'use strict';

const path = require('path');
const express = require('express');
const session = require('express-session');

const { PORT, SESSION_SECRET, RP_ID, ORIGIN, IS_PRODUCTION } = require('./config');
const {
  correlationIdMiddleware,
  securityHeadersMiddleware,
  corsMiddleware,
  errorHandler,
  catBrowserExclusivityMiddleware,
} = require('./security');

const webauthnRouter = require('./routes/webauthn');
const { router: authRouter } = require('./routes/auth');
const oauthRouter = require('./routes/oauth');
const authUnifiedRouter = require('./routes/authUnified');
const e2eeVaultRouter = require('./routes/e2eeVault');
const authCardRouter = require('./routes/authCard');
const connectorRouter = require('./routes/connector');
const { router: groupsRouter } = require('./routes/groups');
const fattyRouter = require('./routes/fatty');

const app = express();

// Disable Express fingerprinting header
app.disable('x-powered-by');

// Security & Correlation ID Middlewares (applied to every response)
app.use(correlationIdMiddleware);
app.use(securityHeadersMiddleware);
app.use(corsMiddleware);

// Request parsing with body size limits to prevent DoS attacks
app.use(express.json({ limit: '1mb' }));
app.use(express.urlencoded({ extended: false, limit: '1mb' }));

// Session handling with strict cookie flags
app.use(
  session({
    name: 'fomoji.sid',
    secret: SESSION_SECRET,
    resave: false,
    saveUninitialized: false,
    cookie: {
      httpOnly: true,
      sameSite: 'lax',
      secure: IS_PRODUCTION || ORIGIN.startsWith('https://'),
      maxAge: 1000 * 60 * 60 * 24 * 30, // 30 days
    },
  })
);

// Exclusively protect ALL Fomoji APIs, static frontend, JS/CSS, and assets:
// strictly accessible only inside CAT Browser & authenticated CAT CLI.
app.use(catBrowserExclusivityMiddleware);

app.use('/api/webauthn', webauthnRouter);
app.use('/api/auth', authUnifiedRouter);
app.use('/api/vault', e2eeVaultRouter);
app.use('/api', authRouter);
app.use('/api', oauthRouter);
app.use('/api/auth-card', authCardRouter);
app.use('/api/connector', connectorRouter);
app.use('/api/groups', groupsRouter);
app.use('/api/fatty', fattyRouter);
app.use('/api/workspace', fattyRouter);

// External OS browser launching is permanently disabled: FOMOJI runs ONLY in CAT Browser.
app.all('/api/open-system-browser', (req, res) => {
  return res.status(403).json({
    error: 'cat_browser_only',
    message: 'FOMOJI authentication runs exclusively inside CAT Browser.',
  });
});

// Serve Archify interactive architecture & workflow diagrams (protected above)
const archifyDir = path.resolve(__dirname, '../../../../.archify');
app.use('/archify', express.static(archifyDir, { dotfiles: 'ignore' }));

// The Fomoji static front-end with dotfiles blocked (protected above)
app.use(express.static(path.join(__dirname, '..', 'public'), { dotfiles: 'ignore', index: ['index.html'] }));

// Production-grade centralized error handler (sanitizes all 500 errors and includes correlationId)
app.use(errorHandler);

// Periodic TTL reaper: permanently delete expired guest/temporary accounts (3h TTL)
// and prune stale IP ban/event history so the SQLite DB stays clean and bounded.
const db = require('./db');
function _reapExpiredRecords() {
  try {
    const nowIso = new Date().toISOString();
    db.prepare(
      `DELETE FROM users WHERE identity_type IN ('TEMPORARY', 'GUEST') AND expires_at IS NOT NULL AND expires_at <= ?`
    ).run(nowIso);
    const nowMs = Date.now();
    db.prepare(`DELETE FROM ip_bans WHERE banned_until <= ?`).run(nowMs);
    db.prepare(`DELETE FROM ip_events WHERE created_at <= ?`).run(nowMs - 7 * 24 * 60 * 60 * 1000);
  } catch (_) {}
}
_reapExpiredRecords();
const _reaperTimer = setInterval(_reapExpiredRecords, 60 * 1000);
if (_reaperTimer.unref) _reaperTimer.unref();

app.listen(PORT, () => {
  console.log(`Fomoji server running at ${ORIGIN} [mode: ${IS_PRODUCTION ? 'production' : 'development'}]`);
  console.log(`WebAuthn RP ID: ${RP_ID}`);
});

