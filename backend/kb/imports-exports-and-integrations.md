# CSV Import, Data Export, and Integration Sync Issues

Category: service
Keywords: CSV import, export failed, sync issue, Slack integration, Jira sync, data missing, upload error, file format

## CSV Import Requirements
- UTF-8 encoding, comma-delimited, max **50 MB** per upload.
- First row must contain valid column headers matching the CloudPulse template.
- Dates must use ISO 8601 format (`YYYY-MM-DD`).

If specific rows fail validation, download the **Error Report CSV** from the Import History table to inspect line numbers and messages.

## Fixing Broken Third-Party Integrations (Slack, Jira, GitHub)
1. Go to **Settings > Integrations** and check the badge status.
2. If marked **Token Expired**, click **Reconnect** and re-authorize OAuth scopes.
3. Confirm the connected workspace/repository still grants CloudPulse write permissions.
4. Trigger **Manual Sync** to backfill missed records from the last 24 hours.

If sync failures persist across multiple records, share the integration name, timestamp, and error message so we can file a bug ticket.
