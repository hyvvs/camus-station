# Original native packaged Web profile

The optional local profile uses the original official prepare_web_package.py and build_modules.py, the existing immutable native Node/npm input and the accepted twenty-module Office/OCR base. It adds the real original nonempty Web module, preserving all 3,548 generated standalone files byte for byte and all existing external versions. No native source patch or new npm install. Exact original notices and font provenance are under docs/licenses/native-web.

From the repository in PowerShell:

```powershell
$webContext = python -B deploy/prepare_native_web_context.py
docker build --network default --build-arg CAMUS_PERSONAL_WEB=1 -t camus-native-web-personal-api:probe $webContext
Get-Content deploy/tests/check_native_packaged_web.py -Raw | docker run --init --rm -i --network none --read-only --memory 4g --cpus 2 --pids-limit 256 --cap-drop ALL --security-opt no-new-privileges:true --tmpfs /tmp:uid=1000,gid=1000,mode=1777 camus-native-web-personal-api:probe python -B -
```

Only the original Next Google-font fetch needs build-time network. Every resulting font is hash-checked against the already accepted immutable native input; a changed font aborts. Python/wheel packaging and actual CLI execution remain offline. The default build explicitly refuses without CAMUS_PERSONAL_WEB=1 before the final installer. Telemetry is explicitly disabled in the final runtime. No owner image/volume/account/default update is performed by these commands.

[Production 85a26426d2, actual original CLI/API/static assets/cache, complete units, hash/evidence checks and retained failure history](../qa/2026-12-02-native-web/REVIEW.md). This is optional 21/25 runtime acceptance, not full product parity or an owner installation. The installed owner remains 2/25. Existing local personal/default-off/non-distribution restrictions of the parent images still apply; public distribution is separately gated.
