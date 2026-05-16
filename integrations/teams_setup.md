# Microsoft Teams Bot Integration Setup Guide

## Prerequisites
- Microsoft 365 account with Teams admin access
- Azure subscription
- Public HTTPS URL for webhook

---

## Step 1: Register a Bot in Azure

1. Go to [portal.azure.com](https://portal.azure.com)
2. Search for **Azure Bot** → Click **Create**
3. Fill in:
   - Bot handle: `TechCorpSupportBot`
   - Subscription & Resource Group: your choice
   - Pricing tier: F0 (free) or S1
   - App type: **Multi Tenant**
4. Click **Review + Create → Create**
5. Once deployed, go to the resource → **Configuration**
6. Note the **Microsoft App ID** (= `MS_TEAMS_APP_ID`)

---

## Step 2: Create App Password

1. In the Azure Bot resource, go to **Configuration → Manage Password**
2. Under **Client secrets → New client secret**
3. Description: `FTE Bot Secret` | Expires: 24 months
4. Copy the **Value** immediately (only shown once) → this is `MS_TEAMS_APP_PASSWORD`

---

## Step 3: Set Messaging Endpoint

1. In the Azure Bot resource, go to **Configuration**
2. Set **Messaging endpoint**: `https://your-domain.com/webhook/teams`
3. Click **Apply**

---

## Step 4: Enable Teams Channel

1. Go to **Channels → Microsoft Teams → Apply**
2. Accept the Terms of Service
3. The bot is now available in Teams

---

## Step 5: Configure Environment

```env
MS_TEAMS_APP_ID=xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx
MS_TEAMS_APP_PASSWORD=your-client-secret-here
```

---

## Step 6: Create Teams App Manifest

Create `integrations/teams_manifest/manifest.json`:

```json
{
  "$schema": "https://developer.microsoft.com/json-schemas/teams/v1.16/MicrosoftTeams.schema.json",
  "manifestVersion": "1.16",
  "id": "YOUR_MS_TEAMS_APP_ID",
  "version": "1.0.0",
  "packageName": "io.techcorp.support-bot",
  "name": { "short": "TechCorp Support", "full": "TechCorp Customer Support Bot" },
  "description": {
    "short": "24/7 AI-powered customer support",
    "full": "Get instant answers to your TechCorp questions via AI-powered support."
  },
  "bots": [{
    "botId": "YOUR_MS_TEAMS_APP_ID",
    "scopes": ["personal", "team", "groupchat"],
    "isNotificationOnly": false,
    "supportsFiles": false
  }]
}
```

Zip the manifest and upload to Teams Admin Center.

---

## Troubleshooting

| Issue | Solution |
|-------|----------|
| 401 Unauthorized | Check `MS_TEAMS_APP_ID` and `MS_TEAMS_APP_PASSWORD` |
| Bot not receiving messages | Verify messaging endpoint URL in Azure Bot Configuration |
| Token fetch fails | Ensure Azure AD tenant allows multi-tenant apps |
