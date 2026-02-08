# CloudFlow Analytics - Product Documentation

## Table of Contents
1. [Getting Started](#getting-started)
2. [Dashboard Builder](#dashboard-builder)
3. [Data Sources](#data-sources)
4. [User Management](#user-management)
5. [Reports & Exports](#reports--exports)
6. [API & Integrations](#api--integrations)
7. [Mobile App](#mobile-app)
8. [Security & Compliance](#security--compliance)
9. [Billing & Subscriptions](#billing--subscriptions)
10. [Troubleshooting](#troubleshooting)

---

## Getting Started

### Creating Your Account

1. Visit cloudflow.io/signup
2. Enter your work email address
3. Choose your password (minimum 8 characters, 1 uppercase, 1 number)
4. Verify your email by clicking the link sent to your inbox
5. Complete the onboarding wizard

### First-Time Setup

After account creation, the setup wizard guides you through:
- Connecting your first data source
- Creating your first dashboard
- Inviting team members
- Setting up notifications

### Resetting Your Password

1. Go to cloudflow.io/login
2. Click "Forgot Password"
3. Enter your registered email
4. Check your inbox for reset link (valid for 24 hours)
5. Create new password
6. Log in with new credentials

**Note**: Password reset links expire after 24 hours. If expired, request a new one.

---

## Dashboard Builder

### Creating a New Dashboard

1. Click "Dashboards" in left sidebar
2. Click "+ New Dashboard" button
3. Enter dashboard name and description
4. Choose visibility: Private, Team, or Public
5. Click "Create"

### Adding Widgets

CloudFlow supports 15+ widget types:

| Widget Type | Use Case |
|-------------|----------|
| Line Chart | Trends over time |
| Bar Chart | Comparisons |
| Pie Chart | Proportions |
| Number Card | Single KPI |
| Table | Detailed data |
| Map | Geographic data |
| Funnel | Conversion flows |
| Gauge | Progress metrics |

**To add a widget**:
1. Click "+ Add Widget" on dashboard
2. Select widget type
3. Choose data source
4. Configure metrics and dimensions
5. Set filters (optional)
6. Click "Save"

### Dashboard Sharing

**Share with Team Members**:
1. Open dashboard
2. Click "Share" button (top right)
3. Search for team member by name or email
4. Set permission level (View, Edit, Admin)
5. Click "Share"

**Public Sharing**:
1. Open dashboard
2. Click "Share" → "Get Public Link"
3. Copy generated URL
4. Anyone with link can view (no login required)

### Dashboard Refresh

- **Manual**: Click refresh icon (top right)
- **Auto-refresh**: Settings → Auto-refresh → Choose interval (1min, 5min, 15min, 1hr)
- **Scheduled**: Professional+ plans can schedule specific times

---

## Data Sources

### Supported Connectors

**Databases**:
- PostgreSQL
- MySQL
- Microsoft SQL Server
- MongoDB
- Amazon Redshift
- Google BigQuery
- Snowflake

**Business Apps**:
- Salesforce
- HubSpot
- Stripe
- QuickBooks
- Shopify
- Google Analytics
- Facebook Ads
- Google Ads

**Files**:
- CSV upload
- Excel (.xlsx)
- Google Sheets
- Dropbox
- OneDrive

### Connecting a Data Source

1. Go to Settings → Data Sources
2. Click "+ Add Data Source"
3. Select connector type
4. Enter connection credentials
5. Test connection
6. Save

### Connection Troubleshooting

**"Connection Failed" Error**:
- Verify credentials are correct
- Check if IP whitelist is needed (add: 34.102.xxx.xxx)
- Ensure firewall allows outbound connections
- For databases: confirm port is open (PostgreSQL: 5432, MySQL: 3306)

**"Authentication Error"**:
- Double-check username/password
- For OAuth apps: re-authorize the connection
- API keys may have expired - regenerate in source app

### Data Sync Frequency

| Plan | Sync Frequency |
|------|----------------|
| Starter | Every 6 hours |
| Professional | Every 1 hour |
| Business | Every 15 minutes |
| Enterprise | Real-time (webhook) |

---

## User Management

### Inviting Team Members

1. Go to Settings → Team
2. Click "Invite Member"
3. Enter email address(es) - comma separated for multiple
4. Select role: Viewer, Editor, Admin
5. Click "Send Invite"

**Role Permissions**:

| Permission | Viewer | Editor | Admin |
|------------|--------|--------|-------|
| View dashboards | ✓ | ✓ | ✓ |
| Create dashboards | ✗ | ✓ | ✓ |
| Edit dashboards | ✗ | ✓ | ✓ |
| Delete dashboards | ✗ | ✗ | ✓ |
| Manage data sources | ✗ | ✗ | ✓ |
| Invite members | ✗ | ✗ | ✓ |
| Billing access | ✗ | ✗ | ✓ |

### Removing Team Members

1. Go to Settings → Team
2. Find member in list
3. Click "..." menu → "Remove"
4. Confirm removal

**Note**: Removing a member revokes access immediately. Their dashboards remain but ownership transfers to the account admin.

### Single Sign-On (SSO)

Available on Business and Enterprise plans:
- SAML 2.0 support
- Okta, Azure AD, Google Workspace, OneLogin
- Contact support@cloudflow.io to enable

---

## Reports & Exports

### Scheduled Reports

1. Open dashboard
2. Click "Schedule" button
3. Configure:
   - Frequency: Daily, Weekly, Monthly
   - Day/Time
   - Recipients (email addresses)
   - Format: PDF or PNG
4. Save schedule

### Manual Export

**Export Dashboard**:
- PDF: Click "Export" → "PDF"
- PNG: Click "Export" → "Image"
- PowerPoint: Click "Export" → "PPTX" (Professional+)

**Export Data**:
- CSV: Widget → "..." → "Export CSV"
- Excel: Widget → "..." → "Export Excel"
- JSON: Available via API

### Report Customization

- Add company logo: Settings → Branding → Upload Logo
- Custom colors: Settings → Branding → Theme
- White-label reports (Enterprise): Remove CloudFlow branding

---

## API & Integrations

### API Access

API available on Professional+ plans.

**Authentication**:
1. Go to Settings → API Keys
2. Click "Generate New Key"
3. Copy key (shown only once)
4. Use in requests: `Authorization: Bearer YOUR_API_KEY`

**Base URL**: `https://api.cloudflow.io/v1`

### Common Endpoints

```
GET /dashboards - List all dashboards
GET /dashboards/{id} - Get dashboard details
GET /dashboards/{id}/data - Get dashboard data
POST /queries - Run custom query
GET /data-sources - List data sources
```

### Rate Limits

| Plan | Requests/minute |
|------|-----------------|
| Professional | 60 |
| Business | 300 |
| Enterprise | Unlimited |

### Webhooks

Receive real-time notifications:
1. Settings → Webhooks
2. "+ Add Webhook"
3. Enter endpoint URL
4. Select events: data_sync, alert_triggered, user_invited
5. Save

---

## Mobile App

### Installation

- iOS: Download from App Store (search "CloudFlow Analytics")
- Android: Download from Google Play Store

### Features

- View all dashboards
- Receive push notifications for alerts
- Share dashboard screenshots
- Offline viewing (cached data)
- Touch ID / Face ID login

### Troubleshooting Mobile App

**"Cannot connect to server"**:
- Check internet connection
- Update app to latest version
- Log out and log back in

**"Dashboards not loading"**:
- Pull down to refresh
- Clear app cache: Settings → Clear Cache
- Reinstall app if issue persists

---

## Security & Compliance

### Data Encryption

- **In transit**: TLS 1.3
- **At rest**: AES-256 encryption
- **Backups**: Encrypted and stored in multiple regions

### Compliance Certifications

- SOC 2 Type II
- GDPR compliant
- CCPA compliant
- HIPAA (Enterprise with BAA)

### Two-Factor Authentication (2FA)

1. Go to Settings → Security
2. Enable 2FA
3. Scan QR code with authenticator app (Google Authenticator, Authy)
4. Enter verification code
5. Save backup codes

**Lost 2FA Access?**
Contact support@cloudflow.io with:
- Account email
- Last 4 digits of payment card
- Recent login activity

### Audit Logs

Available on Business+ plans:
- Track all user actions
- Export logs as CSV
- Retention: 90 days (Business), 1 year (Enterprise)

---

## Billing & Subscriptions

### Viewing Your Plan

1. Go to Settings → Billing
2. View current plan, usage, and next billing date

### Upgrading Your Plan

1. Settings → Billing → "Change Plan"
2. Select new plan
3. Confirm upgrade
4. Prorated charge applied immediately

### Downgrading Your Plan

1. Settings → Billing → "Change Plan"
2. Select lower plan
3. Downgrade takes effect at end of current billing period
4. Excess features disabled at that time

### Payment Methods

- Credit/Debit cards (Visa, Mastercard, Amex)
- ACH bank transfer (Business+)
- Wire transfer (Enterprise)
- Annual billing: 20% discount

### Invoices

- Automatically sent to billing email
- Download from Settings → Billing → Invoices
- PDF format with detailed line items

### Cancellation

1. Settings → Billing → "Cancel Subscription"
2. Select reason (helps us improve)
3. Confirm cancellation
4. Access continues until end of billing period
5. Data retained for 30 days, then deleted

**Note**: For refund requests, contact support@cloudflow.io within 14 days of charge.

---

## Troubleshooting

### Common Issues

**Dashboard loads slowly**:
- Reduce date range
- Limit widgets to 10-15 per dashboard
- Use aggregated data sources
- Check data source connection speed

**Data not updating**:
- Verify data source connection (Settings → Data Sources)
- Check sync schedule for your plan
- Manual refresh: click refresh icon
- Re-authorize OAuth connections if needed

**Widget shows "No Data"**:
- Confirm data source has records for selected time period
- Check filters aren't too restrictive
- Verify column mappings are correct
- Test query in data source directly

**Can't log in**:
- Try password reset
- Clear browser cache/cookies
- Try incognito/private window
- Disable browser extensions
- Try different browser

**"Permission Denied" error**:
- Verify you have correct role (Viewer, Editor, Admin)
- Ask dashboard owner to share with you
- Contact your account admin

### Getting Help

- **Help Center**: help.cloudflow.io
- **Email**: support@cloudflow.io
- **WhatsApp**: +1-555-CLOUD-01
- **Web Form**: cloudflow.io/support
- **Status Page**: status.cloudflow.io

### System Requirements

**Browser**:
- Chrome 90+
- Firefox 88+
- Safari 14+
- Edge 90+

**Mobile**:
- iOS 14+
- Android 10+
