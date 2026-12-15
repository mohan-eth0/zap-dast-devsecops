	#!/usr/bin/env python3

import json
import os
import sys
import time
from urllib.parse import quote

from zapv2 import ZAPv2


# ============================================================
# Environment Validation
# ============================================================

REQUIRED_VARS = [
    "ZAP_URL",
    "ZAP_API_KEY",
    "TARGET_URL",
    "LOGIN_URL",
    "USERNAME",
    "PASSWORD",
    "LOGGED_IN_INDICATOR",
    "LOGGED_OUT_INDICATOR",
]

missing = [var for var in REQUIRED_VARS if not os.getenv(var)]

if missing:
    print(f"❌ Missing required environment variables: {missing}")
    sys.exit(1)


ZAP_URL = os.getenv("ZAP_URL")
ZAP_API_KEY = os.getenv("ZAP_API_KEY")

TARGET_URL = os.getenv("TARGET_URL").rstrip("/")
LOGIN_URL = os.getenv("LOGIN_URL")

USERNAME = os.getenv("USERNAME")
PASSWORD = os.getenv("PASSWORD")

LOGGED_IN_INDICATOR = os.getenv("LOGGED_IN_INDICATOR")
LOGGED_OUT_INDICATOR = os.getenv("LOGGED_OUT_INDICATOR")


# ============================================================
# Constants
# ============================================================

CONTEXT_NAME = "juice-shop-context"
USER_NAME = "scanner-user"
SEED_FILE = "seeds/api_endpoints.txt"

REPORT_DIR = "scans/reports"

os.makedirs(REPORT_DIR, exist_ok=True)


# ============================================================
# ZAP Client
# ============================================================

print(f"[*] Target: {TARGET_URL}")
print(f"[*] ZAP: {ZAP_URL}")

zap = ZAPv2(
    apikey=ZAP_API_KEY,
    proxies={
        "http": ZAP_URL,
        "https": ZAP_URL,
    },
)


# ============================================================
# ZAP Connectivity Check
# ============================================================

print("[*] Checking ZAP connectivity...")

try:
    version = zap.core.version
    print(f"✅ ZAP connected - version {version}")
except Exception as exc:
    print(f"❌ Cannot connect to ZAP: {exc}")
    sys.exit(1)


# ============================================================
# Context
# ============================================================

print("[*] Creating ZAP context...")

for context in list(zap.context.context_list):
    if context == CONTEXT_NAME:
        zap.context.remove_context(context)
        print("🧹 Removed existing context")


context_id = zap.context.new_context(CONTEXT_NAME)

zap.context.include_in_context(
    CONTEXT_NAME,
    f"{TARGET_URL}.*",
)

print(f"✅ Context created: {CONTEXT_NAME} (ID: {context_id})")


# ============================================================
# Authentication Configuration
# ============================================================

print("[*] Configuring JSON authentication...")


login_request_data = (
    '{"email":"{%username%}",'
    '"password":"{%password%}"}'
)

authentication_config = (
    f"loginUrl={quote(LOGIN_URL, safe='')}"
    f"&loginRequestData={quote(login_request_data, safe='')}"
)


zap.authentication.set_authentication_method(
    context_id,
    "jsonBasedAuthentication",
    authentication_config,
)

zap.authentication.set_logged_in_indicator(
    context_id,
    LOGGED_IN_INDICATOR,
)

zap.authentication.set_logged_out_indicator(
    context_id,
    LOGGED_OUT_INDICATOR,
)

print("✅ JSON authentication configured")


# ============================================================
# Create ZAP User
# ============================================================

print("[*] Creating scanner user...")


for uid in zap.users.users_list(context_id):
    zap.users.remove_user(context_id, uid)


user_id = zap.users.new_user(
    context_id,
    USER_NAME,
)


credentials = (
    f"username={quote(USERNAME, safe='')}"
    f"&password={quote(PASSWORD, safe='')}"
)

zap.users.set_authentication_credentials(
    context_id,
    user_id,
    credentials,
)

zap.users.set_user_enabled(
    context_id,
    user_id,
    True,
)

print(f"✅ Scanner user created (ID: {user_id})")


# ============================================================
# Forced User Mode
# ============================================================

print("[*] Enabling forced user mode...")

zap.forcedUser.set_forced_user(
    context_id,
    user_id,
)

zap.forcedUser.set_forced_user_mode_enabled(True)

print("✅ Forced user mode enabled")


# ============================================================
# Authentication Test
# ============================================================

print("[*] Testing authenticated session...")

try:
    zap.core.access_url(
        f"{TARGET_URL}/rest/user/whoami",
        followredirects=True,
    )

    time.sleep(5)

    print("✅ Authentication request completed")

except Exception as exc:
    print(f"❌ Authentication request failed: {exc}")
    sys.exit(1)


# ============================================================
# Seed API Endpoints
# ============================================================

def seed_api_endpoints():

    print("🌱 Seeding API endpoints...")

    if not os.path.exists(SEED_FILE):
        print("⚠️ Seed file not found")
        return []

    urls = []

    with open(SEED_FILE, encoding="utf-8") as file:
        for line in file:
            url = line.strip()

            if not url:
                continue

            if not url.startswith(TARGET_URL):
                print(f"⚠️ Skipping URL outside target: {url}")
                continue

            urls.append(url)

    for url in urls:
        try:
            print(f"   → {url}")

            zap.core.access_url(
                url,
                followredirects=True,
            )

        except Exception as exc:
            print(f"   ⚠️ Could not access {url}: {exc}")

    print(f"✅ Seeded {len(urls)} API endpoints")

    return urls


seeded_urls = seed_api_endpoints()


# ============================================================
# Authenticated Spider
# ============================================================

print("🕷️ Starting authenticated spider...")

try:

    spider_id = zap.spider.scan_as_user(
        context_id,
        user_id,
        TARGET_URL,
        recurse=True,
    )

    while True:

        status = int(zap.spider.status(spider_id))

        print(f"Spider progress: {status}%")

        if status >= 100:
            break

        time.sleep(3)

    print("✅ Authenticated spider completed")

except Exception as exc:

    print(f"❌ Authenticated spider failed: {exc}")
    sys.exit(1)


# ============================================================
# AJAX Spider
# ============================================================

# ============================================================
# AJAX Spider (Disabled by default to avoid headless browser OOM in Docker)
# Set ENABLE_AJAX_SPIDER=true in your environment if you want to run it.
# ============================================================

if os.getenv("ENABLE_AJAX_SPIDER", "false").lower() == "true":
    print("🧭 Starting AJAX spider...")

    try:
        zap.ajaxSpider.set_option_browser_id("htmlunit")
        zap.ajaxSpider.scan(TARGET_URL)

        timeout = time.time() + 120

        while zap.ajaxSpider.status == "running":
            if time.time() > timeout:
                print("⚠️ AJAX spider timeout reached")
                zap.ajaxSpider.stop()
                break

            print("AJAX spider running...")
            time.sleep(5)

        print("✅ AJAX spider completed")

    except Exception as exc:
        print(f"⚠️ AJAX spider failed: {exc}")
else:
    print("⏭️ Skipping AJAX spider (using authenticated spider + seeded API endpoints)...")

# ============================================================
# Active Scan Configuration
# ============================================================

print("[*] Configuring active scanner...")

zap.ascan.set_option_attack_policy("Default Policy")
zap.ascan.set_option_handle_anti_csrf_tokens(True)
zap.ascan.set_option_thread_per_host(1)
zap.ascan.set_option_max_rule_duration_in_mins(1)
zap.ascan.set_option_max_scan_duration_in_mins(5)

# Keep resource usage reasonable for the local lab.
zap.ascan.set_option_thread_per_host(2)

print("✅ Active scanner configured")


# ============================================================
# Active Scan Helper
# ============================================================

def run_active_scan(url):

    print(f"[+] Active scanning: {url}")

    try:

        scan_id = zap.ascan.scan(
            url=url,
            recurse=True,
            inscopeonly=True,
            contextid=context_id,
        )

    except Exception as exc:

        print(f"❌ Could not start active scan: {exc}")
        return False

    if not scan_id or not str(scan_id).isdigit():

        print(
            f"❌ Active scan was not started "
            f"for {url} (scan_id={scan_id})"
        )

        return False

    while True:

        try:
            status = zap.ascan.status(scan_id)
        except Exception as exc:
            print(f"❌ Could not retrieve scan status: {exc}")
            return False

        if not str(status).isdigit():

            print(
                f"❌ Scan disappeared "
                f"for {url} (status={status})"
            )

            return False

        status = int(status)

        print(f"   Active scan progress: {status}%")

        if status >= 100:
            break

        time.sleep(5)

    print(f"✅ Active scan completed: {url}")

    return True


# ============================================================
# Active Scan - Seeded APIs
# ============================================================

print("🔥 Starting active scans against seeded APIs...")

api_scan_failures = 0

for url in seeded_urls:

    if not run_active_scan(url):
        api_scan_failures += 1


# ============================================================
# Active Scan - Full Application
# ============================================================

if not seeded_urls or os.getenv("RUN_FULL_APP_SCAN", "false").lower() == "true":
    print("🔥 Starting authenticated full application scan...")
    full_scan_success = run_active_scan(TARGET_URL)
    if not full_scan_success:
        print("❌ Full application active scan failed")
        sys.exit(1)
else:
    print("✅ Seeded API active scans completed (skipping redundant full-tree rescan to save RAM)")


# ============================================================
# Security Findings
# ============================================================

print("[*] Collecting ZAP alerts...")

alerts = zap.core.alerts(
    baseurl=TARGET_URL,
)

print(f"Total alert instances: {len(alerts)}")


# ============================================================
# Risk Summary
# ============================================================

risk_counts = {
    "Critical": 0,
    "High": 0,
    "Medium": 0,
    "Low": 0,
    "Informational": 0,
}

for alert in alerts:

    risk = alert.get("risk", "Informational")

    if risk in risk_counts:
        risk_counts[risk] += 1


print("")
print("========== ZAP RISK SUMMARY ==========")

for risk, count in risk_counts.items():
    print(f"{risk:15}: {count}")

print("=======================================")


# ============================================================
# Reports
# ============================================================

print("[*] Generating reports...")


json_report = os.path.join(
    REPORT_DIR,
    "authenticated-zap-alerts.json",
)

html_report = os.path.join(
    REPORT_DIR,
    "authenticated-zap-report.html",
)


with open(
    json_report,
    "w",
    encoding="utf-8",
) as file:

    json.dump(
        alerts,
        file,
        indent=2,
    )


with open(
    html_report,
    "w",
    encoding="utf-8",
) as file:

    file.write(
        zap.core.htmlreport()
    )


print("✅ Reports generated:")
print(f"   {json_report}")
print(f"   {html_report}")


# ============================================================
# Security Gate
# ============================================================

high_critical = [
    alert
    for alert in alerts
    if alert.get("risk") in ("High", "Critical")
]


print("")
print("========== SECURITY GATE ==========")
print(f"Critical:       {risk_counts['Critical']}")
print(f"High:           {risk_counts['High']}")
print(f"Medium:         {risk_counts['Medium']}")
print(f"Low:            {risk_counts['Low']}")
print(f"Informational:  {risk_counts['Informational']}")
print("====================================")


if high_critical:

    print("")
    print("❌ SECURITY GATE FAILED")
    print("High/Critical findings:")

    for alert in high_critical:

        print(
            f"- {alert.get('alert')} "
            f"({alert.get('risk')}) "
            f"{alert.get('url')}"
        )

    sys.exit(1)


print("")
print("✅ SECURITY GATE PASSED")

sys.exit(0)
