import {AbsoluteFill, Audio, Sequence, staticFile} from 'remotion';
import {CaptionBar} from './components/CaptionBar';
import {CutVisual} from './components/CutVisual';
import {Header} from './components/Header';
import {Opening} from './components/Opening';
import {ensureFontLoaded} from './fonts';
import type {RenderProps} from './types';

ensureFontLoaded();

export function Short(props: RenderProps) {
  const {theme} = props;
  const fontFamily = `'${theme.fontFamily}', 'Malgun Gothic', sans-serif`;
  return (
    <AbsoluteFill style={{backgroundColor: theme.background, fontFamily}}>
      {props.audioSrc ? <Audio src={staticFile(props.audioSrc)} /> : null}
      <Header title={props.title} logoSrc={props.logoSrc} theme={theme} />
      {props.cuts.map((cut) => (
        <Sequence
          key={`visual-${cut.index}`}
          from={cut.startFrame}
          durationInFrames={cut.endFrame - cut.startFrame}
          name={`cut-${cut.index}`}
        >
          <CutVisual imageSrc={cut.imageSrc} theme={theme} />
        </Sequence>
      ))}
      {props.cuts.map((cut) => (
        <Sequence
          key={`caption-${cut.index}`}
          from={cut.captionStartFrame}
          durationInFrames={cut.endFrame - cut.captionStartFrame}
          name={`caption-${cut.index}`}
        >
          <CaptionBar text={cut.caption} theme={theme} />
        </Sequence>
      ))}
      {props.openingFrames > 0 ? (
        <Sequence from={0} durationInFrames={props.openingFrames} name="opening">
          <Opening title={props.title} logoSrc={props.logoSrc} theme={theme} />
        </Sequence>
      ) : null}
    </AbsoluteFill>
  );
}
