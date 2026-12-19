# Food-safety record sources

| Public source | Coverage and access |
| --- | --- |
| [FSSAI FIRA](https://fira.fssai.gov.in/) | Food import rejection alerts. Individual pages carry rejection IDs, product names and notification dates. Some public pages do not publish manufacturer, brand or batch separately. Import rejections are not domestic recalls. |
| [FoSCoS Food Recall](https://foscos.fssai.gov.in/food-recall) | Consumer-facing search and export. The public UI lists product, FBO, brand, batch and recall dates, but a stable documented public lookup feed was not verified. |
| [FSSAI advisories and orders](https://www.fssai.gov.in/food-law/advisories) | Published advisories, directions and circulars. Many are policy or operational notices, not records about a specific pack. |
| [FSSAI court orders](https://www.fssai.gov.in/court-orders) | Published court and adjudication documents. No structured product or batch search was verified. Coverage does not represent all state enforcement action. |

The application currently searches three records transcribed from public FIRA detail pages reviewed on 2026-12-18. There is no live scraping, nationwide dataset or automatic refresh. The date shown is the date published on each record, not the snapshot date. The official links let users check current records and wider coverage.

The backend adapter contract accepts product, brand, manufacturer and batch criteria and returns official candidates plus a completeness flag for its stated scope. A future adapter should preserve canonical official URLs, record identifiers, publication dates and fields explicitly published by the issuer. Set completeness to false on timeouts, missing pages or partial coverage. Never turn an upstream failure into a negative search result.

Names match after case and punctuation normalization. Batch numbers retain punctuation and leading zeros. All supplied identifiers must match. A missing field on a plausible record is inconclusive. Brand and manufacturer are not inferred from product names. No match refers only to the reviewed records searched and is not evidence of safety.
