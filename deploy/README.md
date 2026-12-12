# Local Caddy deployment (development, not public release)

This deployment keeps DeepTutor's pinned source unchanged and applies only the
recorded 49-line OpenMAIC owner authentication patch. It uses the
real Caddy reverse proxy, first-party Next navigation shell and FastAPI
identity gateway. It is an **opt-in local development setup**, not complete
SSO, parity certification or approval to expose apps on a network.

## Hostmap and security boundaries

| Hostname (port 8080) | Browser destination | Internal service |
| --- | --- | --- |
| `shell.localhost` | Unified Next entry/navigation | `shell:4100` |
| `tutor.localhost` | Native DeepTutor Next UI | `tutor-core-web:3782` |
| `tutor.localhost/ws` | **Native** FastAPI WebSocket | `tutor-core-api:8001` |
| `classroom.localhost` | Native OpenMAIC UI, opt-in signed owner bridge | `classroom:3000` |
| All three, `/gateway/*` | FastAPI gateway, unstripped | `gateway:8000` |

All services except Caddy have **no published host ports**. Caddy publishes
`127.0.0.1:8080` only; the container-internal listener binding to its bridge
network is not a LAN publication. Unknown hostnames receive 404. Both pinned
Next apps have overlapping `/api`, `/_next` and root assets, so they use
separate hostnames instead of unverified basePath rewrites. HTTP-only is
deliberate for loopback local development; a public TLS deployment needs a
separate approval and design.

The gateway checks host-only signed sessions, never relying on shared
`.localhost` cookies. The browser can start target-host sign-in using
`/gateway/auth/sso/start?target=tutor` or
`/gateway/auth/sso/start?target=classroom`; gateway exchanges a one-use
host-bound code through its callback. Caddy authorizes all non-gateway tutor
requests **before** proxying, even assets, SSE and WebSocket upgrades.
DeepTutor still requires its own **native** `dt_token` validation for API/WS.
A successful gateway check does not fabricate that upstream credential.
Native synchronous login was verified with the actual DeepTutor core/server
backend in an isolated test using explicit matching local credentials.

The gateway's `/gateway/auth/verify` and
`/gateway/auth/openmaic/assertion` are **private Caddy-to-gateway endpoints**.
Public direct calls receive 404; Caddy strips any browser-supplied
`X-Gateway-Internal-Secret` and adds the real secret ONLY on internal
`forward_auth` calls. For OpenMAIC, Caddy additionally removes browser
`Authorization` and copies only the gateway-issued short-lived RS256 bearer
assertion. **IMPORTANT:** the opt-in OpenMAIC `OwnerAuthMethod` is implemented
in the recorded patch and passes isolated production HTTP SSO tests. To avoid
unprovisioned authentication,
`CLASSROOM_OWNER_BRIDGE_ENABLED=0` remains the real deployment default:
classroom pages return 503, never anonymous/shared-owner access.
Enable the flag only after provisioning a gateway RSA private key (at least
2048 bits) in its private `/state` volume. Set `GATEWAY_SIGNING_KEY_FILE`
to that absolute in-container path and `CLASSROOM_OWNER_BRIDGE_ENABLED=1`
in the ignored local env file. This enables both Caddy and the native verifier;
no legacy owner migration or general multi-user acceptance is implied.

## Operator preparation

### Fresh persistent local owner (single administrator)

Use the interactive provisioning helper from the repository root, with the
existing Python venv and Docker Desktop. It creates a separate Compose project
`merge-kit-local-owner` on loopback port 8081 by default, not the preview on
8080 or any existing upstream data. It refuses to overwrite an existing
project/config, and provisions a private technical native owner and RSA key
in fresh volumes. The personal workspace opens directly; there is no local
username/password step. Connect optional AI access in Settings.
It does not import upstream `.env.local` or select a provider. This is a
core/server development profile, not the full optional-module build.

Start Docker Desktop in Linux-container mode first. If its engine is still
starting, wait until `docker info --format '{{.OSType}}'` returns `linux`.
The helper checks this before creating state;
an unavailable engine is not a reason to reset Docker or remove volumes.

~~~powershell
.\.venv-deeptutor\Scripts\python.exe -B deploy/provision_local_owner.py init
~~~

Open `http://shell.localhost:8081/`. Existing owner deployments must use `start`,
never `init`; the legacy `/sign-in` address opens the same personal workspace.
Keep `deploy/gateway.owner.env` and the project volumes private. For normal
shutdown and restart use the same helper with `stop` and `start` (or `rebuild`
to build updated images); these commands preserve data. If init fails after
creating state, inspect the failure before attempting recovery. Never delete
existing volumes as a troubleshooting shortcut. Windows file access depends
on the host directory ACL; the ignored env file is not a secret vault.

Once the owner has explicitly selected a provider and exact model, configure
it using the native Tutor Settings page. Enter any required key there, not in
chat or a command-line argument. Use the opt-in acceptance harness:

~~~powershell
# Set these to the owner-approved provider binding and model name, NOT a key.
.\.venv-deeptutor\Scripts\python.exe -B deploy/tests/check_live_socratic.py --preflight --deployment compose --port 8081 --provider "$provider" --model "$model"
# Only after preflight and explicit approval of actual provider calls:
.\.venv-deeptutor\Scripts\python.exe -B deploy/tests/check_live_socratic.py --live --deployment compose --port 8081 --provider "$provider" --model "$model"
~~~

The harness requires interactive confirmation before two real synthetic turns;
the default invocation does not connect or infer. Follow its stop/start
prompts in another terminal, preserving all volumes. Native Settings is the
temporary model authority; no unified settings sync or OAuth enablement is
implied. The harness currently rejects OAuth and separate task models to avoid
unapproved secondary model calls. See its module docstring for the distinct
direct Windows path. Synthetic harness tests alone do not prove inference.

### Manual configuration of the original development profiles

From the repository root, create `deploy/gateway.local.env` from
`deploy/gateway.local.env.example`. It is gitignored. Never commit
credentials, secrets, raw passwords, native session tokens or signing keys.
Set `GATEWAY_LOCAL_USERNAME`, a stable `GATEWAY_LOCAL_SUBJECT`, a
`GATEWAY_LOCAL_PASSWORD_SCRYPT` password verifier (the
`services/gateway/identity.py` `hash_password` helper), random base64url
`GATEWAY_SESSION_SECRET` (at least 32 random bytes), and independent
`GATEWAY_INTERNAL_SECRET` (at least 32 random characters). The gateway reads
the complete private env file, but Caddy receives **only this one internal
secret** through explicit Compose interpolation: use
`--env-file deploy/gateway.local.env` with Compose when starting identity.
Caddy never receives the password verifier, session key or signing key.
Never supply the secret in a browser request header. The gateway helper can
prompt interactively without putting the password in shell history:

~~~powershell
$env:PYTHONPATH = (Resolve-Path services/gateway).Path
@'
import getpass
from identity import hash_password
print(hash_password(getpass.getpass('Local gateway password: ')))
'@ | python -
~~~

The Compose identity service injects `GATEWAY_DEV_HTTP=1`,
`GATEWAY_ALLOWED_ORIGINS` for all three local hostnames, the authority
`http://shell.localhost:8080`, `GATEWAY_ISSUER`, and a private `/state`
volume. Without the complete secret configuration it **fails closed**.
The actual gateway FastAPI app and its pinned Python requirements live in
`services/gateway`; it is not a placeholder auth stub. Optional DeepTutor
credential synchronization needs `GATEWAY_DEEPTUTOR_SYNC_LOGIN=1` and
the validated Docker-internal native API endpoint, plus matching explicitly
provisioned local native administrator credentials.

## Profiles and PowerShell usage

Select profiles explicitly; `compose.dev.yaml` does not start any optional
native app or parser automatically:

~~~powershell
# First-party navigation shell and local loopback Caddy:
docker compose -f deploy/compose.dev.yaml --profile local up --build -d

# Actual private FastAPI gateway, only after provisioning gateway.local.env:
docker compose --env-file deploy/gateway.local.env -f deploy/compose.dev.yaml --profile local --profile identity up --build -d

# Limited DeepTutor CORE + SERVER build (no PyMuPDF, no full optional modules):
docker compose --env-file deploy/gateway.local.env -f deploy/compose.dev.yaml --profile local --profile identity --profile tutor-core up --build -d

# OpenMAIC + PostgreSQL (503 until signing key and owner bridge are provisioned):
docker compose --env-file deploy/gateway.local.env -f deploy/compose.dev.yaml --profile local --profile identity --profile classroom up --build -d

# Explicit PERSONAL/DEVELOPMENT opt-in original full PyMuPDF-containing
# DeepTutor image AND original PyMuPDF-containing sandbox runner:
$env:MERGE_TUTOR_WEB_UPSTREAM = 'tutor:3782'
$env:MERGE_TUTOR_API_UPSTREAM = 'tutor:8001'
docker compose --env-file deploy/gateway.local.env -f deploy/compose.dev.yaml --profile local --profile identity --profile tutor-pymupdf-personal up --build -d
~~~

`tutor-core` is a **limited development mode**. It uses the pinned source,
the upstream `requirements/server.txt` (includes its core dependencies), a
real Next standalone frontend, FastAPI, Redis and an isolated sandbox runner
which also excludes PyMuPDF. It deliberately does **not** install the broad
upstream `requirements/full.txt` optional module closure: some reading, PDF,
knowledge, visualization and other capability dependencies are unavailable;
no parity is implied. To retain **all** native features for licensed personal
development, the separate `tutor-pymupdf-personal` profile builds the original
unchanged upstream `Dockerfile` and `Dockerfile.runner` including the
PyMuPDF dependency. Both native full images contain PyMuPDF; opt-in only under
the owner-approved development/personal scope and license review. Do **not**
run the two tutor profiles concurrently against shared volumes.

OpenMAIC uses the original pinned upstream Dockerfile, unchanged separate
`mathml2omml` package and native Sharp/libvips dependency; their
development/build use was approved, but neither is vendored here. The
Chromium/FFmpeg rendering capability is a separate opt-in
`classroom-video-export` profile, not silently removed. The native
`OWNER_SINGLE_USER` default is set to `false` in this local integration to
avoid the dangerous shared-owner fallback; that does **not** mean SSO is
already implemented. Compose respects native OpenMAIC env files; review
credentials before starting.

The sandbox runner retains a read-only root and workspace with a narrowly
writable outputs volume, capped memory/processes and no docker socket.
No service exposes untrusted execution or its data over a host port.

## Real Caddy validation (disposable synthetic upstream)

The separate `compose.proxy-smoke.yaml` fixture uses pinned Caddy 2.10.2
and Python 3.11 Alpine digests. It publishes **only**
`127.0.0.1:18080`, has no real credentials, no upstream source edits and
no persistent Docker volumes. Fake API and fake frontend are **separate**
processes; the frontend rejects WebSocket upgrades, so a successful
`/ws` test proves Caddy reaches the native API path. The fake gateway
session and assertion are **test-only** and cannot be used by the real
deployment.

~~~powershell
docker compose -f deploy/compose.proxy-smoke.yaml up -d
python -B deploy/tests/check_proxy.py
docker compose -f deploy/compose.proxy-smoke.yaml down
~~~

The test asserts host isolation, public private-route 404, header-secret
stripping, deny-before-upstream access, gateway-only classroom JWT forwarding,
native RFC6455 HTTP 101 with actual masked frame echo, and unbuffered SSE
first/second events separated by about 0.85 seconds on both tutor/classroom.
This is Caddy **transport** evidence, not actual upstream SSO evidence.

Additional isolated tests: `deploy/tests/check_identity_smoke.py` passed
actual gateway/Caddy identity flows; `deploy/tests/check_native_tutor.py`
passed Windows native skill install and restart binding persistence;
`deploy/tests/check_native_smoke.py` passed actual Docker DeepTutor SSO,
skill install and authenticated browser capture. The separate
`deploy/tests/check_openmaic_owner_sso.py` production owner smoke passed
signed/unsigned/forged native HTTP, one-use Caddy SSO and logout (exit 0).
The callback was emulated by an HTTP client, not browser JavaScript. No
live provider reply has been generated. The combined production browser test
`deploy/tests/check_combined_native_sso.py` additionally passed real callback
JavaScript, native page readiness, authenticated API access on both hosts in
one browser context, replay rejection and logout. Its fixture uses the prior
checkpoint's locally built images (including the isolated patched OpenMAIC
production image); see STATUS.md for exact image IDs. This is not yet a
clean-clone build test or full navigation/multi-user acceptance.

Docker Desktop previously showed storage I/O errors when its host volume was
full. Verify free storage before heavy full upstream builds and preserve
volumes. For normal shutdown use `docker compose ... stop`; **never** use
`down -v`, `docker system prune`, factory reset or manual VHDX deletion as
an app troubleshooting shortcut. Keep these dev credentials and app ports
off the LAN until public architecture/auth approval.

## Direct personal workspace (owner overlay, ADR 0012)

The owner overlay enables GATEWAY_LOCAL_WORKSPACE=1 only on the loopback stack. Open http://shell.localhost:8081/ directly and connect ChatGPT/API/local models in Settings > Connections & models. There is no local account form. The compatibility /sign-in route opens Home.

The native API still verifies its own credentials and uses its original owner ID. Its opt-in first-party entry point mounts services/native-engine read-only, adds a service-authenticated fixed-owner endpoint on the existing unpublished API, and issues normal native sessions. Caddy denies /internal/* publicly and forwards its private credential only to trusted gateway routes. The gateway also enforces Origin/CSRF and rejects non-loopback direct-mode configurations. No new port, native auth bypass, account/data deletion or public hosting is enabled.

Existing operator configuration and data are retained. A fresh init uses a random one-off native bootstrap value internally rather than prompting the user for an account. The legacy/general account deployment remains separate; old dated instructions above describe that mode.


## Native frontend regression profile

From the repository root, run `python deploy/tests/check_tutor_frontend.py` after native frontend changes. It uses installed upstream dev dependencies, runs Node/unit/type checks with original timeouts, disables local-env loading for Vitest and isolates child TEMP/TMP under ignored .phase0-artifacts. `--check node`, `--check unit` and `--check typecheck` select individual checks. Original upstream scripts remain available; this helper does not install or activate modules.

Check free space on the actual Docker data drive before large image/profile builds, even if the source workspace is on another drive. The development frontend recipe clears compiler cache before chown to avoid copying it into another overlay layer; it does not reclaim all existing build layers or establish full disk-management/recovery acceptance. Private build-cache recovery copies and app backups stay outside Git. Never remove named application volumes to free build space.
