import {AbsoluteFill, Img, interpolate, spring, staticFile, useCurrentFrame, useVideoConfig} from 'remotion';
import {FADE_FRAMES} from '../theme';
import type {Theme} from '../types';

type OpeningProps = {title: string; logoSrc: string; theme: Theme};

export function Opening({title, logoSrc, theme}: OpeningProps) {
  const frame = useCurrentFrame();
  const {fps, durationInFrames} = useVideoConfig();
  const enter = spring({frame, fps, config: {damping: 14}});
  const fadeStart = Math.max(0, durationInFrames - FADE_FRAMES);
  const opacity = interpolate(frame, [fadeStart, durationInFrames], [1, 0], {
    extrapolateLeft: 'clamp',
    extrapolateRight: 'clamp',
  });
  return (
    <AbsoluteFill
      style={{
        backgroundColor: theme.background,
        alignItems: 'center',
        justifyContent: 'center',
        gap: 48,
        opacity,
      }}
    >
      {logoSrc ? (
        <Img
          src={staticFile(logoSrc)}
          style={{
            width: 360,
            height: 360,
            objectFit: 'cover',
            borderRadius: 180,
            border: `10px solid ${theme.accent}`,
            transform: `scale(${enter})`,
          }}
        />
      ) : null}
      <div
        style={{
          fontSize: 92,
          lineHeight: 1.25,
          textAlign: 'center',
          color: theme.captionText,
          padding: '0 80px',
          wordBreak: 'keep-all',
          transform: `translateY(${(1 - enter) * 60}px)`,
        }}
      >
        {title}
      </div>
    </AbsoluteFill>
  );
}
