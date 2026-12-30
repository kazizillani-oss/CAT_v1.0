import React from 'react';
import {AbsoluteFill, interpolate, spring, useCurrentFrame, useVideoConfig} from 'remotion';
import {EASE_IN, EASE_OUT, FONT_DISPLAY, FONT_MONO, PALETTE, SPRING_HERO, SPRING_SNAP} from '../theme';

const FREE_PROVIDERS = [
  {name: 'Kilo Free', tag: 'NO KEY'},
  {name: 'Pollinations AI', tag: 'NO KEY'},
  {name: 'OVHcloud Free', tag: 'NO KEY'},
  {name: 'Freebuff Hosted', tag: 'FREE'},
  {name: 'Ollama Local', tag: 'LOCAL'},
  {name: 'Ollama Cloud', tag: 'HOSTED'},
];

const CLOUD_PROVIDERS = [
  'OpenAI',
  'Anthropic',
  'Google Gemini',
  'DeepSeek',
  'xAI Grok',
  'OpenRouter',
  'Groq',
  'Mistral',
  'SambaNova',
  'Together AI',
  'Perplexity',
  'Cohere',
  'Alibaba Qwen',
  'NVIDIA',
  'Hugging Face',
  'LM Studio',
];

export const Scene5Providers: React.FC = () => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();

  const enterT = interpolate(frame, [0, 14], [0, 1], {
    extrapolateLeft: 'clamp',
    extrapolateRight: 'clamp',
    easing: EASE_OUT,
  });
  const exitT = interpolate(frame, [116, 130], [1, 0], {
    extrapolateLeft: 'clamp',
    extrapolateRight: 'clamp',
    easing: EASE_IN,
  });

  // Tabular kinetic counter: 0 -> 217
  const countT = interpolate(frame, [4, 48], [0, 1], {
    extrapolateLeft: 'clamp',
    extrapolateRight: 'clamp',
    easing: EASE_OUT,
  });
  const count = Math.round(countT * 217);

  return (
    <AbsoluteFill
      style={{
        backgroundColor: PALETTE.sky,
        opacity: enterT * exitT,
        overflow: 'hidden',
      }}
    >
      {/* Subtle architectural vertical divider rules */}
      <div
        style={{
          position: 'absolute',
          left: 690,
          top: 90,
          bottom: 90,
          width: 2,
          backgroundColor: 'rgba(255,255,255,0.08)',
        }}
      />

      {/* Left Hero Column: Giant 217+ Counter */}
      <div
        style={{
          position: 'absolute',
          left: 96,
          top: 120,
          width: 550,
          display: 'flex',
          flexDirection: 'column',
          justifyContent: 'center',
        }}
      >
        <div
          style={{
            fontFamily: FONT_MONO,
            fontSize: 22,
            color: PALETTE.saffron,
            letterSpacing: 3,
            fontWeight: 700,
          }}
        >
          PROVIDER CENTER
        </div>
        <div
          style={{
            fontFamily: FONT_DISPLAY,
            fontSize: 220,
            fontWeight: 800,
            color: PALETTE.saffron,
            lineHeight: 0.92,
            fontVariantNumeric: 'tabular-nums',
            letterSpacing: -8,
            marginTop: 18,
          }}
        >
          {count}
          <span style={{fontSize: 132, color: PALETTE.ink}}>+</span>
        </div>
        <div
          style={{
            fontFamily: FONT_DISPLAY,
            fontSize: 58,
            fontWeight: 800,
            color: PALETTE.ink,
            lineHeight: 1.04,
            marginTop: 22,
          }}
        >
          AI Providers.
        </div>
        <div
          style={{
            fontFamily: FONT_DISPLAY,
            fontSize: 44,
            fontWeight: 700,
            color: PALETTE.emerald,
            marginTop: 14,
          }}
        >
          No key. Still ships.
        </div>
        <div
          style={{
            fontFamily: FONT_MONO,
            fontSize: 21,
            color: PALETTE.muted,
            marginTop: 28,
            lineHeight: 1.6,
          }}
        >
          Unlimited backup failover pool · Auto-updating models · Local daemons
        </div>
      </div>

      {/* Right Column: Free/No-Key Spotlight + Cloud Grid */}
      <div
        style={{
          position: 'absolute',
          left: 740,
          right: 96,
          top: 120,
          bottom: 110,
          display: 'flex',
          flexDirection: 'column',
          justifyContent: 'center',
          gap: 54,
        }}
      >
        {/* Free / No-Key Row */}
        <div>
          <div
            style={{
              fontFamily: FONT_MONO,
              fontSize: 18,
              color: PALETTE.emerald,
              letterSpacing: 2,
              marginBottom: 18,
              fontWeight: 700,
            }}
          >
            FREE & NO-KEY READY
          </div>
          <div style={{display: 'grid', gridTemplateColumns: 'repeat(3, 1fr)', gap: 18}}>
            {FREE_PROVIDERS.map((fp, i) => {
              const t = spring({frame: frame - (14 + i * 3), fps, config: SPRING_SNAP});
              return (
                <div
                  key={fp.name}
                  style={{
                    padding: '24px 22px',
                    backgroundColor: '#212636',
                    borderTop: `5px solid ${i < 3 ? PALETTE.saffron : PALETTE.emerald}`,
                    opacity: interpolate(t, [0, 1], [0, 1]),
                    transform: `translateY(${interpolate(t, [0, 1], [28, 0])}px)`,
                  }}
                >
                  <div
                    style={{
                      fontFamily: FONT_MONO,
                      fontSize: 14,
                      color: i < 3 ? PALETTE.saffron : PALETTE.emerald,
                      fontWeight: 800,
                      letterSpacing: 1.5,
                    }}
                  >
                    {fp.tag}
                  </div>
                  <div
                    style={{
                      fontFamily: FONT_DISPLAY,
                      fontSize: 30,
                      fontWeight: 700,
                      color: PALETTE.ink,
                      marginTop: 8,
                    }}
                  >
                    {fp.name}
                  </div>
                </div>
              );
            })}
          </div>
        </div>

        {/* Cloud & Router Provider Grid */}
        <div>
          <div
            style={{
              fontFamily: FONT_MONO,
              fontSize: 18,
              color: PALETTE.muted,
              letterSpacing: 2,
              marginBottom: 18,
              fontWeight: 700,
            }}
          >
            EVERY MAJOR CLOUD & LOCAL RUNTIME
          </div>
          <div style={{display: 'grid', gridTemplateColumns: 'repeat(4, 1fr)', gap: 14}}>
            {CLOUD_PROVIDERS.map((name, i) => {
              const t = spring({frame: frame - (28 + i * 2), fps, config: SPRING_HERO});
              return (
                <div
                  key={name}
                  style={{
                    padding: '20px 18px',
                    backgroundColor: PALETTE.surface,
                    fontFamily: FONT_DISPLAY,
                    fontSize: 23,
                    fontWeight: 600,
                    color: '#dfe3ee',
                    opacity: interpolate(t, [0, 1], [0, 1]),
                    transform: `scale(${interpolate(t, [0, 1], [0.9, 1])})`,
                  }}
                >
                  {name}
                </div>
              );
            })}
          </div>
        </div>
      </div>
    </AbsoluteFill>
  );
};
