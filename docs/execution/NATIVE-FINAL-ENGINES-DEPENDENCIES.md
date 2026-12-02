# Remaining original parser/render runtime review

2026-12-02, S4-01. **Owner-approved local-use profile; built and bounded operations verified in an optional image. No owner activation.** The accepted optional runtime stays **21/25**, image **5d43b1c**. Installed owner stays **2/25**. Existing Office/OCR, LiteParse, service and other exact approvals remain valid and are not requested again.

## Exact bounded proposal

[Complete artifact, version, SHA-256, license and scope inventory](native-final-engines-candidate.json). [Original review receipts](../qa/2026-12-02-native-engine-review/REVIEW.md). [682 original notice/declaration source records](../licenses/native-final-engines/manifest.json), deduplicated without rewriting their bytes. These counts are refreshed by the receipt checks; the JSON governs.

| Layer | Exact proposal | Purpose and boundary |
| --- | --- | --- |
| Native parsers | Docling/Docling Slim 2.148.0, MarkItDown 0.1.9, PyMuPDF4LLM/Layout/PyMuPDF 1.28.2 | Original adapter formats, local structured content and remote/configuration choices retained. No replacement markdown-only parser. |
| Native renderer | Manim 0.19.0; Pycairo 1.29.2 and ManimPango 0.7.1 built from exact sources | Preserve original video/image output, quality, progress, cancellation, CLI and rendering options. |
| Python closure | 87 runtime wheels, two additional runtime source builds; four build-tool wheels | Includes CPU-only Torch 2.15.0+cpu / Torchvision 0.29.2+cpu. No CUDA/NVIDIA graph. SRT 3.5.3 wheel has its original MIT source/build provenance. |
| Build tools | Meson Python 0.22.1, Meson 1.12.1, Cython 3.0.12, pyproject-metadata 0.12.1 | Build-stage only; existing setuptools/wheel retained. Source compilation is still pending. |
| System tools | 298 unique signed Debian archives: runtime profile 183; build profile 135, with 20 overlapping | FFmpeg, headless TeX/dvisvgm, supported CJK fonts, Cairo/Pango and exact compiler/header/Ninja prerequisites. No recommendations, removals or existing package upgrades in the reviewed simulations. Compiler/dev headers stay in the build stage. |
| Native video runtime | All 41 original lockfile packages, including optional platform archives; Remotion/Player 4.0.537, esbuild 0.28.2, QuickJS 0.32.0, React 19.3.1 | Original interactive HTML/player pipeline and QuickJS sandbox. Use supported DEEPTUTOR_REMOTION_RUNTIME; no npm scripts/install/activation has run. Only applicable platform packages are installed. Existing Node 22.23.4 reuse remains approved. No Chromium/server MP4 renderer is added to this HTML pipeline. |
| Document assets | 14 exact public files, 593,876,330 bytes | Heron layout, both fast/accurate TableFormer variants, default ONNX/Torch RapidOCR models and dictionary. All publisher LFS/registry/API SHA-256 or Git-blob hashes match. Supported artifact/cache paths; no account HOME change. |

Runtime wheels total **599,685,590 bytes**; system archives **350,928,404 bytes**. Exact per-artifact sizes govern. This is an optional Docker development/personal profile, not a host install, owner deployment, public binary release or paid service/account connection. Keep notices, dynamic libraries and replaceability. Existing credentials, ChatGPT connection and gpt-6.2-sol defaults are untouched. Disable telemetry explicitly; enabling telemetry is not requested.

## Compatibility choices and evidence

The complete existing Python freeze was constrained. The offline resolver succeeds with exactly **PyMuPDF 1.26.7 to 1.28.2** and **Typer 0.29.3 to 0.27.3** as existing-version change candidates. Original Core accepts Typer >=0.9; Docling requires >=0.19,<0.28. Actual native CLI/format/full-suite tests must establish compatibility before acceptance.

MarkItDown 0.1.7 would require downgrading the working YouTube transcript library. Selecting 0.1.9 preserves existing youtube-transcript-api 1.2.5. Transformers 5.24.0 satisfies the original parser requirements and preserves existing Hugging Face Hub 2.5.0; the latest 5.25.0 would add the kernels runtime, so it is excluded from this candidate. No dependency or functionality is removed from the original module requirements.

This is metadata/download review, not an installed working closure. The original Manim wheel is additionally included; its Pycairo/ManimPango source prerequisites are explicitly recorded, not represented by fake wheels. After approval: compile original sources offline, install exact artifacts without resolving new versions, require pip/dpkg audit and compare every existing version. Re-run the actual original parser/render/CLI operations and original suites. Installation failure must not be hidden by dropping a format, mode or package.

Selected public model repositories: Heron commit 8f39ad3c0b4c58e9c2d2c84a38465abf757272d8 (Apache-2.0); docling-models v2.3.0 commit fc0f2d45e2218ea24bce5045f58a389aed16dc23 (CDLA-Permissive-2.0); RapidOCR v3.10.0 registry/model card (Apache-2.0). Their original cards, declarations and complete license texts are retained. The generic supported on-demand model/language choices remain available; this review does not certify every optional asset, hardware backend or externally configured service.

## License questions for this new batch

- PyMuPDF, PyMuPDF4LLM and Layout 1.28.2 declare AGPL v3 or an Artifex commercial license. Exact public Layout 1.28.2 source tag publishes the complete AGPL text; the wheel's stale proprietary classifier is retained rather than silently rewritten. The publisher confirms the transition at [its 1.28.2 announcement](https://pymupdf.io/blog/open-source-all-the-way-down-pymupdf4llm-goes-fully-agpl). Existing personal/development/default-off/non-distribution restrictions remain; no commercial license is purchased.
- Pycairo declares LGPL-2.1-only OR MPL-1.1. Full original alternatives are retained. Debian FFmpeg/TeX/Cairo/Pango/compiler/font files include GPL/LGPL, LPPL and other terms, with every exact original package copyright and referenced shared license retained.
- PyAV's wrapper declares BSD, but this exact 13.1.0 wheel bundles 39 media shared libraries including x264/x265. Its own binary configuration contains --enable-gpl and --enable-version3; the exact upstream build script confirms those flags. Treat the combined binary as GPL-bearing, not BSD-only. Full bundled-component notice/source correspondence is not established by its short wrapper license. The gap is explicit and public distribution remains gated.
- Scientific/geometry wheels include additional shared GCC/LGPL or other embedded dependencies. Original bundled notices/metadata are retained; inventory is conservative and does not prove which source/test/platform terms are linked. Artifact-specific complete binary/source correspondence remains a public-distribution review obligation.
- Remotion/Player 4.0.537 uses its custom Remotion License, not MIT. It permits free use by individuals, qualifying small organizations and evaluation; it restricts selling/relicensing derivatives and requires a company license outside its free eligibility. Full exact terms are retained. This proposal is only the owner's personal/local development use; it authorizes no sale, hosting, company deployment, fee or license-check bypass.
- Cobble 0.1.4 has a BSD classifier but its wheel, source archive and exact original tag omit a complete license text. This is an unresolved publisher-notice gap. No substitute attribution or permission is invented. Other omitted wheel notices (Docling, MarkItDown, Magika, latex2mathml, FlatBuffers) are supplemented from exact primary release tags. Model cards omit some standalone full license files; their declarations plus original upstream/standard full texts are retained with attribution.

## Execution containment and acceptance work

Native Manim currently launches generated Python with the API's inherited environment. Before owner activation, route untrusted generated code into a contained, non-root, secret-free worker under the existing runner requirements, preserving original outputs/quality/progress/cancel/flags. This is required S4-03/S5-03/S8 work, not permission to weaken native sandboxing or bypass the patch budget. No such native patch has been made in this review.

Use supported public asset paths; retain local/remote parser modes and all settings/CLI overrides. Reuse the original QuickJS/restricted compiler boundaries for video. No default automatic model downloads, telemetry, account connection or network grant is enabled. A package/module check cannot complete a parity row. Actual configured provider operations, all three complete learning journeys, continuous installation, canonical Settings/Skills and the remaining stages stay mandatory.

## Concrete owner decision

[AGENTS.md section 2.1](../../AGENTS.md) requires: **"Ask first before adding or enabling any dependency or integration with GPL, AGPL, LGPL, SSPL, or unknown license."** Section 5 also gates uncovered license questions. This batch includes genuinely new restricted/custom terms and disclosed publisher/binary-source gaps, beyond the exact scopes already approved.

Recommendation: approve this exact recorded profile and its two compatibility pins for isolated **local development/personal use**, with original notices retained and public distribution gated. On approval, record the decision before enabling anything. Without an answer, leave the new profile disabled and continue independent authorized integration work. Existing owner installation/data/connections remain unchanged. No standing approval for future unknown/restricted dependencies is inferred.

## Owner decision recorded - 2026-12-02

The owner explicitly answered **"Approve this exact local engine profile"** to the complete proposal above, including both compatibility pins and all disclosed custom/copyleft/publisher/binary-source gaps. AGENTS 2.21 records this decision. Do not request this exact scope again. Preserve notices and the local personal/development/default-off/non-distribution boundary; actual build/operation acceptance follows separately. No owner installation/data/default/account/telemetry change is inferred.

## Bounded runtime acceptance - 2026-12-02

All 25 original module packages build offline in optional API e0f613df. Production d224ab3b73 passes actual original parsing/OCR/table/page/video/restart and the existing full continuous-state/storage checks; original CLI twice and trusted advanced Manim output/cancellation pass. Full original default backend units: 13,759 pass / 127 original skips / zero failures, plus 31 subtests; 13 original Video Lesson isolation tests pass. A separate one-line native dry-run TeX directory fix is recorded; no original test/timeouts changed. [Exact evidence, history and remaining obligations](../qa/2026-12-02-native-final-engines/REVIEW.md). Owner stays 2/25; untrusted render/probe containment and full configured/journey/native-mode acceptance remain.
