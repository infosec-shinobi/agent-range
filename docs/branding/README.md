# Agent Range brand kit

**A hands-on lab for AI agent security.**

![Agent Range brand sheet showing logo variants, app icons, the color palette, typography examples, and placement guidelines](brand-sheet.png)

Agent Range is an open-source, vendor-neutral project for exploring how AI agent security controls behave in practice. Run reproducible labs, follow requests across trust boundaries, and inspect the evidence produced by a run.

## Logo

The Agent Range logo pairs the brand mark with the wordmark. Two angled strokes form the A, endpoint rings evoke connected systems, and a teal crossbar traces a path through the center node.

| Asset | Intended use |
| --- | --- |
| [Primary logo for light backgrounds](assets/agent-range-logo-light.svg) | README headers, documentation, slides, and light surfaces |
| [Primary logo for dark backgrounds](assets/agent-range-logo-dark.svg) | Dark surfaces and presentations |
| [Standalone mark for light backgrounds](assets/agent-range-mark-light.svg) | Avatars, compact navigation, and diagrams |
| [Standalone mark for dark backgrounds](assets/agent-range-mark-dark.svg) | Compact placement on dark surfaces |
| [Monochrome mark](assets/agent-range-mark-mono.svg) | One-color print and other limited-color uses |
| [App icon and favicon](assets/agent-range-app-icon.svg) | Browser tabs, launcher icons, and small square placements |

- Prefer the full lockup when introducing Agent Range. Use the standalone mark when the name is already visible nearby.
- Keep at least the outside diameter of one endpoint ring of clear space around the artwork. Start at 140 px wide for the lockup and 24 px for the standalone mark. Use the square app icon at 16 px and 32 px.
- Keep the proportions and supplied colors. Choose the variant that suits the background and place it on a quiet surface.
- Use `alt="Agent Range"` when the logo introduces the name. Use empty alt text when adjacent text already names the project.
- Wordmark lettering is outlined in the SVG files, so it renders without installing a font. The SVGs use no scripts or external resources.

## Color

| Color | Hex | Role |
| --- | --- | --- |
| Range Ink | `#101938` | Primary wordmark and text on light surfaces, app icon background |
| Range Teal | `#00796B` | Route and interactive accents on light surfaces |
| Route Mint | `#00C9AD` | Route and active highlights on dark surfaces |
| Cloud | `#F3F6FA` | Light canvas and reversed wordmark |
| Slate | `#4F5F74` | Secondary text on light surfaces |

Use Range Teal or Route Mint to indicate focus or the active route. In diagrams, retain arrow direction, dash patterns, and labels for edge meaning. For run results, retain written outcomes such as **PASS**, **FAIL**, and **NOT RUN** alongside any status colors.

## Typography

- **Inter** for headings and body copy when available. Use 700–750 for headlines, 600 for labels, and 400–500 for body text. Use `system-ui, sans-serif` as the fallback. The wordmark is based on Inter.
- **System monospace** for commands, HTTP status codes, and run IDs. Use `ui-monospace, Consolas, monospace` so technical content fits the platform.
- For example, set “Follow a request” and its explanation in Inter. Set `GET /api/v1/services` and `HTTP 403` in system monospace.
- Use sentence case for headings and interface labels. Reserve all caps for short status labels.

## Voice and naming

Use **Agent Range** in prose and the phrase **A hands-on lab for AI agent security** when the reader needs context. Use **Agent Range logo** for the full lockup and **Agent Range brand mark** for the symbol alone. Prefer concrete verbs such as **run**, **follow**, **inspect**, and **verify**.

| Context | Example |
| --- | --- |
| Intro | Run agent security labs, follow request paths, and inspect control evidence. |
| Action | Run Lab 01 |
| Authored walkthrough | Follow an illustrative request through the gateway. |
| Observed result | The gateway returned HTTP 403. Expected HTTP 403. |
| Evidence unavailable | No evidence is available for this run. |

Label planned, illustrative, and observed material where the distinction matters. Describe the result a specific run demonstrated and keep broader effectiveness claims tied to supporting evidence.

## Sharing assets

| Asset | Size | Intended use |
| --- | --- | --- |
| [GitHub banner](assets/agent-range-github-banner.png) | 1280 × 640 px | Repository social preview, README banner, and link cards |
| [Profile image](assets/agent-range-profile.png) | 512 × 512 px | Square or circular avatars and social profiles |
