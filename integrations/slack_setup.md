# Slack Bot Integration Setup Guide

## Prerequisites
- Slack workspace where you have admin rights
- Public HTTPS URL for webhooks

---

## Step 1: Create a Slack App

1. Go to [api.slack.com/apps](https://api.slack.com/apps)
2. Click **Create New App → From scratch**
3. Name: `TechCorp Support Bot` | Workspace: your workspace
4. Click **Create App**

---

## Step 2: Configure OAuth Scopes

1. Go to **OAuth & Permissions → Scopes → Bot Token Scopes**
2. Add these scopes:
   - `chat:write` — send messages
   - `im:read` — read DMs
   - `im:write` — open DM channels
   - `channels:read` — read channel info
   - `app_mentions:read` — receive @mentions

---

## Step 3: Enable Event Subscriptions

1. Go to **Event Subscriptions → Enable Events: ON**
2. Set **Request URL**: `https://your-domain.com/webhook/slack`
3. Slack will send a `url_verification` challenge — the app handles this automatically
4. Under **Subscribe to bot events**, add:
   - `message.im` — direct messages to the bot
   - `app_mention` — @mentions in channels

---

## Step 4: Install App to Workspace

1. Go to **OAuth & Permissions → Install to Workspace**
2. Authorize the permissions
3. Copy the **Bot User OAuth Token** (`xoxb-...`)

---

## Step 5: Configure Environment

```env
SLACK_BOT_TOKEN=xoxb-your-token-here
SLACK_SIGNING_SECRET=your-signing-secret-here
SLACK_APP_ID=A0XXXXXXX
```

Get the **Signing Secret** from **Basic Information → App Credentials → Signing Secret**.

---

## Step 6: Test

1. Invite the bot to a channel: `/invite @TechCorp Support Bot`
2. Send a DM to the bot or @mention it in a channel
3. The bot should respond within seconds

---

## Troubleshooting

| Issue | Solution |
|-------|----------|
| 403 Invalid signature | Check `SLACK_SIGNING_SECRET` is correct |
| Bot not responding | Verify event subscriptions are saved and URL is reachable |
| `not_in_channel` error | Invite bot to the channel first |
