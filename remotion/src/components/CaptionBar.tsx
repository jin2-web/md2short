import {spring, useCurrentFrame, useVideoConfig} from 'remotion';
import {CAPTION_HEIGHT, CAPTION_TOP, SIDE_MARGIN, WIDTH} from '../theme';
import type {Theme} from '../types';

type CaptionBarProps = {text: string; theme: Theme};

export function CaptionBar({text, theme}: CaptionBarProps) {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const pop = spring({frame, fps, config: {damping: 12, stiffness: 180, mass: 0.6}});
  const fontSize = text.length > 22 ? 64 : 76;
  return (
    <div
      style={{
        position: 'absolute',
        top: CAPTION_TOP,
        left: SIDE_MARGIN,
        width: WIDTH - SIDE_MARGIN * 2,
        height: CAPTION_HEIGHT,
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'center',
        transform: `scale(${0.6 + 0.4 * pop})`,
        opacity: pop,
      }}
    >
      <div
        style={{
          backgroundColor: theme.captionBg,
          color: theme.captionText,
          borderRadius: 40,
          border: `6px solid ${theme.highlight}`,
          padding: '28px 44px',
          fontSize,
          lineHeight: 1.3,
          textAlign: 'center',
          wordBreak: 'keep-all',
          boxShadow: '0 10px 28px rgba(0,0,0,0.10)',
          maxWidth: '100%',
          boxSizing: 'border-box',
        }}
      >
        {text}
      </div>
    </div>
  );
}
