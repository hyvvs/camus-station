# Native navigation continuity checkpoint

Source **3d765b0**, isolated native seam **aa74833**. Implemented, fully production-tested and installed on the existing 8081 owner deployment. This completes a navigation increment; persistent cross-engine routing and the full integration program remain unfinished.

## Result

Within Tutor, the shared dock/tools/Settings landing uses the original Next router and scopedUrl instead of unloading through another shell/SSO document. Known native paths carry the selected workspace before the original capture-phase guards or new-tab behavior sees them. The 13-line opt-in host seam registers only in the existing hosted Tutor mode; standalone mode and missing hooks retain original navigation. Other engines, unknown links, modified clicks, downloads/actions and native content links keep their original handling.

The shared chrome DOM survives navigation. Command dialogs close after an accepted move; native unsaved Settings and appearance-write guards run first. Correct breadcrumb metadata covers all 63 Tutor page families, with Workspace for unknown paths. No native route/provider/store/auth/data format is replaced. Skin budget is 140 changed lines including this seam; separate behavior patches remain unchanged. No optional module or dependency was activated.

## Production evidence

Disposable **merge-kit-combined-4dd4539d3f exits 0**. Fourteen native route/history visits perform **zero document requests** and retain the same chrome DOM. Actual Back/Forward, an ordinary chat draft, the original unsaved Settings dialog/cancel, selected workspace URLs/new-tab hrefs and an independent workspace draft pass. Advanced Knowledge/Memory/task/notebook/reading/books/practice checks establish routing and labels, not unavailable optional feature execution. Explicit resource-subset configuration is not accepted by this test; the limited runtime returns 409 and S3-01/S4-03 retain that obligation.

The complete existing regression also passes: cold native SSO/CSP/replay/forgery/guest denial, five warm visits with no additional auth exchange, actual synthetic native chat/skill-context transport and lifecycle/transcript/draft reload, all 46 available Settings sections with real saves/readback/reload/restore, native draft/cross-host/Progress guards, held real appearance-write navigation, 15 layouts/four light cases and five chat sizes. Ten bounded screenshot contrast reports / **486 text runs / zero failures**. Expected optional discovery 404 and sandbox deployment 403 remain separately reported. All disposable resources were removed, original containers/volumes retained and 18105 closed.

## Native and first-party checks

- Frozen native Tutor before and final after: 1,407 Node checks, 1,468 unit tests / 262 files and typecheck pass. The committed isolated-temp frontend runner independently passes Node/typecheck and the full unit suite; original timeouts retained and no ambient provider credentials/local env loaded.
- First-party shell: 27 tests pass offline/nonroot/read-only in the pinned Linux Node image. GitHub CI now runs the same check plus all 118 requirement/task coverage and shared invocation contracts.
- Classroom source is unchanged in this increment. Its prior fresh 16,419 pass / 889 skipped result remains historical; full real runtime/database/service acceptance remains required.
- An early host-mode environment flag was unavailable in the browser; it was corrected to the existing document marker and rebuilt. An interrupted native run had three temp-cache collection failures; a fresh complete run with isolated workspace temp passed. These failures are not counted as passes.

## Installation, recovery and limits

Only the exact tested shell and Tutor frontend images were installed. The other seven owner containers, all persistent volumes and unrelated services remain; old immutable images have rollback tags. Public Home/Skills/shared assets/health return 200. No owner model turn, credential reimport/reconnection, provider default apply or data migration occurred. Sanitized update and image/source hashes accompany this review.

The original verified source/config/eight-volume backup and isolated restore/rollback receipt remain valid; an additional pre-navigation source bundle was verified privately. Browser-local plan/media/undo is untouched and still requires separate export before migration. Private backups/config/owner content are never published.

The owner confirmed manually closing Docker during interrupted attempts and subsequently cleared space. After restart, Docker's existing data disk was absent from the WSL block list; attaching that same VHD with the documented bare-attach operation restored it without reset/format/volume removal. The clean full acceptance run above then passed. Compiler cache is cleared before ownership changes to avoid copying it into another overlay layer. General startup/recovery and expanded-profile headroom remain S8 work.

No new screen/layout is introduced. Existing visual/G2/license/release gates remain; all 118 full parity requirements are still mandatory and no whole row is promoted. The frontend boundary spike under ADR 0015 continues separately, without installing an experimental host over the owner app.
