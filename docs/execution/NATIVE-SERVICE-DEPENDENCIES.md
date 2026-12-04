# Native service dependency review

2026-12-01, S4-01/S4-03. The original Partners, Providers, Research and Video module manifests were resolved without changing native source. No candidate dependency is installed or enabled. The accepted 13-module personal document image and owner installation remain unchanged.

## Owner local-use approval recorded - 2026-12-01

AGENTS section 2.1 requires asking before adding or enabling new GPL/LGPL/unknown dependencies. The owner's recorded ReportLab/NumPy/FAISS approval remains valid and is not being re-requested. The owner explicitly approved local development/personal use of these two additional original dependencies on 2026-12-01:

- **python-telegram-bot 22.8: LGPL-3.0-only**, required by the original Partners module. Its unmodified exact wheel contains original GPL/LGPL and dual-license notices; [retained notices](../licenses/native-services/python-telegram-bot-NOTICES.txt).
- **edge-tts 7.4.2: LGPL-3.0-only AND MIT**, required by the original Video Lesson module. The wheel's license restricts MIT to srt.py and uses LGPLv3 for the remaining files; [retained complete notices](../licenses/native-services/edge-tts-NOTICES.txt).

[Exact wheel filenames, SHA-256 hashes, primary download URLs and notice hashes](native-service-restricted-candidate.json) identify the proposed unmodified local dependencies. **Decision: approved** for local development/personal use with original notices and replaceability retained. Do not ask again for this exact scope. Public distribution stays separately gated. Approval unblocks the license decision, not installation or technical acceptance. This does not authorize service/account access, credentials, telemetry or public packaging.

## Compatibility and remaining technical work

A fully frozen-base resolution fails: the original python-telegram-bot >=22.6,<23.0 requires httpx <0.29, whereas the existing API has httpx 0.29.0. A review-only second resolution succeeds with httpx 0.28.1 and every other existing external distribution frozen. This proposed compatible pin must be notice-verified, checked against all installed consumer constraints, and tested through the original engine/backend/production flows before acceptance. No working engine source or SDK behavior is rewritten to bypass this conflict.

The second candidate contains 32 new/changed wheels. Remaining permissive source-notice gaps (WeCom, Perplexity and Zulip) and exact transitive inventory are under review. Video also needs its original Node/npm runtime and authoring execution checks. Full native backend/optional parsing/rendering/service capabilities and all 118 parity requirements remain mandatory. No whole feature or release acceptance follows from dependency approval.

## Complete candidate review and automatic review rejection

Automatic approval review rejected the initial 32-wheel service build attempt because it considered WeCom/Perplexity/Zulip/provider and other candidates uncleared beyond the two expressly approved LGPL packages. The rejected command did not execute: no service builder files or image were created. This rejection is not bypassed. The [complete candidate](native-services-candidate.json) now records each exact reviewed license route and wheel/notice integrity check. Both restricted libraries have explicit owner approval; the other 30 have MIT/BSD/Apache/Unlicense routes under the existing engine-restoration instruction. Source files supplement Perplexity and Zulip root notices. WeCom 1.0.8 explicitly declares MIT in its exact release metadata/README but supplies no full original LICENSE; those declarations/authorship are retained, and the publisher notice gap remains a public-distribution review item. No invented notice or broader release permission is inferred.

A retry may occur only with this additional reviewed evidence accepted by automatic review. Until then the entire 32-wheel candidate remains uninstalled. No splitting, indirect execution, or silently omitted native dependency substitutes for that decision.

| Dependency | Version | Reviewed route |
|---|---|---|
| qrcode | 8.2 | BSD-3-Clause |
| python-telegram-bot | 22.8 | LGPL-3.0-only |
| wecom-aibot-sdk | 1.0.8 | MIT |
| lark-oapi | 1.5.5 | MIT |
| dingtalk-stream | 0.24.3 | MIT |
| slack_sdk | 3.48.0 | MIT |
| slackify_markdown | 0.2.4 | MIT |
| qq-botpy | 1.2.1 | MIT |
| python-socketio | 5.18.1 | MIT |
| msgpack | 1.2.4 | Apache-2.0 |
| python-socks | 2.8.2 | Apache-2.0 |
| socksio | 1.0.0 | MIT |
| websocket-client | 1.9.2 | Apache-2.0 |
| zulip | 0.9.1 | Apache-2.0 |
| anthropic | 2.16.0 | Apache-2.0 |
| dashscope | 2.1.3 | Apache-2.0 |
| perplexityai | 0.50.0 | Apache-2.0 |
| oauth-cli-kit | 0.1.6 | MIT |
| arxiv | 4.1.0 | MIT |
| edge-tts | 7.4.2 | LGPL-3.0-only AND MIT |
| bidict | 0.24.1 | MIT |
| distro | 1.9.0 | Apache-2.0 |
| docstring_parser | 0.18.0 | MIT |
| httpx | 0.28.1 | BSD-3-Clause |
| python-engineio | 4.15.1 | MIT |
| tabulate | 0.10.0 | MIT |
| APScheduler | 3.11.3 | MIT |
| pycryptodome | 4.7.0 | BSD-2-Clause AND Unlicense AND MIT |
| requests-toolbelt | 1.0.0 | Apache-2.0 |
| simple-websocket | 1.1.0 | MIT |
| tzlocal | 5.4.5 | MIT |
| wsproto | 1.3.2 | MIT |

## Complete profile explicitly approved - 2026-12-01

After automatic review rejected the wider candidate, the owner explicitly answered **"Approve the exact local service profile"**. This approves all 32 exact wheels below, HTTPX 0.29.0 to 0.28.1 and reuse of the existing Node 22.23.4 for local development/personal building and isolated testing. The WeCom MIT publisher notice gap was disclosed in the request and remains a public-distribution review item. Preserve notices and replaceability. Existing installed app/data/credentials/connections are unchanged; public distribution is not approved. This supersedes the earlier candidate approval block for this exact scope; **do not ask again**. Technical build/test acceptance remains outstanding.
