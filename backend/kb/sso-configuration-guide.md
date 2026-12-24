# SSO Configuration (SAML 2.0 and OIDC)

Category: login
Keywords: SSO, SAML, OIDC, Okta, Azure AD, Entra ID, Google Workspace, single sign-on, ACS URL, login redirect

## Supported Identity Providers
CloudPulse supports SAML 2.0 and OpenID Connect (OIDC) on **Pro** and **Enterprise** plans, including Okta, Microsoft Entra ID (Azure AD), Google Workspace, and OneLogin.

## Setup Steps
1. Open **Settings > Security > Single Sign-On**.
2. Copy the **ACS URL** and **Entity ID** into your Identity Provider.
3. Upload the IdP metadata XML or paste the Issuer URL, SSO URL, and X.509 certificate.
4. Run **Test SSO Connection** before toggling **Enforce SSO**.

## Common SAML Errors
- **Invalid Signature**: Your IdP certificate rotated; upload the latest certificate.
- **NameID Mismatch**: Ensure the IdP maps `NameID` to the user's primary email address.
- **Clock Skew**: Synchronize your IdP server clock via NTP (max tolerance 2 minutes).
