import {Easing} from 'remotion';

export const FPS = 30;
export const WIDTH = 1920;
export const HEIGHT = 1080;
export const TOTAL_FRAMES = 720; // 24.0s at 30fps

// Single motion language (Kinetic-Precision: Playful-Sharp)
export const BASE_UNIT = 12; // 0.4s at 30fps
export const STAGGER = 3; // 100ms
export const EASE_OUT = Easing.bezier(0.16, 1, 0.3, 1);
export const EASE_IN = Easing.bezier(0.7, 0, 0.84, 0);
export const EASE_IN_OUT = Easing.bezier(0.65, 0, 0.35, 1);

export const SPRING_HERO = {stiffness: 240, damping: 24, mass: 0.9};
export const SPRING_SNAP = {stiffness: 310, damping: 28, mass: 0.8};
export const SPRING_HOP = {stiffness: 280, damping: 18, mass: 0.7};

// Palette 100% derived from CAT CLI (zero default neon-blue slop)
export const PALETTE = {
  sky: '#181a24',
  skyDeep: '#12141c',
  surface: '#222533',
  cave: '#1d202c',
  caveBorder: '#353a50',
  grassTop: '#56c66d',
  grassMid: '#3e9c56',
  grassDark: '#2c7140',
  dirtA: '#5a3d27',
  dirtB: '#4a311f',
  dirtC: '#3c2718',
  stoneA: '#2f3342',
  stoneB: '#262936',
  stoneC: '#1f222d',
  saffron: '#f5b82e',
  saffronDeep: '#ff8c00',
  lavender: '#bb9af7',
  lavenderDark: '#7c5cbf',
  emerald: '#34d399',
  pink: '#f472b6',
  blue: '#7aa2f7',
  ink: '#f1f3f8',
  muted: '#9aa1b4',
  faint: '#6c7388',
  // Colorless nocturnal desert palette (Act 4)
  desertSky: '#0d0f14',
  desertSkyMid: '#151821',
  desertMoon: '#e6e9f2',
  desertCloud: '#242834',
  desertSandA: '#434654',
  desertSandB: '#353844',
  desertSandC: '#272a34',
  desertBone: '#d8dce8',
};

export const FONT_DISPLAY = '"Bahnschrift", "Segoe UI", "Arial", sans-serif';
export const FONT_MONO = '"Cascadia Mono", "Consolas", monospace';

export const SCENES = {
  dashboard: {from: 0, dur: 132},
  kitties: {from: 120, dur: 132},
  browser: {from: 240, dur: 130},
  auth: {from: 358, dur: 134},
  providers: {from: 480, dur: 130},
  outro: {from: 598, dur: 122},
} as const;
