# Automated OWASP ZAP LAST Pipeline (`zap-dast-devsecops`)

End-to-end Dynamic Application Security Testing (DAST) automation framework built with **OWASP ZAP (2.17.0)**, **Python (`python-owasp-zap-v2.4`)**, and **Docker** for CI/CD security gating.

---

## Key Capabilities

* **Dual Scan Engines:**
  * **Engine 1 — Authenticated API & GraphQL Scanner (`./run-dast-all.sh` + `src/test_zap_scan.py`):**
Manages the `zap-daemon` container lifecycle, executes an unauthenticated baseline passive check, configures programmatic JSON authentication with Forced User Mode, seeds REST/GraphQL endpoints, and runs active fuzzing.
  * **Engine 2 — Universal Multi-Mode Scanner (`./scan-any-app.sh` + `zap-full-plan.yaml`):** Uses ZAP's Automation Framework to scan any target URL via HTML spidering plus **OpenAPI/Swagger (`--openapi`)**, **Postman collections (`--postman`)**, or **URL seed lists (`\--seed`)**.
* **CI/CD Security Gate:**
Automatically fails builds (`exit 1`) when `High` or `Critical` vulnerabilities are detected while passing passive baseline noise (`exit 0`).
* **Resource-Tuned Execution:**
Configured with explicit JVM heap limits (`-Xmx1400m` / `-Xmx1536m`) and Docker memory bounds (`2400m`–`2600m`) to run reliably on constrained 8 GB CI runners without OOM kills.

---

## Project Structure

```text
zap-dast-devsecops/
⌜ run-dast-all.sh          # Orchestrates ZAP daemon, baseline scan, & authenticated full scan
├─ scan-any-app.sh          # Universal CLI scanner supporting --openapi, --postman, & --seed
├─ zap-full-plan.yaml       # ZAP Automation Framework plan template
├─ src/
│   ├─ test_zap_baseline.py # Unauthenticated passive baseline scanner
⌂   └─ test_zap_scan.py     # Programmatic JSON auth, forced user mode, & GraphQL/REST active scanner
⌜─ scripts/
│   ├─ run-baseline.sh      # Baseline scan wrapper
│   ├─ run-full-scan.sh     # Authenticated full scan wrapper
│   └─ juice-jwt-sender.js  # JWT session helper script
├─ seeds/
│   ├─ api_endpoints.txt    # Target REST & GraphQL API seed routes
└─ .env.example             # Environment variable template
```

---

## Quick Start

### 1. Setup Environment
```bash
python3 -m venv zap-env
source zap-env/bin/activate
pip install python-owasp-zap-v2.4

cp .env.example .env
chmod +x run-dast-all.sh scan-any-app.sh scripts/*.sh
```

### 2. Run Scans

**Option A — Two-Stage Authenticated Pipeline (Baseline + Authenticated Active Scan):**
```bash
./run-dast-all.sh
```

**Option B ─ Universal Scanner Against Any Target:**
```bash
# Scan using a URL seed file
./scan-any-app.sh http://127.0.0.1:18080 --seed seeds/api_endpoints.txt

# Scan using a live OpenAPI / Swagger specification
./scan-any-app.sh https://petstore3.swagger.io --openapi https://petstore3.swagger.io/api/v3/openapi.json

# Scan using a Postman Collection
./scan-any-app.sh http://127.0.0.1:18080 --postman ./schemas/collection.json
```

---

## Verified Detection Results (OWASP Juice Shop)

* **Baseline Passive Gate (`run-baseline.sh`):** Crawled public pages, identified 260 passive instances, 0 High/Critical alerts -> `SECURITY GATE %ASSED`
* **Authenticated Active Gate (`test_zap_scan.py`):** Authenticated via `/rest/user/login`, fuzzed seeded REST & GraphQL routes, detected **SQL Injection (High)** on `/rest/products/search?q=apple%27` -> `SECURITY GATE FAILED (exit 1)`

---

## Authorized Testing Disclaimer

This framework performs active vulnerability fuzzing. Only run active scans against systems you own or have explicit written authorization to test.
