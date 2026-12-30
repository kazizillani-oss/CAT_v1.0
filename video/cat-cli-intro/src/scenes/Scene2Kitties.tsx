import React from 'react';
import {AbsoluteFill, interpolate, spring, useCurrentFrame, useVideoConfig} from 'remotion';
import {PixelSprite, getSprite} from '../PixelArt';
import {EASE_IN, EASE_OUT, FONT_DISPLAY, FONT_MONO, PALETTE, SPRING_HERO, SPRING_HOP, STAGGER} from '../theme';

const KITTIES = [
  {id: 'nova', name: 'Nova', role: 'Operator', acc: 'Crown', color: '#bb9af7'},
  {id: 'alex', name: 'Alex', role: 'Build & Debug', acc: 'Hardhat', color: '#facc15'},
  {id: 'plan', name: 'Mira', role: 'Plan', acc: 'Beret', color: '#34d399'},
  {id: 'research', name: 'Sage', role: 'Research', acc: 'Mortarboard', color: '#ff69b4'},
  {id: 'notebook', name: 'Qala', role: 'Science & LaTeX', acc: 'Bowtie', color: '#7aa2f7'},
  {id: 'vision', name: 'Vision', role: 'UI Inspect', acc: 'Goggles', color: '#f472b6'},
] as const;

const EXPR_CYCLE = ['happy', 'thinking_1', 'thinking_2', 'thinking_bulb', 'stars'];

export const Scene2Kitties: React.FC = () => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();

  const enterT = interpolate(frame, [0, 14], [0, 1], {
    extrapolateLeft: 'clamp',
    extrapolateRight: 'clamp',
    easing: EASE_OUT,
  });
  const exitT = interpolate(frame, [118, 132], [1, 0], {
    extrapolateLeft: 'clamp',
    extrapolateRight: 'clamp',
    easing: EASE_IN,
  });

  // Active Kitty spotlight snaps cleanly beneath the highlighted card (pixel-perfect alignment!)
  const activeIdx = Math.min(5, Math.floor(Math.max(0, frame - 14) / 16));
  const activeKitty = KITTIES[activeIdx];
  const cardW = (1920 - 192 - 24 * 5) / 6; // 268px exact
  const barStep = cardW + 24; // 292px exact
  const targetBarX = 96 + activeIdx * barStep;
  const expandT = interpolate(frame, [114, 132], [0, 1], {
    extrapolateLeft: 'clamp',
    extrapolateRight: 'clamp',
    easing: EASE_OUT,
  });
  const barLeft = interpolate(expandT, [0, 1], [targetBarX, 96]);
  const barWidth = interpolate(expandT, [0, 1], [cardW, 1728]);

  return (
    <AbsoluteFill
      style={{
        backgroundColor: PALETTE.sky,
        opacity: enterT * exitT,
        overflow: 'hidden',
      }}
    >
      {/* Subtle cave-grid horizon texture */}
      <div
        style={{
          position: 'absolute',
          left: 0,
          right: 0,
          top: 760,
          bottom: 0,
          backgroundColor: PALETTE.cave,
          borderTop: `4px solid ${activeKitty.color}`,
        }}
      />

      {/* Giant editorial headline */}
      <div
        style={{
          position: 'absolute',
          left: 96,
          top: 78,
          right: 96,
          display: 'flex',
          alignItems: 'baseline',
          justifyContent: 'space-between',
        }}
      >
        <div
          style={{
            fontFamily: FONT_DISPLAY,
            fontSize: 108,
            fontWeight: 800,
            color: PALETTE.ink,
            letterSpacing: -2.5,
            lineHeight: 0.96,
            transform: `translateY(${interpolate(frame, [0, 18], [40, 0], {
              extrapolateLeft: 'clamp',
              extrapolateRight: 'clamp',
              easing: EASE_OUT,
            })}px)`,
          }}
        >
          Meet the <span style={{color: activeKitty.color}}>Kitties.</span>
        </div>
        <div
          style={{
            fontFamily: FONT_MONO,
            fontSize: 24,
            color: PALETTE.muted,
          }}
        >
          {activeKitty.name} · {activeKitty.role}
        </div>
      </div>

      {/* 6 Real Pixel-Art Kitties stage filling 88% width */}
      <div
        style={{
          position: 'absolute',
          left: 96,
          right: 96,
          top: 290,
          display: 'grid',
          gridTemplateColumns: 'repeat(6, 1fr)',
          gap: 24,
        }}
      >
        {KITTIES.map((k, idx) => {
          const sp = spring({frame: frame - (6 + idx * STAGGER), fps, config: SPRING_HOP});
          const isActive = idx === activeIdx;
          const exprIdx = Math.floor((frame + idx * 7) / 10) % EXPR_CYCLE.length;
          const pose = isActive ? EXPR_CYCLE[exprIdx] : frame % 32 < 16 ? 'happy' : 'center';
          const hopY = isActive ? Math.abs(Math.sin(frame * 0.24)) * -20 : Math.sin(frame * 0.1 + idx) * -6;
          const scale = isActive ? 1.07 : 0.96;

          return (
            <div
              key={k.id}
              style={{
                height: 430,
                backgroundColor: isActive ? '#262a3a' : PALETTE.surface,
                borderTop: `6px solid ${isActive ? k.color : 'rgba(255,255,255,0.08)'}`,
                borderBottom: `4px solid ${isActive ? k.color : 'rgba(0,0,0,0.4)'}`,
                display: 'flex',
                flexDirection: 'column',
                alignItems: 'center',
                justifyContent: 'space-between',
                padding: '28px 14px 26px',
                opacity: interpolate(sp, [0, 1], [0, 1]),
                transform: `translateY(${interpolate(sp, [0, 1], [90, 0])}px) scale(${scale})`,
              }}
            >
              {/* Animated expression pill */}
              <div
                style={{
                  fontFamily: FONT_MONO,
                  fontSize: 15,
                  color: isActive ? k.color : PALETTE.faint,
                  letterSpacing: 1.2,
                  textTransform: 'uppercase',
                  fontWeight: 700,
                }}
              >
                {k.acc}
              </div>

              {/* REAL pixel sprite from cat_sprites_sheet.py */}
              <div style={{transform: `translateY(${hopY}px)`}}>
                <PixelSprite sprite={getSprite(k.id, pose)} size={196} />
              </div>

              <div style={{textAlign: 'center'}}>
                <div
                  style={{
                    fontFamily: FONT_DISPLAY,
                    fontSize: 38,
                    fontWeight: 800,
                    color: isActive ? PALETTE.ink : '#cfd4e3',
                    lineHeight: 1.05,
                  }}
                >
                  {k.name}
                </div>
                <div
                  style={{
                    fontFamily: FONT_MONO,
                    fontSize: 18,
                    color: isActive ? k.color : PALETTE.muted,
                    marginTop: 6,
                  }}
                >
                  {k.role}
                </div>
              </div>
            </div>
          );
        })}
      </div>

      {/* Gliding saffron underline bar — snaps beneath active card then morphs into Scene 3 */}
      <div
        style={{
          position: 'absolute',
          left: barLeft,
          top: 794,
          width: barWidth,
          height: 10,
          backgroundColor: activeKitty.color,
        }}
      />

      {/* Bottom micro-strip: 3 factual capabilities */}
      <div
        style={{
          position: 'absolute',
          left: 96,
          right: 96,
          bottom: 92,
          display: 'flex',
          justifyContent: 'space-between',
          alignItems: 'center',
          fontFamily: FONT_MONO,
          fontSize: 26,
          color: PALETTE.ink,
          opacity: interpolate(
            spring({frame: frame - 24, fps, config: SPRING_HERO}),
            [0, 1],
            [0, 1]
          ),
        }}
      >
        <span>Custom skin tones</span>
        <span style={{color: PALETTE.saffron}}>Animated thinking</span>
        <span>Multi-agent collaboration</span>
      </div>
    </AbsoluteFill>
  );
};
