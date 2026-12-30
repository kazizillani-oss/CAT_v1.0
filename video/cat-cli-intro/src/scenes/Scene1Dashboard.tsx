import React from 'react';
import {AbsoluteFill, interpolate, random, spring, useCurrentFrame, useVideoConfig} from 'remotion';
import {NightTerrain, PixelSprite, getSprite} from '../PixelArt';
import {EASE_IN, EASE_OUT, FONT_DISPLAY, FONT_MONO, PALETTE, SPRING_HERO, SPRING_HOP} from '../theme';

// Real hollow double-line ASCII-box CAT wordmark matching CAT CLI screenshots (Images 1 & 2)
const CatOutlineLogo: React.FC<{
  topColor: string;
  bottomColor: string;
  strokeWidth?: number;
  width?: number;
  shimmer?: number;
}> = ({topColor, bottomColor, strokeWidth = 5, width = 370}) => {
  const gradId = `cat-out-${topColor.replace('#', '')}`;
  return (
    <svg width={width} height={Math.round(width * 0.36)} viewBox="0 0 380 136" style={{display: 'block'}}>
      <defs>
        <linearGradient id={gradId} x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stopColor={topColor} />
          <stop offset="100%" stopColor={bottomColor} />
        </linearGradient>
      </defs>
      {/* Crisp double-line box-drawing silhouette matching the real dashboard */}
      <g fill="none" stroke={`url(#${gradId})`} strokeWidth={strokeWidth} strokeLinejoin="miter">
        {/* C */}
        <path d="M98 16 H20 V116 H98 V92 H46 V40 H98 Z" />
        <path d="M108 26 H30 V126 H108" strokeWidth={2.5} opacity={0.85} />
        {/* A */}
        <path d="M138 116 V16 H218 V116 H190 V80 H166 V116 Z M166 56 H190 V40 H166 Z" />
        <path d="M228 26 V126 H200 V90" strokeWidth={2.5} opacity={0.85} />
        {/* T */}
        <path d="M258 16 H356 V40 H322 V116 H292 V40 H258 Z" />
        <path d="M366 26 V50 H332 V126 H302" strokeWidth={2.5} opacity={0.85} />
      </g>
    </svg>
  );
};

// Shaded pixel crescent moon matching real dashboard screenshot
const ShadedMoon: React.FC<{size?: number}> = ({size = 118}) => {
  const rows = [
    '   11122   ',
    '  1112233  ',
    ' 1112223   ',
    ' 11122     ',
    ' 111222    ',
    ' 111122233 ',
    '  11112233 ',
    '   111223  ',
    '     233   ',
  ];
  const pal: Record<string, string> = {'1': '#f4f6fc', '2': '#c4cada', '3': '#7c8499'};
  return (
    <svg width={size} height={size * 0.85} viewBox="0 0 11 9" shapeRendering="crispEdges">
      {rows.map((r, y) =>
        [...r].map((c, x) =>
          c === ' ' ? null : <rect key={`${x}-${y}`} x={x} y={y} width={1.04} height={1.04} fill={pal[c]} />
        )
      )}
    </svg>
  );
};

export const Scene1Dashboard: React.FC = () => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();

  // Live theme switch from Qala Blue (WORK / Notebook) -> Alex Saffron (START / Alex) around frame 58!
  const isAlex = frame >= 58;
  const accent = isAlex ? '#f5b82e' : '#7aa2f7';
  const accentEnd = isAlex ? '#ff8c00' : '#a7c5ff';
  const wordmarkTop = isAlex ? '#facc15' : '#7aa2f7';
  const wordmarkBot = isAlex ? '#f59e0b' : '#93b4ff';
  const kittyName = isAlex ? 'Alex' : 'Qala';
  const kittyIcon = isAlex ? '🔨' : '🧬';
  const kittySprite = isAlex ? 'alex' : 'notebook';
  const centerWord = isAlex ? 'START' : 'WORK';
  const centerSub = isAlex ? "Let's get started." : 'Back to work.';
  const centerLabel = isAlex ? 'Alex · 12:35 PM' : 'Notebook · 12:34 PM';

  // Mascot walks smoothly in beside the hollow CAT logo
  const walkT = interpolate(frame, [0, 34], [0, 1], {
    extrapolateLeft: 'clamp',
    extrapolateRight: 'clamp',
    easing: EASE_OUT,
  });
  const mascotX = interpolate(walkT, [0, 1], [140, 610]);
  const walkBob = frame < 34 ? Math.abs(Math.sin(frame * 0.45)) * -12 : Math.sin(frame * 0.09) * -3;
  const switchPop = spring({frame: frame - 58, fps, config: SPRING_HOP});

  const enterT = spring({frame, fps, config: SPRING_HERO});
  const exitT = interpolate(frame, [118, 132], [1, 0], {
    extrapolateLeft: 'clamp',
    extrapolateRight: 'clamp',
    easing: EASE_IN,
  });

  // Subtle camera push into dashboard right before cut to Scene 2
  const zoom = interpolate(frame, [0, 114, 132], [1.04, 1.0, 1.12], {
    extrapolateLeft: 'clamp',
    extrapolateRight: 'clamp',
    easing: EASE_OUT,
  });

  return (
    <AbsoluteFill style={{backgroundColor: '#1b1d28', opacity: exitT, overflow: 'hidden'}}>
      <AbsoluteFill style={{transform: `scale(${zoom})`, transformOrigin: '50% 42%'}}>
        {/* REAL TOP HEADER BAR (matching Images 1 & 2) */}
        <div
          style={{
            position: 'absolute',
            left: 28,
            right: 28,
            top: 22,
            height: 68,
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'space-between',
            zIndex: 5,
          }}
        >
          <div style={{display: 'flex', alignItems: 'center', gap: 22}}>
            <div
              style={{
                width: 68,
                height: 64,
                backgroundColor: '#212432',
                border: '2px solid #3c425c',
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'center',
                color: '#d8dce8',
                fontSize: 28,
                fontFamily: FONT_MONO,
              }}
            >
              ≡
            </div>
            <div style={{fontFamily: FONT_MONO, fontSize: 26, fontWeight: 700, color: accent}}>
              ⬡ CAT
            </div>
          </div>

          <div
            style={{
              padding: '16px 40px',
              backgroundColor: '#202332',
              border: '2px solid #3e4560',
              fontFamily: FONT_MONO,
              fontSize: 24,
              fontWeight: 700,
              color: '#e6e9f2',
            }}
          >
            ◷  Ask Every Time
          </div>

          <div
            style={{
              padding: '16px 34px',
              backgroundColor: '#202332',
              border: '2px solid #3e4560',
              fontFamily: FONT_MONO,
              fontSize: 24,
              fontWeight: 700,
              color: '#f1f3f8',
            }}
          >
            <span style={{color: PALETTE.saffron, marginRight: 10}}>■</span>ADMIN
          </div>
        </div>

        {/* REAL TAB BAR (▸ ✎ ✕ · o New Chat × +) */}
        <div
          style={{
            position: 'absolute',
            left: 28,
            right: 28,
            top: 98,
            height: 44,
            display: 'flex',
            alignItems: 'center',
            gap: 24,
            fontFamily: FONT_MONO,
            fontSize: 22,
            zIndex: 5,
          }}
        >
          <span style={{color: accent}}>▸</span>
          <span style={{color: '#f5b82e'}}>✎</span>
          <span style={{color: '#f472b6'}}>✕</span>
          <div
            style={{
              padding: '4px 24px',
              backgroundColor: isAlex ? 'rgba(245,184,46,0.22)' : 'rgba(122,162,247,0.22)',
              color: accent,
              fontWeight: 700,
            }}
          >
            ◦ New Chat
          </div>
          <span style={{color: accent}}>×</span>
          <span style={{color: accent, fontWeight: 700}}>+</span>
        </div>

        {/* REAL HERO SKY + TERRAIN (clipped cleanly with left/right/bottom fade!) */}
        <div
          style={{
            position: 'absolute',
            left: 28,
            right: 28,
            top: 146,
            height: 618,
            overflow: 'hidden',
            WebkitMaskImage:
              'linear-gradient(90deg, rgba(0,0,0,0) 0%, #000 5%, #000 95%, rgba(0,0,0,0) 100%)',
            maskImage:
              'linear-gradient(90deg, rgba(0,0,0,0) 0%, #000 5%, #000 95%, rgba(0,0,0,0) 100%)',
          }}
        >
          <NightTerrain frame={frame} horizonY={232} showTree showMoon={false} showDirt />

          {/* Shaded real crescent moon (top right) */}
          <div style={{position: 'absolute', right: 86, top: 64}}>
            <ShadedMoon size={122} />
          </div>

          {/* Walking dirt puffs */}
          {frame < 34 &&
            Array.from({length: 5}, (_, i) => {
              const p = ((frame * 2 + i * 6) % 16) / 16;
              return (
                <div
                  key={i}
                  style={{
                    position: 'absolute',
                    left: mascotX - 20 - p * 70 - i * 8,
                    top: 214 - p * 22 - random(`dd-${i}`) * 10,
                    width: 8,
                    height: 8,
                    backgroundColor: PALETTE.dirtA,
                    opacity: (1 - p) * 0.5,
                  }}
                />
              );
            })}

          {/* Real pixel Kitty mascot (morphs Qala -> Alex live!) */}
          <div
            style={{
              position: 'absolute',
              left: mascotX,
              top: 72 + walkBob,
              transform: `scale(${isAlex ? interpolate(switchPop, [0, 1], [0.85, 1]) : 1})`,
              transformOrigin: '50% 100%',
            }}
          >
            <PixelSprite
              sprite={getSprite(kittySprite, frame < 34 ? 'right' : 'happy')}
              size={158}
            />
          </div>

          {/* Real Hollow Outline CAT Wordmark */}
          <div
            style={{
              position: 'absolute',
              left: 815,
              top: 64,
              transform: `scale(${interpolate(enterT, [0, 1], [0.9, 1])})`,
            }}
          >
            <CatOutlineLogo topColor={wordmarkTop} bottomColor={wordmarkBot} width={410} />
          </div>

          {/* AI STATUS RIBBON directly over pixel dirt */}
          <div
            style={{
              position: 'absolute',
              left: 0,
              right: 0,
              top: 274,
              display: 'flex',
              justifyContent: 'center',
              fontFamily: FONT_MONO,
              fontSize: 22,
              gap: 12,
              alignItems: 'center',
            }}
          >
            <span style={{color: '#4ade80'}}>●</span>
            <span style={{color: '#f5b82e', fontWeight: 700}}>AI STATUS</span>
            <span style={{color: '#9aa1b4'}}>—</span>
            <span style={{color: '#f1f3f8', fontWeight: 700}}>
              kilo-free nvidia/nemotron-3-nano-omni-30b-a3b-reasoning:free
            </span>
            <span style={{color: '#4ee6d4', fontWeight: 700}}>· Ready</span>
          </div>

          {/* 4 Borderless Faded Quick Buttons over brown pixel dirt */}
          <div
            style={{
              position: 'absolute',
              left: 220,
              right: 220,
              top: 326,
              display: 'grid',
              gridTemplateColumns: 'repeat(4, 1fr)',
              gap: 44,
            }}
          >
            {[
              {icon: '■', label: 'Open', ic: '#f5b82e'},
              {icon: '▪', label: 'New Chat', ic: '#f472b6'},
              {icon: '◔', label: 'Settings', ic: '#cbd5e1'},
              {icon: '▤', label: 'Docs', ic: '#7aa2f7'},
            ].map((b, i) => {
              const bt = spring({frame: frame - (12 + i * 3), fps, config: SPRING_HOP});
              return (
                <div
                  key={b.label}
                  style={{
                    height: 60,
                    backgroundColor: 'rgba(28,31,42,0.88)',
                    display: 'flex',
                    alignItems: 'center',
                    justifyContent: 'center',
                    gap: 12,
                    fontFamily: FONT_MONO,
                    fontSize: 22,
                    fontWeight: 700,
                    color: '#f1f3f8',
                    opacity: interpolate(bt, [0, 1], [0, 1]),
                    transform: `translateY(${interpolate(bt, [0, 1], [16, 0])}px)`,
                  }}
                >
                  <span style={{color: b.ic}}>{b.icon}</span>
                  <span>{b.label}</span>
                </div>
              );
            })}
          </div>

          {/* 3 Dark Cave Panels inside pixel stone */}
          <div
            style={{
              position: 'absolute',
              left: 56,
              right: 56,
              top: 410,
              display: 'grid',
              gridTemplateColumns: '1fr 1fr 1fr',
              gap: 42,
            }}
          >
            {/* Recent Projects */}
            <div
              style={{
                height: 170,
                padding: '16px 26px',
                backgroundColor: 'rgba(26,28,38,0.88)',
                fontFamily: FONT_MONO,
              }}
            >
              <div style={{textAlign: 'center', fontSize: 20, fontWeight: 700, color: accent, marginBottom: 12}}>
                Recent Projects
              </div>
              <div style={{fontSize: 21, color: '#e6e9f2', lineHeight: 1.55}}>
                <div><span style={{color: '#f5b82e'}}>■</span> -p</div>
                <div><span style={{color: '#f5b82e'}}>■</span> calc_terminal-OS</div>
              </div>
            </div>

            {/* Center CAT -> WORK / START */}
            <div
              style={{
                height: 170,
                padding: '14px 26px',
                backgroundColor: 'rgba(26,28,38,0.9)',
                fontFamily: FONT_MONO,
              }}
            >
              <div style={{textAlign: 'center', fontSize: 20, fontWeight: 700, color: accent}}>
                CAT
              </div>
              <div
                style={{
                  fontFamily: FONT_DISPLAY,
                  fontSize: 68,
                  fontWeight: 800,
                  letterSpacing: 8,
                  color: wordmarkTop,
                  lineHeight: 1.0,
                  marginTop: 2,
                }}
              >
                {centerWord}
              </div>
              <div style={{fontSize: 18, color: accent, marginTop: 6}}>
                /\_/\ {kittyIcon} {centerLabel}
              </div>
              <div style={{fontSize: 17, color: '#9aa1b4'}}>
                (o.o) {centerSub}
              </div>
            </div>

            {/* Project & Workspace */}
            <div
              style={{
                height: 170,
                padding: '16px 26px',
                backgroundColor: 'rgba(26,28,38,0.88)',
                fontFamily: FONT_MONO,
              }}
            >
              <div style={{textAlign: 'center', fontSize: 20, fontWeight: 700, color: accent, marginBottom: 12}}>
                Project & Workspace
              </div>
              <div style={{fontSize: 21, color: '#e6e9f2', lineHeight: 1.55}}>
                <div><span style={{color: '#f5b82e'}}>■</span> ADMIN</div>
                <div style={{color: '#9aa1b4'}}>2.5 GB+  ·  71 files</div>
              </div>
            </div>
          </div>

          {/* Soft bottom gradient fade into slate */}
          <div
            style={{
              position: 'absolute',
              left: 0,
              right: 0,
              bottom: 0,
              height: 70,
              background: 'linear-gradient(180deg, transparent 0%, #1b1d28 100%)',
            }}
          />
        </div>

        {/* REAL TALL-BEVEL COMPOSER (bottom, matching exact layout!) */}
        <div
          style={{
            position: 'absolute',
            left: 38,
            right: 38,
            top: 842,
            height: 162,
            backgroundColor: '#1b1d28',
            borderLeft: `6px solid ${accent}`,
            borderRight: `6px solid ${accent}`,
            borderTop: `2px solid ${accentEnd}`,
            borderBottom: `2px solid ${accent}`,
            display: 'flex',
            flexDirection: 'column',
            justifyContent: 'space-between',
          }}
        >
          <div
            style={{
              padding: '22px 26px',
              fontFamily: FONT_MONO,
              fontSize: 25,
              color: '#8f96aa',
              display: 'flex',
              alignItems: 'center',
            }}
          >
            <span style={{color: accent, fontWeight: 700, marginRight: 16}}>❯</span>
            <span
              style={{
                display: 'inline-block',
                width: 14,
                height: 28,
                backgroundColor: frame % 16 < 9 ? accent : 'transparent',
                marginRight: 2,
              }}
            />
            <span style={{fontStyle: 'italic', marginLeft: -16}}>Type a message...</span>
          </div>
          <div
            style={{
              height: 60,
              borderTop: '2px solid #2b2f42',
              padding: '0 22px',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'space-between',
              fontFamily: FONT_MONO,
              fontSize: 22,
            }}
          >
            <div style={{display: 'flex', alignItems: 'center', gap: 18}}>
              <span style={{color: '#cbd5e1'}}>📎</span>
              <span style={{color: accent, letterSpacing: 3, fontWeight: 800}}>||||</span>
              <span style={{color: accent, fontWeight: 700}}>{kittyIcon} {kittyName} ▾</span>
              <span style={{color: '#5a6178'}}>·</span>
              <span style={{color: '#767f99'}}>MODEL:</span>
              <span style={{color: '#9aa1b4'}}>kilo-free ·</span>
              <span style={{color: accent, fontWeight: 700}}>
                nvidia/nemotron-3-nano-omni-30b-a3b-reasoning:free
              </span>
            </div>
            <div style={{display: 'flex', alignItems: 'center', gap: 20}}>
              <span style={{color: '#9aa1b4'}}>Context OK</span>
              <div
                style={{
                  width: 58,
                  height: 30,
                  backgroundColor: '#363a4d',
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'flex-end',
                  paddingRight: 8,
                  fontSize: 16,
                  color: '#d8dce8',
                }}
              >
                ◉
              </div>
              <div
                style={{
                  width: 54,
                  height: 34,
                  backgroundColor: accent,
                  color: '#141620',
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'center',
                  fontWeight: 900,
                }}
              >
                ▸
              </div>
            </div>
          </div>
        </div>

        {/* REAL FOOTER STRIP (v1.0.5ab left, o UI  Tools right) */}
        <div
          style={{
            position: 'absolute',
            left: 34,
            right: 34,
            bottom: 22,
            display: 'flex',
            justifyContent: 'space-between',
            fontFamily: FONT_MONO,
            fontSize: 22,
            color: '#9aa1b4',
          }}
        >
          <span>v1.0.5ab</span>
          <span style={{color: accent, fontWeight: 700}}>◦ UI &nbsp;&nbsp;&nbsp;Tools</span>
        </div>
      </AbsoluteFill>
    </AbsoluteFill>
  );
};
