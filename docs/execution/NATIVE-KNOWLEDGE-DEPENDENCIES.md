# Native knowledge dependency review

2026-12-01, S4-01 preparation. The [exact candidate inventory](native-knowledge-candidate.json) records 66 downloaded, SHA-256-verified Linux wheels resolved from the original Knowledge/Books/Reading manifests against the frozen core image. The exact candidate is now installed only in the accepted isolated personal document image 4e02ef4; production run e94717a6db passes the bounded native operations below. The owner installation is unchanged. These are original engine dependencies, not added product features.

The first resolution conflicted with the base setuptools 79.0.1; the original llama-index-core requires at least 80.9.0. The candidate changes only that already-installed external version. It pins PyMuPDF 1.26.7 within the native range and existing personal/development approval, avoiding the newer package family's additional layout dependencies. Other existing external versions remain constrained. This is a candidate closure, not a fully locked/accepted runtime.

## Owner approval recorded - 2026-12-01

Root AGENTS.md section 2.1 says: **“Ask first before adding or enabling any dependency or integration with GPL, AGPL, LGPL, SSPL, or unknown license.”** Existing PyMuPDF, Sharp and mathml2omml approvals do not cover every native Python dependency.

- ReportLab 5.1.3's library is BSD, but its original wheel includes the DarkGarden font under GPL-2.0-or-later with a document embedding exception. Preserve the font, its notices and original functionality; no stripped wheel is proposed.
- NumPy 2.4.6 and FAISS CPU 1.16.0 Linux wheels include unmodified shared GCC runtimes: libgfortran, and FAISS libgomp, under GPL with the GCC Runtime Library Exception, plus libquadmath under LGPL. The package's top-level BSD/MIT metadata alone does not establish these binary terms. Exact wheel hashes and names are in the inventory.
- setuptools 80.9.0 retains the original vendored autocommand 2.2.2 LGPL component, also verified present in the frozen setuptools 79.0.1 base. No modification to that component is proposed. This existing component is documented rather than treated as a newly permissive license.

The owner answered the exact pending request on 2026-12-01: **"I approve it."** This authorizes the listed unmodified ReportLab font and NumPy/FAISS shared runtimes for **local development and personal use**, retaining notices and replaceability. The dependency activation approval gate for this exact scope is resolved; future sessions must not ask again. Public distribution remains separately gated. This is not blanket approval for unknown dependencies, additional parsers or releases. Existing PyMuPDF restrictions are unchanged.

Approval and subsequent technical evidence are distinct. The 66 exact wheels now install offline with hash verification; pip/native catalogue checks and actual common-origin PDF/Reading storage operations pass. [Bounded production/build evidence and failed backend baselines](../qa/2026-12-01-native-documents/REVIEW.md). This is not complete indexing/Book/model execution or full parity acceptance.

## Remaining work

[Bundled and supplemental source notices](../licenses/native-knowledge/README.md), exact hash lock, offline install and pip/native catalogue consistency are recorded. Complete artifact-specific distribution/source-offer review, the original backend baseline and all native resource/grant/indexing/reading/book executions. The accepted production check covers storage/parsing/Reading state and Knowledge CRUD only. PyMuPDF stays explicitly opt-in/default-off and excluded from distributed artifacts. Optional parser families, model weights, media binaries and partner/provider dependencies have separate outstanding reviews. No whole feature or parity row is complete from this dependency preparation.
