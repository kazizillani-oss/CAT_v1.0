import React from 'react';
import {AbsoluteFill, Img, interpolate, spring, staticFile, useCurrentFrame, useVideoConfig} from 'remotion';
import {EASE_IN, EASE_OUT, FONT_DISPLAY, FONT_MONO, SPRING_HERO, SPRING_HOP} from '../theme';

const QUICK_TILES_TOP = [
  {icon: '⚡', title: 'CAT Docs', sub: 'Docs & Web Portal', color: '#ff8c00'},
  {icon: '🔒', title: 'Fomoji Portal', sub: 'Auth & Passkeys', color: '#f5b82e'},
  {icon: '📖', title: 'CAT Manual', sub: 'CLI Docs & Guide', color: '#7aa2f7'},
];
const QUICK_TILES_BOT = [
  {icon: '⚙', title: 'Settings', sub: 'Browser & System', color: '#cbd5e1'},
  {icon: '○', title: 'New Window', sub: 'Open Blank Tab', color: '#e6e9f2'},
];

export const Scene3Browser: React.FC = () => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();

  const enterT = spring({frame, fps, config: SPRING_HERO});
  const exitT = interpolate(frame, [116, 130], [1, 0], {
    extrapolateLeft: 'clamp',
    extrapolateRight: 'clamp',
    easing: EASE_IN,
  });

  // Subtle living Ken Burns drift on the REAL CAT Browser glowing cat-ear wallpaper
  const bgScale = interpolate(frame, [0, 130], [1.0, 1.05], {
    extrapolateLeft: 'clamp',
    extrapolateRight: 'clamp',
  });

  // Live typing inside the centered Google / URL search bar
  const typed = 'catx.vercel.app'.slice(0, Math.max(0, Math.floor((frame - 48) * 0.8)));

  // Smooth cursor glides to highlight Fomoji Portal card cleanly
  const cursorHoverFomoji = frame >= 64 && frame <= 104;
  const curX = interpolate(frame, [26, 68, 108], [1340, 985, 1660], {
    extrapolateLeft: 'clamp',
    extrapolateRight: 'clamp',
    easing: EASE_OUT,
  });
  const curY = interpolate(frame, [26, 68, 108], [760, 560, 48], {
    extrapolateLeft: 'clamp',
    extrapolateRight: 'clamp',
    easing: EASE_OUT,
  });

  return (
    <AbsoluteFill
      style={{
        backgroundColor: '#070b14',
        opacity: exitT,
        overflow: 'hidden',
      }}
    >
      {/* 100% REAL CAT BROWSER WALLPAPER (midnight obsidian + glowing amber/blue cat-ear light arcs!) */}
      <Img
        src={staticFile('cat_browser_wallpaper.png')}
        style={{
          position: 'absolute',
          inset: 0,
          width: '100%',
          height: '100%',
          objectFit: 'cover',
          transform: `scale(${bgScale})`,
        }}
      />

      {/* REAL TOP PILL CHROME BAR (exact match to Image 3!) */}
      <div
        style={{
          position: 'absolute',
          left: 0,
          right: 0,
          top: 0,
          height: 68,
          padding: '0 26px',
          backgroundColor: 'rgba(12, 16, 28, 0.86)',
          borderBottom: '1px solid rgba(255,255,255,0.08)',
          display: 'flex',
          alignItems: 'center',
          gap: 16,
          transform: `translateY(${interpolate(enterT, [0, 1], [-68, 0])}px)`,
        }}
      >
        {/* macOS-style traffic dots */}
        <div style={{display: 'flex', gap: 11, marginRight: 8}}>
          {['#ff5f57', '#febc2e', '#28c840'].map((c) => (
            <div key={c} style={{width: 17, height: 17, borderRadius: 99, backgroundColor: c}} />
          ))}
        </div>

        {/* [cat_browser.png] CAT pill */}
        <div
          style={{
            height: 44,
            padding: '0 18px 0 10px',
            borderRadius: 99,
            backgroundColor: 'rgba(30, 38, 60, 0.92)',
            border: '1px solid rgba(126, 180, 255, 0.25)',
            display: 'flex',
            alignItems: 'center',
            gap: 10,
            fontFamily: FONT_DISPLAY,
            fontSize: 20,
            fontWeight: 700,
            color: '#f1f3f8',
          }}
        >
          <Img src={staticFile('cat_browser.png')} style={{width: 28, height: 28, borderRadius: 6}} />
          <span>CAT</span>
        </div>

        {/* Circular Back / Forward buttons */}
        {['◀', '▶'].map((sym) => (
          <div
            key={sym}
            style={{
              width: 44,
              height: 44,
              borderRadius: 99,
              backgroundColor: 'rgba(28, 35, 54, 0.88)',
              border: '1px solid rgba(255,255,255,0.1)',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              color: '#cbd5e1',
              fontSize: 16,
            }}
          >
            {sym}
          </div>
        ))}

        {/* Full rounded capsule address bar */}
        <div
          style={{
            flex: 1,
            height: 44,
            borderRadius: 99,
            padding: '0 22px',
            backgroundColor: 'rgba(22, 27, 42, 0.9)',
            border: '1px solid rgba(255,255,255,0.12)',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'space-between',
            fontFamily: FONT_DISPLAY,
            fontSize: 20,
            color: '#9aa4ba',
          }}
        >
          <span>◐ &nbsp;Search Google or enter address</span>
          <span style={{color: '#cbd5e1', fontSize: 22}}>↻</span>
        </div>

        {/* Active Tab Pill */}
        <div
          style={{
            height: 42,
            padding: '0 20px',
            borderRadius: 99,
            backgroundColor: 'rgba(38, 45, 66, 0.92)',
            border: '1px solid rgba(255,255,255,0.14)',
            display: 'flex',
            alignItems: 'center',
            gap: 18,
            fontFamily: FONT_DISPLAY,
            fontSize: 19,
            fontWeight: 600,
            color: '#f1f3f8',
          }}
        >
          <span>New Tab</span>
          <span style={{color: '#9aa4ba'}}>×</span>
        </div>

        {/* Tabs pill */}
        <div
          style={{
            height: 42,
            padding: '0 20px',
            borderRadius: 99,
            backgroundColor: 'rgba(30, 36, 54, 0.9)',
            border: '1px solid rgba(255,255,255,0.12)',
            display: 'flex',
            alignItems: 'center',
            gap: 8,
            fontFamily: FONT_DISPLAY,
            fontSize: 19,
            fontWeight: 600,
            color: '#f1f3f8',
          }}
        >
          <span>⊞</span>
          <span>Tabs</span>
        </div>

        {/* + circle */}
        <div
          style={{
            width: 42,
            height: 42,
            borderRadius: 99,
            backgroundColor: 'rgba(30, 36, 54, 0.9)',
            border: '1px solid rgba(255,255,255,0.12)',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            color: '#f1f3f8',
            fontSize: 26,
          }}
        >
          +
        </div>

        {/* Agent pill */}
        <div
          style={{
            height: 42,
            padding: '0 24px',
            borderRadius: 99,
            backgroundColor: frame > 88 ? '#f5b82e' : 'rgba(30, 36, 54, 0.9)',
            border: '1px solid rgba(255,255,255,0.12)',
            display: 'flex',
            alignItems: 'center',
            fontFamily: FONT_DISPLAY,
            fontSize: 19,
            fontWeight: 700,
            color: frame > 88 ? '#111520' : '#f1f3f8',
          }}
        >
          Agent
        </div>
      </div>

      {/* CENTERED REAL CAT BROWSER HOME PAGE (exact match to Image 3!) */}
      <AbsoluteFill
        style={{
          display: 'flex',
          flexDirection: 'column',
          alignItems: 'center',
          justifyContent: 'center',
          paddingTop: 56,
        }}
      >
        {/* Real app icon */}
        <Img
          src={staticFile('cat_browser.png')}
          style={{
            width: 112,
            height: 112,
            borderRadius: 24,
            objectFit: 'contain',
            transform: `scale(${interpolate(enterT, [0, 1], [0.7, 1])})`,
          }}
        />

        {/* Real wide-spaced sky-blue C A T wordmark */}
        <div
          style={{
            fontFamily: FONT_DISPLAY,
            fontSize: 88,
            fontWeight: 900,
            letterSpacing: 34,
            paddingLeft: 34,
            color: '#7fb5ff',
            marginTop: 20,
            lineHeight: 1.0,
            opacity: interpolate(enterT, [0, 1], [0, 1]),
          }}
        >
          CAT
        </div>
        <div
          style={{
            fontFamily: FONT_DISPLAY,
            fontSize: 21,
            fontWeight: 600,
            letterSpacing: 16,
            paddingLeft: 16,
            color: '#9aa4ba',
            marginTop: 12,
          }}
        >
          BROWSER
        </div>

        {/* Golden-rimmed capability capsule */}
        <div
          style={{
            marginTop: 24,
            padding: '10px 30px',
            borderRadius: 99,
            backgroundColor: 'rgba(18, 22, 34, 0.85)',
            border: '1.5px solid rgba(245, 184, 46, 0.45)',
            fontFamily: FONT_MONO,
            fontSize: 16,
            fontWeight: 700,
            letterSpacing: 1.6,
            color: '#f5b82e',
          }}
        >
          OS-NATIVE WEBVIEW · ZERO EXTENSIONS · HARDWARE VIDEO · AGENT POOL
        </div>

        {/* Wide rounded Search Bar */}
        <div
          style={{
            marginTop: 34,
            width: 960,
            height: 70,
            borderRadius: 99,
            padding: '0 32px',
            backgroundColor: 'rgba(20, 26, 40, 0.88)',
            border: '1.5px solid rgba(255,255,255,0.16)',
            display: 'flex',
            alignItems: 'center',
            gap: 18,
            fontFamily: FONT_DISPLAY,
            fontSize: 24,
            color: typed ? '#f1f3f8' : '#8b95ab',
          }}
        >
          <span style={{fontSize: 26}}>🔍</span>
          <span>
            {typed || 'Search with Google or enter URL (e.g. catx.vercel.app, github.com)...'}
          </span>
          {typed && (
            <span
              style={{
                width: 3,
                height: 28,
                backgroundColor: frame % 16 < 9 ? '#f5b82e' : 'transparent',
                marginLeft: -10,
              }}
            />
          )}
        </div>

        {/* Exact 3-over-2 Quick-Link Tiles */}
        <div
          style={{
            marginTop: 38,
            display: 'grid',
            gridTemplateColumns: 'repeat(3, 326px)',
            gap: 20,
          }}
        >
          {QUICK_TILES_TOP.map((tile, i) => {
            const sp = spring({frame: frame - (16 + i * 3), fps, config: SPRING_HOP});
            const isHover = i === 1 && cursorHoverFomoji;
            return (
              <div
                key={tile.title}
                style={{
                  height: 120,
                  padding: '22px 26px',
                  borderRadius: 20,
                  backgroundColor: isHover ? 'rgba(30, 38, 58, 0.94)' : 'rgba(18, 24, 38, 0.82)',
                  border: `1.5px solid ${isHover ? '#f5b82e' : 'rgba(255,255,255,0.12)'}`,
                  display: 'flex',
                  flexDirection: 'column',
                  justifyContent: 'space-between',
                  opacity: interpolate(sp, [0, 1], [0, 1]),
                  transform: `translateY(${interpolate(sp, [0, 1], [26, 0]) + (isHover ? -6 : 0)}px)`,
                }}
              >
                <div style={{fontSize: 22, color: tile.color}}>{tile.icon}</div>
                <div>
                  <div style={{fontFamily: FONT_DISPLAY, fontSize: 23, fontWeight: 700, color: '#f1f3f8'}}>
                    {tile.title}
                  </div>
                  <div style={{fontFamily: FONT_DISPLAY, fontSize: 17, color: '#8b95ab', marginTop: 2}}>
                    {tile.sub}
                  </div>
                </div>
              </div>
            );
          })}
        </div>
        <div
          style={{
            marginTop: 20,
            display: 'grid',
            gridTemplateColumns: 'repeat(2, 326px)',
            gap: 20,
          }}
        >
          {QUICK_TILES_BOT.map((tile, i) => {
            const sp = spring({frame: frame - (26 + i * 3), fps, config: SPRING_HOP});
            return (
              <div
                key={tile.title}
                style={{
                  height: 120,
                  padding: '22px 26px',
                  borderRadius: 20,
                  backgroundColor: 'rgba(18, 24, 38, 0.82)',
                  border: '1.5px solid rgba(255,255,255,0.12)',
                  display: 'flex',
                  flexDirection: 'column',
                  justifyContent: 'space-between',
                  opacity: interpolate(sp, [0, 1], [0, 1]),
                  transform: `translateY(${interpolate(sp, [0, 1], [26, 0])}px)`,
                }}
              >
                <div style={{fontSize: 22, color: tile.color}}>{tile.icon}</div>
                <div>
                  <div style={{fontFamily: FONT_DISPLAY, fontSize: 23, fontWeight: 700, color: '#f1f3f8'}}>
                    {tile.title}
                  </div>
                  <div style={{fontFamily: FONT_DISPLAY, fontSize: 17, color: '#8b95ab', marginTop: 2}}>
                    {tile.sub}
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      </AbsoluteFill>

      {/* Clean gliding agent cursor */}
      <div
        style={{
          position: 'absolute',
          left: curX,
          top: curY,
          pointerEvents: 'none',
          opacity: interpolate(frame, [24, 34, 112, 120], [0, 1, 1, 0], {
            extrapolateLeft: 'clamp',
            extrapolateRight: 'clamp',
          }),
        }}
      >
        <svg width={28} height={32} viewBox="0 0 24 28">
          <path d="M2 2 L20 14 L12 16 L8 25 Z" fill="#f5b82e" stroke="#0d1018" strokeWidth={2} />
        </svg>
      </div>
    </AbsoluteFill>
  );
};
