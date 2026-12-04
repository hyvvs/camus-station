# Original backend test system utility review

2026-12-01, S4-01/S8-03. Four of the five remaining original backend failures pass with faithful Git/LF/executable test inputs. The remaining simulated Darwin process check calls the real `/bin/ps`, absent from the slim Linux image. Retain the original test and process semantics; provision the real unmodified utility in the isolated development-test image.

## Exact local development decision needed

AGENTS section 2.1 says **"Ask first before adding or enabling any dependency or integration with GPL, AGPL, LGPL, SSPL, or unknown license."** Existing document and complete 32-wheel service profile approvals remain recorded and are not re-requested.

Proposed exact Debian 13 packages: **procps 2:4.0.4-9** and **libproc2-0 2:4.0.4-9**, with original copyright sections under GPL-2.0+, LGPL-2.0+ and LGPL-2.1+. [Exact package hashes, primary URLs and notice hashes](native-test-system-candidate.json); [procps copyright](../licenses/native-test-system/procps-copyright), [libproc2 copyright](../licenses/native-test-system/libproc2-0-copyright).

Apt verified the existing Debian archive signatures; both downloaded packages match their signed-metadata SHA-256 values. A dependency simulation needs only those two new packages: zero existing upgrades/removals. No package is installed, extracted or enabled yet. Recommendation: approve local development/personal use of these two unmodified packages with complete notices retained, scoped to the isolated backend test image. Public distribution remains gated. The owner app/runtime/data/credentials/connections are unchanged.

On approval, provision the original files without executing package service-maintenance hooks, retain all original notices, check the exact utility version/library linkage and rerun the complete original default backend suite under read-only/non-root/offline/resource limits with Docker init and an explicit executable test tmpfs. No test filter, fake ps, platform-condition change or engine patch substitutes for the full rerun. Without approval, keep this candidate disabled and continue independent engine work; whole-baseline acceptance remains open.

## Owner approval recorded - 2026-12-01

The owner explicitly answered **"Approve these local test utilities"** for the exact two packages and scoped isolated development/personal test-image use above, unmodified with notices retained. Public distribution stays gated. This resolves this specific activation decision; **do not ask again**. Existing owner app/runtime/data/connections remain unchanged. Technical provisioning and full baseline acceptance follow separately.
