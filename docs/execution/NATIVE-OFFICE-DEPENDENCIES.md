# Original Office conversion and offline OCR prerequisite review

2026-12-02, S4-01 engine foundations. This is a **owner-approved local profile; build/operation acceptance follows separately**. The previously approved LiteParse wheel remains approved. Actual native testing exposed two prerequisites of its original supported behavior: LibreOffice for Office/iWork/OpenDocument files, and English Tesseract data for offline default OCR. The initial LiteParse review missed LibreOffice; native `formats.py` documents it. No original format or OCR mode is removed to bypass the failures.

## Exact local proposal

[The complete 135-package/hash/license record](native-office-candidate.json) adds headless LibreOffice Writer, Calc and Impress (including required Draw/filter libraries), version **4:26.8.3.1-0+deb13u1**, over the isolated LiteParse image 4ad6549. Signed Debian metadata resolution with recommendations disabled selected **135 new packages, zero existing package upgrades and zero removals**. [Original simulation](native-office-simulation.log), [original package metadata](native-office-package-metadata.txt). Download-only review verified every archive's SHA-256 and size against that metadata. Archives total **131,845,436 bytes (125.74 MiB)**; declared installed size totals **421.53 MiB**. Exact sizes in the JSON record govern if this prose differs.

The profile includes GPL/LGPL libraries/utilities, LibreOffice MPL-2.0 components, permissive libraries and original fonts. All **89 unique original Debian copyright texts**, including existing GCC-base texts referenced by libgfortran/libgomp, plus 15 shared license texts are retained [verbatim with hash/offset attribution](../licenses/native-office). The inventory conservatively includes source/test/platform notices; their appearance does not establish binary linkage. Debian's GPL-2.0 filename reference is resolved to the unchanged GPL v2 text. No notices or rights are invented. The current record is for local development/personal use; public distribution still requires its separate complete review.

One original English OCR data file is pinned to tesseract-ocr/tessdata_best commit **e12c65a915945e4c28e237a9b52bc4a8f39a0cec**: eng.traineddata, **15,400,601 bytes**, SHA-256 **8280aed0782fe27257a68ea10fe7ef324ca0f8d85bd2fd145d1c2b560bcb66ba**. The original Apache-2.0 text is retained. The candidate preloads this public file and uses LiteParse's supported `TESSDATA_PREFIX`; **HOME, account credentials and model defaults remain unchanged**. Additional native language/path overrides remain available; an opt-in named parser-assets cache can retain user-added languages without overwriting existing files. No third-party OCR service/account is connected.

## Installation and verification boundary

The proposal is an optional local development image, not a Windows host install or owner-app deployment. Install exact offline package files, retain notices, preserve existing system/Python versions, and confine original package registry/font-cache configuration to the build. Do not start system/host services. Native conversion, OCR, links/images, page references, max-pages, read-only/non-root/offline operation and original CLI/advanced modes require actual verification after approval. Package/module metadata readiness does not complete runtime acceptance.

The earlier experimental LiteParse wheel/module image 4ad6549 builds offline with pip check and unchanged existing Python versions. Actual substantive two-page PDF extraction reaches the native Office test; DOCX then fails truthfully because LibreOffice is absent. Default OCR also tries to fetch an unpinned asset into a read-only home. Historical diagnostic output is retained privately; no passing whole-parser or 20-module acceptance is claimed. At that earlier prerequisite checkpoint, accepted production remained 19/25. The completed increment below supersedes it; installed owner remains **2/25**.

## Owner decision recorded - 2026-12-02

[AGENTS.md section 2.1](../../AGENTS.md) says: **"Ask first before adding or enabling any dependency or integration with GPL, AGPL, LGPL, SSPL, or unknown license."** Section 5 also gates uncovered license questions. The earlier procps/libproc2 approval was for a test image; this proposal explicitly includes their runtime scope. Previous approvals remain recorded and are not requested again.

Recommendation: approve this exact **135-package headless Office + pinned English OCR** profile for isolated local development/personal use, unmodified with retained notices and public distribution gated. On approval, record the decision before enabling it. Without an answer, keep these prerequisites disabled and continue independent authorized work. The user's installed app/data/connections are untouched.

The owner explicitly answered **"Approve this exact local Office/OCR profile"**. This resolves the exact batch above, including the runtime scope of procps/libproc2 and pinned English data. Do not request it again. Retain all notices; the owner app, existing connections/defaults and public distribution permissions remain unchanged.

## Bounded runtime acceptance - 2026-12-02

The approved closure builds offline as optional API **fc1eb1a**, with zero existing package-version changes and clean dpkg/pip audit. Actual original PDF/Office/OCR/link/image checks and production restart/state/continuity **176c37cc01** pass. Fresh complete original backend units: **13,750 pass / 136 original skips / zero failures**, plus 31 passing subtests. [Exact evidence/limits](../qa/2026-12-02-native-liteparse/REVIEW.md). Owner profile remains 2/25 and unchanged; this is bounded optional 20/25 execution, not full parity or distribution approval.
