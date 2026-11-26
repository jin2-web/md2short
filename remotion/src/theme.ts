import type {Theme} from './types';

// Layout constants (px) for the 1080x1920 canvas. Colors and font come from props.theme.
export const WIDTH = 1080;
export const HEIGHT = 1920;
export const FPS = 30;

export const HEADER_HEIGHT = 300;
export const VISUAL_TOP = 340;
export const VISUAL_HEIGHT = 1140;
export const CAPTION_TOP = 1520;
export const CAPTION_HEIGHT = 330;
export const SIDE_MARGIN = 60;

export const FADE_FRAMES = 8;

export const fallbackTheme: Theme = {
  background: '#FFF4EC',
  panel: '#FFFFFF',
  accent: '#7BC67E',
  headerBg: '#FFE3D3',
  captionBg: '#FFFFFF',
  captionText: '#3B3B3B',
  highlight: '#FF8A65',
  fontFamily: 'Jua',
};
