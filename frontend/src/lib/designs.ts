// The same designs as backend/src/fineprint/outputs/designs/__init__.py. A test there compares the two.
// Each one has a picture of its first slide in public/designs/.

export type Design = {
  id: string
  name: string
  about: string
}

export const DEFAULT_DESIGN = 'house-style'

export const DESIGNS: Design[] = [
  { id: 'swiss-grid', name: 'Swiss Grid', about: 'One number for each idea, one red' },
  { id: 'data-desk', name: 'Data Desk', about: 'Financial newspaper with small charts' },
  { id: 'redline', name: 'Redline', about: "The borrower's words, marked in red" },
  { id: 'night-desk', name: 'Night Desk', about: 'Dark slides for a screen, white memo' },
  { id: 'front-page', name: 'Front Page', about: 'Heavy type in newspaper boxes' },
  { id: 'house-style', name: 'House Style', about: 'Looks like this website' },
]
