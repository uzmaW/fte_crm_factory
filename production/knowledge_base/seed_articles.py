"""
Knowledge base seed script.
Run once to populate the knowledge_base table with starter articles.

Usage:
    python -m production.knowledge_base.seed_articles
"""
from __future__ import annotations

import asyncio
import json
from datetime import datetime, timezone

# ─── Seed Articles ─────────────────────────────────────────────────────────────
# Each article: title, category, content, tags, priority (higher = ranked first)

SEED_ARTICLES = [
    # ── Billing ───────────────────────────────────────────────────────────────
    {
        "title": "How to update your payment method",
        "category": "billing",
        "content": (
            "To update your payment method:\n"
            "1. Log in to your account at app.techcorp.io\n"
            "2. Click your avatar → Account Settings → Billing\n"
            "3. Click 'Update Payment Method'\n"
            "4. Enter your new card details and click Save\n\n"
            "Changes take effect immediately. Your next invoice will use the new card.\n"
            "If you see a 'payment declined' error, check that your card has international "
            "transactions enabled and the billing address matches your card statement."
        ),
        "tags": ["billing", "payment", "credit card", "invoice"],
        "priority": 10,
    },
    {
        "title": "Understanding your invoice",
        "category": "billing",
        "content": (
            "Your monthly invoice includes:\n"
            "• Base subscription fee for your plan tier\n"
            "• Per-seat charges for additional users added mid-cycle (prorated)\n"
            "• Any usage-based charges (API calls, storage overages)\n"
            "• Applicable taxes based on your billing address\n\n"
            "Invoices are generated on the 1st of each month and charged 3 days later.\n"
            "Download past invoices from Account Settings → Billing → Invoice History.\n"
            "For billing disputes, contact billing@techcorp.io within 30 days of the invoice date."
        ),
        "tags": ["billing", "invoice", "charges", "subscription"],
        "priority": 9,
    },
    {
        "title": "Requesting a refund",
        "category": "billing",
        "content": (
            "Refund policy:\n"
            "• Annual plans: full refund within 14 days of payment, prorated refund after that\n"
            "• Monthly plans: refunds considered case-by-case for service outages or billing errors\n"
            "• Add-ons and usage charges: non-refundable unless due to a TechCorp error\n\n"
            "To request a refund, email billing@techcorp.io with:\n"
            "- Your account email\n"
            "- Invoice number\n"
            "- Reason for refund request\n\n"
            "Refunds are processed within 5-10 business days to the original payment method."
        ),
        "tags": ["billing", "refund", "policy", "cancellation"],
        "priority": 8,
    },
    {
        "title": "Upgrading or downgrading your plan",
        "category": "billing",
        "content": (
            "To change your plan:\n"
            "1. Go to Account Settings → Billing → Change Plan\n"
            "2. Select your new plan and confirm\n\n"
            "Upgrades: Take effect immediately. You're charged the prorated difference.\n"
            "Downgrades: Take effect at the start of your next billing cycle.\n"
            "Plan comparison: techcorp.io/pricing\n\n"
            "Enterprise plans with custom pricing — contact sales@techcorp.io."
        ),
        "tags": ["billing", "plan", "upgrade", "downgrade", "pricing"],
        "priority": 8,
    },

    # ── Technical ─────────────────────────────────────────────────────────────
    {
        "title": "API rate limits and how to handle them",
        "category": "technical",
        "content": (
            "TechCorp API rate limits by plan:\n"
            "• Starter: 100 req/min, 10,000 req/day\n"
            "• Pro: 1,000 req/min, 100,000 req/day\n"
            "• Enterprise: custom limits\n\n"
            "When rate-limited, the API returns HTTP 429 with a Retry-After header.\n"
            "Best practices:\n"
            "- Implement exponential backoff: wait 1s, 2s, 4s, 8s between retries\n"
            "- Cache responses where possible\n"
            "- Use bulk endpoints instead of looping single-item calls\n"
            "- Monitor your usage at app.techcorp.io → Developer → API Usage\n\n"
            "To request a limit increase, email api@techcorp.io with your use case."
        ),
        "tags": ["api", "rate limit", "429", "technical", "developer"],
        "priority": 10,
    },
    {
        "title": "Resetting your password",
        "category": "technical",
        "content": (
            "To reset your password:\n"
            "1. Go to app.techcorp.io/login\n"
            "2. Click 'Forgot password?'\n"
            "3. Enter your email address\n"
            "4. Check your email for a reset link (valid for 1 hour)\n"
            "5. Click the link and enter your new password\n\n"
            "If you don't receive the email within 5 minutes:\n"
            "- Check your spam/junk folder\n"
            "- Ensure you're using the email address registered to your account\n"
            "- Try adding noreply@techcorp.io to your contacts\n\n"
            "For SSO accounts (Google, Microsoft, Okta), log in via your identity provider."
        ),
        "tags": ["password", "login", "account", "access", "sso"],
        "priority": 10,
    },
    {
        "title": "Setting up two-factor authentication (2FA)",
        "category": "technical",
        "content": (
            "Enable 2FA for enhanced security:\n"
            "1. Go to Account Settings → Security → Two-Factor Authentication\n"
            "2. Choose your method: Authenticator app (recommended) or SMS\n"
            "3. For authenticator app: scan the QR code with Google Authenticator or Authy\n"
            "4. Enter the 6-digit code to verify setup\n"
            "5. Save your backup codes in a secure location\n\n"
            "If you're locked out due to lost 2FA device:\n"
            "- Use one of your saved backup codes\n"
            "- Contact support with government-issued ID for account recovery (24-48h)"
        ),
        "tags": ["2fa", "security", "authentication", "mfa", "account"],
        "priority": 9,
    },
    {
        "title": "Troubleshooting slow performance",
        "category": "technical",
        "content": (
            "If TechCorp is running slowly, try these steps:\n\n"
            "1. Check status.techcorp.io for any active incidents\n"
            "2. Clear browser cache: Ctrl+Shift+Delete (Windows) or Cmd+Shift+Delete (Mac)\n"
            "3. Try a different browser or incognito/private mode\n"
            "4. Disable browser extensions one by one\n"
            "5. Check your network connection (try speedtest.net)\n\n"
            "For API performance issues:\n"
            "- Use the /health endpoint to check service status\n"
            "- Review your query complexity — avoid N+1 patterns\n"
            "- Enable response compression (gzip) in your HTTP client\n\n"
            "If issues persist, open a support ticket with your browser version, "
            "OS, and a HAR file capture."
        ),
        "tags": ["performance", "slow", "troubleshooting", "technical", "browser"],
        "priority": 8,
    },
    {
        "title": "Webhook setup and troubleshooting",
        "category": "technical",
        "content": (
            "Setting up webhooks:\n"
            "1. Go to Developer Settings → Webhooks → Add Endpoint\n"
            "2. Enter your endpoint URL (must be HTTPS)\n"
            "3. Select the events you want to receive\n"
            "4. Save — TechCorp will send a test event\n\n"
            "Webhook security:\n"
            "- Verify the X-TechCorp-Signature header using HMAC-SHA256\n"
            "- Signature = HMAC(secret, raw_body)\n"
            "- Always return HTTP 200 quickly; process async to avoid timeouts\n\n"
            "Troubleshooting:\n"
            "- View delivery logs at Developer Settings → Webhooks → [your endpoint] → Logs\n"
            "- Failed deliveries are retried with exponential backoff for up to 72 hours\n"
            "- Common issues: firewall blocking TechCorp IPs, SSL certificate errors"
        ),
        "tags": ["webhook", "api", "developer", "integration", "technical"],
        "priority": 8,
    },
    {
        "title": "Integrating with Salesforce CRM",
        "category": "technical",
        "content": (
            "TechCorp ↔ Salesforce integration:\n\n"
            "Install from AppExchange: search 'TechCorp' and click Install.\n\n"
            "Configuration:\n"
            "1. In TechCorp: Settings → Integrations → Salesforce → Connect\n"
            "2. Authorize with your Salesforce admin credentials\n"
            "3. Map TechCorp fields to Salesforce objects (Accounts, Contacts, Opportunities)\n"
            "4. Set sync direction: one-way or bidirectional\n"
            "5. Choose sync frequency: real-time (webhook) or scheduled (hourly/daily)\n\n"
            "Data synced: Contacts, Accounts, Deals, Activities, Custom Objects\n\n"
            "Troubleshooting: Check Settings → Integrations → Salesforce → Sync Logs"
        ),
        "tags": ["salesforce", "crm", "integration", "technical", "sync"],
        "priority": 7,
    },

    # ── Account / Onboarding ──────────────────────────────────────────────────
    {
        "title": "How to add team members to your account",
        "category": "account",
        "content": (
            "To invite team members:\n"
            "1. Go to Account Settings → Team → Invite Members\n"
            "2. Enter their email address(es) — comma-separate for bulk invites\n"
            "3. Assign a role: Admin, Editor, or Viewer\n"
            "4. Click Send Invites\n\n"
            "They'll receive an email to accept the invite and set their password.\n"
            "Invite links expire after 7 days — resend from Settings → Team → Pending Invites.\n\n"
            "Role permissions:\n"
            "• Admin: full access including billing and settings\n"
            "• Editor: create/edit/delete data, no billing access\n"
            "• Viewer: read-only access"
        ),
        "tags": ["team", "users", "invite", "roles", "account"],
        "priority": 9,
    },
    {
        "title": "Getting started — onboarding checklist",
        "category": "account",
        "content": (
            "Welcome to TechCorp! Complete these steps to get fully set up:\n\n"
            "✅ Step 1: Complete your profile (Settings → Profile)\n"
            "✅ Step 2: Set up your workspace branding (Settings → Branding)\n"
            "✅ Step 3: Import your data (Settings → Import → CSV or API)\n"
            "✅ Step 4: Invite your team (Settings → Team → Invite)\n"
            "✅ Step 5: Connect your CRM integration (Settings → Integrations)\n"
            "✅ Step 6: Configure notifications (Settings → Notifications)\n"
            "✅ Step 7: Explore the API (Developer → API Docs)\n\n"
            "Resources:\n"
            "• Video tutorials: techcorp.io/tutorials\n"
            "• API docs: docs.techcorp.io\n"
            "• Community forum: community.techcorp.io\n"
            "• Book an onboarding call: techcorp.io/onboarding"
        ),
        "tags": ["onboarding", "getting started", "setup", "quickstart"],
        "priority": 10,
    },
    {
        "title": "Data export and account deletion",
        "category": "account",
        "content": (
            "Exporting your data:\n"
            "1. Go to Account Settings → Data → Export\n"
            "2. Select what to export: All data, or specific categories\n"
            "3. Click Export — you'll receive an email with download link within 1 hour\n"
            "Data is exported in JSON and CSV formats.\n\n"
            "Deleting your account:\n"
            "1. Export your data first (cannot be recovered after deletion)\n"
            "2. Go to Account Settings → Danger Zone → Delete Account\n"
            "3. Type your account name to confirm\n"
            "4. Account is permanently deleted within 30 days (GDPR compliant)\n\n"
            "Note: Active subscriptions must be cancelled before deletion."
        ),
        "tags": ["data", "export", "gdpr", "delete", "account", "privacy"],
        "priority": 7,
    },

    # ── Features / Product ─────────────────────────────────────────────────────
    {
        "title": "Automation rules — how to set them up",
        "category": "features",
        "content": (
            "Automation rules let you trigger actions based on events.\n\n"
            "Creating a rule:\n"
            "1. Go to Automations → New Rule\n"
            "2. Set the trigger: Record created / updated / deleted, or scheduled time\n"
            "3. Add conditions (optional): filter by field values\n"
            "4. Add actions: send email, update field, create record, call webhook, etc.\n"
            "5. Save and enable\n\n"
            "Examples:\n"
            "• Auto-assign leads based on region\n"
            "• Send welcome email when a new contact is created\n"
            "• Alert team on Slack when a deal > $10K is created\n"
            "• Sync to Google Sheets daily at 9am\n\n"
            "Limits: Starter=10 rules, Pro=100 rules, Enterprise=unlimited"
        ),
        "tags": ["automation", "rules", "workflow", "features", "triggers"],
        "priority": 9,
    },
    {
        "title": "Custom fields and data modelling",
        "category": "features",
        "content": (
            "Add custom fields to any object (Contacts, Companies, Deals, etc.):\n"
            "1. Go to Settings → Objects → [Object name] → Fields → Add Field\n"
            "2. Choose field type: Text, Number, Date, Dropdown, Multi-select, Checkbox, URL, File\n"
            "3. Set field label, description, and whether it's required\n"
            "4. Click Save\n\n"
            "Field types and limits:\n"
            "• Text: up to 255 characters\n"
            "• Long text: up to 10,000 characters\n"
            "• Number: decimal precision up to 10 places\n"
            "• Date/time: stored in UTC, displayed in user timezone\n\n"
            "Custom fields appear in list views, filters, exports, and the API."
        ),
        "tags": ["custom fields", "data model", "configuration", "features"],
        "priority": 8,
    },

    # ── Service / SLA ─────────────────────────────────────────────────────────
    {
        "title": "Service Level Agreement (SLA) and uptime guarantee",
        "category": "general",
        "content": (
            "TechCorp SLA by plan:\n"
            "• Starter: 99.5% monthly uptime\n"
            "• Pro: 99.9% monthly uptime\n"
            "• Enterprise: 99.99% monthly uptime\n\n"
            "Uptime is measured 24/7 excluding scheduled maintenance windows "
            "(announced 48h in advance at status.techcorp.io).\n\n"
            "SLA credits (applied automatically):\n"
            "• 99.0-99.5%: 10% credit\n"
            "• 95.0-99.0%: 25% credit\n"
            "• Below 95%: 50% credit\n\n"
            "Credits are applied to next invoice. Not eligible for cash refund.\n"
            "Current status: status.techcorp.io"
        ),
        "tags": ["sla", "uptime", "reliability", "credits", "general"],
        "priority": 8,
    },
    {
        "title": "Contacting support — channels and hours",
        "category": "general",
        "content": (
            "Support channels:\n"
            "• AI Chat (24/7): This chat window — instant responses\n"
            "• Email: support@techcorp.io — response within 4 hours (business hours)\n"
            "• WhatsApp: +1 415 523 8886 — business hours\n"
            "• Phone: Enterprise customers only — number in your contract\n\n"
            "Business hours: Monday–Friday, 9am–6pm EST\n\n"
            "Priority support:\n"
            "• Pro plan: < 4 hour email response\n"
            "• Enterprise plan: < 1 hour response, dedicated CSM\n\n"
            "For security issues: security@techcorp.io (PGP key at techcorp.io/security)"
        ),
        "tags": ["support", "contact", "hours", "general", "help"],
        "priority": 10,
    },
]


async def seed_knowledge_base() -> None:
    """Insert all seed articles into the knowledge_base table."""
    from production.database.queries import get_pool

    print(f"Seeding {len(SEED_ARTICLES)} knowledge base articles...")
    pool = await get_pool()

    inserted = 0
    skipped = 0

    async with pool.acquire() as conn:
        for article in SEED_ARTICLES:
            # Skip if title already exists
            existing = await conn.fetchval(
                "SELECT id FROM knowledge_base WHERE title = $1",
                article["title"],
            )
            if existing:
                print(f"  ↷ Skipping (exists): {article['title']}")
                skipped += 1
                continue

            await conn.execute(
                """
                INSERT INTO knowledge_base (title, category, content, tags, priority, is_active, created_at, updated_at)
                VALUES ($1, $2, $3, $4, $5, TRUE, NOW(), NOW())
                """,
                article["title"],
                article["category"],
                article["content"],
                article["tags"],
                article["priority"],
            )
            print(f"  ✓ Inserted: {article['title']}")
            inserted += 1

    print(f"\nDone. Inserted: {inserted}, Skipped: {skipped}")


if __name__ == "__main__":
    asyncio.run(seed_knowledge_base())
