# Ultron - Privacy & Session Management

## Privacy Principles

Ultron is designed with privacy as a core principle:

### Data Handling

| Aspect | Policy |
|--------|--------|
| **Permanent storage** | No persistent database |
| **External telemetry** | No data sent to third parties |
| **Automatic uploading** | Recordings never sent to cloud services |
| **External AI API** | All processing local; no required APIs |
| **User identifiers** | Random session identifiers only |
| **Session isolation** | Recordings isolated per session |

### Data Lifecycle

1. **Upload**: User selects EEG file via frontend
2. **Processing**: File parsed, metadata extracted, analysis performed
3. **Storage**: Temporary working directory only
4. **Expiration**: Auto-cleanup after session timeout
5. **Deletion**: User-initiated manual removal
6. **Shutdown**: Cleanup on application exit

### User Controls

- **Manual delete recording action** — explicit removal of specific recordings
- **Clear all session data** — remove everything
- **Configurable session expiration** — user-set timeout (default: 24 hours)
- **No external accounts** — no registration or login required

### Compliance

- GDPR-compliant data handling (no persistent personal data)
- HIPAA-adjacent (research-grade only, no medical data claims)
- No tracking, analytics, or monitoring beyond essential session management

### What Ultron Does NOT Do

- ❌ Upload recordings to third-party services
- ❌ Store user profiles or history
- ❌ Share data with advertisers or analytics companies
- ❌ Require internet connection for core functionality
- ❌ Collect usage metrics without consent