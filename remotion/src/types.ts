// Mirror of md2short/schema.py RenderProps (camelCase). Python is the single source of
// every frame value; components only animate relative to their own Sequence.

export type Theme = {
  background: string;
  panel: string;
  accent: string;
  headerBg: string;
  captionBg: string;
  captionText: string;
  highlight: string;
  fontFamily: string;
};

export type PropsCut = {
  index: number;
  startFrame: number;
  endFrame: number;
  captionStartFrame: number;
  caption: string;
  imageSrc: string;
};

export type RenderProps = {
  title: string;
  audioSrc: string;
  logoSrc: string;
  durationInFrames: number;
  openingFrames: number;
  cuts: PropsCut[];
  theme: Theme;
};
