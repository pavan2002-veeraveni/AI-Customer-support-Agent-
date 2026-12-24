# Webhook Delivery Failures and Signature Verification

Category: technical
Keywords: webhook, failed delivery, timeout, signature invalid, HMAC, retry webhook, HTTP 502, HTTP 504, callback

## Delivery Requirements
Your webhook endpoint must:
- Respond with an `HTTP 2xx` status within **10 seconds**.
- Accept HTTPS TLS 1.2+ connections.
- Verify the `X-CloudPulse-Signature` HMAC-SHA256 header using your webhook signing secret.

## Automatic Retry Policy
Failed deliveries are retried with exponential backoff up to **6 attempts** over 24 hours (1m, 5m, 15m, 1h, 6h, 16h). After 6 consecutive failures, the webhook is marked **Paused**.

## Troubleshooting Checklist
1. Confirm your firewall allows CloudPulse egress IPs.
2. Verify signature computation uses the **raw request body bytes** (not re-serialized JSON).
3. Acknowledge receipt immediately and process heavy tasks asynchronously in a queue.
4. Click **Replay Event** under **Settings > Developers > Webhooks** after fixing the endpoint.
