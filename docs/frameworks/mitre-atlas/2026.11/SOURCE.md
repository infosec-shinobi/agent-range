# MITRE ATLAS source attribution

Source metadata: MITRE ATLAS (Adversarial Threat Landscape for AI Systems).

- Copyright 2021-2026 MITRE.
- [Publisher source license and notice](https://github.com/mitre-atlas/atlas-data/blob/1d789c03d4a76db50bad63c0cd7a1a7e79e23e0e/LICENSE): Apache License, Version 2.0. [License text](LICENSE-ATLAS.txt).
- [Content release v2026.11](https://github.com/mitre-atlas/atlas-data/releases/tag/v2026.11), November 27, 2026; format 6.2.0.
- [Distributed publisher YAML](https://github.com/mitre-atlas/atlas-data/blob/1d789c03d4a76db50bad63c0cd7a1a7e79e23e0e/dist/v6/ATLAS-2026.11.yaml) at commit `1d789c03d4a76db50bad63c0cd7a1a7e79e23e0e`, Git blob `6c567923e8852dda0bf3e6f9727afcb0b87ff293`. Retrieved December 17, 2026.

Agent Range extracted exact tactic, technique/sub-technique and mitigation names, identifiers, YAML line locations and explicit `achieves`, `specializes` and `mitigates` source relationships into [source-inventory.json](source-inventory.json). The extraction excludes source descriptions, case studies, software records, procedural details and relationship descriptions. It is a metadata subset, **not** a full republication of ATLAS data. Titles and source relationship metadata remain attributable to MITRE; Agent Range's draft control proposals, residual gaps, planning guide and synthetic fixture designs are original additions and are not MITRE-authored or endorsed. MITRE ATLAS publisher mitigation relationships are preserved separately from native draft proposals; no equivalence or inference is asserted.

The exact normalized inventory digest is checked by the offline release-specific validator. For source review, retrieve the pinned YAML, compare `collection.version`, `format-version`, the names and ID keys under `tactics`, `techniques` and `mitigations`, and the selected relationship types under `relationships`. The recorded line locators refer to the initial two-space-indented ID key. Confirm the retrieved Git blob identity, compare against the source inventory and use a new immutable mapping revision for any changes. The full YAML is not vendored and the validator never fetches it.
