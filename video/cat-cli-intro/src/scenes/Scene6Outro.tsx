import React from 'react';
import {AbsoluteFill, interpolate, spring, useCurrentFrame, useVideoConfig} from 'remotion';
import {CatWordmark, NightTerrain, PixelSprite, getSprite} from '../PixelArt';
import {EASE_OUT, FONT_DISPLAY, FONT_MONO, PALETTE, SPRING_HERO, SPRING_HOP} from '../theme';

export const Scene6Outro: React.FC<{version: string}> = ({version}) => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();

  const enterT = interpolate(frame, [0, 12], [0, 1], {
    extrapolateLeft: 'clamp',
    extrapolateRight: 'clamp',
    easing: EASE_OUT,
  });

  // First 44 frames flash the sleek new smooth-fade chat border layout, then settle into Hero Outro
  const heroT = spring({frame: frame - 36, fps, config: SPRING_HERO});
  const shimmer = ((frame * 0.018) % 1.4) - 0.2;

  return (
    <AbsoluteFill style={{backgroundColor: PALETTE.sky, opacity: enterT, overflow: 'hidden'}}>
      <NightTerrain frame={frame} horizonY={890} showTree={false} showMoon showDirt={false} cloudSpeed={0.45} />

      {/* Beat A (0..44): Smooth Linear-Fade Chat Layout preview */}
      <div
        style={{
          position: 'absolute',
          left: 180,
          right: 180,
          top: 135,
          opacity: interpolate(frame, [0, 10, 34, 48], [0, 1, 1, 0], {
            extrapolateLeft: 'clamp',
            extrapolateRight: 'clamp',
          }),
          transform: `translateY(${interpolate(frame, [34, 48], [0, -40], {
            extrapolateLeft: 'clamp',
            extrapolateRight: 'clamp',
          })}px)`,
        }}
      >
        <div
          style={{
            fontFamily: FONT_DISPLAY,
            fontSize: 78,
            fontWeight: 800,
            color: PALETTE.ink,
            marginBottom: 30,
          }}
        >
          Smooth <span style={{color: PALETTE.saffron}}>Fade Layout.</span>
        </div>
        <div
          style={{
            display: 'flex',
            flexDirection: 'column',
            gap: 22,
            padding: '26px 0',
            WebkitMaskImage:
              'linear-gradient(180deg, rgba(0,0,0,0.16) 0%, #000 18%, #000 84%, rgba(0,0,0,0.28) 100%)',
            maskImage:
              'linear-gradient(180deg, rgba(0,0,0,0.16) 0%, #000 18%, #000 84%, rgba(0,0,0,0.28) 100%)',
          }}
        >
          <div
            style={{
              alignSelf: 'flex-end',
              width: '56%',
              padding: '24px 32px',
              backgroundColor: '#232736',
              borderLeft: `5px solid ${PALETTE.saffron}`,
              borderRight: `5px solid ${PALETTE.saffron}`,
              borderTop: `2px solid ${PALETTE.saffron}`,
              borderBottom: `2px solid ${PALETTE.saffron}`,
              fontFamily: FONT_MONO,
              fontSize: 24,
              color: PALETTE.ink,
            }}
          >
            <div style={{fontSize: 16, color: PALETTE.saffron, fontWeight: 700, marginBottom: 8}}>
              USER · 10:58
            </div>
            ❯ Build a responsive landing page with Agent Skills
          </div>
          <div
            style={{
              padding: '26px 36px',
              backgroundColor: '#1a1d2a',
              borderLeft: `5px solid ${PALETTE.saffron}`,
              borderRight: `5px solid ${PALETTE.saffron}`,
              borderTop: `2px solid ${PALETTE.saffron}`,
              borderBottom: `2px solid ${PALETTE.saffron}`,
            }}
          >
            <div style={{fontFamily: FONT_MONO, fontSize: 19, color: PALETTE.saffron, fontWeight: 700}}>
              LIVE ACTIVITIES · COMPLETED · 0-FREEZE SCROLL
            </div>
            <div style={{fontFamily: FONT_MONO, fontSize: 25, color: PALETTE.ink, marginTop: 14}}>
              Loaded skills (3): frontend-design, archify, vercel-skills
            </div>
            <div style={{fontFamily: FONT_MONO, fontSize: 21, color: PALETTE.emerald, marginTop: 12}}>
              +142 lines written  ·  Linear-light edge fade  ·  2–4 ms frame time
            </div>
          </div>
          <div
            style={{
              padding: '22px 36px',
              backgroundColor: '#171925',
              borderLeft: `5px solid ${PALETTE.lavender}`,
              borderRight: `5px solid ${PALETTE.lavender}`,
              fontFamily: FONT_MONO,
              fontSize: 22,
              color: PALETTE.muted,
            }}
          >
            CAT Bot · Verified in CAT Browser (200 OK) · Zero dead space across aspects
          </div>
        </div>
      </div>

      {/* Beat B (36..122): Hero Outro — never freezes, continuous starlight + shimmer + breathing */}
      <AbsoluteFill
        style={{
          display: 'flex',
          flexDirection: 'column',
          alignItems: 'center',
          justifyContent: 'center',
          opacity: interpolate(heroT, [0, 1], [0, 1]),
          transform: `scale(${interpolate(heroT, [0, 1], [0.92, 1])})`,
          paddingBottom: 150,
        }}
      >
        <div style={{display: 'flex', alignItems: 'flex-end', gap: 56}}>
          <div style={{transform: `translateY(${Math.sin(frame * 0.1) * -6}px)`}}>
            <PixelSprite
              sprite={getSprite('nova', frame % 28 < 14 ? 'happy' : 'stars')}
              size={184}
            />
          </div>
          <CatWordmark
            cell={34}
            fill={PALETTE.lavender}
            shadow="#3b2b63"
            accent={PALETTE.saffron}
            shimmerProgress={shimmer}
          />
          <div style={{transform: `translateY(${Math.sin(frame * 0.1 + 1.6) * -6}px)`}}>
            <PixelSprite
              sprite={getSprite('alex', frame % 28 < 14 ? 'stars' : 'happy')}
              size={184}
            />
          </div>
        </div>

        <div
          style={{
            fontFamily: FONT_DISPLAY,
            fontSize: 82,
            fontWeight: 800,
            color: PALETTE.ink,
            letterSpacing: -1.5,
            marginTop: 34,
          }}
        >
          Code. Research. <span style={{color: PALETTE.saffron}}>Ship.</span>
        </div>

        <div
          style={{
            display: 'flex',
            gap: 20,
            marginTop: 34,
            fontFamily: FONT_MONO,
            fontSize: 23,
          }}
        >
          {[
            'pip install cct-cli',
            'npm i -g @fomojiauth/catcli',
            'catx',
          ].map((cmd, idx) => {
            const ct = spring({frame: frame - (50 + idx * 4), fps, config: SPRING_HOP});
            return (
              <div
                key={cmd}
                style={{
                  padding: '16px 28px',
                  backgroundColor: idx === 2 ? PALETTE.saffron : '#222637',
                  color: idx === 2 ? '#12141c' : PALETTE.ink,
                  fontWeight: idx === 2 ? 800 : 600,
                  opacity: interpolate(ct, [0, 1], [0, 1]),
                  transform: `translateY(${interpolate(ct, [0, 1], [20, 0])}px)`,
                }}
              >
                {cmd}
              </div>
            );
          })}
        </div>

        <div
          style={{
            fontFamily: FONT_MONO,
            fontSize: 22,
            color: PALETTE.muted,
            marginTop: 30,
            letterSpacing: 1,
          }}
        >
          catx.vercel.app · {version}
        </div>
      </AbsoluteFill>
    </AbsoluteFill>
  );
};
