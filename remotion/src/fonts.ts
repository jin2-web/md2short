import {continueRender, delayRender, staticFile} from 'remotion';

const FONT_FAMILY = 'Jua';
let loaded = false;

export function ensureFontLoaded(): void {
  if (loaded || typeof document === 'undefined') {
    return;
  }
  loaded = true;
  const handle = delayRender('Loading Jua font');
  const face = new FontFace(FONT_FAMILY, `url('${staticFile('fonts/Jua-Regular.ttf')}') format('truetype')`);
  face
    .load()
    .then((font) => {
      // TS 5.9's DOM lib omits FontFaceSet.add, which every Chromium build supports.
      (document.fonts as FontFaceSet & {add(face: FontFace): FontFaceSet}).add(font);
      continueRender(handle);
    })
    .catch((err: unknown) => {
      // Rendering continues with the fallback font; the error is surfaced in render.log.
      console.error('Jua font failed to load', err);
      continueRender(handle);
    });
}
