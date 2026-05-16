-- ============================================================
-- Customer Success Digital FTE - PostgreSQL Schema
-- Run: psql -U fte_user -d customer_success_fte -f schema.sql
-- ============================================================

-- Enable pgvector extension for semantic search
CREATE EXTENSION IF NOT EXISTS pgvector;
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

-- --------------------------------------------------------
-- CUSTOMERS TABLE
-- Unified customer record across all channels
-- --------------------------------------------------------
CREATE TABLE IF NOT EXISTS customers (
    id              UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    name            VARCHAR(255),
    email           VARCHAR(255) UNIQUE,
    phone           VARCHAR(50),           -- E.164 format: +1234567890
    whatsapp_id     VARCHAR(100),
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    metadata        JSONB DEFAULT '{}'
);

-- Cross-channel identifiers for fuzzy matching
CREATE TABLE IF NOT EXISTS customer_identifiers (
    id              UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    customer_id     UUID NOT NULL REFERENCES customers(id) ON DELETE CASCADE,
    identifier_type VARCHAR(50) NOT NULL,  -- email, phone, whatsapp_id
    identifier_value VARCHAR(255) NOT NULL,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE(identifier_type, identifier_value)
);

CREATE INDEX IF NOT EXISTS idx_customer_identifiers_value
    ON customer_identifiers(identifier_type, identifier_value);
CREATE INDEX IF NOT EXISTS idx_customer_identifiers_customer
    ON customer_identifiers(customer_id);

-- --------------------------------------------------------
-- CONVERSATIONS TABLE
-- One conversation per channel session
-- --------------------------------------------------------
CREATE TABLE IF NOT EXISTS conversations (
    id              UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    customer_id     UUID NOT NULL REFERENCES customers(id),
    channel         VARCHAR(20) NOT NULL,  -- email, whatsapp, web_form
    status          VARCHAR(20) NOT NULL DEFAULT 'open',  -- open, resolved, escalated
    started_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    resolved_at     TIMESTAMPTZ,
    sentiment_score FLOAT,                 -- Latest overall sentiment
    metadata        JSONB DEFAULT '{}'
);

CREATE INDEX IF NOT EXISTS idx_conversations_customer
    ON conversations(customer_id);
CREATE INDEX IF NOT EXISTS idx_conversations_status
    ON conversations(status);
CREATE INDEX IF NOT EXISTS idx_conversations_channel
    ON conversations(channel);

-- --------------------------------------------------------
-- MESSAGES TABLE
-- Every inbound and outbound message
-- --------------------------------------------------------
CREATE TABLE IF NOT EXISTS messages (
    id              UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    conversation_id UUID NOT NULL REFERENCES conversations(id) ON DELETE CASCADE,
    role            VARCHAR(20) NOT NULL,  -- customer, agent
    content         TEXT NOT NULL,
    channel         VARCHAR(20) NOT NULL,
    sentiment_score FLOAT,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    metadata        JSONB DEFAULT '{}'      -- thread_id, message_id, sid, etc.
);

CREATE INDEX IF NOT EXISTS idx_messages_conversation
    ON messages(conversation_id, created_at);

-- --------------------------------------------------------
-- TICKETS TABLE
-- Support ticket per interaction
-- --------------------------------------------------------
CREATE TABLE IF NOT EXISTS tickets (
    id              UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    customer_id     UUID NOT NULL REFERENCES customers(id),
    conversation_id UUID REFERENCES conversations(id),
    category        VARCHAR(50) NOT NULL DEFAULT 'general',  -- general, technical, billing, feedback, bug
    priority        VARCHAR(20) NOT NULL DEFAULT 'medium',   -- low, medium, high
    status          VARCHAR(20) NOT NULL DEFAULT 'open',     -- open, in_progress, resolved, escalated
    source_channel  VARCHAR(20) NOT NULL,
    initial_message TEXT,
    escalation_reason VARCHAR(100),
    escalation_notes  TEXT,
    escalated_at    TIMESTAMPTZ,
    resolved_at     TIMESTAMPTZ,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    metadata        JSONB DEFAULT '{}'
);

CREATE INDEX IF NOT EXISTS idx_tickets_customer
    ON tickets(customer_id);
CREATE INDEX IF NOT EXISTS idx_tickets_status
    ON tickets(status);
CREATE INDEX IF NOT EXISTS idx_tickets_created
    ON tickets(created_at DESC);

-- --------------------------------------------------------
-- KNOWLEDGE BASE TABLE
-- Product documentation with vector embeddings
-- --------------------------------------------------------
CREATE TABLE IF NOT EXISTS knowledge_base (
    id          UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    title       VARCHAR(500) NOT NULL,
    content     TEXT NOT NULL,
    category    VARCHAR(100),              -- api, billing, features, general
    tags        TEXT[],
    embedding   vector(1536),             -- OpenAI text-embedding-3-small
    source_url  VARCHAR(1000),
    is_active   BOOLEAN NOT NULL DEFAULT TRUE,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at  TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- IVFFlat index for fast approximate nearest-neighbor search
CREATE INDEX IF NOT EXISTS idx_knowledge_base_embedding
    ON knowledge_base USING ivfflat (embedding vector_cosine_ops)
    WITH (lists = 100);

CREATE INDEX IF NOT EXISTS idx_knowledge_base_category
    ON knowledge_base(category);

-- --------------------------------------------------------
-- METRICS TABLE
-- Operational metrics per message
-- --------------------------------------------------------
CREATE TABLE IF NOT EXISTS metrics (
    id                          UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    ticket_id                   UUID REFERENCES tickets(id),
    channel                     VARCHAR(20) NOT NULL,
    processing_latency_ms       INTEGER,
    knowledge_search_latency_ms INTEGER,
    sentiment_score             FLOAT,
    escalated                   BOOLEAN DEFAULT FALSE,
    escalation_reason           VARCHAR(100),
    tool_calls                  INTEGER DEFAULT 0,
    success                     BOOLEAN DEFAULT TRUE,
    error_message               TEXT,
    recorded_at                 TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_metrics_recorded
    ON metrics(recorded_at DESC);
CREATE INDEX IF NOT EXISTS idx_metrics_channel
    ON metrics(channel, recorded_at DESC);

-- --------------------------------------------------------
-- PASSWORD RESET TOKENS TABLE
-- Secure token storage for employee password resets
-- --------------------------------------------------------
CREATE TABLE IF NOT EXISTS password_reset_tokens (
    id              UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    email           VARCHAR(255) NOT NULL,
    token_hash      VARCHAR(255) NOT NULL UNIQUE,
    expires_at      TIMESTAMPTZ NOT NULL,
    used            BOOLEAN DEFAULT FALSE,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_reset_tokens_email ON password_reset_tokens(email);
CREATE INDEX IF NOT EXISTS idx_reset_tokens_expires ON password_reset_tokens(expires_at);

-- --------------------------------------------------------
-- SEED DATA: Knowledge Base articles
-- --------------------------------------------------------
INSERT INTO knowledge_base (title, content, category, tags) VALUES
(
    'Getting Started with TechCorp',
    'Welcome to TechCorp! To get started:
1. Sign up at app.techcorp.io using your work email.
2. Verify your email address.
3. Complete the onboarding wizard (takes ~5 minutes).
4. Invite your team members from Settings > Team.
5. Connect your first integration from the Integrations tab.

If you encounter any issues during setup, our support team is available 24/7.',
    'general',
    ARRAY['onboarding', 'setup', 'getting started', 'signup']
),
(
    'How to Reset Your Password',
    'To reset your password:
1. Go to app.techcorp.io/login
2. Click "Forgot Password" below the login form.
3. Enter your registered email address.
4. Check your email for a reset link (valid for 24 hours).
5. Click the link and enter your new password.
6. Your new password must be at least 12 characters and include uppercase, lowercase, numbers, and symbols.

If you do not receive the email within 5 minutes, check your spam folder. If the issue persists, contact support.',
    'general',
    ARRAY['password', 'reset', 'login', 'access']
),
(
    'API Authentication & Keys',
    'TechCorp uses API keys for authentication. To generate an API key:
1. Navigate to Settings > API Keys.
2. Click "Generate New Key".
3. Name your key (e.g., "Production", "Development").
4. Copy the key immediately - it will not be shown again.
5. Include the key in requests as a header: Authorization: Bearer YOUR_API_KEY

API Rate Limits:
- Free tier: 100 requests/minute
- Pro tier: 1,000 requests/minute
- Enterprise: Custom limits

To rotate a key, generate a new one and delete the old one after updating your integrations.',
    'api',
    ARRAY['api', 'authentication', 'keys', 'integration', 'bearer', 'rate limit']
),
(
    'Billing & Subscription Plans',
    'TechCorp offers three subscription tiers:

Free Plan: Up to 3 users, 1GB storage, basic features.
Pro Plan: Up to 25 users, 50GB storage, all features, priority support.
Enterprise Plan: Unlimited users, custom storage, dedicated support, SLA.

Billing is monthly or annual (20% discount for annual).
Invoices are emailed on the 1st of each month.
Payment methods accepted: Credit card, ACH transfer, wire transfer (Enterprise).

For pricing inquiries, plan upgrades/downgrades, or billing disputes, please speak with our sales team.',
    'billing',
    ARRAY['billing', 'pricing', 'subscription', 'plan', 'invoice', 'payment', 'upgrade']
),
(
    'Integrations Overview',
    'TechCorp integrates with the following platforms:

CRM: Salesforce, HubSpot, Pipedrive
Communication: Slack, Microsoft Teams, Gmail
Storage: Google Drive, Dropbox, OneDrive
Development: GitHub, GitLab, Jira
Analytics: Google Analytics, Mixpanel, Amplitude

To set up an integration:
1. Go to Settings > Integrations.
2. Find the integration and click Connect.
3. Authorize TechCorp to access your account.
4. Configure sync settings.

Webhook support is available for custom integrations. See API documentation for details.',
    'api',
    ARRAY['integrations', 'webhook', 'salesforce', 'slack', 'github', 'connect']
),
(
    'Troubleshooting: Why Is My Data Not Syncing?',
    'If your data is not syncing, try these steps:

1. Check your internet connection and try refreshing the page.
2. Verify the integration is connected: Settings > Integrations > check status shows "Active".
3. Check for error messages in the Integrations log.
4. Ensure your API key/credentials have not expired.
5. Check if the source platform has any known outages.
6. Try disconnecting and reconnecting the integration.
7. Clear your browser cache and cookies.

If the issue persists after these steps, contact support with your account ID and the integration name.',
    'features',
    ARRAY['sync', 'data', 'troubleshoot', 'integration', 'error', 'not working']
),
(
    'Managing Team Members & Permissions',
    'To manage your team:
- Invite members: Settings > Team > Invite Member (enter email).
- Set roles: Owner, Admin, Member, Viewer.
- Owner: Full access, can delete account.
- Admin: Full access except billing.
- Member: Can create and edit content.
- Viewer: Read-only access.

To remove a member: Settings > Team > click the member > Remove.
Removing a member immediately revokes their access.
You can transfer ownership from Settings > Team > Transfer Ownership.',
    'general',
    ARRAY['team', 'members', 'permissions', 'roles', 'invite', 'admin']
),
(
    'Data Export & Backup',
    'To export your data:
1. Go to Settings > Data Management > Export.
2. Select the data types to export (Users, Projects, Reports, etc.).
3. Choose format: CSV, JSON, or Excel.
4. Click Export - you will receive an email with a download link within 30 minutes.

Automatic backups: Your data is backed up every 6 hours. Backups are retained for 90 days.
To restore from a backup, contact support with the date/time of the backup you need.',
    'general',
    ARRAY['export', 'backup', 'data', 'csv', 'download', 'restore']
),
(
    'Security & Two-Factor Authentication',
    'TechCorp takes security seriously:

Two-Factor Authentication (2FA):
1. Go to Settings > Security > Enable 2FA.
2. Scan the QR code with an authenticator app (Google Authenticator, Authy).
3. Enter the 6-digit code to confirm.
4. Save your backup codes in a safe place.

Security features:
- All data encrypted at rest (AES-256) and in transit (TLS 1.3).
- SOC 2 Type II certified.
- GDPR compliant.
- IP allowlisting available on Enterprise plan.
- Activity logs available under Settings > Security > Audit Log.',
    'general',
    ARRAY['security', '2fa', 'authentication', 'encryption', 'gdpr', 'soc2', 'audit']
),
(
    'Webhooks & Real-Time Events',
    'TechCorp webhooks allow you to receive real-time event notifications.

Setup:
1. Go to Settings > Webhooks > Add Endpoint.
2. Enter your endpoint URL (must be HTTPS).
3. Select events to subscribe to.
4. Copy your webhook secret for signature verification.

Available events: user.created, user.deleted, project.updated, data.synced, export.completed

Webhook format: JSON POST request with X-TechCorp-Signature header for verification.
Retries: Failed webhooks are retried 3 times with exponential backoff.
View webhook logs under Settings > Webhooks > Logs.',
    'api',
    ARRAY['webhook', 'events', 'real-time', 'api', 'notifications', 'integration']
);
