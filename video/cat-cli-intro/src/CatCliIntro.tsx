import React from 'react';
import {AbsoluteFill, Sequence} from 'remotion';
import {z} from 'zod';
import {PALETTE, SCENES} from './theme';
import {Scene1Dashboard} from './scenes/Scene1Dashboard';
import {Scene2Kitties} from './scenes/Scene2Kitties';
import {Scene3Browser} from './scenes/Scene3Browser';
import {Scene4AuthDesert} from './scenes/Scene4AuthDesert';
import {Scene5Providers} from './scenes/Scene5Providers';
import {Scene6Outro} from './scenes/Scene6Outro';

export const catCliIntroSchema = z.object({
  version: z.string().default('v1.0.5ab'),
  accent: z.string().default(PALETTE.saffron),
});

export type CatCliIntroProps = z.infer<typeof catCliIntroSchema>;

export const CatCliIntro: React.FC<CatCliIntroProps> = ({version}) => {
  return (
    <AbsoluteFill style={{backgroundColor: PALETTE.sky}}>
      <Sequence from={SCENES.dashboard.from} durationInFrames={SCENES.dashboard.dur}>
        <Scene1Dashboard />
      </Sequence>
      <Sequence from={SCENES.kitties.from} durationInFrames={SCENES.kitties.dur}>
        <Scene2Kitties />
      </Sequence>
      <Sequence from={SCENES.browser.from} durationInFrames={SCENES.browser.dur}>
        <Scene3Browser />
      </Sequence>
      <Sequence from={SCENES.auth.from} durationInFrames={SCENES.auth.dur}>
        <Scene4AuthDesert />
      </Sequence>
      <Sequence from={SCENES.providers.from} durationInFrames={SCENES.providers.dur}>
        <Scene5Providers />
      </Sequence>
      <Sequence from={SCENES.outro.from} durationInFrames={SCENES.outro.dur}>
        <Scene6Outro version={version} />
      </Sequence>
    </AbsoluteFill>
  );
};
