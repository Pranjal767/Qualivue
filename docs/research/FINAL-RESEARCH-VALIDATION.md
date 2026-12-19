# Talk4Food Automated Research Output — Final Validation

**Audit date:** 2026-12-19  
**Scope:** All 40 catalogue products in Batches 1–5, their generated `sources.json` and `research-gaps.md`, and [`tools/research_scraper.py`](../../tools/research_scraper.py).

## Executive result

The generated files are structurally usable as an **unverified discovery queue**, but they are **not ready for ingestion as evidence or publication**. The all-products run reported 685 newly appended candidates. The final files contain 714 automated (`AUTO-`) records because 29 Paneer candidates had already been appended by the preceding single-product smoke run.

The corrected validator completed successfully. Its prior failure was in the audit command: it treated JSON `retrieval: null` as an object. The corrected check normalizes it with `record.get("retrieval") or {}`. All 40 products have a `sources.json` and `research-gaps.md`; all JSON files parsed.

## Validation counts

| Check | Result |
|---|---:|
| Catalogue products / product output pairs | 40 / 40 |
| Automated records in final files | 714 |
| Added during the all-products run | 685 |
| Existing non-automated source records still present | 35 |
| JSON parse failures | 0 |
| Automated records associated with the expected product ID | 714 / 714 |
| Automated records with both verification statuses unverified and publication unpublished | 714 / 714 |
| Syntactically valid, credential-free HTTP(S) URLs | 712 / 714 |
| Malformed URLs | 2 |
| Duplicate canonical URLs within one product | 0 |
| URLs repeated across multiple product IDs | 39 URL groups; 65 extra occurrences |
| Original tracked Batch 2 source records compared with `HEAD` | 6 checked; 0 missing or changed |

The 39 cross-product URL groups are not necessarily duplicates in meaning—a regulation or study may cover several foods—but each product association needs checking. The two malformed URLs contain mojibake/unescaped path characters and point to unrelated Microsoft Windows support pages.

## Product relevance and classification

Relevance was recalculated using whole product-name/alias phrases in the title or snippet. These are screening signals, **not human relevance decisions**.

| Direct text match | Records |
|---|---:|
| Product phrase in title | 158 |
| Product phrase in snippet only | 72 |
| No direct product phrase in title or snippet | 484 |

Seven records stored as `high` by the scraper become `medium` under whole-phrase matching; the scraper uses substring matching. A low result is not automatically irrelevant, but it lacks a direct product match and should not be treated as evidence without inspection.

| Automated source classification | Records |
|---|---:|
| News | 513 |
| Scientific | 173 |
| Official | 25 |
| Manufacturer | 3 |
| Laboratory | 0 |
| Independent testing | 0 |

The scraper assigns otherwise-unclassified results to `news`; that is a fallback label, not a verified source-type determination. The generated set includes clearly irrelevant results, including Windows support pages, a travel-booking page, a U.S. border form, an entertainment page, and adult-content forum results. Examples include Besan/Black Pepper results from Microsoft support, a Red Chilli result from RedBus, an Iodised Salt result linking to a U.S. I-94 PDF, and Saffron forum results. The only PDF extracted was that I-94 form (2 pages; 1,326 extracted characters), not a food or laboratory document.

There are no records labelled laboratory or independent testing. This does **not** establish that no such reports exist; it reflects this scraper run and its classification heuristics.

## Retrieval, access, and metadata

| Retrieval outcome | Records |
|---|---:|
| Retrieved with an extraction record | 149 |
| Retrieval errors | 51 |
| Not fetched because of the five-page-per-product cap | 512 |
| Malformed URLs not suitable for retrieval | 2 |
| Successful retrievals with empty extracted text | 3 |

The 51 retrieval errors comprise 40 HTTP 403 responses, 6 TLS certificate failures, 2 timeouts, 2 DNS failures, and 1 TLS EOF. The run also logged one Bing anti-automation challenge; it was not bypassed. Frequently affected hosts included Zhihu (18), Britannica (13), adult-content forums (5), BigBasket (3), and RedBus (2). HTTP 403 means the scraper could not retrieve the page; it does not prove that the URL is invalid or that a user cannot access it through another permitted route.

The three empty extractions were Amul Milk and Ghee listing pages and an IMDb page returned for Honey. They provide no usable extracted text. The 512 unattempted pages have search-result metadata/snippets only; their accessibility and contents remain unknown.

Metadata completeness across the 714 automated records:

- Titles present: 714.
- Snippets missing: 4.
- Publication dates missing: 535.
- Dates that are present come from search metadata or snippet text and have not been independently checked against the original publication.

## Counts by batch

“No retrieval” includes candidates not fetched under the cap and the two malformed URLs.

| Batch | Automated records | Title match | Snippet-only match | No direct phrase | Retrieved | Failed | No retrieval |
|---|---:|---:|---:|---:|---:|---:|---:|
| Batch 1 | 68 | 27 | 11 | 30 | 23 | 2 | 43 |
| Batch 2 | 119 | 12 | 7 | 100 | 21 | 4 | 94 |
| Batch 3 | 168 | 36 | 14 | 118 | 34 | 16 | 118 |
| Batch 4 | 206 | 37 | 18 | 151 | 36 | 14 | 156 |
| Batch 5 | 153 | 46 | 22 | 85 | 35 | 15 | 103 |
| **Total** | **714** | **158** | **72** | **484** | **149** | **51** | **514** |

## Product-level screening

`H/M/L` means title phrase / snippet-only phrase / no direct phrase. Retrieval is shown as successful extractions / failed retrievals / no retrieval; the last column includes the two malformed URLs.

| Product | Candidates | H / M / L | Retrieved / failed / no retrieval |
|---|---:|---:|---:|
| TF-P001 Paneer | 29 | 3 / 1 / 25 | 5 / 0 / 24 |
| TF-P002 Milk | 10 | 7 / 3 / 0 | 4 / 1 / 5 |
| TF-P003 Ghee | 9 | 9 / 0 / 0 | 5 / 0 / 4 |
| TF-P004 Honey | 10 | 7 / 3 / 0 | 5 / 0 / 5 |
| TF-P005 Turmeric powder | 10 | 1 / 4 / 5 | 4 / 1 / 5 |
| TF-P006 Red chilli powder | 7 | 1 / 1 / 5 | 3 / 2 / 2 |
| TF-P007 Mustard oil | 26 | 3 / 2 / 21 | 5 / 0 / 21 |
| TF-P008 Basmati rice | 29 | 4 / 0 / 25 | 3 / 2 / 24 |
| TF-P009 Besan | 30 | 4 / 1 / 25 | 5 / 0 / 25 |
| TF-P010 Packaged fruit juice | 27 | 0 / 3 / 24 | 5 / 0 / 22 |
| TF-P011 Sunflower oil | 10 | 4 / 1 / 5 | 4 / 1 / 5 |
| TF-P012 Groundnut oil | 30 | 2 / 3 / 25 | 5 / 0 / 25 |
| TF-P013 Coconut oil | 9 | 3 / 1 / 5 | 4 / 1 / 4 |
| TF-P014 Sesame oil | 10 | 4 / 1 / 5 | 4 / 1 / 5 |
| TF-P015 Coriander powder | 10 | 1 / 3 / 6 | 4 / 1 / 5 |
| TF-P016 Cumin seeds | 10 | 7 / 3 / 0 | 4 / 1 / 5 |
| TF-P017 Black pepper | 30 | 5 / 0 / 25 | 5 / 0 / 25 |
| TF-P018 Saffron | 21 | 4 / 0 / 17 | 0 / 5 / 16 |
| TF-P019 Asafoetida | 29 | 4 / 0 / 25 | 0 / 5 / 24 |
| TF-P020 Wheat flour (Atta) | 9 | 2 / 2 / 5 | 4 / 1 / 4 |
| TF-P021 Non-basmati rice | 24 | 2 / 1 / 21 | 4 / 1 / 19 |
| TF-P022 Toor dal | 10 | 4 / 5 / 1 | 5 / 0 / 5 |
| TF-P023 Chana dal | 8 | 2 / 1 / 5 | 3 / 2 / 3 |
| TF-P024 Moong dal | 30 | 5 / 0 / 25 | 2 / 3 / 25 |
| TF-P025 Urad dal | 29 | 2 / 2 / 25 | 2 / 3 / 24 |
| TF-P026 Masoor dal | 28 | 4 / 1 / 23 | 3 / 2 / 23 |
| TF-P027 Sugar | 29 | 2 / 2 / 25 | 3 / 2 / 24 |
| TF-P028 Jaggery | 9 | 6 / 2 / 1 | 5 / 0 / 4 |
| TF-P029 Iodised salt | 30 | 3 / 2 / 25 | 5 / 0 / 25 |
| TF-P030 Curd | 9 | 7 / 2 / 0 | 4 / 1 / 4 |
| TF-P031 Butter | 8 | 6 / 2 / 0 | 4 / 1 / 3 |
| TF-P032 Khoya (Mawa) | 29 | 2 / 2 / 25 | 5 / 0 / 24 |
| TF-P033 Bread | 10 | 6 / 4 / 0 | 3 / 2 / 5 |
| TF-P034 Biscuits | 30 | 2 / 3 / 25 | 0 / 5 / 25 |
| TF-P035 Instant noodles | 9 | 3 / 1 / 5 | 3 / 2 / 4 |
| TF-P036 Potato chips | 10 | 4 / 1 / 5 | 4 / 1 / 5 |
| TF-P037 Tea | 9 | 8 / 1 / 0 | 4 / 1 / 4 |
| TF-P038 Coffee | 9 | 7 / 2 / 0 | 5 / 0 / 4 |
| TF-P039 Packaged drinking water | 30 | 2 / 3 / 25 | 5 / 0 / 25 |
| TF-P040 Eggs | 9 | 6 / 3 / 0 | 2 / 3 / 4 |

## Preservation and verification status

- The final files contain 35 non-automated source records alongside the automated leads.
- All 6 source records present in tracked Batch 2 files at `HEAD` compare equal to records in the generated files.
- Batch 1 was untracked at this audit baseline, so Git does not provide a pre-run snapshot for a byte-for-byte comparison there. The scraper writes existing records followed by new URL-deduplicated candidates; the 35 current non-automated records remain present.
- No `standards.json`, `evidence.json`, application code, or existing research findings were modified for this validation.
- All 714 automated records retain `SOURCE_FOUND_NOT_FULLY_VERIFIED` for both source and evidence status, and `not_published` publication status. A reachable URL, extracted text, search-engine date, or source classification is not verification of the source or its claims.

## Manual verification priorities

1. **Quarantine irrelevant and malformed leads first.** Review the 484 no-direct-match records and the two malformed Microsoft URLs. Exclude clearly unrelated Windows-support, travel, entertainment, border-form, and adult-forum results from any research dossier.
2. **Prioritize low-relevance products.** Paneer, Mustard oil, Basmati rice, Besan, Packaged fruit juice, Groundnut oil, Black pepper, Asafoetida, Non-basmati rice, Moong dal, Urad dal, Sugar, Iodised salt, Khoya, Biscuits, and Packaged drinking water each have at least 21 candidates without a direct title/snippet product phrase. Inspect these before relying on any candidate.
3. **Resolve incomplete retrieval using authorized originals.** Saffron and Asafoetida had no successful page extraction among their attempted pages; Biscuits also had none. Retrieve only accessible originals or authorized copies. Do not work around HTTP 403, TLS, or anti-automation controls.
4. **Reclassify sources manually.** The 513 `news` labels include generic fallback classifications; inspect the publisher and original document. No candidates were classified as laboratory or independent-testing sources.
5. **Verify substance before creating evidence.** For any useful official or scientific lead, check the original document, exact FSSAI clause/amendment/effective date, product/category applicability, sample and batch identity, report date, method, units, and any laboratory accreditation scope. Keep sample-specific results separate from brand-wide claims.
6. **Treat missing and unattempted content as unknown.** Publication dates are absent in 535 records, 512 valid candidates were not fetched under the scraper’s cap, and 3 successful page retrievals yielded empty text. None of these conditions supports a compliance or safety conclusion.

**Disposition:** retain this output as a machine-generated lead list only. Human review is required before source-status changes, evidence creation, or publication.
