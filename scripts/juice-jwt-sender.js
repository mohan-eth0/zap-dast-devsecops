function sendingRequest(msg, initiator, helper) {
    // Test script: mark requests so we can verify the HTTP Sender hook.
    msg.getRequestHeader().setHeader(
        "X-ZAP-Script-Test",
        "enabled"
    );
}

function responseReceived(msg, initiator, helper) {
    // No action required.
}
