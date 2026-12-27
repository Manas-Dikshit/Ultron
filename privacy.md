# Ultron — Privacy & Session Management

## Data handling

| Aspect | Implementation |
|--------|----------------|
| Permanent database | None. Session state lives in memory; numerical arrays are temporary float32 `.npy` files |
| Uploaded originals | Staged only during parsing, then deleted; the `Recording` holds only the normalized numerical array |
| External telemetry | None; no analytics, tracking, or third-party API calls |
| External AI APIs | None; all computation runs locally |
| User identifiers | Random session IDs (`X-Session-Id`), no accounts or profiles |
| Identifying EDF/BDF header fields | Discarded on ingestion (patient name, birthdate, recording ID, hospital/technician fields) |
| Session isolation | Each session has its own temporary directory and in-memory `Session` object |

## Temporary storage lifecycle

1. **Upload:** file staged inside `ULTRON_TEMP_DIR/session_<id>`, parsed into µV
   `(channels, samples)`, saved as `<recording_id>.npy` (float32); staged original removed.
2. **Preprocessing:** writes a separate `<recording_id>_processed.npy`; raw file untouched.
3. **Access:** session `last_access` is refreshed on each request.
4. **Expiration:** a background cleanup thread checks every 60 s and destroys
   sessions idle longer than `ULTRON_SESSION_TIMEOUT_MIN` (default 240 minutes).
5. **Deletion:** `DELETE /recordings/{recording_id}` removes that recording's
   `.npy` files; `DELETE /recordings/` clears all recordings in the session.
6. **Cleanup on error:** failed uploads remove their staged originals.

The frontend stores only `ultron_session` and `ultron_recording` identifiers in
browser `localStorage`; no signal data is stored in the browser cache.

## Scope of these guarantees

Ultron performs no persistent storage or network transmission of EEG data by
design, but it is **not certified** for HIPAA or GDPR compliance. Compliance in
a clinical or research deployment depends on your host, network, access
controls, and data-governance procedures. Ultron is a research signal-analysis
platform, not a medical device.
