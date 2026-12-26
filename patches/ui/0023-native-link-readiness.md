# 0023: Keep shared native-link navigation ready before paint

Scope: first-party continuous-root.jsx only; both original engines remain unchanged.

## Observation and change

A strict broad replay intermittently replaces the frame when returning from Book/Home/Back and immediately following a native link. The existing document interceptor is installed by a passive effect. Install that same listener with the existing React layout-effect mechanism, before returned native controls can paint and be clicked. This closes an identified timing window; it is not, on its own, proof of the intermittent reload cause or resolution.

The handler body, URL allowlist, same-origin/API/download exclusions, modifier keys, native settings busy guard, workspace scoping, route-intent event, router push and cleanup are unchanged. No browser history, native module, data format, permission or API is patched.

## Verification

The Book profile retains the strict original frame identity assertion and adds ten Home/Back/chapter-navigation cycles, waiting for the actual Home and restored reader UI to commit before the next action. URL updates alone do not establish that the returned screen is ready. It does not replace the marker or accept full reloads. Continuous verification records document requests and bounded frame diagnostics on failure. A separate native Partner reproduction exercises twenty immediate cycles without replacing the frame; that passing baseline is not claimed to reproduce the intermittent Book failure.

Final exact-image replay, captured results and remaining scope belong in docs/execution/UI-COH-01.md. Failed broad attempts remain diagnostic evidence. No all-navigation, all-UI or whole parity claim is inferred from this bounded increment.
