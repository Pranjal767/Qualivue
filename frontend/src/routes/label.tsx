import { ScannerResearch } from './core'
import { zodResolver } from '@hookform/resolvers/zod'
import { useMutation } from '@tanstack/react-query'
import { ArrowDown, FileImage, Plus, ScanLine, Trash2, UploadCloud } from 'lucide-react'
import { useRef, useState } from 'react'
import { useFieldArray, useForm, useWatch } from 'react-hook-form'
import { api, ApiError, basisNames, categories, nutrients, type Basis, type Label, type LabelSource, type LabelDraft } from '@/lib/api'
import { emptyPanel, formSchema, formToLabel, labelToForm, labelDetailFields, type Form } from '@/lib/label-form'
import { Report } from '@/components/report'
import { ErrorNotice, Loading } from '@/components/status'
import { Button, Card, Input } from '@/components/ui/primitives'

const emptyLabel: Label = { name: null, category: null, ingredients_text: null, allergens_text: null, nutrition: [] }
const imageTypes = ['image/jpeg', 'image/png', 'image/webp']

export function LabelPage() {
  const manual = useRef<HTMLElement>(null)
  const report = useRef<HTMLElement>(null)
  const [image, setImage] = useState<File | null>(null)
  const [imageError, setImageError] = useState('')
  const [draft, setDraft] = useState<LabelDraft | null>(null)
  const [confirmed, setConfirmed] = useState(false)
  const form = useForm<Form>({ resolver: zodResolver(formSchema), defaultValues: labelToForm(emptyLabel) })
  const panels = useFieldArray({ name: 'panels', control: form.control })
  const currentPanels = useWatch({ name: 'panels', control: form.control })
  const errors = form.formState.errors

  function jumpTo(target: HTMLElement | null) {
    target?.focus({ preventScroll: true })
    target?.scrollIntoView({ block: 'start' })
  }

  const analyze = useMutation({
    mutationFn: ({ label, source }: { label: Label; source: LabelSource }) => api.analyze(label, source),
    onSuccess: () => requestAnimationFrame(() => jumpTo(report.current)),
  })
  const extract = useMutation({
    mutationFn: api.extract,
    onSuccess: payload => {
      setDraft(payload)
      setConfirmed(false)
      form.reset(labelToForm(payload.label, payload.details))
      analyze.reset()
      requestAnimationFrame(() => jumpTo(manual.current))
    },
  })

  function choose(file: File | null) {
    setDraft(null)
    setConfirmed(false)
    form.reset(labelToForm(emptyLabel))
    analyze.reset()

    if (file && (!imageTypes.includes(file.type) || file.size > 5 * 1024 * 1024)) {
      setImageError('Choose a JPEG, PNG or WebP image of 5 MiB or less.')
      setImage(null)
      return
    }
    setImageError('')
    setImage(file)
    extract.reset()
  }

  const submit = form.handleSubmit(values => {
    if (draft && !confirmed) return
    analyze.mutate({ label: formToLabel(values), source: draft ? 'confirmed_ocr' : 'manual_label' })
  })

  function addPanel() {
    const basis = (Object.keys(basisNames) as Basis[]).find(value => !currentPanels.some(item => item.basis === value))
    if (basis) panels.append(emptyPanel(basis))
  }

  return <div className="shell page">
    <h1>Analyze a label</h1>
    <p className="intro">Upload a food label photo or enter the nutrition values and ingredients yourself.</p>
    <Card className="my-6 p-5 sm:p-6">
      <div className="flex items-center gap-3"><span className="banner-icon"><ScanLine size={21} aria-hidden="true" /></span><h2 className="text-xl font-bold">Upload a label photo</h2></div>
      <p className="my-3 text-sm text-muted-foreground">For extraction, the photo is sent to Google Gemini. Use a clear image of the label without personal information.</p>
      <div className="upload-zone">
        <FileImage size={24} className="text-primary" aria-hidden="true" />
        <label className="form-label">Choose JPEG, PNG or WebP
          <input type="file" accept={imageTypes.join(',')} disabled={extract.isPending}
            onChange={event => choose(event.target.files?.[0] ?? null)} className="file-input" />
        </label>
        <Button disabled={!image || extract.isPending} onClick={() => image && extract.mutate(image)}>
          <UploadCloud size={18} aria-hidden="true" />Extract label
        </Button>
      </div>
      {imageError && <div className="mt-3"><ErrorNotice message={imageError} /></div>}
      {extract.isPending && <Loading label="Reading the label…" />}
      {extract.isError && <div className="mt-3"><ErrorNotice message={extract.error.message} /></div>}
      <button type="button" className="text-link mt-4" onClick={() => jumpTo(manual.current)}><ArrowDown size={16} aria-hidden="true" />Enter values manually</button>
    </Card>

    <section ref={manual} tabIndex={-1} className="scroll-mt-6 outline-none">
      <Card className="p-5 sm:p-6">
        <h2 className="text-xl font-bold">{draft ? 'Review the extracted label' : 'Label details'}</h2>
        <p className="mt-2 text-sm text-muted-foreground">Leave unavailable values blank.</p>
        {draft && <div role="status" className="notice notice-caution my-4 flex-col items-start">
          <strong>Review every extracted value before analysis.</strong>
          {draft.warnings.map(warning => <p key={warning.field}>{warning.message}</p>)}
        </div>}
        <form onSubmit={submit} className="mt-5" onChange={() => {
          if (confirmed) setConfirmed(false)
          if (analyze.data || analyze.error) analyze.reset()
        }}>
          <fieldset disabled={analyze.isPending || extract.isPending} className="min-w-0 space-y-5">
          <div className="grid gap-4 sm:grid-cols-2">
            <label className="form-label">Product name<Input {...form.register('name')} maxLength={160} placeholder="Optional" /></label>
            <label className="form-label">Product category<select className="field" {...form.register('category')}>
              <option value="">Choose a category</option>{categories.map(item => <option value={item.slug} key={item.slug}>{item.name}</option>)}
            </select></label>
          </div>
          {draft && <div className="grid gap-4 sm:grid-cols-2">
            {labelDetailFields.map(([key, label, max]) => (
              <label className="form-label" key={key}>{label}
                <Input {...form.register(`details.${key}`)} maxLength={max} placeholder="Optional" />
              </label>
            ))}
          </div>}
          {panels.fields.map((field, index) => <fieldset key={field.id} className="panel-form">
            <legend className="px-1 font-bold">Nutrition panel {panels.fields.length > 1 ? index + 1 : ''}</legend>
            <div className="mb-4 flex flex-wrap items-end gap-3">
              <label className="form-label">Measurement basis<select className="field" {...form.register(`panels.${index}.basis`)}>
                {Object.entries(basisNames).map(([value, label]) => <option value={value} key={value}>{label}</option>)}
              </select></label>
              {currentPanels[index]?.basis === 'per_serving' && <>
                <label className="form-label">Serving size<Input inputMode="decimal" placeholder="Optional" {...form.register(`panels.${index}.servingSize`)} /></label>
                <label className="form-label">Unit<select className="field" {...form.register(`panels.${index}.servingUnit`)}>
                  <option value="g">g</option><option value="ml">mL</option>
                </select></label>
              </>}
              {panels.fields.length > 1 && <Button variant="ghost" aria-label={'Remove nutrition panel ' + (index + 1)} onClick={() => {
                panels.remove(index); setConfirmed(false); analyze.reset()
              }}><Trash2 size={18} aria-hidden="true" /></Button>}
            </div>
            {errors.panels?.[index]?.basis && <p className="field-error" role="alert">{errors.panels[index]?.basis?.message}</p>}
            {errors.panels?.[index]?.servingSize && <p className="field-error" role="alert">{errors.panels[index]?.servingSize?.message}</p>}
            <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-5">
              {nutrients.map(([key, label, unit]) => {
                const error = errors.panels?.[index]?.amounts?.[key]?.message
                const errorId = 'panel-' + index + '-' + key + '-error'
                return <label key={key} className="form-label">{label} ({unit})
                  <Input inputMode="decimal" placeholder="—" aria-invalid={Boolean(error)} aria-describedby={error ? errorId : undefined}
                    {...form.register(`panels.${index}.amounts.${key}`)} />
                  {error && <span className="field-error" id={errorId}>{error}</span>}
                </label>
              })}
            </div>
          </fieldset>)}
          <Button variant="outline" disabled={panels.fields.length >= 3} onClick={() => {
            addPanel(); setConfirmed(false); analyze.reset()
          }}><Plus size={17} aria-hidden="true" />Add another nutrition basis</Button>
          <div className="grid gap-4 sm:grid-cols-2">
            <label className="form-label">Ingredient list<textarea className="field" rows={3} maxLength={6000} {...form.register('ingredients')} /></label>
            <label className="form-label">Allergen declaration<textarea className="field" rows={3} maxLength={1000} {...form.register('allergens')} /></label>
          </div>
          {draft && <label className="flex items-start gap-2 font-medium">
            <input type="checkbox" className="mt-1 accent-primary" checked={confirmed}
              onChange={event => { event.stopPropagation(); setConfirmed(event.target.checked) }} />I checked these fields against the label.
          </label>}
          {analyze.isError && <ErrorNotice message={
            analyze.error instanceof ApiError && analyze.error.fields.length
              ? analyze.error.fields.map(field => field.message).join(' ')
              : analyze.error.message
          } />}
          <Button type="submit" disabled={analyze.isPending || extract.isPending || Boolean(draft && !confirmed)}>
            <ScanLine size={18} aria-hidden="true" />{analyze.isPending ? 'Analyzing…' : 'Analyze label'}
          </Button>
          </fieldset>
        </form>
      </Card>
    </section>
    {analyze.data && analyze.variables && <section ref={report} tabIndex={-1} className="mt-7 scroll-mt-6 outline-none">
      <h2 className="mb-4 text-2xl font-bold">{form.getValues('name') || 'Your label report'}</h2>
      <ScannerResearch name={analyze.variables.label.name}/>
      <Report category={analyze.variables.label.category} productName={analyze.variables.label.name ?? undefined} assessment={analyze.data}
        claimInput={{ label: analyze.variables.label, label_source: analyze.variables.source }} />
    </section>}
  </div>
}
