// Copied from the tmux-skins skins. tests/test_status_bar.py keeps them equal.
export type Palette = { fill: string; hot: string; dim: string }

const PALETTES: Record<string, Palette> = {
  'default': { fill: '#5fd7ff', hot: '#ffaf00', dim: '#808080' },
  'memes': { fill: '#ffff00', hot: '#ff00ff', dim: '#767676' },
  'movies': { fill: '#d7af00', hot: '#af0000', dim: '#767676' },
  'pokemon': { fill: '#ff0000', hot: '#ffff00', dim: '#808080' },
  'pop-culture': { fill: '#ff87ff', hot: '#00ffff', dim: '#af87d7' },
  'smash-bros': { fill: '#ffff00', hot: '#ff0000', dim: '#808080' },
  'street-fighter': { fill: '#ffff00', hot: '#ff0000', dim: '#585858' },
  'videogames': { fill: '#ffff00', hot: '#ffaf00', dim: '#8a8a8a' },
  'zelda': { fill: '#ffd700', hot: '#00af00', dim: '#87875f' },
}

export function paletteOf(set: string | undefined): Palette {
  return (set && Object.hasOwn(PALETTES, set) ? PALETTES[set] : PALETTES['default'])!
}
