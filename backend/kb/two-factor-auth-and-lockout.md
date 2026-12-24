# Two-Factor Authentication (2FA) Setup and Lockout

Category: login
Keywords: 2FA, MFA, authenticator app, backup codes, locked out, verification code invalid, TOTP

## Enabling 2FA
1. Go to **Settings > Security > Two-Factor Authentication**.
2. Scan the QR code with an authenticator app (Google Authenticator, 1Password, Authy).
3. Enter the 6-digit verification code.
4. Download and securely store your **10 single-use backup codes**.

## Invalid Code Errors
TOTP codes depend on accurate device time:
- Enable **Set time automatically** on your phone or laptop.
- Try the next freshly generated 6-digit code.

## Locked Out Without Backup Codes
If you lost both your authenticator device and backup codes:
1. Ask another Workspace **Owner** or **Admin** to reset your 2FA under **Settings > Team**.
2. If you are the sole Owner, contact support to initiate an identity-verified escalation.
