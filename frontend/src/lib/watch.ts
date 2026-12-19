export const foods = [
  {
    id: 'milk',
    name: 'Milk',
    family: 'Dairy',
    parameters: ['Added water', 'Starch', 'Milk fat'],
    check: 'Record the milk type and whether it was sold loose or sealed.',
  },
  {
    id: 'turmeric',
    name: 'Turmeric Powder',
    family: 'Spices',
    parameters: ['Added colours', 'Lead', 'Foreign starch'],
    check: 'Photograph the ingredient declaration and retain the lot number.',
  },
  {
    id: 'honey',
    name: 'Honey',
    family: 'Sweeteners',
    parameters: ['Added sugar syrups', 'Moisture', 'Sugar profile'],
    check: 'Record the floral source if declared and any added ingredients.',
  },
  {
    id: 'oil',
    name: 'Mustard Oil',
    family: 'Edible oils',
    parameters: ['Oil identity', 'Other oils', 'Argemone oil'],
    check: 'Record the exact oil name, processing description and seal condition.',
  },
]
export const templates = {
  cereals: ['Moisture', 'Foreign matter', 'Added sugars'],
  biscuits: ['Fat declaration', 'Added sugars', 'Allergen declaration'],
  snacks: ['Oil declaration', 'Added colours', 'Sodium'],
  beverages: ['Sweeteners', 'Added colours', 'Fruit content'],
}
export const statuses = [
  'Submitted',
  'Under Review',
  'More Evidence Required',
  'Verified Evidence',
  'Company Notified',
  'Response Received',
  'No Response Received',
  'Published',
  'Closed',
] as const
export type Status = (typeof statuses)[number]
export const types = ['Local vendor', 'Packaged brand'] as const
export const places = {
  'Indiranagar, Bengaluru': [12.972, 77.641],
  'Domlur, Bengaluru': [12.961, 77.638],
  'Koramangala, Bengaluru': [12.935, 77.624],
  'Jayanagar, Bengaluru': [12.925, 77.593],
  'Bandra, Mumbai': [19.06, 72.84],
  'Dadar, Mumbai': [19.018, 72.84],
} as const
export type Place = keyof typeof places
export function distance(a: Place, b: Place) {
  const [x, y] = places[a]
  const [u, v] = places[b]
  const radians = Math.PI / 180
  const chord =
    Math.sin(((x - u) * radians) / 2) ** 2 +
    Math.cos(x * radians) * Math.cos(u * radians) * Math.sin(((y - v) * radians) / 2) ** 2
  return 12742 * Math.asin(Math.sqrt(chord))
}
export const today = () => new Intl.DateTimeFormat('sv-SE', { timeZone: 'Asia/Kolkata' }).format(new Date())
