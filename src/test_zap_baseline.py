#!/usr/bin/env python3

import os
import sys
import time
import json
from zapv2 import ZAPv2

ZAP_API_KEY = os.getenv("ZAP_API_KEY", "SECUREKEY123")
ZAP_URL = os.getenv("ZAP_URL", "http://127.0.0.1:8090")
TARGET = os.getenv("TARGET_URL")

if not TARGET:
    print("❌ TARGET_URL is not set")
    sys.exit(1)

print(f"[*] Target: {TARGET}")
print(f"[*] ZAP: {ZAP_URL}")

zap = ZAPv2(
    apikey=ZAP_API_KEY,
    proxies={
        "http": ZAP_URL,
        "https": ZAP_URL,
    },
)

# ------------------------------------------------------------
# Access target
# ------------------------------------------------------------
print("[*] Accessing target")
zap.urlopen(TARGET)
time.sleep(2)

# ------------------------------------------------------------
# Spider
# ------------------------------------------------------------
print("[*] Starting baseline spider")
scan_id = zap.spider.scan(TARGET)

while int(zap.spider.status(scan_id)) < 100:
    status = zap.spider.status(scan_id)
    print(f"Spider progress: {status}%")
    time.sleep(2)

print("[*] Spider completed")

# ------------------------------------------------------------
# Passive scan
# ------------------------------------------------------------
print("[*] Waiting for passive scan")

while int(zap.pscan.records_to_scan) > 0:
    remaining = zap.pscan.records_to_scan
    print(f"Passive scan records remaining: {remaining}")
    time.sleep(2)

print("[*] Passive scan completed")

# ------------------------------------------------------------
# Alerts
# ------------------------------------------------------------
alerts = zap.core.alerts(baseurl=TARGET)

high_critical = [
    alert for alert in alerts
    if alert.get("risk") in ("High", "Critical")
]

print(f"Total alerts found: {len(alerts)}")
print(f"High/Critical alerts: {len(high_critical)}")

# ------------------------------------------------------------
# Reports
# ------------------------------------------------------------
os.makedirs("scans/reports", exist_ok=True)

with open("scans/reports/zap-alerts.json", "w") as f:
    json.dump(alerts, f, indent=2)

with open("scans/reports/zap-report.html", "w", encoding="utf-8") as f:
    f.write(zap.core.htmlreport())

print("[+] Reports generated:")
print("    scans/reports/zap-report.html")
print("    scans/reports/zap-alerts.json")

# ------------------------------------------------------------
# Security Gate
# ------------------------------------------------------------
if high_critical:
    print("❌ SECURITY GATE FAILED")
    for alert in high_critical:
        print(f"- {alert['alert']} ({alert['risk']})")
    sys.exit(1)

print("✅ SECURITY GATE PASSED")
sys.exit(0)
