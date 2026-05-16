"""HTML templates for the Web Form UI and Operations Dashboard."""


WEB_FORM_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>TechCorp Support</title>
  <style>
    *, *::before, *::after { box-sizing: border-box; margin: 0; padding: 0; }

    body {
      font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Oxygen, sans-serif;
      background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
      min-height: 100vh;
      display: flex;
      align-items: center;
      justify-content: center;
      padding: 20px;
    }

    .card {
      background: #fff;
      border-radius: 16px;
      box-shadow: 0 20px 60px rgba(0,0,0,0.2);
      padding: 40px;
      width: 100%;
      max-width: 560px;
    }

    .logo {
      font-size: 28px;
      font-weight: 800;
      color: #667eea;
      margin-bottom: 4px;
    }

    .subtitle {
      color: #6b7280;
      font-size: 14px;
      margin-bottom: 32px;
    }

    .badge {
      display: inline-block;
      background: #ecfdf5;
      color: #059669;
      font-size: 12px;
      font-weight: 600;
      padding: 3px 10px;
      border-radius: 20px;
      margin-bottom: 24px;
    }

    label {
      display: block;
      font-size: 13px;
      font-weight: 600;
      color: #374151;
      margin-bottom: 6px;
    }

    input, select, textarea {
      width: 100%;
      padding: 10px 14px;
      border: 1.5px solid #d1d5db;
      border-radius: 8px;
      font-size: 14px;
      color: #111827;
      transition: border-color 0.2s;
      margin-bottom: 18px;
      font-family: inherit;
    }

    input:focus, select:focus, textarea:focus {
      outline: none;
      border-color: #667eea;
      box-shadow: 0 0 0 3px rgba(102,126,234,0.15);
    }

    textarea { resize: vertical; min-height: 120px; }

    .row { display: flex; gap: 16px; }
    .row > div { flex: 1; }

    button[type="submit"] {
      width: 100%;
      padding: 13px;
      background: linear-gradient(135deg, #667eea, #764ba2);
      color: #fff;
      border: none;
      border-radius: 8px;
      font-size: 15px;
      font-weight: 700;
      cursor: pointer;
      transition: opacity 0.2s, transform 0.1s;
      margin-top: 4px;
    }

    button[type="submit"]:hover { opacity: 0.92; }
    button[type="submit"]:active { transform: scale(0.99); }
    button[type="submit"]:disabled { opacity: 0.6; cursor: not-allowed; }

    .alert {
      padding: 16px;
      border-radius: 10px;
      font-size: 14px;
      margin-top: 20px;
      display: none;
    }

    .alert-success {
      background: #ecfdf5;
      border: 1px solid #a7f3d0;
      color: #065f46;
    }

    .alert-error {
      background: #fef2f2;
      border: 1px solid #fca5a5;
      color: #991b1b;
    }

    .ref-badge {
      display: inline-block;
      background: #ddd6fe;
      color: #5b21b6;
      font-family: monospace;
      font-size: 16px;
      font-weight: 700;
      padding: 4px 12px;
      border-radius: 6px;
      margin-top: 8px;
    }

    .channels {
      display: flex;
      gap: 12px;
      margin-top: 24px;
      padding-top: 20px;
      border-top: 1px solid #f3f4f6;
      font-size: 12px;
      color: #9ca3af;
      justify-content: center;
    }

    .channel-pill {
      display: flex;
      align-items: center;
      gap: 5px;
    }

    .spinner {
      display: none;
      width: 18px; height: 18px;
      border: 3px solid rgba(255,255,255,0.3);
      border-top-color: #fff;
      border-radius: 50%;
      animation: spin 0.7s linear infinite;
      margin: 0 auto;
    }

    @keyframes spin { to { transform: rotate(360deg); } }
  </style>
</head>
<body>
  <div class="card">
    <div class="logo">TechCorp</div>
    <div class="subtitle">AI-Powered Customer Support</div>
    <span class="badge">24/7 AI Support Active</span>

    <form id="supportForm" novalidate>
      <div class="row">
        <div>
          <label for="name">Full Name *</label>
          <input type="text" id="name" name="name" placeholder="Jane Smith" required />
        </div>
        <div>
          <label for="email">Email Address *</label>
          <input type="email" id="email" name="email" placeholder="jane@company.com" required />
        </div>
      </div>

      <div class="row">
        <div>
          <label for="category">Category</label>
          <select id="category" name="category">
            <option value="general">General Question</option>
            <option value="technical">Technical Issue</option>
            <option value="billing">Billing & Subscription</option>
            <option value="feedback">Feedback / Feature Request</option>
            <option value="bug">Bug Report</option>
          </select>
        </div>
        <div>
          <label for="priority">Priority</label>
          <select id="priority" name="priority">
            <option value="low">Low</option>
            <option value="medium" selected>Medium</option>
            <option value="high">High / Urgent</option>
          </select>
        </div>
      </div>

      <label for="message">Describe your issue *</label>
      <textarea id="message" name="message" placeholder="Please describe your issue in detail. Include any error messages, steps to reproduce, and what you expected to happen." required></textarea>

      <button type="submit" id="submitBtn">
        <span id="btnText">Send to AI Support</span>
        <div class="spinner" id="spinner"></div>
      </button>
    </form>

    <div class="alert alert-success" id="successAlert">
      <strong>Message received!</strong><br/>
      Our AI support agent is processing your request. You'll receive a response at your email within a few minutes.<br/>
      <div id="ticketRef"></div>
    </div>

    <div class="alert alert-error" id="errorAlert">
      <strong>Submission failed.</strong><br/>
      <span id="errorMsg">Please try again or email us directly at support@techcorp.io</span>
    </div>

    <div class="channels">
      <span class="channel-pill">Email</span>
      <span>·</span>
      <span class="channel-pill">WhatsApp</span>
      <span>·</span>
      <span class="channel-pill">Web Form</span>
      <span>·</span>
      <span>Avg response &lt; 30s</span>
    </div>
  </div>

  <script>
    const RECAPTCHA_SITE_KEY = '{{RECAPTCHA_SITE_KEY}}';
    if (RECAPTCHA_SITE_KEY && RECAPTCHA_SITE_KEY !== '{{RECAPTCHA_SITE_KEY}}') {
      var s = document.createElement('script');
      s.src = 'https://www.google.com/recaptcha/api.js?render=' + RECAPTCHA_SITE_KEY;
      s.id = 'recaptcha-script';
      document.head.appendChild(s);
    }

    const form = document.getElementById('supportForm');
    const btn = document.getElementById('submitBtn');
    const btnText = document.getElementById('btnText');
    const spinner = document.getElementById('spinner');
    const successAlert = document.getElementById('successAlert');
    const errorAlert = document.getElementById('errorAlert');

    form.addEventListener('submit', async (e) => {
      e.preventDefault();

      const name = document.getElementById('name').value.trim();
      const email = document.getElementById('email').value.trim();
      const message = document.getElementById('message').value.trim();

      if (!name || !email || !message) {
        alert('Please fill in all required fields.');
        return;
      }
      if (message.length < 10) {
        alert('Please provide more detail about your issue (min 10 characters).');
        return;
      }

      btn.disabled = true;
      btnText.style.display = 'none';
      spinner.style.display = 'block';
      successAlert.style.display = 'none';
      errorAlert.style.display = 'none';

      let recaptchaToken = '';
      if (RECAPTCHA_SITE_KEY && RECAPTCHA_SITE_KEY !== '{{RECAPTCHA_SITE_KEY}}') {
        try {
          recaptchaToken = await grecaptcha.execute(RECAPTCHA_SITE_KEY, {action: 'submit'});
        } catch (err) {
          console.warn('reCAPTCHA execution failed:', err);
        }
      }

      const payload = {
        name,
        email,
        category: document.getElementById('category').value,
        priority: document.getElementById('priority').value,
        message,
        recaptcha_token: recaptchaToken,
      };

      try {
        const res = await fetch('/api/web-form', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(payload),
        });

        const data = await res.json();

        if (res.ok) {
          successAlert.style.display = 'block';
          document.getElementById('ticketRef').innerHTML =
            `Reference: <span class="ref-badge">#${data.ticket_reference}</span>`;
          form.reset();
        } else {
          errorAlert.style.display = 'block';
          document.getElementById('errorMsg').textContent =
            data.detail || 'Please try again.';
        }
      } catch (err) {
        errorAlert.style.display = 'block';
        document.getElementById('errorMsg').textContent =
          'Network error. Please try again.';
      } finally {
        btn.disabled = false;
        btnText.style.display = 'inline';
        spinner.style.display = 'none';
      }
    });
  </script>
</body>
</html>
"""

DASHBOARD_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8"/>
  <meta name="viewport" content="width=device-width, initial-scale=1.0"/>
  <title>FTE Operations Dashboard</title>
  <style>
    *, *::before, *::after { box-sizing: border-box; margin: 0; padding: 0; }
    body { font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
           background: #0f172a; color: #e2e8f0; min-height: 100vh; padding: 24px; }
    h1 { font-size: 1.5rem; font-weight: 700; color: #f8fafc; margin-bottom: 4px; }
    .subtitle { color: #94a3b8; font-size: 0.85rem; margin-bottom: 24px; }
    .grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(180px, 1fr)); gap: 16px; margin-bottom: 24px; }
    .stat-card { background: #1e293b; border-radius: 12px; padding: 20px; border: 1px solid #334155; }
    .stat-label { font-size: 0.75rem; color: #64748b; text-transform: uppercase; letter-spacing: 0.05em; margin-bottom: 6px; }
    .stat-value { font-size: 2rem; font-weight: 700; color: #f1f5f9; }
    .stat-sub { font-size: 0.75rem; color: #64748b; margin-top: 4px; }
    .good { color: #22c55e; } .warn { color: #f59e0b; } .bad { color: #ef4444; }
    .section { background: #1e293b; border-radius: 12px; padding: 20px; border: 1px solid #334155; margin-bottom: 16px; }
    .section h2 { font-size: 0.9rem; font-weight: 600; color: #94a3b8; margin-bottom: 16px; text-transform: uppercase; letter-spacing: 0.05em; }
    table { width: 100%; border-collapse: collapse; font-size: 0.85rem; }
    th { text-align: left; color: #475569; font-weight: 500; padding: 8px 12px; border-bottom: 1px solid #334155; }
    td { padding: 10px 12px; border-bottom: 1px solid #1e293b; color: #cbd5e1; }
    tr:last-child td { border-bottom: none; }
    .badge { display: inline-block; padding: 2px 8px; border-radius: 999px; font-size: 0.72rem; font-weight: 600; }
    .badge-open { background: #1e40af22; color: #60a5fa; border: 1px solid #1e40af; }
    .badge-escalated { background: #7c3aed22; color: #c084fc; border: 1px solid #7c3aed; }
    .badge-critical { background: #7f1d1d33; color: #f87171; }
    .badge-high { background: #78350f33; color: #fb923c; }
    .badge-medium { background: #1c3a1c33; color: #86efac; }
    .badge-low { background: #0c1a2e33; color: #7dd3fc; }
    .channel-bar { display: flex; align-items: center; gap: 10px; margin-bottom: 10px; }
    .bar-bg { flex: 1; background: #334155; border-radius: 4px; height: 8px; }
    .bar-fill { background: #6366f1; border-radius: 4px; height: 8px; transition: width 0.5s; }
    .ts { color: #475569; font-size: 0.75rem; text-align: right; margin-top: 8px; }
    .sla-row { display: flex; justify-content: space-between; padding: 8px 0; border-bottom: 1px solid #334155; font-size: 0.85rem; }
    .sla-row:last-child { border-bottom: none; }
    .pulse { display: inline-block; width: 8px; height: 8px; border-radius: 50%; background: #22c55e;
             animation: pulse 2s infinite; margin-right: 6px; }
    @keyframes pulse { 0%,100%{opacity:1;transform:scale(1)} 50%{opacity:.5;transform:scale(1.2)} }
  </style>
</head>
<body>
  <div style="display:flex;justify-content:space-between;align-items:flex-start;margin-bottom:24px;">
    <div>
      <h1>FTE Operations Dashboard</h1>
      <p class="subtitle"><span class="pulse"></span>Live, refreshes every 5 seconds</p>
    </div>
    <div style="text-align:right;">
      <div style="font-size:0.8rem;color:#64748b;">Links</div>
      <a href="/" style="color:#6366f1;font-size:0.85rem;text-decoration:none;">Web Form</a> &nbsp;
      <a href="/docs" style="color:#6366f1;font-size:0.85rem;text-decoration:none;">API Docs</a> &nbsp;
      <a href="/health" style="color:#6366f1;font-size:0.85rem;text-decoration:none;">Health</a>
    </div>
  </div>

  <!-- KPI Cards -->
  <div class="grid" id="kpi-grid">
    <div class="stat-card"><div class="stat-label">Tickets (24h)</div><div class="stat-value" id="kpi-total">--</div></div>
    <div class="stat-card"><div class="stat-label">Resolved (24h)</div><div class="stat-value good" id="kpi-resolved">--</div></div>
    <div class="stat-card"><div class="stat-label">Escalated (24h)</div><div class="stat-value" id="kpi-escalated">--</div></div>
    <div class="stat-card"><div class="stat-label">Avg Latency</div><div class="stat-value" id="kpi-latency">--</div><div class="stat-sub">target &lt;3s</div></div>
    <div class="stat-card"><div class="stat-label">Resolution Rate</div><div class="stat-value" id="kpi-resolution">--</div><div class="stat-sub">target >=99%</div></div>
    <div class="stat-card"><div class="stat-label">Escalation Rate</div><div class="stat-value" id="kpi-escalation-rate">--</div><div class="stat-sub">target &lt;20%</div></div>
    <div class="stat-card"><div class="stat-label">Avg Sentiment</div><div class="stat-value" id="kpi-sentiment">--</div><div class="stat-sub">-1 to +1</div></div>
  </div>

  <div style="display:grid;grid-template-columns:1fr 1fr;gap:16px;">
    <!-- Channel breakdown -->
    <div class="section">
      <h2>Channel Breakdown</h2>
      <div id="channel-breakdown">Loading...</div>
    </div>

    <!-- SLA Status -->
    <div class="section">
      <h2>SLA Status</h2>
      <div id="sla-status">Loading...</div>
    </div>
  </div>

  <!-- Open Tickets Queue -->
  <div class="section" style="margin-top:16px;">
    <h2>Open Tickets Queue</h2>
    <table>
      <thead><tr>
        <th>ID</th><th>Category</th><th>Priority</th><th>Channel</th><th>Status</th><th>Created</th><th>Escalation Reason</th>
      </tr></thead>
      <tbody id="open-tickets-body"><tr><td colspan="7" style="text-align:center;color:#475569;padding:20px;">Loading...</td></tr></tbody>
    </table>
  </div>

  <div class="ts" id="last-updated">Last updated: --</div>

<script>
  const fmt = (n, unit='') => n !== undefined && n !== null ? n + unit : '--';
  const fmtMs = ms => ms >= 1000 ? (ms/1000).toFixed(1)+'s' : ms+'ms';
  const fmtPct = p => p !== undefined ? p.toFixed(1)+'%' : '--';
  const colorClass = (val, good, bad, invert=false) => {
    if(val===undefined||val===null) return '';
    if(invert) return val<=good?'good':val<=bad?'warn':'bad';
    return val>=good?'good':val>=bad?'warn':'bad';
  };

  async function refresh() {
    try {
      const r = await fetch('/api/dashboard/live');
      if(!r.ok) return;
      const d = await r.json();
      const s = d.stats || {};
      const targets = d.sla_targets || {};

      document.getElementById('kpi-total').textContent = fmt(s.total_24h);
      document.getElementById('kpi-resolved').textContent = fmt(s.resolved_24h);
      document.getElementById('kpi-escalated').textContent = fmt(s.escalated_24h);
      document.getElementById('kpi-latency').textContent = s.avg_latency_ms !== undefined ? fmtMs(s.avg_latency_ms) : '--';
      const resEl = document.getElementById('kpi-resolution');
      resEl.textContent = fmtPct(s.resolution_rate_pct);
      resEl.className = 'stat-value ' + colorClass(s.resolution_rate_pct, 99, 95);
      const escEl = document.getElementById('kpi-escalation-rate');
      escEl.textContent = fmtPct(s.escalation_rate_pct);
      escEl.className = 'stat-value ' + colorClass(s.escalation_rate_pct, 10, 20, true);
      const sentEl = document.getElementById('kpi-sentiment');
      sentEl.textContent = s.avg_sentiment !== undefined ? s.avg_sentiment.toFixed(2) : '--';
      sentEl.className = 'stat-value ' + colorClass(s.avg_sentiment, 0.2, 0);

      const channels = d.channels || [];
      const maxCount = Math.max(...channels.map(c=>c.count), 1);
      document.getElementById('channel-breakdown').innerHTML = channels.length
        ? channels.map(c => `
            <div class="channel-bar">
              <div style="width:80px;font-size:0.82rem;color:#94a3b8;">${c.channel}</div>
              <div class="bar-bg"><div class="bar-fill" style="width:${Math.round(c.count/maxCount*100)}%"></div></div>
              <div style="font-size:0.82rem;color:#94a3b8;min-width:40px;text-align:right;">${c.count}</div>
              <div style="font-size:0.75rem;color:#475569;min-width:60px;text-align:right;">${fmtMs(c.avg_latency_ms)}</div>
            </div>`).join('')
        : '<div style="color:#475569;padding:12px 0;">No data yet</div>';

      const lt = s.avg_latency_ms || 0;
      const ep = s.escalation_rate_pct || 0;
      const rp = s.resolution_rate_pct || 0;
      document.getElementById('sla-status').innerHTML = `
        <div class="sla-row"><span>Avg Latency</span><span class="${colorClass(lt,1000,3000,true)}">${fmtMs(lt)} / ${fmtMs(targets.p95_latency_ms||3000)} target</span></div>
        <div class="sla-row"><span>Escalation Rate</span><span class="${colorClass(ep,10,20,true)}">${fmtPct(ep)} / &lt;${targets.escalation_rate_max_pct||20}% target</span></div>
        <div class="sla-row"><span>Resolution Rate</span><span class="${colorClass(rp,99,95)}">${fmtPct(rp)} / >=${targets.resolution_rate_min_pct||99}% target</span></div>
      `;

      const tickets = d.open_tickets || [];
      const tbody = document.getElementById('open-tickets-body');
      if(tickets.length === 0) {
        tbody.innerHTML = '<tr><td colspan="7" style="text-align:center;color:#22c55e;padding:20px;">No open tickets</td></tr>';
      } else {
        tbody.innerHTML = tickets.map(t => `<tr>
          <td style="font-family:monospace;font-size:0.75rem;">${t.id.slice(0,8)}</td>
          <td>${t.category}</td>
          <td><span class="badge badge-${t.priority}">${t.priority}</span></td>
          <td>${t.channel}</td>
          <td><span class="badge badge-${t.status}">${t.status}</span></td>
          <td style="font-size:0.75rem;">${new Date(t.created_at).toLocaleTimeString()}</td>
          <td style="font-size:0.75rem;color:#94a3b8;">${t.escalation_reason||'--'}</td>
        </tr>`).join('');
      }

      document.getElementById('last-updated').textContent = 'Last updated: ' + new Date().toLocaleTimeString();
    } catch(e) {
      console.error('Dashboard refresh error:', e);
    }
  }

  refresh();
  setInterval(refresh, 5000);
</script>
</body>
</html>
"""

PASSWORD_RESET_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8"/>
  <meta name="viewport" content="width=device-width, initial-scale=1.0"/>
  <title>Set Your Password</title>
  <style>
    *, *::before, *::after { box-sizing: border-box; margin: 0; padding: 0; }

    body {
      font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
      background: linear-gradient(135deg, #0f172a 0%, #1e293b 100%);
      min-height: 100vh;
      display: flex;
      align-items: center;
      justify-content: center;
      padding: 20px;
      color: #e2e8f0;
    }

    .card {
      background: #1e293b;
      border-radius: 16px;
      box-shadow: 0 20px 60px rgba(0,0,0,0.4);
      padding: 40px;
      width: 100%;
      max-width: 440px;
      border: 1px solid #334155;
    }

    .logo {
      font-size: 24px;
      font-weight: 800;
      color: #6366f1;
      margin-bottom: 8px;
    }

    .subtitle {
      color: #94a3b8;
      font-size: 14px;
      margin-bottom: 32px;
    }

    label {
      display: block;
      font-size: 13px;
      font-weight: 600;
      color: #cbd5e1;
      margin-bottom: 6px;
    }

    input {
      width: 100%;
      padding: 10px 14px;
      border: 1.5px solid #475569;
      border-radius: 8px;
      font-size: 14px;
      color: #f1f5f9;
      background: #0f172a;
      transition: border-color 0.2s;
      margin-bottom: 18px;
      font-family: inherit;
    }

    input:focus {
      outline: none;
      border-color: #6366f1;
      box-shadow: 0 0 0 3px rgba(99,102,241,0.15);
    }

    button[type="submit"] {
      width: 100%;
      padding: 13px;
      background: linear-gradient(135deg, #6366f1, #8b5cf6);
      color: #fff;
      border: none;
      border-radius: 8px;
      font-size: 15px;
      font-weight: 700;
      cursor: pointer;
      transition: opacity 0.2s;
      margin-top: 4px;
    }

    button[type="submit"]:hover { opacity: 0.92; }
    button[type="submit"]:disabled { opacity: 0.6; cursor: not-allowed; }

    .alert {
      padding: 16px;
      border-radius: 10px;
      font-size: 14px;
      margin-top: 20px;
      display: none;
    }

    .alert-success {
      background: #064e3b;
      border: 1px solid #059669;
      color: #6ee7b7;
    }

    .alert-error {
      background: #7f1d1d;
      border: 1px solid #dc2626;
      color: #fca5a5;
    }

    .strength-bar {
      height: 4px;
      border-radius: 2px;
      background: #334155;
      margin-top: -12px;
      margin-bottom: 18px;
      overflow: hidden;
    }

    .strength-fill {
      height: 100%;
      width: 0%;
      border-radius: 2px;
      transition: width 0.3s, background 0.3s;
    }

    .strength-text {
      font-size: 12px;
      color: #64748b;
      margin-top: -14px;
      margin-bottom: 14px;
    }

    .spinner {
      display: none;
      width: 18px; height: 18px;
      border: 3px solid rgba(255,255,255,0.3);
      border-top-color: #fff;
      border-radius: 50%;
      animation: spin 0.7s linear infinite;
      margin: 0 auto;
    }

    @keyframes spin { to { transform: rotate(360deg); } }
  </style>
</head>
<body>
  <div class="card">
    <div class="logo">Set Your Password</div>
    <div class="subtitle">Create a strong password for your account</div>

    <form id="resetForm" novalidate>
      <label for="newPassword">New Password *</label>
      <input type="password" id="newPassword" name="newPassword" placeholder="Minimum 8 characters" required />
      <div class="strength-bar"><div class="strength-fill" id="strengthFill"></div></div>
      <div class="strength-text" id="strengthText"></div>

      <label for="confirmPassword">Confirm Password *</label>
      <input type="password" id="confirmPassword" name="confirmPassword" placeholder="Re-enter your password" required />

      <button type="submit" id="submitBtn">
        <span id="btnText">Set Password</span>
        <div class="spinner" id="spinner"></div>
      </button>
    </form>

    <div class="alert alert-success" id="successAlert">
      <strong>Password updated successfully!</strong><br/>
      You can now log in with your new password.
    </div>

    <div class="alert alert-error" id="errorAlert">
      <strong>Failed to update password.</strong><br/>
      <span id="errorMsg">Please try again or contact IT support.</span>
    </div>
  </div>

  <script>
    const TOKEN = '{{TOKEN}}';
    const form = document.getElementById('resetForm');
    const btn = document.getElementById('submitBtn');
    const btnText = document.getElementById('btnText');
    const spinner = document.getElementById('spinner');
    const successAlert = document.getElementById('successAlert');
    const errorAlert = document.getElementById('errorAlert');
    const newPassword = document.getElementById('newPassword');
    const confirmPassword = document.getElementById('confirmPassword');
    const strengthFill = document.getElementById('strengthFill');
    const strengthText = document.getElementById('strengthText');

    newPassword.addEventListener('input', () => {
      const val = newPassword.value;
      let score = 0;
      if (val.length >= 8) score++;
      if (val.length >= 12) score++;
      if (/[A-Z]/.test(val)) score++;
      if (/[a-z]/.test(val)) score++;
      if (/[0-9]/.test(val)) score++;
      if (/[^A-Za-z0-9]/.test(val)) score++;

      const levels = [
        { width: '0%', color: '#334155', text: '' },
        { width: '16%', color: '#ef4444', text: 'Very weak' },
        { width: '33%', color: '#f97316', text: 'Weak' },
        { width: '50%', color: '#eab308', text: 'Fair' },
        { width: '66%', color: '#22c55e', text: 'Good' },
        { width: '83%', color: '#22c55e', text: 'Strong' },
        { width: '100%', color: '#22c55e', text: 'Very strong' },
      ];
      const level = levels[score];
      strengthFill.style.width = level.width;
      strengthFill.style.background = level.color;
      strengthText.textContent = level.text;
    });

    form.addEventListener('submit', async (e) => {
      e.preventDefault();

      const pw = newPassword.value;
      const confirm = confirmPassword.value;

      if (!pw || !confirm) {
        alert('Please fill in both password fields.');
        return;
      }
      if (pw.length < 8) {
        alert('Password must be at least 8 characters.');
        return;
      }
      if (pw !== confirm) {
        alert('Passwords do not match.');
        return;
      }

      btn.disabled = true;
      btnText.style.display = 'none';
      spinner.style.display = 'block';
      successAlert.style.display = 'none';
      errorAlert.style.display = 'none';

      try {
        const res = await fetch('/api/password-reset/confirm', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ token: TOKEN, new_password: pw }),
        });

        const data = await res.json();

        if (res.ok) {
          successAlert.style.display = 'block';
          form.style.display = 'none';
        } else {
          errorAlert.style.display = 'block';
          document.getElementById('errorMsg').textContent = data.detail || 'Please try again.';
        }
      } catch (err) {
        errorAlert.style.display = 'block';
        document.getElementById('errorMsg').textContent = 'Network error. Please try again.';
      } finally {
        btn.disabled = false;
        btnText.style.display = 'inline';
        spinner.style.display = 'none';
      }
    });
  </script>
</body>
</html>
"""
