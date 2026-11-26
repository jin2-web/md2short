import {Composition} from 'remotion';
import {Short} from './Short';
import {FPS, HEIGHT, WIDTH, fallbackTheme} from './theme';
import type {RenderProps} from './types';

const defaultProps: RenderProps = {
  title: 'MD2Short 미리보기',
  audioSrc: '',
  logoSrc: '',
  durationInFrames: 150,
  openingFrames: 45,
  cuts: [
    {index: 1, startFrame: 0, endFrame: 150, captionStartFrame: 45, caption: '자막 미리보기', imageSrc: ''},
  ],
  theme: fallbackTheme,
};

export function RemotionRoot() {
  return (
    <Composition
      id="Short"
      component={Short}
      width={WIDTH}
      height={HEIGHT}
      fps={FPS}
      durationInFrames={defaultProps.durationInFrames}
      defaultProps={defaultProps}
      calculateMetadata={({props}) => ({durationInFrames: props.durationInFrames})}
    />
  );
}
