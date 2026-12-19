import { BrowserMultiFormatReader, BarcodeFormat, type IScannerControls } from '@zxing/browser'
import { useEffect, useRef, useState } from 'react'
import { Link } from 'react-router'
import { Camera, CameraOff, ImageUp, ScanLine, Search, Type } from 'lucide-react'
import { api, type Product } from '@/lib/api'
import { ProductImage } from '@/components/catalog'
import { ErrorNotice, Loading } from '@/components/status'
import { Button, Card, Input } from '@/components/ui/primitives'

const acceptedTypes = ['image/jpeg', 'image/png', 'image/webp']
const gtinFormats = [BarcodeFormat.EAN_8, BarcodeFormat.EAN_13, BarcodeFormat.UPC_A, BarcodeFormat.UPC_E]

function validGtin(value: string) {
  const digits = value.replace(/\s/g, '')
  if (!/^(?:\d{8}|\d{12}|\d{13}|\d{14})$/.test(digits)) return false
  const body = digits.slice(0, -1)
  const checksum = [...body].reverse().reduce(
    (sum, digit, index) => sum + Number(digit) * (index % 2 === 0 ? 3 : 1), 0,
  )
  return (10 - checksum % 10) % 10 === Number(digits.at(-1))
}

export function FoodScannerPage() {
  const video = useRef<HTMLVideoElement>(null)
  const controls = useRef<IScannerControls | null>(null)
  const handled = useRef(false)
  const reader = useRef<BrowserMultiFormatReader | null>(null)
  if (!reader.current) {
    reader.current = new BrowserMultiFormatReader()
    reader.current.possibleFormats = gtinFormats
  }
  useEffect(() => () => {
    controls.current?.stop()
  }, [])

  const [cameraActive, setCameraActive] = useState(false)
  const [barcode, setBarcode] = useState('')
  const [scanMessage, setScanMessage] = useState('')
  const [scanError, setScanError] = useState('')
  const [lookupBusy, setLookupBusy] = useState(false)
  const [lookupError, setLookupError] = useState('')
  const [matches, setMatches] = useState<Product[] | null>(null)

  function stopCamera() {
    controls.current?.stop()
    controls.current = null
    setCameraActive(false)
  }

  async function findProduct(value: string) {
    const code = value.replace(/\s/g, '')
    if (!validGtin(code)) {
      setScanError('Enter or scan a valid 8, 12, 13 or 14 digit product barcode.')
      setMatches(null)
      return
    }
    stopCamera()
    setBarcode(code)
    setScanError('')
    setLookupError('')
    setMatches(null)
    setLookupBusy(true)
    setScanMessage('Barcode detected. Looking for a matching food product…')
    try {
      const page = await api.searchBarcode(code)
      setMatches(page.items)
      setScanMessage(page.items.length ? 'Product lookup finished.' : 'Barcode read. No matching product was found in the catalog.')
    } catch (error) {
      setLookupError(error instanceof Error ? error.message : 'The catalog lookup failed. Try again.')
      setScanMessage('Barcode read, but the product lookup could not be completed.')
    } finally {
      setLookupBusy(false)
    }
  }

  async function startCamera() {
    if (!video.current || !reader.current) return
    if (!navigator.mediaDevices?.getUserMedia) {
      setScanError('Camera scanning is unavailable in this browser. Upload a barcode photo or enter the digits instead.')
      return
    }
    stopCamera()
    handled.current = false
    setScanError('')
    setLookupError('')
    setMatches(null)
    setScanMessage('Point the camera at the package barcode.')
    try {
      controls.current = await reader.current.decodeFromVideoDevice(undefined, video.current, result => {
        if (!result || handled.current) return
        handled.current = true
        void findProduct(result.getText())
      })
      setCameraActive(true)
    } catch {
      setScanError('Could not start the camera. Allow camera access or use a photo or manual entry.')
    }
  }

  async function readImage(file: File | undefined) {
    if (!file) return
    stopCamera()
    handled.current = false
    setScanError('')
    setLookupError('')
    setMatches(null)
    setScanMessage('Reading barcode from image…')
    if (!acceptedTypes.includes(file.type) || file.size > 10 * 1024 * 1024) {
      setScanMessage('')
      setScanError('Choose a JPEG, PNG or WebP image of 10 MiB or less.')
      return
    }
    const imageUrl = URL.createObjectURL(file)
    try {
      const result = await reader.current!.decodeFromImageUrl(imageUrl)
      handled.current = true
      await findProduct(result.getText())
    } catch {
      setScanMessage('')
      setScanError('No supported product barcode was found. Try a sharper photo with the full barcode visible.')
    } finally {
      URL.revokeObjectURL(imageUrl)
    }
  }

  function submitManual(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault()
    handled.current = true
    void findProduct(barcode)
  }

  const exactMatches = (matches ?? []).filter(product => product.barcode === barcode)

  return <div className="shell page">
    <h1>Food Scanner</h1>
    <p className="intro">Scan a package barcode to look for a catalog match. You can also upload a food label photo for OCR and review.</p>

    <Card className="my-6 p-5 sm:p-6">
      <div className="flex items-center gap-3">
        <span className="banner-icon"><ScanLine size={21} aria-hidden="true" /></span>
        <h2 className="text-xl font-bold">Scan a barcode</h2>
      </div>
      <p className="my-3 text-sm text-muted-foreground">Use the camera, upload a clear barcode photo, or type the barcode digits. Codes are checked before lookup.</p>

      <div className="flex flex-wrap gap-3">
        <Button type="button" onClick={() => void startCamera()} disabled={cameraActive}>
          <Camera size={18} aria-hidden="true" />{cameraActive ? 'Camera scanning' : 'Start camera'}
        </Button>
        {cameraActive && <Button type="button" variant="outline" onClick={stopCamera}>
          <CameraOff size={18} aria-hidden="true" />Stop camera
        </Button>}
      </div>
      <video ref={video} className={cameraActive ? 'mt-4 block max-h-80 w-full rounded-xl bg-black object-contain' : 'hidden'} muted autoPlay playsInline aria-label="Live barcode camera preview" />

      <label className="form-label mt-5 block">Upload a barcode photo
        <input className="file-input mt-2" type="file" accept={acceptedTypes.join(',')} capture="environment"
          onChange={event => void readImage(event.target.files?.[0])} />
      </label>
      <p className="mt-2 text-xs text-muted-foreground">
        Test images: <a className="text-link" href="/examples/synthetic-ean13.png" download>EAN-13</a>
        {' · '}<a className="text-link" href="/examples/synthetic-ean8.png" download>EAN-8</a>
        {' · '}Both are synthetic codes without catalog listings.
      </p>

      <form className="mt-5 flex flex-wrap items-end gap-3" onSubmit={submitManual}>
        <label className="form-label min-w-[15rem] flex-1">Barcode digits
          <Input inputMode="numeric" autoComplete="off" maxLength={14} value={barcode}
            onChange={event => setBarcode(event.target.value.replace(/[^\d\s]/g, ''))} placeholder="e.g. 5901234123457" />
        </label>
        <Button type="submit" disabled={lookupBusy || !barcode.trim()}>
          <Type size={17} aria-hidden="true" />Look up barcode
        </Button>
      </form>

      {scanError && <div className="mt-4"><ErrorNotice message={scanError} /></div>}
      <p className="mt-3 text-sm text-muted-foreground" role="status" aria-live="polite">{scanMessage}</p>
      {lookupBusy && <Loading label="Searching the food catalog…" />}
      {lookupError && <div className="mt-3"><ErrorNotice message={lookupError} retry={() => void findProduct(barcode)} /></div>}
      {matches && <section className="mt-5" aria-labelledby="barcode-results-title">
        <h3 id="barcode-results-title" className="font-bold">{exactMatches.length ? 'Barcode match' : matches.length ? 'Possible catalog results' : 'No catalog match'}</h3>
        {matches.length > 0
          ? <ul className="mt-3 grid gap-3 sm:grid-cols-2">
            {matches.map(product => <li key={product.id}>
              <Link to={'/catalog/' + encodeURIComponent(product.id)} className="flex h-full items-center gap-3 rounded-xl border bg-white p-3 hover:border-primary focus-visible:outline-2 focus-visible:outline-offset-2">
                <ProductImage product={product} className="size-20 shrink-0" />
                <span className="min-w-0">
                  <strong className="block truncate">{product.name}</strong>
                  <small className="block text-muted-foreground">{[product.brand, product.variant].filter(Boolean).join(' · ') || 'Pack details unavailable'}</small>
                  <small className="mt-1 flex items-center gap-1 font-semibold text-primary">View product <Search size={13} aria-hidden="true" /></small>
                </span>
              </Link>
            </li>)}
          </ul>
          : <p className="mt-2 text-sm text-muted-foreground">The code was read, but no matching listing is available. You can still scan the printed food label.</p>}
      </section>}
    </Card>

    <Card className="p-5 sm:p-6">
      <div className="flex items-center gap-3"><span className="banner-icon"><ImageUp size={21} aria-hidden="true" /></span><h2 className="text-xl font-bold">Read the food label</h2></div>
      <p className="my-3 text-sm text-muted-foreground">Use OCR to draft label fields, then review them against the package before analysis.</p>
      <Link to="/label" className="text-link"><ScanLine size={17} aria-hidden="true" />Open label OCR scanner</Link>
    </Card>
  </div>
}
