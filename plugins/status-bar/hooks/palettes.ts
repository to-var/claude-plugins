// Copied from the tmux-skins skins. tests/test_status_bar.py keeps them equal.
export type Palette = { fill: string; hot: string; dim: string }

const PALETTES: Record<string, Palette> = {
  'default': { fill: '#5fd7ff', hot: '#ffaf00', dim: '#808080' },
  'memes': { fill: '#ffff00', hot: '#ff00ff', dim: '#767676' },
  'movies': { fill: '#d7af00', hot: '#af0000', dim: '#767676' },
  'pokemon': { fill: '#ff0000', hot: '#ffff00', dim: '#808080' },
  'pop-culture': { fill: '#ff87ff', hot: '#00ffff', dim: '#af87d7' },
  'smash-bros': { fill: '#d78700', hot: '#ff0000', dim: '#808080' },
  'street-fighter': { fill: '#ffff00', hot: '#ff0000', dim: '#585858' },
  'videogames': { fill: '#ffff00', hot: '#ffaf00', dim: '#8a8a8a' },
  'zelda': { fill: '#ffd700', hot: '#00af00', dim: '#87875f' },
}

export type Section = 'context' | 'usage' | 'weekly' | 'codegraph' | 'tokens'
export type Swatch = { bg: string; text: string }

// A set with its own color for each section. smash-bros takes the tiles of the
// Super Smash Bros. Ultimate main menu.
const SECTIONS: Record<string, Record<Section, Swatch>> = {
  'smash-bros': {
    context: { bg: '#0165da', text: '#ffffff' },
    usage: { bg: '#019a33', text: '#ffffff' },
    weekly: { bg: '#e69903', text: '#000000' },
    codegraph: { bg: '#e5307a', text: '#ffffff' },
    tokens: { bg: '#a30a03', text: '#ffffff' },
  },
}

export function swatchOf(set: string | undefined, section: Section): Swatch {
  if (set && Object.hasOwn(SECTIONS, set)) return SECTIONS[set]![section]
  return { bg: paletteOf(set).fill, text: '#000000' }
}

export function paletteOf(set: string | undefined): Palette {
  return (set && Object.hasOwn(PALETTES, set) ? PALETTES[set] : PALETTES['default'])!
}
