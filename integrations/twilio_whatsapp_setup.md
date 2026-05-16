# Twilio WhatsApp & SMS Integration Setup Guide

## Prerequisites
- Twilio account (sign up free at [twilio.com](https://twilio.com))
- A public HTTPS URL for webhooks (use [ngrok](https://ngrok.com) for local dev)

---

## Part A: WhatsApp Sandbox (Development)

### Step 1: Access WhatsApp Sandbox

1. Log in to [console.twilio.com](https://console.twilio.com)
2. Go to **Messaging → Try it out → Send a WhatsApp Message**
3. Note your sandbox number (e.g., `+1 415 523 8886`)
4. Follow the on-screen instructions to join the sandbox:
   - Send `join <sandbox-keyword>` via WhatsApp to the sandbox number

### Step 2: Configure Sandbox Webhook

1. In the Twilio Console, go to **Messaging → Try it out → WhatsApp Sandbox Settings**
2. Set **When a message comes in**: `https://your-domain.com/webhook/whatsapp`
3. Method: `HTTP POST`
4. Click **Save**

### Step 3: Test

Send a WhatsApp message to the sandbox number. You should see:
- A log entry in your app: `whatsapp_webhook_received`
- The message in Kafka topic `fte.tickets.incoming`
- An AI response sent back within seconds

---

## Part B: SMS Setup

### Step 1: Get a Twilio Phone Number

1. Go to **Phone Numbers → Manage → Buy a Number**
2. Search for numbers with SMS capability in your target country
3. Purchase a number (e.g., `+15005550006`)

### Step 2: Configure SMS Webhook

1. Go to **Phone Numbers → Manage → Active Numbers**
2. Click your number
3. Under **Messaging → A Message Comes In**:
   - Set to `Webhook`: `https://your-domain.com/webhook/sms`
   - Method: `HTTP POST`
4. Click **Save**

### Step 3: Configure Environment

```env
TWILIO_ACCOUNT_SID=ACxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
TWILIO_AUTH_TOKEN=your_auth_token_here
TWILIO_WHATSAPP_FROM=whatsapp:+14155238886
TWILIO_PHONE_NUMBER=+15005550006
```

Get your **Account SID** and **Auth Token** from the [Twilio Console Dashboard](https://console.twilio.com).

---

## Part C: Production WhatsApp (Facebook Business)

For production WhatsApp (non-sandbox), you need:

1. **Facebook Business Manager** account verified
2. **WhatsApp Business Account** approved by Meta
3. Submit your Twilio account for WhatsApp production access

**Steps:**
1. Go to Twilio Console → **Messaging → Senders → WhatsApp Senders**
2. Click **Request a Sender** → follow the Facebook Business verification flow
3. Once approved (1-5 business days), update `TWILIO_WHATSAPP_FROM` to your approved number

---

## Local Development with ngrok

```bash
# Install ngrok
brew install ngrok  # or download from ngrok.com

# Start your app
uvicorn production.api.main:app --reload

# In another terminal — expose port 8000
ngrok http 8000

# Copy the HTTPS URL (e.g., https://abc123.ngrok.io)
# Use this as your webhook URL in Twilio Console
```

---

## Webhook Signature Validation

The app automatically validates Twilio signatures using `TWILIO_AUTH_TOKEN`.

To verify manually:
```python
from production.channels.sms_handler import validate_twilio_signature

is_valid = validate_twilio_signature(
    auth_token="your_token",
    url="https://your-domain.com/webhook/sms",
    params={"From": "+1234567890", "Body": "Hello"},
    signature="header_value",
)
```

---

## Troubleshooting

| Issue | Solution |
|-------|----------|
| Webhook not receiving messages | Check ngrok is running; verify URL in Twilio Console |
| Signature validation fails | Ensure `TWILIO_AUTH_TOKEN` is correct; use the full webhook URL including query params |
| WhatsApp sandbox session expired | Re-join sandbox by sending `join <keyword>` again (sessions last 72h) |
| SMS not delivered | Check recipient number is E.164 format (`+1234567890`) |
| `twilio.base.exceptions.TwilioRestException` | Check Account SID and Auth Token are correct |
