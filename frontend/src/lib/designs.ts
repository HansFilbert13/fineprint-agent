// The same designs as backend/src/fineprint/outputs/designs/__init__.py. A test there compares the two.
// Each one has a picture of its first slide in public/designs/.

export type Design = {
  id: string
  name: string
  about: string
}

export const DEFAULT_DESIGN = 'house-style'

/** Six in each group. The menu shows the title above them. */
export const DESIGN_GROUPS: { title: string; designs: Design[] }[] = [
  {
    title: 'Classic',
    designs: [
      { id: 'swiss-grid', name: 'Swiss Grid', about: 'One number for each idea, one red' },
      { id: 'data-desk', name: 'Data Desk', about: 'Financial newspaper with small charts' },
      { id: 'redline', name: 'Redline', about: "The borrower's words, marked in red" },
      { id: 'night-desk', name: 'Night Desk', about: 'Dark slides for a screen, white memo' },
      { id: 'front-page', name: 'Front Page', about: 'Heavy type in newspaper boxes' },
      { id: 'house-style', name: 'House Style', about: 'Looks like this website' },
    ],
  },
  {
    title: 'Graphic',
    designs: [
      { id: 'split-brief', name: 'Split Brief', about: 'The claim on green, the proof beside it' },
      { id: 'paper-trail', name: 'Paper Trail', about: 'A line from one document to the next' },
      { id: 'risk-tiles', name: 'Risk Tiles', about: 'The darker the tile, the more it matters' },
      { id: 'one-line', name: 'One Line', about: 'One sentence on each slide, in large type' },
      { id: 'ledger', name: 'Ledger', about: 'Set like a page of accounts' },
      { id: 'gallery', name: 'Gallery', about: 'Light type, and circles sized to the numbers' },
    ],
  },
  {
    title: 'Photo',
    designs: [
      { id: 'harbour-dusk', name: 'Harbour Dusk', about: 'Hong Kong harbour, from sunset to night' },
      { id: 'monolith', name: 'Monolith', about: 'Black and white towers with one yellow' },
      { id: 'quayside', name: 'Quayside', about: 'Shipping containers and blocks of colour' },
      { id: 'high-ground', name: 'High Ground', about: 'Fog, forest and snow' },
      { id: 'coastline', name: 'Coastline', about: 'Sea against sand' },
      { id: 'glass-house', name: 'Glass House', about: 'Blue glass offices and a slanted edge' },
    ],
  },
]

export const DESIGNS: Design[] = DESIGN_GROUPS.flatMap(({ designs }) => designs)
