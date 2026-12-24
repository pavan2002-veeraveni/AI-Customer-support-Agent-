# API Keys, Tokens, and Rotation Best Practices

Category: faq
Keywords: API key, generate token, rotate key, revoke key, secret exposed, authentication header, Bearer token

## Creating an API Key
1. Navigate to **Settings > Developers > API Keys**.
2. Click **Create Key**, enter a descriptive name, and choose minimal scopes (`read` vs `write`).
3. Copy the secret **immediately** — CloudPulse displays it only once.

## Using Your API Key
Pass the key in the HTTP `Authorization` header:
```http
Authorization: Bearer cp_live_xxxxxxxxx
```
Never commit API keys to Git repositories, frontend JavaScript bundles, or support ticket descriptions.

## Rotating a Compromised Key
1. Generate a replacement key with the same scopes.
2. Update your backend environment variables and deploy.
3. Verify traffic is flowing with the new key.
4. Click **Revoke** on the old key immediately.
