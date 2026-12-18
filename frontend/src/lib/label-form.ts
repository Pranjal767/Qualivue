import { z } from 'zod'
import { nutrients, type Label, type LabelDetails, type Nutrient } from './api'

const decimal = z.string().refine(value => {
  if (!value.trim()) return true
  return /^\d+(?:\.\d+)?$/.test(value.trim()) && Number.isFinite(Number(value))
}, 'Enter a non-negative number, or leave it blank.')

const panel = z.object({
  basis: z.enum(['per_100_g', 'per_100_ml', 'per_serving']),
  servingSize: decimal,
  servingUnit: z.enum(['g', 'ml']),
  amounts: z.object(Object.fromEntries(nutrients.map(([key]) => [key, decimal])) as Record<Nutrient, typeof decimal>),
}).superRefine((value, ctx) => {
  if (value.basis === 'per_serving' && value.servingSize.trim() && Number(value.servingSize) === 0) {
    ctx.addIssue({ code: 'custom', path: ['servingSize'], message: 'Enter a serving size greater than zero.' })
  }
})

export const labelDetailFields = [
  ['brand', 'Brand', 160],
  ['net_quantity', 'Net quantity', 80],
  ['serving_description', 'Serving description', 160],
  ['servings_per_container', 'Servings per container', 80],
] as const

const detailsSchema = z.object(Object.fromEntries(
  labelDetailFields.map(([key, , max]) => [key, z.string().max(max)]),
) as Record<keyof LabelDetails, z.ZodString>)

export const formSchema = z.object({
  name: z.string().max(160),
  details: detailsSchema,
  category: z.enum(['', 'cereals', 'biscuits', 'snacks', 'beverages']),
  panels: z.array(panel).max(3),
  ingredients: z.string().max(6000),
  allergens: z.string().max(1000),
}).superRefine((value, ctx) => {
  const bases = new Set()
  value.panels.forEach((item, index) => {
    if (bases.has(item.basis)) ctx.addIssue({ code: 'custom', path: ['panels', index, 'basis'], message: 'Choose a different basis for this panel.' })
    bases.add(item.basis)
  })
})
export type Form = z.infer<typeof formSchema>

export function emptyPanel(basis: Form['panels'][number]['basis'] = 'per_100_g'): Form['panels'][number] {
  return {
    basis, servingSize: '', servingUnit: 'g',
    amounts: Object.fromEntries(nutrients.map(([key]) => [key, ''])) as Record<Nutrient, string>,
  }
}

export function labelToForm(label: Label, details?: LabelDetails): Form {
  return {
    details: {
      brand: details?.brand ?? '',
      net_quantity: details?.net_quantity ?? '',
      serving_description: details?.serving_description ?? '',
      servings_per_container: details?.servings_per_container ?? '',
    },
    name: label.name ?? '', category: label.category ?? '', ingredients: label.ingredients_text ?? '',
    allergens: label.allergens_text ?? '',
    panels: label.nutrition.length ? label.nutrition.map(item => ({
      basis: item.basis,
      servingSize: item.serving_size ? String(item.serving_size.value) : '',
      servingUnit: item.serving_size?.unit ?? 'g',
      amounts: Object.fromEntries(nutrients.map(([key]) => [
        key, item.values[key] == null ? '' : String(item.values[key]),
      ])) as Record<Nutrient, string>,
    })) : [emptyPanel()],
  }
}

export function formToLabel(form: Form): Label {
  return {
    name: form.name.trim() || null, category: form.category || null,
    ingredients_text: form.ingredients.trim() || null, allergens_text: form.allergens.trim() || null,
    nutrition: form.panels.flatMap(item => {
      const values = Object.fromEntries(nutrients.flatMap(([key]) => {
        const value = item.amounts[key].trim()
        return value ? [[key, Number(value)]] : []
      }))
      if (Object.keys(values).length === 0) return []
      return [{
        basis: item.basis,
        serving_size: item.basis === 'per_serving' && item.servingSize.trim() ? { value: Number(item.servingSize), unit: item.servingUnit } : null,
        values,
      }]
    }),
  }
}
