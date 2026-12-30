import React from 'react';
import {Composition} from 'remotion';
import {CatCliIntro, catCliIntroSchema} from './CatCliIntro';
import {FPS, HEIGHT, PALETTE, TOTAL_FRAMES, WIDTH} from './theme';

export const RemotionRoot: React.FC = () => {
  return (
    <Composition
      id="CatCliIntro"
      component={CatCliIntro}
      durationInFrames={TOTAL_FRAMES}
      fps={FPS}
      width={WIDTH}
      height={HEIGHT}
      schema={catCliIntroSchema}
      defaultProps={{
        version: 'v1.0.5ab',
        accent: PALETTE.saffron,
      }}
    />
  );
};
