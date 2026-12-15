# Approved Foliolo frontend design

## Current direction — 01A.1 (approved 2026-12-10)

The owner replaced the former pixel-art direction with the 01A.1 editorial
concept in [the shortlisted preview](design-explorations/01-shortlist.html).
Espresso text and ivory surfaces dominate. The home hero uses warm sculptural
CSS forms, champagne-gold supporting text, and a restrained violet primary
action. Do not show the short gold/violet line on the hero. Use clean rules,
generous whitespace, and modern typography throughout Home, portfolio,
holdings, dialogs, and sign-in. No pixel imagery appears in the live UI.

The following historical design rules describe the earlier accepted concept;
they are superseded wherever they specify pixel art, blue/gold identity,
pixel fonts, stepped frames, the ocean scene, or the decorative growth banner.
Functional and data-integrity rules still apply.

This specification preserves the user's design direction and later corrections.
The source requirements remain in the user's Foliolo UI brief; repository
reference copies are in [design-references](design-references/README.md).
The images are visual references, not static page backgrounds.

## Visual language

- Modern, spacious financial dashboard with a light pixel-art identity.
- Pure white page background; deep navy text; restrained blue outlines and
  labels; bright blue/gold illustrations; green and red only for supported
  financial changes.
- Pixelify Sans for branding, headings, important numbers, and select buttons;
  Inter for dense content and supporting labels.
- Stepped pixel-style corners for controls, tabs, badges, and table borders.
  Keep controls compact. Preserve generous whitespace and asymmetric desktop
  composition.
- Use the supplied artwork and transparent assets without regenerating,
  recoloring, or substituting it. Preserve color saturation and pixel edges.
  Existing app assets are under `frontend/src/assets/`.

## Navigation and home

- Shared Foliolo logo, Home, Portfolios dropdown, notification icon, and
  profile/sign-out control. Keep navigation position stable when the dropdown
  opens; overlay the menu on page content.
- Home shows the portfolio count after loading and a clear empty state when
  there are no portfolios. Keep loading, empty, and API error states distinct.
- Portfolio rows link to the selected portfolio. Show only real holdings,
  values, and returns supported by data; never populate mock figures.
- Preserve the golden shell and continuous blue ocean waves at the bottom of
  the home page. The user specifically corrected a seam caused by splitting
  the image: use the continuous source scene at responsive widths.
- Portfolio creation is available from Home, subject to account limits.
- Home places New portfolio and Delete portfolio beside the portfolio count,
  right aligned with the portfolio list. Delete portfolio opens a selection
  dialog like Delete ticker, then confirms deletion. Hide it when the account
  has no portfolios.

## Portfolio and holdings page

- Keep the portfolio title, count, and supplied growth/treasure artwork in a
  stable header. The artwork is decorative until real history is implemented.
- Every portfolio, including the initial one, offers Rename portfolio and
  Delete portfolio actions. Deleting the last portfolio leaves the account in
  the Home empty state.
- "Holdings" is a tab attached to the table, not a standalone action button.
  Show the holding count once beneath the main title.
- The toolbar provides last refresh information, Refresh, value/weight toggle,
  Add ticker, and Delete ticker. Keep add/delete dialogs aligned with the
  supplied references. Add ticker requires ticker, exchange, and currency;
  quantity remains optional. The provider supplies instrument type.
- Table columns show ticker, instrument name when available, price, and price
  last-updated time. Numeric values and the last-updated column align right.
  A chronological newest-first default order is preferred for holdings.
- Show value/weight and allocation only when all required quantities and
  same-currency usable quotes exist. State unavailability clearly; do not
  insert fake zeros. Pagination and sorting remain usable.
- Refresh follows the backend's on-demand quote cache and should show the
  source/status/timestamp honestly. A click does not guarantee a provider call.

## Responsive and accessible behavior

- Desktop layout follows the reference images; narrower windows may wrap the
  toolbar and stack table/analytics without horizontal page overflow.
- Decorative art must stay behind content and scale without seams, cropping
  important details, or introducing a gray wash.
- Use semantic labels, visible focus, keyboard-operable controls, and readable
  contrast. Loading indicators cover only the content they replace.

## Data and feature boundaries

- Do not depict decorative banner art as a measured performance graph.
- Historical charts, real returns, FX conversion, Canadian quotes, and
  brokerage account linking require separate accepted stages.
- Notification behavior remains inactive unless a supported feature exists.
