# API Rate Limits and Error 429 Troubleshooting

Category: technical
Keywords: 429, rate limit, API quota, too many requests, retry-after, API error, exponential backoff, SDK

## Default Rate Limits
- **Standard Plan**: 60 requests / minute
- **Pro Plan**: 300 requests / minute
- **Enterprise Plan**: 1,200 requests / minute (custom burst limits available)

## Handling HTTP 429 Responses
When you exceed your quota, CloudPulse returns `HTTP 429 Too Many Requests` along with a `Retry-After` header indicating seconds to wait.

Recommended fixes:
1. Implement **exponential backoff with jitter** in your client retries.
2. Cache read-only metadata responses instead of polling every second.
3. Batch bulk operations using the `/bulk` endpoints.
4. Check `X-RateLimit-Remaining` and `X-RateLimit-Reset` response headers.

## Reporting Persistent 429 Bugs
If you receive 429 errors while well below your plan's quota, provide your endpoint path, UTC timestamp, reproduction steps, and the `X-Request-Id` header so engineering can investigate.
