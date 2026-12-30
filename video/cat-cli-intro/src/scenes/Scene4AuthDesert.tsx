import React from 'react';
import {AbsoluteFill, interpolate, random, spring, useCurrentFrame, useVideoConfig} from 'remotion';
import {CatWordmark, NightTerrain, PixelSprite, getSprite} from '../PixelArt';
import {EASE_IN, EASE_OUT, FONT_DISPLAY, FONT_MONO, PALETTE, SPRING_HERO, SPRING_HOP} from '../theme';

const OAUTH_PROVIDERS = ['Google', 'GitHub', 'Microsoft', 'Apple', 'Meta'];
const SECURITY_BADGES = ['PKCE S256', 'AES-256-GCM E2EE', 'Ed25519 Signed', 'Zero Secrets in JS'];

export const Scene4AuthDesert: React.FC = () => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();

  const enterT = interpolate(frame, [0, 14], [0, 1], {
    extrapolateLeft: 'clamp',
    extrapolateRight: 'clamp',
    easing: EASE_OUT,
  });
  const exitT = interpolate(frame, [120, 134], [1, 0], {
    extrapolateLeft: 'clamp',
    extrapolateRight: 'clamp',
    easing: EASE_IN,
  });

  // Mascot walks calmly into colorless night desert
  const walkT = interpolate(frame, [0, 40], [0, 1], {
    extrapolateLeft: 'clamp',
    extrapolateRight: 'clamp',
    easing: EASE_OUT,
  });
  const mascotX = interpolate(walkT, [0, 1], [-180, 460]);
  const bob = frame < 40 ? Math.abs(Math.sin(frame * 0.45)) * -16 : Math.sin(frame * 0.08) * -4;

  // CAT wordmark falls from top to bottom into desert with sand-spray impact!
  const dropT = spring({frame: frame - 12, fps, config: {stiffness: 220, damping: 18, mass: 1.1}});
  const logoY = interpolate(dropT, [0, 1], [-340, 210]);
  const impactAge = frame - 26;

  // Auth card slides up after logo lands
  const cardT = spring({frame: frame - 34, fps, config: SPRING_HERO});

  return (
    <AbsoluteFill
      style={{
        backgroundColor: PALETTE.desertSky,
        opacity: enterT * exitT,
        overflow: 'hidden',
      }}
    >
      <NightTerrain frame={frame} desert horizonY={500} showTree showMoon cloudSpeed={0.35} />

      {/* Impact sand spray when CAT wordmark lands */}
      {impactAge >= 0 &&
        impactAge < 34 &&
        Array.from({length: 18}, (_, i) => {
          const t = impactAge / 34;
          const side = i % 2 === 0 ? 1 : -1;
          const vx = (80 + random(`svx-${i}`) * 260) * side;
          const vy = -35 - random(`svy-${i}`) * 85;
          return (
            <div
              key={i}
              style={{
                position: 'absolute',
                left: 880 + vx * t,
                top: 472 + vy * t + 140 * t * t,
                width: 9,
                height: 9,
                backgroundColor: PALETTE.desertBone,
                opacity: (1 - t) * 0.55,
              }}
            />
          );
        })}

      {/* Walking monochrome mascot */}
      <div style={{position: 'absolute', left: mascotX, top: 316 + bob}}>
        <PixelSprite
          sprite={getSprite('base', frame < 40 ? 'right' : 'happy')}
          size={180}
          monochrome={frame < 46}
        />
      </div>

      {/* Falling CAT wordmark in bone white (centered beside mascot on desert horizon) */}
      <div style={{position: 'absolute', left: 690, top: logoY}}>
        <CatWordmark
          cell={28}
          fill={PALETTE.desertBone}
          shadow="#1d202b"
          accent={PALETTE.saffron}
          shimmerProgress={frame > 52 && frame < 94 ? (frame - 52) / 42 : -1}
        />
      </div>

      {/* Headline top-left */}
      <div
        style={{
          position: 'absolute',
          left: 96,
          top: 66,
          fontFamily: FONT_DISPLAY,
          fontSize: 68,
          fontWeight: 800,
          color: PALETTE.desertBone,
          letterSpacing: -1.5,
        }}
      >
        Hardened <span style={{color: PALETTE.saffron}}>Auth & E2EE.</span>
      </div>

      {/* Main Auth Panel: Fomoji Connector + 5 OAuth Providers + Crypto Badges */}
      <div
        style={{
          position: 'absolute',
          left: 96,
          right: 96,
          top: 560,
          display: 'grid',
          gridTemplateColumns: '1fr 1.35fr',
          gap: 32,
          opacity: interpolate(cardT, [0, 1], [0, 1]),
          transform: `translateY(${interpolate(cardT, [0, 1], [60, 0])}px)`,
        }}
      >
        {/* Fomoji Connector Card */}
        <div
          style={{
            padding: '34px 38px',
            backgroundColor: 'rgba(18,20,28,0.94)',
            borderLeft: `6px solid ${PALETTE.desertBone}`,
            borderRight: `6px solid ${PALETTE.desertBone}`,
            borderTop: `2px solid ${PALETTE.desertBone}`,
            borderBottom: `2px solid ${PALETTE.desertBone}`,
          }}
        >
          <div style={{fontFamily: FONT_MONO, fontSize: 18, color: PALETTE.muted, letterSpacing: 2}}>
            FOMOJI CONNECTOR
          </div>
          <div
            style={{
              fontFamily: FONT_MONO,
              fontSize: 66,
              fontWeight: 800,
              color: PALETTE.desertBone,
              letterSpacing: 8,
              marginTop: 18,
            }}
          >
            KPUG-5HU6
          </div>
          <div style={{fontFamily: FONT_MONO, fontSize: 20, color: PALETTE.saffron, marginTop: 14}}>
            Encrypted IP · 3h Guest Auto-Purge · 24h Rate Cap
          </div>
          <div style={{display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginTop: 12}}>
            <span style={{fontFamily: FONT_MONO, fontSize: 18, color: PALETTE.muted}}>
              CAT Browser Exclusive Sign-In Shell
            </span>
            <span
              style={{
                padding: '6px 14px',
                backgroundColor: '#1f292b',
                color: PALETTE.emerald,
                fontFamily: FONT_MONO,
                fontSize: 15,
                fontWeight: 700,
              }}
            >
              VERIFIED
            </span>
          </div>
        </div>

        {/* Multi-Provider OAuth + Cryptographic Boundaries */}
        <div
          style={{
            padding: '34px 38px',
            backgroundColor: 'rgba(18,20,28,0.94)',
            borderTop: `4px solid ${PALETTE.saffron}`,
            display: 'flex',
            flexDirection: 'column',
            justifyContent: 'space-between',
          }}
        >
          <div>
            <div style={{fontFamily: FONT_MONO, fontSize: 18, color: PALETTE.muted, letterSpacing: 2, marginBottom: 18}}>
              UNIFIED OAUTH 2.0 / OIDC
            </div>
            <div style={{display: 'flex', flexWrap: 'wrap', gap: 14}}>
              {OAUTH_PROVIDERS.map((p, idx) => {
                const pt = spring({frame: frame - (46 + idx * 3), fps, config: SPRING_HOP});
                return (
                  <div
                    key={p}
                    style={{
                      padding: '14px 26px',
                      backgroundColor: '#252936',
                      borderBottom: `3px solid ${PALETTE.desertBone}`,
                      fontFamily: FONT_DISPLAY,
                      fontSize: 26,
                      fontWeight: 700,
                      color: PALETTE.desertBone,
                      opacity: interpolate(pt, [0, 1], [0, 1]),
                      transform: `translateY(${interpolate(pt, [0, 1], [18, 0])}px)`,
                    }}
                  >
                    {p}
                  </div>
                );
              })}
            </div>
          </div>

          <div style={{display: 'flex', flexWrap: 'wrap', gap: 12, marginTop: 22}}>
            {SECURITY_BADGES.map((b, i) => (
              <div
                key={b}
                style={{
                  padding: '9px 18px',
                  backgroundColor: i === 1 ? 'rgba(245,184,46,0.16)' : '#1e212d',
                  color: i === 1 ? PALETTE.saffron : PALETTE.emerald,
                  fontFamily: FONT_MONO,
                  fontSize: 18,
                  fontWeight: 700,
                }}
              >
                {b}
              </div>
            ))}
          </div>
        </div>
      </div>
    </AbsoluteFill>
  );
};
