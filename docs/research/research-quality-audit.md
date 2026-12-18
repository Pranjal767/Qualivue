# Talk4Food Research Quality Audit

**Audit date:** 2026-12-19
**Scope:** Existing Batch 1 and Batch 2 research files only. No batch files or application code were changed.

## Repository and validation state

- `git fetch origin` completed. The checked-out branch is **`main`**, not `features`. Local `HEAD` and `origin/features` both point to `8f1c483` (`research: add Talk4Food batch 2 dossiers`); `origin/features` has no commits beyond that batch. No newer collaborator commit was visible after fetch.
- `main` is one commit ahead of `origin/main` and the worktree has pre-existing modifications and untracked files, including the untracked `docs/research/batch-01/`. They were preserved. No branch switch was attempted because it could interact with those changes.
- Both research batches exist and contain the expected five product folders. All 30 product JSON files (15 per batch) parsed successfully.
- HTTP HEAD checks on 2026-12-19 returned 200 for the FSSAI compendium/page, Consumer Affairs reports and Archive.org BIS mirror. PubMed returned 203 in the command-line check and the page reader encountered a cookie requirement. This is a retrieval limitation, not evidence that the URLs are broken. No confirmed 4xx/5xx source URL was found.

## Batch-wise findings

### Batch 1 — Paneer, Milk, Ghee, Honey, Turmeric

- Paneer has an inspected FSSAI dairy standard and retained BIS material. The Department of Consumer Affairs 2018 comparative report is accessible, with sample-level results transcribed for named brands, but the report does not provide complete laboratory identity, report identifiers, batch codes or collection/test dates. Its historical microbiology interpretations must not be presented as current brand findings.
- Milk and ghee have FSSAI dairy-standard records, but this pass found no original brand/batch-linked independent report or verified current enforcement record. The milk dossier also correctly notes that results need the exact milk species/class.
- Honey and turmeric records explicitly leave limits unknown pending exact current standard and amendment verification. No independent brand/batch report was verified for either.
- The batch summary and product gaps are candid about these absences. A completed record marked `NOT_FOUND` documents a search outcome; it is not evidence that a product passed or failed.

### Batch 2 — Red Chilli, Mustard Oil, Basmati Rice, Besan, Packaged Fruit Juice

- Basmati rice and besan have numerical requirements transcribed from the official FSSAI cereal-products compendium dated 2023-10-05. Confirm the latest Gazette amendments and applicable methods before treating these as current legal comparisons.
- The red-chilli and mustard-oil records leave category clauses, limits and methods unresolved. No original brand/batch-specific reports or current enforcement records were found for these products.
- The 2013 orange-juice/beverage and 2018 mixed-fruit reports are accessible primary government-published comparative reports, but their results remain incompletely verified as evidence: lab names, report identifiers, batch identifiers and test dates are absent from the accessible material. The dossiers appropriately describe them as historical. The juice standards file itself says its requirements are transcribed from reports and require confirmation against current FSSAI clauses; those values should not be treated as independently verified current legal limits.
- No current official brand/batch enforcement record was verified for Batch 2.
- The Batch 2 summary’s status counts combine source and evidence records rather than count unique documents: the nine `NOT_FOUND` entries are search-result placeholders, not nine independent negative findings. Label these counts as record counts if retained.

## Product-wise gaps and records needed

Priority order below reflects the need to establish applicable requirements and obtain traceable, sample-specific evidence; it is not a product-risk ranking.

| Priority | Product | Material gap | Specific records needed |
|---|---|---|---|
| 1 | Honey | Current applicable honey clause, amendments, numerical limits and test methods are not established; no independent sample report. | Latest FSSAI sweetening-agents/honey compendium text and relevant Gazette amendments; official methods for sugar profile, HMF, diastase and C4-sugar analysis; full lab report for an exact product and batch. |
| 2 | Red chilli powder | Exact chilli-powder standard and numerical requirements for quality/contaminants are unresolved; no original report. | Latest FSSAI spices-and-condiments standard and amendments; official methods and applicable contaminant/colour provisions; report with sample, batch, methods, results and lab scope. |
| 3 | Mustard oil | Exact oil standard and methods/limits for identity and argemone/mineral-oil testing are unresolved; no original report. | Latest FSSAI fats-and-oils standard and amendments; official analysis methods for oil characteristics and adulterants; complete batch-specific report and laboratory scope. |
| 4 | Turmeric powder | Exact turmeric clause, limits and methods for curcumin, contaminants and prohibited colours remain unresolved; no original report. | Latest FSSAI spices-and-condiments standard/amendments and applicable contaminant rules; official analytical methods; complete sample- and batch-linked report. |
| 5 | Packaged fruit juice | Category distinctions and cited TSS/acidity/preservative requirements need primary legal-source confirmation; historic evidence has incomplete provenance. | Current FSSAI fruit/vegetable-product and beverage standards with amendments and methods; the original laboratory reports and accreditation-scope records underlying the 2013/2018 comparative reports; newer reports with batch details. |
| 6 | Paneer | 2018 comparative findings lack lab/report and batch provenance; current microbiological applicability needs clause-level confirmation. | Current FSSAI dairy standard, Appendix B and amendments; original report/lab identifiers and sampling details; current report for an identified variant and batch. |
| 7 | Basmati rice | Standard values are transcribed, but latest amendment status and report-backed identity testing remain open. | Current FSSAI/Gazette text and official PCR or other applicable identity method; independent report identifying variety/product, sample and batch. |
| 8 | Besan | Standard values are transcribed, but current amendment status and product-level evidence remain open. | Current FSSAI/Gazette text and official methods; independent report covering relevant composition/adulteration parameters with sample and batch provenance. |
| 9 | Milk | No brand/variant/batch result; interpretation depends on species and standardized class. | Current FSSAI dairy standard and microbiological requirements; exact package/class declaration; full report for a matching product and batch. |
| 10 | Ghee | No brand/batch report; fatty-acid requirements are not fully transcribed in the standards record. | Current FSSAI milk-fat standard/amendments and applicable analytical methods; complete fatty-acid/adulteration report with sample and batch provenance. |

For any report used as evidence, request the complete original report, report number, exact product/variant, sample and batch identifiers, collection and test dates, methods and original units. Verify the laboratory’s accreditation validity and scope for the method and date separately; accreditation alone does not authenticate a report. Search official FSSAI/state enforcement and recall records by product, brand and lot, and retain the original record or notice.

## Schema and editorial consistency

- Batch 1 evidence and source records generally use one `verification_status` field. Batch 2 separates `source_verification_status`, `evidence_verification_status` and `publication_status`. Batch 1 therefore cannot consistently distinguish whether the source or the underlying claim/result was verified. Adopt the Batch 2 distinction in future batches without rewriting existing records until an explicit migration is approved.
- Status properties are not uniform: some Batch 1 source records omit publication status; standards use variants such as `status`, `verification_status`, `effective_date`, or a descriptive section string. Keep unknown values explicit and normalize future records to documented field names.
- Standards structures vary between numeric operator/limit fields and free-text requirements. This complicates consistent legal comparisons. Future records should preserve the exact source clause, effective date, category, measurement basis, original unit, method and numeric comparator where available; do not convert unresolved prose into numeric limits.
- Batch 2’s `NOT_FOUND` evidence placeholders are useful for transparency but should remain clearly distinct from published evidence and actual laboratory observations.
- The Batch 2 summary contains the phrase “saffron-like” in its human-review requirements, although saffron is outside Batch 2. This appears to be an editorial carry-over and should be corrected in a future summary-only cleanup.

No evidence in these files supports a blanket safety conclusion for any product or brand. Sample findings, where present, must remain limited to the exact tested sample and source limitations stated above.
