import React from 'react';
import {random, interpolate} from 'remotion';
import spritesData from './sprites.json';
import {PALETTE} from './theme';

export type SpriteMap = {pal: Record<string, string>; rows: string[]};

export const getSprite = (
  kind: 'base' | 'nova' | 'alex' | 'plan' | 'research' | 'notebook' | 'vision',
  pose: string
): SpriteMap => {
  if (kind === 'base') {
    const b = spritesData.base as Record<string, SpriteMap>;
    return b[pose] || b.happy;
  }
  const v = (spritesData.variants as Record<string, Record<string, unknown>>)[kind];
  if (!v) return (spritesData.base as Record<string, SpriteMap>).happy;
  return (v[pose] as SpriteMap) || (v.happy as SpriteMap);
};

export const PixelSprite: React.FC<{
  sprite: SpriteMap;
  size: number;
  monochrome?: boolean;
  flipX?: boolean;
  style?: React.CSSProperties;
}> = ({sprite, size, monochrome = false, flipX = false, style}) => {
  const h = sprite.rows.length;
  const w = sprite.rows[0]?.length || 12;
  const rects: React.ReactNode[] = [];
  for (let y = 0; y < h; y++) {
    const row = sprite.rows[y];
    for (let x = 0; x < row.length; x++) {
      const ch = row[x];
      if (ch === ' ') continue;
      let col = sprite.pal[ch];
      if (!col) continue;
      if (monochrome) {
        const r = parseInt(col.slice(1, 3), 16);
        const g = parseInt(col.slice(3, 5), 16);
        const b = parseInt(col.slice(5, 7), 16);
        const lum = Math.round(0.299 * r + 0.587 * g + 0.114 * b);
        const hi = Math.min(242, Math.max(20, Math.round(lum * 1.02)));
        col = `rgb(${hi},${hi},${Math.min(248, hi + 4)})`;
      }
      rects.push(
        <rect key={`${x}-${y}`} x={x} y={y} width={1.03} height={1.03} fill={col} />
      );
    }
  }
  return (
    <svg
      width={size}
      height={(size * h) / w}
      viewBox={`0 0 ${w} ${h}`}
      shapeRendering="crispEdges"
      style={{
        display: 'block',
        transform: flipX ? 'scaleX(-1)' : undefined,
        ...style,
      }}
    >
      {rects}
    </svg>
  );
};

// Crisp block-pixel CAT wordmark (5×7 glyphs with bevel shadow matching CAT CLI dashboard)
const GLYPHS: Record<string, string[]> = {
  C: [
    '011110',
    '111111',
    '110000',
    '110000',
    '110000',
    '111111',
    '011110',
  ],
  A: [
    '011110',
    '111111',
    '110011',
    '111111',
    '111111',
    '110011',
    '110011',
  ],
  T: [
    '111111',
    '111111',
    '001100',
    '001100',
    '001100',
    '001100',
    '001100',
  ],
};

export const CatWordmark: React.FC<{
  cell?: number;
  fill?: string;
  shadow?: string;
  accent?: string;
  shimmerProgress?: number; // 0..1 diagonal highlight sweep
  style?: React.CSSProperties;
}> = ({
  cell = 26,
  fill = PALETTE.lavender,
  shadow = '#3c2a66',
  accent = PALETTE.saffron,
  shimmerProgress = -1,
  style,
}) => {
  const letters = ['C', 'A', 'T'];
  const gap = 1.6;
  const gw = 6;
  const gh = 7;
  const totalW = letters.length * gw + (letters.length - 1) * gap + 0.6;
  const totalH = gh + 0.6;
  const sweepX = shimmerProgress >= 0 ? -4 + shimmerProgress * (totalW + 10) : -999;

  return (
    <svg
      width={totalW * cell}
      height={totalH * cell}
      viewBox={`0 0 ${totalW} ${totalH}`}
      shapeRendering="crispEdges"
      style={{display: 'block', ...style}}
    >
      {letters.map((ch, li) => {
        const ox = li * (gw + gap);
        const rows = GLYPHS[ch];
        return rows.map((row, ry) =>
          [...row].map((px, rx) => {
            if (px !== '1') return null;
            const gx = ox + rx;
            const dist = Math.abs(gx + ry * 0.45 - sweepX);
            const lit = shimmerProgress >= 0 && dist < 1.3;
            return (
              <React.Fragment key={`${li}-${rx}-${ry}`}>
                <rect x={gx + 0.36} y={ry + 0.42} width={1.02} height={1.02} fill={shadow} />
                <rect
                  x={gx}
                  y={ry}
                  width={1.02}
                  height={1.02}
                  fill={lit ? accent : fill}
                />
              </React.Fragment>
            );
          })
        );
      })}
    </svg>
  );
};

// Pixel tree (green lush canopy for dashboard, leafless monochrome silhouette for desert auth)
export const PixelTree: React.FC<{
  scale?: number;
  monochrome?: boolean;
  style?: React.CSSProperties;
}> = ({scale = 18, monochrome = false, style}) => {
  const leafRows = [
    '   11111   ',
    '  1122211  ',
    ' 122232221 ',
    '11223332211',
    '12222222221',
    ' 112222211 ',
    '   33443   ',
    '    44     ',
    '    45     ',
    '    45     ',
    '    45     ',
    '   4454    ',
  ];
  const bareRows = [
    ' 1       1 ',
    '  1  1  1  ',
    '   1 1 1   ',
    ' 1  111  1 ',
    '  11 1 11  ',
    '    111    ',
    '    22     ',
    '    23     ',
    '    23     ',
    '    23     ',
    '   2232    ',
    '  222322   ',
  ];
  const rows = monochrome ? bareRows : leafRows;
  const pal: Record<string, string> = monochrome
    ? {'1': '#5c6173', '2': '#454958', '3': '#2c2f3b'}
    : {'1': '#2d7c46', '2': '#45a85f', '3': '#67d47f', '4': '#6b4326', '5': '#472c18'};
  return (
    <svg
      width={11 * scale}
      height={12 * scale}
      viewBox="0 0 11 12"
      shapeRendering="crispEdges"
      style={{display: 'block', ...style}}
    >
      {rows.map((r, y) =>
        [...r].map((c, x) =>
          c === ' ' ? null : (
            <rect key={`${x}-${y}`} x={x} y={y} width={1.03} height={1.03} fill={pal[c]} />
          )
        )
      )}
    </svg>
  );
};

// Pixel crescent moon
export const PixelMoon: React.FC<{
  size?: number;
  color?: string;
  cutColor?: string;
  style?: React.CSSProperties;
}> = ({size = 120, color = '#e9ecf5', cutColor = PALETTE.sky, style}) => (
  <svg
    width={size}
    height={size}
    viewBox="0 0 10 10"
    shapeRendering="crispEdges"
    style={{display: 'block', ...style}}
  >
    {[
      '  11111   ',
      ' 1111122  ',
      '111122222 ',
      '1112222222',
      '1112222222',
      '1112222222',
      '1111222222',
      ' 11111112 ',
      '  111111  ',
    ].map((r, y) =>
      [...r].map((c, x) =>
        c === ' ' || (c === '2' && cutColor === 'transparent') ? null : (
          <rect
            key={`${x}-${y}`}
            x={x}
            y={y}
            width={1.03}
            height={1.03}
            fill={c === '1' ? color : cutColor}
          />
        )
      )
    )}
  </svg>
);

// Reusable nocturnal sky + clouds + stars + terrain layer (dashboard or desert mode)
export const NightTerrain: React.FC<{
  frame: number;
  desert?: boolean;
  horizonY?: number; // px from top
  showTree?: boolean;
  showMoon?: boolean;
  showDirt?: boolean;
  cloudSpeed?: number;
  moonScale?: number;
}> = ({
  frame,
  desert = false,
  horizonY = 420,
  showTree = true,
  showMoon = true,
  showDirt = true,
  cloudSpeed = 0.55,
  moonScale = 1,
}) => {
  const skyBg = desert ? PALETTE.desertSky : PALETTE.sky;
  const cloudCol = desert ? PALETTE.desertCloud : '#282c3d';
  const tileSize = 48;
  const cols = Math.ceil(1920 / tileSize) + 1;
  const stoneStartY = horizonY + tileSize * 3.1;

  // Deterministic twinkling stars
  const stars = Array.from({length: 36}, (_, i) => {
    const sx = Math.floor(random(`sx-${desert ? 'd' : 'n'}-${i}`) * 1860) + 30;
    const sy = Math.floor(random(`sy-${desert ? 'd' : 'n'}-${i}`) * (horizonY - 90)) + 24;
    const sz = random(`sz-${i}`) > 0.72 ? 8 : 5;
    const tw = 0.25 + 0.75 * (0.5 + 0.5 * Math.sin(frame * 0.08 + i * 1.9));
    return {sx, sy, sz, tw, warm: !desert && i % 7 === 0};
  });

  // Drifting pixel clouds
  const clouds = [
    {x0: 260, y: 118, w: 220, h: 30, sp: 1.0},
    {x0: 980, y: 82, w: 260, h: 34, sp: 0.72},
    {x0: 1520, y: 155, w: 190, h: 26, sp: 0.88},
    {x0: 620, y: 205, w: 150, h: 22, sp: 0.55},
  ];

  // Subtle sand / flower specks
  const flowers = Array.from({length: 26}, (_, i) => ({
    x: i * 76 + 18 + Math.floor(random(`fl-${i}`) * 34),
    c: [PALETTE.saffron, PALETTE.pink, '#9be8ff', PALETTE.lavender][i % 4],
    h: random(`flh-${i}`) > 0.5 ? 10 : 6,
  }));

  const drift = frame * cloudSpeed;

  return (
    <div style={{position: 'absolute', inset: 0, backgroundColor: skyBg, overflow: 'hidden'}}>
      {/* Subtle horizon band shift (no neon gradient) */}
      <div
        style={{
          position: 'absolute',
          left: 0,
          right: 0,
          top: 0,
          height: horizonY,
          background: desert
            ? `linear-gradient(180deg, ${PALETTE.desertSky} 0%, ${PALETTE.desertSkyMid} 100%)`
            : `linear-gradient(180deg, ${PALETTE.skyDeep} 0%, ${PALETTE.sky} 100%)`,
        }}
      />

      {/* Twinkling pixel stars */}
      {stars.map((s, i) => (
        <div
          key={i}
          style={{
            position: 'absolute',
            left: s.sx,
            top: s.sy,
            width: s.sz,
            height: s.sz,
            backgroundColor: s.warm ? PALETTE.saffron : desert ? '#d8dce8' : '#e4e8f5',
            opacity: s.tw * 0.85,
          }}
        />
      ))}

      {/* Flat pixel clouds */}
      {clouds.map((cl, i) => {
        const cx = ((cl.x0 + drift * cl.sp) % 2300) - 260;
        return (
          <div key={i} style={{position: 'absolute', left: cx, top: cl.y}}>
            <div
              style={{
                width: cl.w,
                height: cl.h,
                backgroundColor: cloudCol,
                opacity: 0.72,
              }}
            />
            <div
              style={{
                position: 'absolute',
                left: 34,
                top: -12,
                width: cl.w - 72,
                height: 14,
                backgroundColor: cloudCol,
                opacity: 0.72,
              }}
            />
          </div>
        );
      })}

      {/* Crescent Moon (transparent cutout blends into ANY sky gradient!) */}
      {showMoon && (
        <div
          style={{
            position: 'absolute',
            right: 120,
            top: 66,
            transform: `scale(${moonScale})`,
            transformOrigin: 'center center',
          }}
        >
          <PixelMoon
            size={132}
            color={desert ? PALETTE.desertMoon : '#e8ecf6'}
            cutColor="transparent"
          />
        </div>
      )}

      {/* Pixel tree */}
      {showTree && (
        <div style={{position: 'absolute', left: 140, top: horizonY - 216}}>
          <PixelTree scale={18} monochrome={desert} />
        </div>
      )}

      {/* Grass band OR monochrome desert dunes */}
      {!desert ? (
        <>
          <div
            style={{
              position: 'absolute',
              left: 0,
              right: 0,
              top: horizonY - 12,
              height: 18,
              backgroundColor: PALETTE.grassTop,
            }}
          />
          <div
            style={{
              position: 'absolute',
              left: 0,
              right: 0,
              top: horizonY + 6,
              height: 16,
              backgroundColor: PALETTE.grassMid,
            }}
          />
          {flowers.map((fl, i) => (
            <div
              key={i}
              style={{
                position: 'absolute',
                left: fl.x,
                top: horizonY - 12 - fl.h,
                width: 8,
                height: fl.h,
                backgroundColor: fl.c,
              }}
            />
          ))}
        </>
      ) : (
        <>
          {/* Layered monochrome desert dunes */}
          <div
            style={{
              position: 'absolute',
              left: -40,
              right: -40,
              top: horizonY - 26,
              height: 120,
              backgroundColor: '#2d303c',
              borderRadius: '60% 45% 0 0 / 50% 40% 0 0',
            }}
          />
          <div
            style={{
              position: 'absolute',
              left: 0,
              right: 0,
              top: horizonY,
              height: 1080 - horizonY,
              backgroundColor: PALETTE.desertSandB,
            }}
          />
          {/* Subtle sand grain rows */}
          {Array.from({length: 48}, (_, i) => {
            const x = ((i * 53 + frame * (i % 3 === 0 ? 1.4 : 0.7)) % 1980) - 30;
            const y = horizonY + 18 + Math.floor(random(`dg-${i}`) * 580);
            const c = i % 3 === 0 ? PALETTE.desertSandA : PALETTE.desertSandC;
            return (
              <div
                key={i}
                style={{
                  position: 'absolute',
                  left: x,
                  top: y,
                  width: 32 + (i % 4) * 16,
                  height: 10,
                  backgroundColor: c,
                  opacity: 0.55,
                }}
              />
            );
          })}
        </>
      )}

      {/* Pixel dirt & cave stone (non-desert) */}
      {!desert && showDirt && (
        <div
          style={{
            position: 'absolute',
            left: 0,
            right: 0,
            top: horizonY + 22,
            bottom: 0,
            overflow: 'hidden',
          }}
        >
          {Array.from({length: 14}, (_, ry) =>
            Array.from({length: cols}, (_, cx) => {
              const py = ry * tileSize;
              const isStone = horizonY + 22 + py >= stoneStartY;
              const r = random(`tile-${ry}-${cx}`);
              const fill = isStone
                ? r > 0.66
                  ? PALETTE.stoneA
                  : r > 0.3
                  ? PALETTE.stoneB
                  : PALETTE.stoneC
                : r > 0.66
                ? PALETTE.dirtA
                : r > 0.3
                ? PALETTE.dirtB
                : PALETTE.dirtC;
              // Fade stone smoothly into twilight slate near bottom
              const fade = interpolate(ry, [8, 13], [1, 0.25], {
                extrapolateLeft: 'clamp',
                extrapolateRight: 'clamp',
              });
              return (
                <div
                  key={`${ry}-${cx}`}
                  style={{
                    position: 'absolute',
                    left: cx * tileSize,
                    top: py,
                    width: tileSize,
                    height: tileSize,
                    backgroundColor: fill,
                    opacity: fade,
                  }}
                />
              );
            })
          )}
          {/* Edge vignette fade blending terrain into background */}
          <div
            style={{
              position: 'absolute',
              inset: 0,
              background: `linear-gradient(180deg, transparent 0%, transparent 56%, ${PALETTE.skyDeep} 100%)`,
            }}
          />
        </div>
      )}
    </div>
  );
};
