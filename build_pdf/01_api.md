<div class="cover">
  <div class="eyebrow">iCare MC · Pediatric Primary-Care Platform</div>
  <h1>API &amp; Integration Architecture</h1>
  <div class="sub">How the platform's APIs are configured, authenticated, called, and secured — reconstructed from the Doctor and Caregiver Android application artifacts.</div>
  <div class="meta">
    <div><span class="pill">Document 1 of 3</span> <span class="pill">Reverse-Engineered Reference</span></div>
    <div><b>Apps analysed:</b> <code>com.icaremc.doctors</code> (v1.0.0) · <code>com.icaremc.app</code> (v1.0.1)</div>
    <div><b>Method:</b> Static analysis of JADX output, AndroidManifest, Flutter <code>libapp.so</code>, bundled <code>.env</code> &amp; assets</div>
    <div><b>Status:</b> Single source of truth · <b>Generated:</b> 2026-07-14</div>
  </div>
</div>

<div class="toc">

# Table of Contents

<ol>
<li><span class="num">1</span> Evidence &amp; Confidence Model</li>
<li><span class="num">2</span> Platform Overview &amp; Technology Stack</li>
<li><span class="num">3</span> Backend-as-a-Service: Supabase Configuration</li>
<li><span class="num">4</span> API Surface Map (all observed endpoints)</li>
<li><span class="num">5</span> Authentication &amp; Token Handling</li>
<li><span class="num">6</span> Supabase REST (PostgREST) Data API</li>
<li><span class="num">7</span> Realtime, Storage &amp; Edge Functions</li>
<li><span class="num">8</span> Custom Companion APIs (Admin, SMS, Push)</li>
<li><span class="num">9</span> Payments API — Chapa</li>
<li><span class="num">10</span> Networking Layer (Dio / Supabase client)</li>
<li><span class="num">11</span> Request/Response Contracts (observed models)</li>
<li><span class="num">12</span> Error Handling, Retries &amp; Timeouts</li>
<li><span class="num">13</span> Security Review of the API Layer</li>
<li><span class="num">14</span> Sequence Diagrams</li>
<li><span class="num">15</span> Future API Development Guidelines</li>
</ol>

</div>

# 1. Evidence & Confidence Model

Both applications are **Flutter release builds**. The user-visible business logic is AOT-compiled into `lib/<abi>/libapp.so` (Dart), while the Java/Kotlin visible in JADX is only the Flutter embedding + plugins. This document is therefore reconstructed primarily from:

- `AndroidManifest.xml` (components, permissions, providers)
- The bundled Flutter `.env` and `.env.example` (backend configuration — recovered verbatim)
- `assets/who_lms/who_lms.json` (clinical reference data)
- Extracted string tables and symbol names from `libapp.so` (class names, endpoint paths, table names, error messages)

Every claim is tagged:

<span class="tag confirmed">CONFIRMED</span> Directly present in artifacts (config value, endpoint literal, class symbol).
<span class="tag likely">LIKELY</span> Strongly implied by naming/structure but not the full implementation.
<span class="tag unknown">UNKNOWN</span> Not determinable from artifacts — **"Unknown from available artifacts."**

> Because the code is obfuscated/AOT-compiled, request bodies and exact query shapes are inferred from model class names and column tokens, not from readable source. Where a body cannot be reconstructed it is marked UNKNOWN.

# 2. Platform Overview & Technology Stack

<span class="tag confirmed">CONFIRMED</span> The platform is a two-app pediatric primary-care system sharing **one backend Supabase project**.

| Layer | Technology | Evidence |
|-------|-----------|----------|
| Client framework | **Flutter** (Dart AOT) | `flutterEmbedding=2`, `io.flutter.*`, `libflutter.so`, `libapp.so` |
| State / DI / routing | **GetX** (`get`, `get_rx`, `get_instance`) | `GetxController`, `*Binding`, `GetPage`, `GetMaterialController` symbols |
| Backend (BaaS) | **Supabase** (Postgres + GoTrue + Realtime + Storage + Edge Functions) | `Initialize Supabase v2.14.2`, `/rest/v1`, `/auth/v1`, `/realtime/v1`, `/storage/v1`, `/functions/v1` |
| HTTP client | **Dio** (caregiver) + Supabase's internal client | `DioClient`, `AuthorizationInterceptor`, `DioException.*` |
| Push notifications | **Firebase Cloud Messaging** | `FlutterFirebaseMessagingService`, `default_notification_channel_id=icare_default` |
| Payments | **Chapa** (Ethiopian PSP) | `https://api.chapa.co/v1/hosted/pay`, `/v1/transaction/verify/` |
| SMS / OTP | **Betegna AI** gateway | `SMS_API_BASE_URL=https://betegna-ai.vercel.app` |
| Admin / broadcast | **icaremc-admin** (Vercel) | `PUSH_API_BASE_URL=https://icaremc-admin.vercel.app/` |
| Local storage | `SharedPreferences`, GoTrue async storage | `MethodChannelSharedPreferencesStore`, `GotrueAsyncStorage` |

```mermaid
graph TD
  subgraph Clients
    D[Doctor App<br/>com.icaremc.doctors]
    C[Caregiver App<br/>com.icaremc.app]
  end
  subgraph Supabase["Supabase Project bjripaytpikgjvroypru"]
    AUTH[GoTrue /auth/v1]
    REST[PostgREST /rest/v1]
    RT[Realtime /realtime/v1]
    ST[Storage /storage/v1]
    FN[Edge Functions /functions/v1]
    PG[(Postgres DB + RLS)]
  end
  ADMIN[icaremc-admin<br/>Vercel · Push/Broadcast/Booking]
  SMS[Betegna AI<br/>SMS OTP gateway]
  CHAPA[Chapa PSP]
  FCM[Firebase Cloud Messaging]

  D --> AUTH & REST & RT & ST & FN
  C --> AUTH & REST & RT & ST & FN
  REST --> PG
  RT --> PG
  D --> ADMIN
  C --> ADMIN & SMS & CHAPA
  ADMIN --> FCM --> D & C
  CHAPA -. verify .-> FN
```

# 3. Backend-as-a-Service: Supabase Configuration

<span class="tag confirmed">CONFIRMED</span> Both apps ship a Flutter `.env` file inside `assets/flutter_assets/.env`, loaded at runtime (`flutter_dotenv`). Recovered values:

| Key | Doctor App | Caregiver App |
|-----|-----------|---------------|
| `SUPABASE_URL` | `https://bjripaytpikgjvroypru.supabase.co` | *(same — shared project)* |
| `SUPABASE_ANON_KEY` | present (JWT, role `anon`) | present (identical) |
| `SUPABASE_SERVICE_ROLE_KEY` | — | **present (JWT, role `service_role`)** |
| `PUSH_API_BASE_URL` | `https://icaremc-admin.vercel.app/` | same |
| `SMS_API_BASE_URL` | `https://betegna-ai.vercel.app` | same |
| `PLAY_STORE_URL` | doctors listing | app listing |
| `APP_STORE_URL` / `IOS_APP_STORE_ID` | placeholder | placeholder |
| `MOCK_UPDATE_PROMPT` | — | `false` |

The `.env` comment confirms the design intent:

> `# Supabase (shared project — MC + doctors apps)`

<div class="callout sec">
<b>CRITICAL SECURITY FINDING (S-1).</b> The caregiver <code>.env</code> ships a <b>service-role JWT</b> and an <code>ACCESS_TOKEN_SECRET</code> inside the APK. A service-role key bypasses all Row-Level Security. Anyone unpacking the APK obtains full read/write to the entire database. This must be rotated immediately and removed from the client; service-role keys belong only on trusted servers (e.g. the icaremc-admin backend or Edge Functions). See §13.
</div>

The initialization sequence is confirmed by log strings:

```
***** Supabase init completed *****
Initialize Supabase v2.14.2
Initialize SupabaseClient v2.12.2 with no custom access token
Initialize SupabaseStorageClient v...
Initialize RealtimeClient with endpoint: <SUPABASE_URL>/realtime/v1
```

# 4. API Surface Map (all observed endpoints)

<span class="tag confirmed">CONFIRMED</span> Endpoint path literals extracted from `libapp.so`. Base host for Supabase paths is `SUPABASE_URL`.

| # | Host / Base | Path | Consumer | Purpose (inferred) | Conf. |
|---|-------------|------|----------|--------------------|-------|
| 1 | Supabase | `/auth/v1/*` (`/signup`, token, verify, recover) | both | Authentication (GoTrue) | <span class="tag confirmed">C</span> |
| 2 | Supabase | `/rest/v1/<table>` | both | PostgREST CRUD over tables | <span class="tag confirmed">C</span> |
| 3 | Supabase | `/realtime/v1` (WebSocket) | both | Live chat / presence / row changes | <span class="tag confirmed">C</span> |
| 4 | Supabase | `/storage/v1/*` | both | File/image buckets (avatars, docs) | <span class="tag confirmed">C</span> |
| 5 | Supabase | `/functions/v1/*` | both | Edge Functions | <span class="tag confirmed">C</span> |
| 6 | icaremc-admin | `POST /api/broadcast` | both | Broadcast notification trigger | <span class="tag confirmed">C</span> |
| 7 | icaremc-admin | `POST /api/chat/push` | both | Push a chat message notification | <span class="tag confirmed">C</span> |
| 8 | icaremc-admin | `GET /api/public/chapa-banks` | doctor | List Chapa payout banks | <span class="tag confirmed">C</span> |
| 9 | icaremc-admin | `POST /api/bookings/push` | caregiver | Notify on booking events | <span class="tag confirmed">C</span> |
| 10 | Betegna AI | `POST /sms/send-otp` | caregiver | Send SMS OTP | <span class="tag confirmed">C</span> |
| 11 | Betegna AI | `POST /sms/verify-otp` | caregiver | Verify SMS OTP | <span class="tag confirmed">C</span> |
| 12 | Chapa | `POST /v1/hosted/pay` | caregiver | Start hosted checkout | <span class="tag confirmed">C</span> |
| 13 | Chapa | `GET /v1/transaction/verify/{tx_ref}` | caregiver/fn | Verify payment | <span class="tag confirmed">C</span> |

Additional TV/media edge function names appear only in the caregiver build (`playback_controls`, `playback_status`, `player_settings`, `queueing_functions`, `video_information`) — <span class="tag likely">LIKELY</span> an in-app educational-video/TV feature backed by Edge Functions. Exact contracts: **Unknown from available artifacts.**

# 5. Authentication & Token Handling

<span class="tag confirmed">CONFIRMED</span> Authentication is **Supabase GoTrue**. Evidence: `GoTrueClient`, `GoTrueAdminApi`, `AuthResponse.fromJson`, `SignUpStep`, `ResetPasswordStep`, `OtpType`, `refresh_token`, `provider_token`, `provider_refresh_token`, `code verifier` (PKCE), `captcha_token`.

### 5.1 Methods observed

| Flow | Evidence | App |
|------|----------|-----|
| Email/password sign-up | `SignUpController`, `/signup`, `SignUpStep` | both |
| Email/password sign-in | `LoginController`, `AuthResponse` | both |
| Password reset | `ForgotPasswordController`, `ResetPasswordStep`, `resetPassword` | both |
| Phone/SMS OTP | `sms_otp_client`, `PhoneAuthApiClient`, `/sms/send-otp`, `/sms/verify-otp`, `OtpType` | caregiver |
| PKCE (code verifier) | `Code verifier could not be found in local storage.` | both |

### 5.2 Token storage & transport

- Tokens (`access_token`, `refresh_token`, `token_type`, `provider_token`) are persisted via **`GotrueAsyncStorage`** on top of `SharedPreferences`. <span class="tag confirmed">C</span>
- Requests carry two headers: `apikey: <SUPABASE_ANON_KEY>` and `Authorization: Bearer <access_token>`. <span class="tag confirmed">C</span>
- JWTs are decoded client-side (`jwt_decode`) to read claims/expiry. <span class="tag confirmed">C</span>
- The caregiver Dio stack has an `AuthorizationInterceptor` that injects the bearer token and handles `Bearer Token Expired` → refresh. <span class="tag confirmed">C</span>

<div class="callout warn">
<b>S-2.</b> Tokens live in <code>SharedPreferences</code> (GoTrue async storage) which is <b>not</b> hardware-encrypted. No evidence of <code>flutter_secure_storage</code> / EncryptedSharedPreferences or biometric gating was found. See §13.
</div>

# 6. Supabase REST (PostgREST) Data API

<span class="tag confirmed">CONFIRMED</span> Data access uses `PostgrestClient` (`/rest/v1`). Table access is by name; each model exposes a `fromRow(...)` factory (row → object). The confirmed table set is enumerated in Document 2 (Database). PostgREST semantics apply:

```
# Read (filter/select/order handled by PostgREST query params)
GET  {SUPABASE_URL}/rest/v1/doctor_profiles?select=*&is_active=eq.true&order=full_name
Headers: apikey: <anon>, Authorization: Bearer <jwt>

# Insert
POST {SUPABASE_URL}/rest/v1/child_growth_measurements
Prefer: return=representation
Body: { child_id, weight_kg, height_cm, head_circumference_cm, recorded_at, ... }

# Update / Upsert
PATCH {SUPABASE_URL}/rest/v1/child_vaccine_records?id=eq.<uuid>
```

<span class="tag likely">LIKELY</span> Row-Level Security policies scope rows to the authenticated user (doctor vs caregiver vs child ownership). The exact policies are server-side and **Unknown from available artifacts**, but the presence of a `service_role` key in the client (S-1) suggests RLS may currently be bypassed for some operations — a defect to correct.

`PostgrestException.fromJson` confirms structured PostgREST error parsing (see §12).

# 7. Realtime, Storage & Edge Functions

### 7.1 Realtime <span class="tag confirmed">CONFIRMED</span>
- `RealtimeClient` connects to `/realtime/v1` over WebSocket (`IOWebSocketChannel.connect`).
- Concepts present: `Channel`, `ChannelFilter`, `ChannelStates` (`ChannelUp`/`ChannelDown`), `Presence.fromJson`, `channel.subscribe()`.
- <span class="tag likely">LIKELY</span> used to power live **chat** (`chat_conversations`, `chat_messages`) and presence indicators, plus live updates of bookings/appointments.

### 7.2 Storage <span class="tag confirmed">CONFIRMED</span>
- `SupabaseStorageClient`, `StorageBucketApi`, `StorageFileApi`, `Bucket.fromJson`, `FileObject.fromJson`.
- Used for uploaded images: `profile_photo_url`, `doctor_avatar`, `child_avatar`, `service_image`, and doctor **document verification** uploads (`VerifyDocumentsController`). Bucket names: **Unknown from available artifacts** (created server-side).

### 7.3 Edge Functions <span class="tag confirmed">CONFIRMED</span>
- `FunctionsClient` invokes `/functions/v1/*`.
- Named functions seen in caregiver build relate to media/TV: `playback_controls`, `playback_status`, `player_settings`, `queueing_functions`, `video_information`.
- <span class="tag likely">LIKELY</span> a Chapa payment-verification function is invoked server-side (transaction verify). Contract: **Unknown from available artifacts.**

# 8. Custom Companion APIs (Admin, SMS, Push)

### 8.1 icaremc-admin (Vercel) <span class="tag confirmed">CONFIRMED base URL</span>
Base: `https://icaremc-admin.vercel.app/` (`PUSH_API_BASE_URL`). Used for server-mediated push (so FCM server keys never ship in the client).

| Method | Path | Purpose | Body (inferred) |
|--------|------|---------|-----------------|
| `POST` | `/api/broadcast` | Fan-out notification | `{ title, body, audience, data }` <span class="tag likely">L</span> |
| `POST` | `/api/chat/push` | Notify recipient of new chat msg | `{ conversation_id, sender_id, recipient_id, message }` <span class="tag likely">L</span> |
| `POST` | `/api/bookings/push` | Notify on booking lifecycle | `{ booking_id, doctor_id, patient_id, status }` <span class="tag likely">L</span> |
| `GET` | `/api/public/chapa-banks` | Payout bank list | → `[ChapaBankOption]` <span class="tag confirmed">C model</span> |

Runtime guards confirm optionality: `ChapaBanksService: PUSH_API_BASE_URL not set, using fallback banks`, `Push skipped: set PUSH_API_BASE_URL in .env`, `Push timed out (/api/chat/push)`.

### 8.2 Betegna AI SMS gateway <span class="tag confirmed">CONFIRMED</span>
Base: `https://betegna-ai.vercel.app`. From `.env.example`: `Endpoints: POST /sms/send-otp, POST /sms/verify-otp`. Optional bearer via `SMS_API_KEY`. Guard string: `SMS service is not configured. Add SMS_API_BASE_URL to .env`.

# 9. Payments API — Chapa

<span class="tag confirmed">CONFIRMED</span> (caregiver app). Chapa is the payment processor.

| Step | Call | Evidence |
|------|------|----------|
| Start checkout | `POST https://api.chapa.co/v1/hosted/pay` | literal in `libapp.so` |
| Verify | `GET https://api.chapa.co/v1/transaction/verify/{tx_ref}` | literal |
| Native/direct charge | `DirectChargeSuccessResponse`, `DirectChargeApiError`, `ValidateDirectChargeResponse` | model symbols |
| Bank/payout options | `ChapaBankOption`, `bank_code`, `bank_name` | model + columns |

Booking-payment state columns are stored on the appointment row: `appointment_chapa_tx_ref`, `appointment_chapa_checkout_total`, `appointment_chapa_payment_amount`, `appointment_chapa_prepayment_amount`, `appointment_chapa_checkout_started_at`, `appointment_chapa_booking_payload`, plus `prepayment_mode` / `prepayment_percent` / `prepayment_amount`. This shows a **deposit/prepayment** flow before confirmation (`awaiting_patient_confirmation`, `PendingChapaBooking`).

<div class="callout warn">
<b>S-3.</b> Any Chapa <b>secret</b> key must never live in the client. Only a public key + server-side verification (Edge Function / admin) is safe. The verify call should be authoritative server-side. Confirm no secret key is bundled (none observed, but validate).
</div>

# 10. Networking Layer (Dio / Supabase client)

<span class="tag confirmed">CONFIRMED</span>

- **Caregiver** uses a **Dio**-based `ApiClient` / `DioClient` with interceptors: `AuthorizationInterceptor`, `ImplyContentTypeInterceptor`, `ErrorInterceptorHandler`. Timeouts configurable (`DioException.connectionTimeout`, `DioException.receiveTimeout`).
- **Doctor** relies mainly on the Supabase Dart client's internal HTTP (`AuthHttpClient` in caregiver; doctor build shows the same Supabase stack without a separate Dio symbol set).
- Retry support: `RetryOptions`, `RetryTimer`, `X-Retry-Count`, `AuthRetryableFetchException`, `retryAttempts:` — GoTrue auto-retries transient auth fetches.

```mermaid
graph LR
  VM[GetX Controller] --> REPO[Repository]
  REPO --> SVC[Service]
  SVC -->|Supabase SDK| SB[(Supabase REST/RT/Storage)]
  SVC -->|Dio + AuthInterceptor| ADM[icaremc-admin / SMS / Chapa]
  SB --> REPO
  ADM --> REPO
```

# 11. Request/Response Contracts (observed models)

<span class="tag confirmed">CONFIRMED</span> Serializable DTOs (from `fromJson`/`fromRow`/`fromMap` symbols). Field-level shapes are inferred from column tokens (see Doc 2).

| Model | Direction | Notes |
|-------|-----------|-------|
| `AuthResponse` | ← auth | session + user |
| `UserIdentity`, `Factor` | ← auth | identity / MFA factor |
| `DoctorProfile`, `DoctorCategory`, `DoctorService` | ↔ REST | catalog |
| `AvailabilitySlot` | ↔ REST | scheduling |
| `DoctorWallet`, `WalletTransaction`, `DoctorPayoutMethod`, `DoctorPayoutRequest` | ↔ REST | doctor finance |
| `PatientWallet`, `PatientWalletTransaction` | ↔ REST | caregiver finance |
| `DoctorBooking`, `PendingChapaBooking` | ↔ REST | appointments |
| `ChatConversation`, (chat message) | ↔ REST/RT | messaging |
| `ChildGrowthMeasurement`, `ChildVaccineRecord`, `PregnancyRecord` | ↔ REST | clinical records |
| `FollowupVisitChecklist`, `FollowupVisitModules`, `MilestoneItem` | ↔ REST/asset | care plans |
| `CareSubscription` | ↔ REST | subscription/plan |
| `ServiceReview` | ↔ REST | ratings |
| `ChapaPaymentSettings`, `PaymentSettings`, `ChapaBankOption` | ↔ REST/admin | payments config |
| `AppVersionPolicy` | ← REST | forced-update policy |
| `ApiErrorResponse`, `PostgrestException`, `StorageException` | ← errors | error envelopes |

# 12. Error Handling, Retries & Timeouts

<span class="tag confirmed">CONFIRMED</span>

| Concern | Mechanism | Evidence |
|---------|-----------|----------|
| REST errors | Parse PostgREST error JSON | `PostgrestException.fromJson` |
| Storage errors | `StorageException.fromJson` | symbol |
| Custom API errors | `ApiErrorResponse`, `ValidationErrorData`, `DirectChargeApiError` | symbols |
| Auth transient errors | Auto-retry with backoff | `AuthRetryableFetchException`, `RetryTimer`, `X-Retry-Count` |
| Timeouts | Connect/receive timeout exceptions | `DioException.connectionTimeout/receiveTimeout`, `TimeoutException` |
| Push failures | Soft-fail + skip | `Push timed out (/api/chat/push)`, `Push skipped: ...` |
| Version gate | `AppVersionPolicy` + `in_app_update` | forced/soft update prompts |

# 13. Security Review of the API Layer

| ID | Severity | Finding | Recommendation |
|----|----------|---------|----------------|
| S-1 | **Critical** | `SUPABASE_SERVICE_ROLE_KEY` + `ACCESS_TOKEN_SECRET` bundled in caregiver APK | Rotate now; remove from client; keep service-role only on server / Edge Functions; rely on anon key + RLS |
| S-2 | High | Tokens stored in unencrypted `SharedPreferences` | Use `flutter_secure_storage` / EncryptedSharedPreferences; optional biometric unlock |
| S-3 | High | Ensure Chapa secret + FCM server keys never ship client-side | Verify; keep on icaremc-admin / Edge Functions |
| S-4 | Medium | No certificate pinning observed | Add pinning for Supabase + admin hosts |
| S-5 | Medium | Anon key + endpoints trivially extractable | Acceptable **only** if strict RLS enforced on every table (audit required) |
| S-6 | Low | `apikey`/bearer in headers; ensure HTTPS everywhere | Enforce TLS-only; reject cleartext (already `INTERNET` only) |

<div class="callout info">
RLS is the entire security boundary for a Supabase client app. Because the anon key is public by design, <b>every table and storage bucket must have least-privilege RLS/policies</b>. The presence of a service-role key in the client is the single most urgent issue.
</div>

# 14. Sequence Diagrams

### 14.1 Sign-in + authenticated data read

```mermaid
sequenceDiagram
  participant App as Flutter App (GetX)
  participant Auth as Supabase GoTrue /auth/v1
  participant Rest as PostgREST /rest/v1
  App->>Auth: POST /token (grant=password) apikey+creds
  Auth-->>App: access_token + refresh_token (JWT)
  App->>App: persist via GotrueAsyncStorage
  App->>Rest: GET /rest/v1/<table> (apikey + Bearer)
  Rest-->>App: rows (RLS-scoped) → fromRow()
  Note over App,Auth: on 401 → refresh_token → retry (X-Retry-Count)
```

### 14.2 Caregiver books & pays (Chapa prepayment)

```mermaid
sequenceDiagram
  participant C as Caregiver App
  participant R as PostgREST
  participant Ch as Chapa
  participant Fn as Edge Function
  participant Ad as icaremc-admin
  C->>R: insert doctor_bookings (awaiting_patient_confirmation, tx_ref)
  C->>Ch: POST /v1/hosted/pay (prepayment_amount)
  Ch-->>C: checkout URL / status
  Ch->>Fn: webhook / verify
  C->>Ch: GET /v1/transaction/verify/{tx_ref}
  C->>R: update booking → confirmed
  C->>Ad: POST /api/bookings/push
  Ad->>C: FCM notification (doctor & caregiver)
```

# 15. Future API Development Guidelines

1. **API versioning** — namespace the admin API (`/api/v1/...`); keep Supabase pinned SDK versions in a lockfile; record breaking changes in the changelog.
2. **Auth** — server-issued short-lived access tokens + rotating refresh; enforce PKCE; move all privileged calls behind Edge Functions with `auth.uid()` checks.
3. **Error contract** — standardise a single JSON envelope `{ code, message, details }` across admin/SMS/push to match the existing `ApiErrorResponse` model.
4. **Idempotency** — booking/payment writes should use idempotency keys (`tx_ref` already exists) to survive retries.
5. **Observability** — structured request logging + correlation IDs on the admin API; capture push delivery status.
6. **Secrets** — never bundle service-role/secret keys; use CI secret injection; the client keeps only the anon key.
7. **RLS-first** — treat RLS as the contract; add integration tests that assert a caregiver cannot read another family's rows and a doctor cannot read unrelated patients.
8. **Timeouts/retries** — centralise Dio config (connect 10s / receive 20s, capped exponential backoff); make push/SMS best-effort (already soft-failing).

<div class="callout info">Cross-references: Database schema &amp; clinical engine → <b>Document 2 (Backend &amp; Database Architecture)</b>. Screens, navigation &amp; state flows that consume these APIs → <b>Document 3 (User Interface Architecture)</b>.</div>
