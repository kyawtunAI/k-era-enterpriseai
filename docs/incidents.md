# Incidents

## 2026-12-12 — Role-test invites were mailed through Gmail

### What happened

On 12 December 2026 a role test created a fake company named "Role 625d19" and fake users such as `admin_625d19` and `hr_625d19@r.co`. `POST /auth/invite` sent real invitation emails through Gmail SMTP (`smtp.gmail.com`) to those addresses. The mailboxes do not exist, and Gmail has kept returning "Delivery incomplete" bounce notices to the account owner.

### Cause

`backend/email_util.py` opened an SMTP connection whenever `SMTP_USER` and `SMTP_PASSWORD` were set. The same path runs for local development, automated role tests, and production. Nothing checked `EMAIL_ENABLED`, and nothing refused reserved or throwaway recipients, so a test run that could see the Gmail app password delivered mail to fake addresses such as `@r.co`.

### Fix

`send_email` now returns before any SMTP connection in three cases:

- `EMAIL_ENABLED=false` (the value in `.env.example` for local and test runs)
- `EMAIL_ENABLED` is unset and this process is not a hosted production deploy. Railway sets `RAILWAY_ENVIRONMENT_NAME`, so an existing production service still sends to real addresses with no new variable. Other hosts set `ENVIRONMENT=production` or `EMAIL_ENABLED=true`.
- The recipient is on a reserved test domain: `example.com`, `example.net`, `example.org` (and their subdomains), or a `.test`, `.invalid`, `.example`, or `.localhost` TLD. Those are skipped even in production.

The invite row is still saved. The API returns `emailed: false` and the accept link, which the UI already shows when mail was not sent.

This fix does not delete the test company, the fake users, or any other data.

### Prevention

- Keep `EMAIL_ENABLED=false` in every local `.env`, CI job, and non-production Railway environment that has a copy of the SMTP credentials.
- Point role tests at a reserved domain (`example.com`, `.test`, `.invalid`, `.example`). `@r.co` looks deliverable, so a test aimed at production would still be mailed if delivery is on.
- Leave `EMAIL_ENABLED` unset (or set it to `true`) on the production Railway service. Setting it to `false` there stops invite email.
