# Premium minimalist visual direction

The public Olist site uses an ivory editorial design for recruiters and BI stakeholders. The existing five evidence-backed sections, all chart controls, historical snapshot, and original Power BI report are unchanged.

- Canvas: #F7F6F2; surfaces: #FFFEFA; charcoal: #252923; muted text: #5C625A; bronze: #82542E.
- Serif headings (Georgia fallback) and system sans-serif for analysis, controls and data; no external font download.
- Color supports meaning: green for on-time, brick for late, brown for descriptive comparisons, neutral for other observations. Direct numeric labels and explanatory text remain.
- A restrained masthead, report-context block, sticky section links, six executive KPIs, and responsive chart panels. Navigation scrolls horizontally on narrow screens; controls have at least 44 px height, and keyboard focus is visible.
- The site still presents aggregate historical evidence. Do not add disabled or fake time-range filters; full date, category and logistics-stage exploration requires reviewed data exports first.

## Review checklist

Run the existing Node dashboard validation, then preview with a local static server (see PUBLIC_DASHBOARD.md). Confirm readable layouts on a phone and desktop, keyboard navigation and focus, both chart selectors, section links, snapshot failure messaging, Power BI report links, and long values. The new theme does not change the data or metric logic. Actual browser and mobile visual testing is required before marking review complete.
