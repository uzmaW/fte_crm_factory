# Gmail OAuth2 Integration Setup Guide

## Prerequisites
- Google account with Gmail enabled for your support inbox
- Google Cloud project with billing enabled
- `credentials.json` file from Google Cloud Console

---

## Step 1: Create a Google Cloud Project

1. Go to [console.cloud.google.com](https://console.cloud.google.com)
2. Click **New Project** → name it `TechCorp FTE`
3. Note your **Project ID**

---

## Step 2: Enable Gmail API

1. In the Cloud Console, go to **APIs & Services → Library**
2. Search for **Gmail API** → Click **Enable**

---

## Step 3: Configure OAuth Consent Screen

1. Go to **APIs & Services → OAuth consent screen**
2. Select **Internal** (if using Google Workspace) or **External**
3. Fill in:
   - App name: `TechCorp Customer FTE`
   - User support email: your email
   - Developer contact: your email
4. Click **Save and Continue**
5. Add scopes:
   - `https://www.googleapis.com/auth/gmail.readonly`
   - `https://www.googleapis.com/auth/gmail.send`
   - `https://www.googleapis.com/auth/gmail.modify`
6. Click **Save and Continue**

---

## Step 4: Create OAuth2 Credentials

1. Go to **APIs & Services → Credentials → Create Credentials → OAuth Client ID**
2. Application type: **Desktop App**
3. Name: `TechCorp FTE Gmail Client`
4. Click **Create**
5. Click **Download JSON** → save as `credentials/gmail_credentials.json`

---

## Step 5: Generate Token (First-Time Auth)

Run the token generation script:

```bash
mkdir -p credentials
python -m production.channels.gmail_auth
```

This will:
1. Open a browser window asking you to sign in with the support Gmail account
2. Grant the requested permissions
3. Save the token to `credentials/gmail_token.json`

> **Security Note:** Never commit `credentials/gmail_token.json` to version control.
> Add it to `.gitignore`.

---

## Step 6: Configure Environment

Add to your `.env` file:

```env
GMAIL_CREDENTIALS_FILE=credentials/gmail_credentials.json
GMAIL_TOKEN_FILE=credentials/gmail_token.json
GMAIL_POLL_INTERVAL_SECONDS=30
SUPPORT_EMAIL=support@techcorp.io
```

---

## Step 7: Test the Integration

```bash
# Trigger a manual Gmail poll
curl -X POST http://localhost:8000/api/gmail/poll

# Check the logs for "gmail_poll_triggered"
```

---

## Token Refresh

The OAuth2 token auto-refreshes using the refresh token. If it expires:

```bash
# Delete the old token and re-authorize
rm credentials/gmail_token.json
python -m production.channels.gmail_auth
```

---

## Gmail Label Setup (Recommended)

Create these labels in your Gmail support inbox for organization:
- `FTE/Processed` — applied after AI response sent
- `FTE/Escalated` — applied when escalated to human
- `FTE/Error` — applied if processing failed

The `gmail_handler.py` applies these automatically.

---

## Troubleshooting

| Error | Solution |
|-------|----------|
| `invalid_grant` | Token expired → re-run auth script |
| `insufficient_permission` | Re-authorize with all required scopes |
| `quota_exceeded` | Gmail API has 1B quota units/day; each poll uses ~1 unit per message |
| Messages not found | Check `SUPPORT_EMAIL` matches the Gmail inbox |
