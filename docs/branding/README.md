# Agent Range brand kit

Version 1.0

**A hands-on lab for AI agent security.**

![Agent Range brand sheet showing logo variants, app icons, the color palette, typography examples, and placement guidelines](brand-sheet.png)

Agent Range is an open-source, vendor-neutral project for exploring how AI agent security controls behave in practice. Run reproducible labs, follow requests across trust boundaries, and inspect the evidence produced by a run.

## Logo

The teal network mark is the first **A** in the Agent Range wordmark. Two diagonals and a horizontal crossbar join four hollow nodes at the apex, both feet, and the center. The mark is vertically centered on the capital R, and the remaining letters use outlined Inter.

| Asset | Intended use |
| --- | --- |
| [Primary logo for light backgrounds](../../dashboard/frontend/src/branding/agent-range-logo-light.svg) | README headers, documentation, slides, and light surfaces |
| [Primary logo for dark backgrounds](../../dashboard/frontend/src/branding/agent-range-logo-dark.svg) | Dark surfaces and presentations |
| [Standalone mark for light backgrounds](assets/agent-range-mark-light.svg) | Avatars, compact navigation, and diagrams |
| [Standalone mark for dark backgrounds](assets/agent-range-mark-dark.svg) | Compact placement on dark surfaces |
| [Monochrome mark](assets/agent-range-mark-mono.svg) | One-color print and other limited-color uses |
| [Dark app icon and favicon](../../dashboard/frontend/public/assets/agent-range-favicon.svg) | Default browser tab and launcher icon on a navy tile |
| [Light app icon](assets/agent-range-app-icon-light.svg) | Alternate icon on a cloud tile |

- Prefer the full lockup when introducing Agent Range. Use the standalone mark when the name is already visible nearby.
- Keep at least the outside diameter of one endpoint ring of clear space around the artwork. Start at 140 px wide for the lockup and 24 px for the standalone mark. Use the square app icon at 16 px and 32 px. Its slightly heavier strokes help the network shape hold up at those sizes.
- Keep the proportions and supplied colors. Choose the variant that suits the background and place it on a quiet surface.
- Use `alt="Agent Range"` when the logo introduces the name. Use empty alt text when adjacent text already names the project.
- Wordmark lettering is outlined in the SVG files, so it renders without installing a font. The SVGs use no scripts or external resources.

## Color

| Color | Hex | Role |
| --- | --- | --- |
| Range Ink | `#101938` | Wordmark lettering and text on light surfaces, dark app icon background |
| Range Teal | `#00796B` | Network A and interactive accents on light surfaces |
| Route Mint | `#00C9AD` | Network A and active highlights on dark surfaces |
| Cloud | `#F3F6FA` | Light canvas and reversed wordmark |
| Slate | `#4F5F74` | Secondary text on light surfaces |

Use Range Teal or Route Mint to indicate focus or the active route. In diagrams, retain arrow direction, dash patterns, and labels for edge meaning. For run results, retain written outcomes such as **PASS**, **FAIL**, and **NOT RUN** alongside any status colors.

## Typography

- **Inter** for headings and body copy when available. Use 700–750 for headlines, 600 for labels, and 400–500 for body text. Use `system-ui, sans-serif` as the fallback. The wordmark is based on Inter. The dashboard bundles Inter locally under the [SIL Open Font License](../../dashboard/frontend/public/assets/inter-license.txt).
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
| [Learning modes graphic](assets/agent-range-learning-modes.svg) | 720 × 360 px | GitHub README overview of the four modes |
