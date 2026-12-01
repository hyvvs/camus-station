# Original LiteParse dependency review

2026-12-01, remaining S4 engine foundations. Proposed local profile adds the original **parser-liteparse** module and exact **LiteParse 2.14.2** wheel over accepted 19-module image 0a798eb. No existing package version, data, default or native implementation changes. The approved wheel/module builds in an isolated candidate; runtime acceptance remains incomplete.

The exact wheel SHA-256 is daf015d1d8288ac2e3f0ea163feec44d3e54b6270c2f527effeb1fe79fa610d8. Its package/release source explicitly declares Apache-2.0 at tag python-v2.14.2 / commit e233fa138bd8071a2b625bff5b39c77ef149bd37. The bundled libpdfium.so exactly matches the original chromium/8028 Linux x64 release binary, SHA-256 9d11bbac737e17fb7460a8da7d0b0568e00c775fca45ebd81b69e981a4d72bbe; V8 and XFA are disabled in its original build. Root PDFium BSD and builder MIT notices are retained.

The wheel and source archive omit original license/notice files. Supplemental upstream root texts and 556 checksum-verified locked Rust sources (six local workspace sources, 550 registry archives) provide a conservative inventory. Original notice texts are retained with deduplicated SHA-256 attribution; MPL-2.0 option-ext/resvg/usvg sources are unmodified, and MIT/Apache is selected where LGPL is an alternative. [Exact hashes, source URLs, declarations, original notice attribution and limits](native-liteparse-candidate.json), [retained notices](../licenses/native-liteparse).

Complete artifact-specific PDFium third-party/binary/source correspondence remains a publisher/public-distribution review item; the declared root license alone does not clear every bundled work. No rights or original notices are fabricated. OCR assets/modes still need actual verification. The separate Office/OCR prerequisite review subsequently downloaded a pinned public English asset for review only; it is not enabled. No external account is connected.

## Local activation decision

AGENTS section 2.1/5 requires review of license questions not covered by prior approvals. Existing document, complete service and test-utility decisions remain valid and are not re-requested. Recommendation: approve this exact unmodified local personal/development LiteParse profile, with all retained notices and the disclosed publisher/binary-notice gaps; keep public distribution separately gated. Without approval keep it disabled while other foundation work continues. On approval, install offline by exact hash, build the original native metadata wheel and verify native parsing/content/page provenance and unchanged existing versions under isolation before any owner deployment.

## Owner approval recorded - 2026-12-01

The owner explicitly answered **"Approve this local LiteParse profile"** for the exact local profile and disclosed notice/binary-source correspondence gaps above. Preserve original notices and unmodified components; public distribution remains separately gated. Do not ask again for this exact scope. Installation and actual operation acceptance follow separately; no owner data/default/connection change is inferred.

## Actual prerequisite findings - 2026-12-02

Approved wheel/module candidate 4ad6549 installs offline, leaves all existing external Python versions unchanged and passes pip check; the native catalogue reports metadata-ready 20/25. This is **not accepted 20-module runtime parity**. Substantive PDF extraction reaches the DOCX test, which fails because the original Office converter is missing. Offline OCR also needs preseeded data at its supported asset path. The earlier repeated-header fixture was invalid for a body-extraction assertion and is corrected without changing the engine. Raw PDFium and direct SDK diagnostics do not justify adding a font fix. [Exact pending Office/OCR proposal](NATIVE-OFFICE-DEPENDENCIES.md). At that prerequisite checkpoint accepted production remained 19/25. The completed Office/OCR increment below supersedes it; the installed owner still remains 2/25.

## Bounded runtime acceptance - 2026-12-02

Optional profile **fc1eb1a / 20/25** passes actual original PDF/DOCX/XLSX/PPTX/OCR/link/image/page/max-pages operations, native/gateway restart and production **176c37cc01**, plus the complete original backend unit suite **13,750 pass / 136 original skips / zero failures**. [Exact evidence and remaining limits](../qa/2026-12-02-native-liteparse/REVIEW.md). This supersedes the earlier missing-prerequisite failures without altering native behavior. All original formats/CLI/configured workflows and the remaining five modules still need full acceptance; owner installation and public distribution stay unchanged.
