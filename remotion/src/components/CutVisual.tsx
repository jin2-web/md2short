import {Img, interpolate, staticFile, useCurrentFrame, useVideoConfig} from 'remotion';
import {FADE_FRAMES, SIDE_MARGIN, VISUAL_HEIGHT, VISUAL_TOP, WIDTH} from '../theme';
import type {Theme} from '../types';

type CutVisualProps = {imageSrc: string; theme: Theme};

export function CutVisual({imageSrc, theme}: CutVisualProps) {
  const frame = useCurrentFrame();
  const {durationInFrames} = useVideoConfig();
  const fade = Math.min(FADE_FRAMES, Math.max(1, Math.floor(durationInFrames / 3)));
  const opacity = interpolate(frame, [0, fade], [0, 1], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'});
  const scale = interpolate(frame, [0, Math.max(1, durationInFrames)], [1, 1.06], {
    extrapolateLeft: 'clamp',
    extrapolateRight: 'clamp',
  });
  return (
    <div
      style={{
        position: 'absolute',
        top: VISUAL_TOP,
        left: SIDE_MARGIN,
        width: WIDTH - SIDE_MARGIN * 2,
        height: VISUAL_HEIGHT,
        backgroundColor: theme.panel,
        borderRadius: 48,
        boxShadow: '0 16px 40px rgba(0,0,0,0.10)',
        border: `6px solid ${theme.accent}`,
        overflow: 'hidden',
        opacity,
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'center',
      }}
    >
      {imageSrc ? (
        <Img
          src={staticFile(imageSrc)}
          style={{
            width: '92%',
            height: '92%',
            objectFit: 'contain',
            transform: `scale(${scale})`,
          }}
        />
      ) : null}
    </div>
  );
}
