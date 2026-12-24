# Verification

Package: `disclosure_1405_root_2026-12-22` (v157)  
Generated: 2026-12-22T20:25:46  
Status: **PASS**

- Package files: 22 (including this file and MANIFEST.json)
- Manifest SHA-256: `4eb5caf608bba43caa1ac3c92ac8540f8aca39d5782f710452ba90cfcba49aab`
- Final zip name/SHA-256/byte size/testzip: see `PS4-1405-ROOT-disclosure-2026-12-22-v157.zip.sha256` and `disclosure_1405_root_zip_verification.json` (computed after final packaging).
- Superseded v155 archive retained as `PS4-1405-ROOT-disclosure-2026-12-22-v155.zip` (not part of this package's checks).

## Checks

| Check | Result | Detail |
|---|---|---|
| no legacy project name | PASS |  |
| no real LAN address | PASS |  |
| no manual clear button | PASS |  |
| no trace button id | PASS |  |
| no workstation user path | PASS |  |
| one button in package index | PASS |  |
| MERIDIAN loader present | PASS |  |
| automatic session freshness present | PASS |  |
| hidden diagnostics only | PASS |  |
| no visible technical details | PASS |  |
| no CSS animations/transitions | PASS |  |
| run-time loader quiet enabled | PASS |  |
| v157 asset cache-bust | PASS |  |
| HEN shellcode stub inert | PASS |  |
| no firmware/log/archive/key extensions | PASS |  |
| node --check: env, routeoob, HEN stub | PASS |  |
| inline page scripts syntax (4 scripts) | PASS |  |
| serve.py compiles | PASS |  |

## Live validation notes

- v157 root run `mxyz315m-q65gno7ws4`: `OOB SYS585 sandboxed=0`, `OOB ROOT uid=0 euid=0 pid=66 sb585=0 ... ok=1`, `ROOT OK`; no App Crash/Fatal trap in the run window.
- Earlier live sys585=0 at 19:47 (`mxyxsxd1`).
- The v155 live-update loader regression and v157 fix are documented in `evidence/trial-audit-v155-v157.md` and `evidence/loader-ui.md`.
