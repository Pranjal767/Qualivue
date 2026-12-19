# Talk4Food Research Methodology

This protocol describes how Talk4Food researches food products and records evidence. It is intended for researchers preparing dossiers and structured evidence records. It does not certify any product, brand, laboratory or result.

## 1. Research objectives

For each product, the research should:

- Identify relevant adulteration, contamination, quality defects and mislabelling concerns, distinguishing established hazards from allegations or hypotheses.
- Establish which claims are supported by inspected sources, which are contradicted, and which remain unknown.
- Assess a result only against a standard applicable to the exact product category, variant, sample and measurement basis.
- Avoid blanket safety or adulteration verdicts about brands. A result describes only the tested sample unless stronger evidence supports a carefully scoped conclusion.

The absence of a located report is not evidence that a product passed testing or is safe.

## 2. Product identification

Before collecting results, define the product identity:

1. Record its common name, intended use, ingredients or composition where known, processing/form, and package or label description when available.
2. Identify the applicable FSSAI food category, definition, regulatory classification and exact standard. Distinguish products that sound similar but are governed differently, such as a milk class, paneer fat class, whole spice versus powder, or fruit juice versus fruit drink.
3. Record brand, exact variant/SKU, declared type, pack size and label identifiers only when a source establishes them. Record sample and batch identity separately; do not assume two variants or lots are the same product.
4. Explain the scope of each standard. Species, fat class, processing method, fruit content, blend composition or measurement basis can change the applicable requirement. If identity is insufficient to select a requirement, leave the comparison unresolved.

Do not fill missing identity fields by inference from a brand name, product photograph or category-level description.

## 3. Source hierarchy

Use the highest-authority source available for the specific claim, while recording source limitations:

1. **FSSAI regulations and Gazette notifications** — primary sources for mandatory Indian requirements, clause wording, amendments and effective dates.
2. **Official government testing and enforcement records** — primary records for the stated sample, action or finding; verify the notice/report itself and its scope.
3. **NABL accreditation and laboratory scope records** — evidence of a laboratory's accreditation status and covered methods at a particular time. These records establish capability/scope, not that an individual report is authentic.
4. **Independent laboratory reports** — primary sample evidence when the original report and its provenance can be inspected. Record provenance gaps rather than treating an attributed result as fully authenticated.
5. **Peer-reviewed research** — useful for methods, mechanisms and population-level context; it is not proof about a named commercial product unless that product and sample were actually studied.
6. **Manufacturer declarations** — evidence of what the manufacturer states, not independent confirmation.
7. **Credible news reporting** — secondary leads and context; follow links to original reports, notices or data before making a factual result claim.
8. **Consumer/home screening tests** — preliminary screening only. Record the test and limitations; do not treat it as confirmatory laboratory evidence.
9. **Community submissions** — unverified leads unless independently corroborated. Protect submitter privacy and do not publish personal information unnecessarily.

The hierarchy is claim-specific: for example, an official notice can establish that an enforcement action occurred, but the notice's own sample and procedural scope still govern what it proves.

## 4. Evidence collection

For every source, record its type, title/issuer, original URL, publication or issue date when stated, retrieval date, source verification status and relevant notes. Preserve the source document or a stable reference where permitted; retain the exact cited passage/page or table for extracted claims. Do not silently substitute a search snippet or secondary summary for the original.

For every laboratory or testing record, capture only information actually present:

- Product, brand and exact variant; sample description and batch/lot/code.
- Sample collection and test dates, report date and report/reference number.
- Laboratory name and stated accreditation details.
- Parameter, measured value as reported, original unit, comparator (including `<`, `>`, ranges or “not detected”), measurement basis, method and relevant detection/quantification limit if stated.
- Applicable limit, full standard/clause/version, effective date, units, basis and applicability decision.
- Original report/source URL, publication date, retrieval date, page/table reference and verification notes.

Keep unknown values null or explicitly unknown. Do not invent dates, batches, laboratory credentials, methods, results or legal limits. Preserve original values and units alongside any normalized representation; never replace the original. Where the source only reports a qualitative interpretation, record it as such rather than manufacturing a numeric value.

## 5. Laboratory verification

When accreditation is claimed:

1. Search the relevant NABL accreditation record and verify the laboratory identity and certificate number against the original report, where available.
2. Check validity dates against the sample test date, not just today's accreditation status.
3. Inspect the exact scope: analyte/parameter, method, sample matrix/category and relevant facility. A laboratory may be accredited for some tests but not others.
4. Record whether the scope record was inspected and any mismatch or missing identifier.
5. Independently assess report provenance: original document, report number, issuing laboratory, sample identity and chain-of-custody information where available.

Accreditation alone does not authenticate an individual report, prove that a sample was correctly collected, or establish that a reported result belongs to a current product. Do not generalize a sample-specific result to a brand, all variants, other batches or current production.

## 6. Standards verification

Before making a legal comparison, inspect the exact primary document and record:

- Regulation/document name, clause/table/appendix, version or amendment.
- Gazette notification and effective date, when applicable.
- Product category and variants to which the clause applies.
- Parameter definition, limit/operator, unit, measurement basis and analytical method.
- Whether the requirement is mandatory and any stated sampling or point-of-sale applicability.

Distinguish mandatory FSSAI legal limits from voluntary BIS or other specifications, contractual requirements, scientific reference values and limits quoted only by a secondary source. A voluntary standard is not a legal requirement unless made applicable by law or contract. If a current clause, amendment or category applicability cannot be verified, mark it unresolved and do not compare a result as compliant/non-compliant.

## 7. Evidence interpretation

Compare a result with a limit only when the product/category, parameter definition, analytical method, matrix, unit, measurement basis and relevant time/version are compatible. Convert units only when the conversion is valid and fully documented; retain the original value and unit.

Preserve qualifiers such as “less than,” “not detected,” ranges, estimated values and qualitative report conclusions. “Not detected” is not zero; do not infer a detection limit if the report does not state one. Keep results from different samples, batches, dates or methods as separate evidence records.

Describe uncertainty explicitly: missing provenance, incomplete report tables, method limitations, unknown sample dates, conflicting standards, or conflicting results. Present contradictory credible evidence side by side with source and scope; do not average it away or select a preferred result without justification. If compatibility or applicability is uncertain, state that no valid comparison can yet be made.

## 8. Verification labels

Use the established labels without silently upgrading legacy records:

- `VERIFIED_PRIMARY_SOURCE` — the original authoritative source was inspected for the stated record. This label does not automatically authenticate every claim or result reproduced by that source.
- `SOURCE_FOUND_NOT_FULLY_VERIFIED` — a relevant source was located, but material provenance, scope, applicability or authenticity details remain unresolved.
- `SECONDARY_SOURCE` — the record relies on reporting or commentary rather than an inspected original source.
- `SELF_DECLARED` — the information is a manufacturer's or other interested party's own declaration.
- `COMMUNITY_UNVERIFIED` — submitted by a community member and not independently corroborated.
- `NOT_FOUND` — a documented search within the stated scope/date did not locate the specified source or record. It is not a test result and does not imply pass, failure or safety.

Track three separate dimensions:

1. **Source verification:** Is the cited source authentic, primary, accessible and correctly identified?
2. **Evidence verification:** Is the underlying claim or result sufficiently traceable and applicable to the stated product/sample?
3. **Publication status:** Is this research record a draft, reviewed, published or withheld?

Do not collapse these into one status. A published record may contain unverified evidence; an authentic official report may still have incomplete sample provenance. Record search scope and date for `NOT_FOUND`.

## 9. Consumer communication

For each material finding, explain in plain language:

- What the source directly reports and what Talk4Food interprets from it.
- Which exact product/sample/period it concerns and what it does not establish.
- Whether the result was compared with a verified applicable limit, and any limits to that comparison.
- Whether evidence is historical, incomplete, conflicting or unavailable.

Label historical tests with their dates and do not present them as current brand status. Explain that home tests are preliminary screening, not proof of adulteration or safety. Do not publish unverified allegations as established facts, imply a brand-wide verdict from one sample, or use “safe,” “unsafe,” “pass” or “fail” without a supported, scoped basis.

## 10. Research gaps and review

Keep a product-specific gap list. Each gap should identify:

- What is unknown or disputed and why it matters.
- The exact record needed to resolve it (for example, a current Gazette amendment, a clause/page, the original report, a batch identifier, or the applicable laboratory scope).
- Where and how to search, the result of the search, and the next verification step.
- Whether the gap prevents a legal comparison, sample finding or consumer conclusion.

Before publication, a human reviewer should check source identity and access, quotations and transcription, product match, standard version/effective date, method/unit/basis compatibility, status labels, privacy, and wording of conclusions. Keep a review trail. If material evidence remains insufficient or contradictory, publish the limitation or withhold the conclusion; do not fill the gap with a guess.

## 11. Batch 1 application

The original review was a snapshot of the Batch 1 records. Follow-up work on 2026-12-19 added source-checked Honey and Turmeric findings below. Earlier evidence records and their statuses were retained; newly verified standards and evidence are separate records. The reviewed Batch 1 files were untracked in the original checkout and were not present on `origin/features` at the time of the methodology commit.

| Product | Methodology already followed | Actual deviations and unresolved issues |
|---|---|---|
| Paneer | The dossier distinguishes paneer fat classes, cites FSSAI 2.1.16 separately from the voluntary BIS specification, keeps the 2018 comparative results historical, and distinguishes controlled/peer-reviewed research from brand evidence. The report's stated lab and batch gaps are disclosed. Reviewed files: `docs/research/batch-01/paneer/dossier.md`, `evidence.json`, `research-gaps.md`. | The 2018 report does not identify its laboratory, report number, batch, collection date or test date; NABL scope was not checked. Evidence uses a single `verification_status` rather than consistently separating source and evidence verification. Some result fields remain qualitative (for example, titratable acidity “reported as slightly high”), so they cannot be compared numerically. Current microbiological applicability and later amendments remain open. |
| Milk | The dossier records species and standardized classes, their separate fat/SNF requirements and basis; it says no brand result is claimed and requires a method to come from a report or official method. Reviewed files: `docs/research/batch-01/milk/dossier.md`, `evidence.json`, `research-gaps.md`. | No brand/variant/batch laboratory report, manufacturer declaration or verified current enforcement record was included. The exact current clause/amendments and microbiological requirements still need review. General hazards are listed, but no brand-specific result follows from them. |
| Ghee | The dossier records the FSSAI ghee category and numeric composition values from the dairy compendium, and states that no brand/batch report is verified. Reviewed files: `docs/research/batch-01/ghee/dossier.md`, `evidence.json`, `research-gaps.md`. | The exact fatty-acid composition table is not transcribed in the standards record; no brand/batch test, current enforcement record or authenticated manufacturer declaration was included. Test methods and current amendment applicability need source-level confirmation. |
| Honey | The dossier records the 2021 Gazette amendment and current honey limits separately from the 2023 compendium, and preserves the 2015 Consumer Voice sample-specific results, company replies and provenance gaps. Reviewed files: `docs/research/batch-01/honey/dossier.md`, `standards.json`, `evidence.json`, `sources.json`, `research-gaps.md`. | The comparative report does not disclose its laboratory identity, original report, sample batches or test dates; claimed NABL accreditation and scope remain unchecked. Exact analytical method documents and a current brand/batch report remain outstanding. Legacy partial-status records were not silently upgraded. |
| Turmeric powder | The dossier records current FSSAI 2.9.18 powder limits, distinguishes whole turmeric and oleoresin, transcribes Appendix B Table 3, and cites the original 2020 microbiological amendment. It includes a peer-reviewed 2024 South Asian study as aggregate research, not a brand finding. Reviewed files: `docs/research/batch-01/turmeric/dossier.md`, `standards.json`, `evidence.json`, `sources.json`, `research-gaps.md`. | Original Gazette history/effective date for 2.9.18(2), chemical methods and contaminant/pesticide limits remain unresolved. The 2024 pesticide order is image-based and untranscribed; the research paper full text is paywalled. No brand/batch report or product-specific enforcement result was verified. |

Across Batch 1, official FSSAI standards are now cited for all five products, with clause-level gaps still open for some products. The Paneer comparative report and Honey's historical comparative report have incomplete laboratory/sample provenance. Turmeric's peer-reviewed study is not brand/batch-specific and its full text was not reviewed. No original brand/batch-specific reports were verified for Milk, Ghee, Honey or Turmeric, and no current brand/batch enforcement finding is recorded. Historical company responses for Honey are self-declared/reported responses, not authenticated certificates. Existing records use inconsistent status fields: Paneer generally has `verification_status`; some other Batch 1 records include both that field and `source_verification_status`, but they do not consistently record a separate `evidence_verification_status`. This is a schema inconsistency, not grounds to upgrade or downgrade a record in place.

Accordingly, Batch 1 is **not fully verified** merely because this methodology is now documented. Its existing unknowns, source statuses and publication statuses remain as recorded until the underlying evidence is independently reviewed.
