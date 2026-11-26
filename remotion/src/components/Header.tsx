import {Img, staticFile} from 'remotion';
import {HEADER_HEIGHT, SIDE_MARGIN, WIDTH} from '../theme';
import type {Theme} from '../types';

type HeaderProps = {title: string; logoSrc: string; theme: Theme};

export function Header({title, logoSrc, theme}: HeaderProps) {
  return (
    <div
      style={{
        position: 'absolute',
        top: 0,
        left: 0,
        width: WIDTH,
        height: HEADER_HEIGHT,
        backgroundColor: theme.headerBg,
        display: 'flex',
        alignItems: 'center',
        gap: 32,
        padding: `0 ${SIDE_MARGIN}px`,
        boxSizing: 'border-box',
        borderBottomLeftRadius: 48,
        borderBottomRightRadius: 48,
      }}
    >
      {logoSrc ? (
        <Img
          src={staticFile(logoSrc)}
          style={{
            width: 200,
            height: 200,
            objectFit: 'cover',
            borderRadius: 100,
            border: `8px solid ${theme.panel}`,
            flexShrink: 0,
          }}
        />
      ) : null}
      <div
        style={{
          fontSize: 66,
          lineHeight: 1.2,
          color: theme.captionText,
          wordBreak: 'keep-all',
        }}
      >
        {title}
      </div>
    </div>
  );
}
