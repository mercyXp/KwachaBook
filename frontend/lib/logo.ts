/**
 * The K mark. Both files are transparent PNGs trimmed from the owner's artwork.
 * `dark` keeps the white strokes for black surfaces. `light` turns those strokes
 * near-black so the whole K stays visible on white. Small icons are the same
 * drawing scaled down from a 1024px square. public/manifest.json uses these names.
 */
export const LOGO_SRC = {
  dark: "/logo-dark.png",
  light: "/logo-light.png",
  mark: "/logo.png",
  iconDark: "/icon-dark-512.png",
  iconLight: "/icon-light-512.png",
  iconDark32: "/icon-dark-32.png",
  iconLight32: "/icon-light-32.png",
  iconDark192: "/icon-dark-192.png",
  iconDark512: "/icon-dark-512.png",
  apple: "/apple-touch-icon.png",
} as const;
