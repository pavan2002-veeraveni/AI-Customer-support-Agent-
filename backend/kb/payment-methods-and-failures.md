# Updating Payment Methods and Card Failures

Category: billing
Keywords: credit card, payment failed, declined card, update payment method, expired card, payment retry, ACH, SEPA

## Accepted Payment Methods
CloudPulse accepts Visa, Mastercard, American Express, and ACH/SEPA direct debit for annual Enterprise plans. We do not accept cash, checks, or cryptocurrency.

## Updating Your Card
1. Open **Settings > Billing > Payment Methods**.
2. Click **Add Payment Method** and enter your updated card details.
3. Select **Set as Default**, then remove the expired card.

For security, never email or paste full card numbers into support tickets or chat messages.

## Automatic Retry Schedule for Declined Payments
When a renewal charge fails, CloudPulse retries automatically at:
- Day 1 (24 hours after initial failure)
- Day 3
- Day 7 (final retry before grace period ends)

During the 10-day grace period, workspaces remain accessible in read-write mode. On Day 11, unpaid workspaces downgrade to read-only until payment succeeds.
