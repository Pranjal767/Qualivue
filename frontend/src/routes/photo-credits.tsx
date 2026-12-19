import legacy from '@/lib/catalogue-images.json'
import fruit from '@/lib/fruit-photo-credits.json'
const photos = { ...legacy, ...fruit }
import { SourceLink } from '@/components/source-link'

export function PhotoCredits() {
  return <article className="shell page photo-credits">
    <h1>Catalogue photo credits</h1>
    <p className="intro">Illustrative photographs of foods. Packaging does not identify a tested brand, batch or endorsement. Photographs provide no evidence of quality or safety.</p>
    <div className="product-grid">{Object.entries(photos).map(([code, photo]) => <section id={code} key={code}>
      <img src={photo.src} width={960} height={720} alt={photo.caption} loading="lazy" />
      <h2>{code}</h2><p>{photo.title}</p><p>{photo.author || 'Author not recorded in source metadata'}</p>
      <SourceLink href={photo.source} className="text-link">Original photograph</SourceLink>
      <p>{photo.licenseUrl ? <SourceLink href={photo.licenseUrl} className="text-link">{photo.license}</SourceLink> : photo.license}</p>
      <p>{photo.changes}</p>
    </section>)}</div>
  </article>
}
