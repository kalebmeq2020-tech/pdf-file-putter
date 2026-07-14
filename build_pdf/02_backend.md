<div class="cover">
  <div class="eyebrow">iCare MC · Pediatric Primary-Care Platform</div>
  <div class="accentbar"></div>
  <h1>Backend &amp; Database Architecture</h1>
  <div class="sub">The Supabase/Postgres data model, entity relationships, repository layer, offline strategy, and the WHO clinical growth engine — reconstructed from the two Flutter applications.</div>
  <div class="meta">
    <div><span class="pill">Document 2 of 3</span> <span class="pill">Reverse-Engineered Reference</span></div>
    <div><b>Apps analysed:</b> <code>com.icaremc.doctors</code> (v1.0.0) · <code>com.icaremc.app</code> (v1.0.1)</div>
    <div><b>Backend:</b> Shared Supabase project <code>bjripaytpikgjvroypru</code> (Postgres + RLS)</div>
    <div><b>Status:</b> Single source of truth · <b>Generated:</b> 2026-07-14</div>
  </div>
</div>

<div class="toc">

# Table of Contents

<ol>
<li><span class="num">1</span> Scope, Evidence &amp; Confidence</li>
<li><span class="num">2</span> Backend Topology</li>
<li><span class="num">3</span> Storage Technologies Used</li>
<li><span class="num">4</span> Entity Inventory (confirmed tables)</li>
<li><span class="num">5</span> Entity-Relationship Model</li>
<li><span class="num">6</span> Detailed Schema (per domain)</li>
<li><span class="num">7</span> Repository &amp; Service Layer</li>
<li><span class="num">8</span> Data Flow &amp; State Management</li>
<li><span class="num">9</span> Offline &amp; Local Persistence</li>
<li><span class="num">10</span> Realtime &amp; Synchronisation</li>
<li><span class="num">11</span> The WHO Clinical Growth Engine</li>
<li><span class="num">12</span> Clinical Logic: Vaccines, Milestones, Pregnancy</li>
<li><span class="num">13</span> Row-Level Security &amp; Data Governance</li>
<li><span class="num">14</span> Clinical Validation Framework</li>
<li><span class="num">15</span> Future Database &amp; Server Guidelines</li>
</ol>

</div>

# 1. Scope, Evidence & Confidence

This document reconstructs the **server-side data model** that both Flutter apps read/write via Supabase. Because the backend (Postgres schema, RLS policies, Edge Function code) lives on Supabase and is **not** shipped in the APK, the schema here is inferred from:

- **`fromRow(...)` model classes** — each maps 1:1 to a Postgres table/view. <span class="tag confirmed">C</span>
- **`snake_case` token tables** extracted from `libapp.so` — Postgres table & column names surface as string literals used in queries. <span class="tag confirmed">C</span>
- **`assets/who_lms/who_lms.json`** — the bundled clinical reference dataset. <span class="tag confirmed">C</span>

Confidence tags: <span class="tag confirmed">CONFIRMED</span> (literal in artifact) · <span class="tag likely">LIKELY</span> (strongly implied) · <span class="tag unknown">UNKNOWN</span> ("Unknown from available artifacts").

> Column *types*, nullability, defaults, exact FK constraints, indexes and RLS policies are defined server-side and are therefore **LIKELY/UNKNOWN**. Column *names* that appear as literals are CONFIRMED. Where a type is stated it is an informed inference from naming and usage.

# 2. Backend Topology

<span class="tag confirmed">CONFIRMED</span> Single shared Supabase project serves both apps (`.env`: "shared project — MC + doctors apps"). Supporting services surround it.

```mermaid
graph TD
  subgraph SB["Supabase (bjripaytpikgjvroypru)"]
    PG[(PostgreSQL + RLS)]
    GT[GoTrue Auth]
    RT[Realtime]
    STG[Storage buckets]
    FN[Edge Functions]
  end
  DOC[Doctor App] --> GT & PG & RT & STG
  CG[Caregiver App] --> GT & PG & RT & STG & FN
  ADMIN[icaremc-admin<br/>Vercel] --> PG
  ADMIN --> FCM[Firebase FCM]
  CHAPA[Chapa] -. verify .-> FN
  PG -. reference data .- LMS[who_lms.json<br/>bundled in app]
```

# 3. Storage Technologies Used

| Technology | Present | Evidence | Role |
|-----------|:-------:|----------|------|
| **PostgreSQL** (Supabase) | ✅ | PostgREST `/rest/v1`, `fromRow` models | System of record |
| **Supabase Storage** | ✅ | `StorageBucketApi`, `FileObject.fromJson` | Avatars, service images, verification docs |
| **SharedPreferences** | ✅ | `MethodChannelSharedPreferencesStore` | Session, prefs, small local state |
| **GoTrue async storage** | ✅ | `GotrueAsyncStorage`, `LocalStorageD` | Auth tokens (on SharedPreferences) |
| Room / SQLite | ❌ not found | — | No local relational DB observed |
| Realm | ❌ not found | — | — |
| Encrypted storage | ❌ not found | — | **Gap** — see S-2 in Doc 1 |

<div class="callout info">
This is a <b>cloud-first / thin-client</b> architecture. There is no embedded relational database; the phone caches only lightweight key-value state and a bundled read-only clinical reference file. Offline capability is therefore limited (see §9).
</div>

# 4. Entity Inventory (confirmed tables)

<span class="tag confirmed">CONFIRMED</span> Derived from `fromRow` model classes + plural `snake_case` table literals. Ownership shows which app primarily reads/writes.

| # | Table (inferred) | Backing model | Owner | Domain |
|---|------------------|---------------|-------|--------|
| 1 | `doctor_profiles` | `DoctorProfile` | Doctor | Provider |
| 2 | `doctor_categories` | `DoctorCategory` | both | Catalog |
| 3 | `doctor_services` / `booking_services` | `DoctorService` | both | Catalog |
| 4 | `doctor_availability_slots` | `AvailabilitySlot` | both | Scheduling |
| 5 | `doctor_hospital_affiliations` | — | Doctor | Provider |
| 6 | `hospitals` | `Hospital` | Doctor | Reference |
| 7 | `doctor_bookings` | `DoctorBooking` | both | Appointments |
| 8 | `appointment_reviews` / `service_reviews` | `ServiceReview` | both | Ratings |
| 9 | `chat_conversations` | `ChatConversation` | both | Messaging |
| 10 | `chat_messages` | *(msg model)* | both | Messaging |
| 11 | `doctor_wallets` | `DoctorWallet` | Doctor | Finance |
| 12 | `wallet_transactions` | `WalletTransaction` | Doctor | Finance |
| 13 | `doctor_payout_methods` | `DoctorPayoutMethod` | Doctor | Finance |
| 14 | `doctor_payout_requests` | `DoctorPayoutRequest` | Doctor | Finance |
| 15 | `bank_details` | *(bank fields)* | Doctor | Finance |
| 16 | `finance_settings` | `FinanceSettings` | Doctor | Finance |
| 17 | `patient_wallets` | `PatientWallet` | Caregiver | Finance |
| 18 | `patient_wallet_transactions` | `PatientWalletTransaction` | Caregiver | Finance |
| 19 | `care_subscriptions` | `CareSubscription` | Caregiver | Subscription |
| 20 | `children` / `child_record` | *(child model)* | Caregiver | Clinical |
| 21 | `child_growth_measurements` | `ChildGrowthMeasurement` | Caregiver | Clinical |
| 22 | `child_vaccine_records` | `ChildVaccineRecord` | Caregiver | Clinical |
| 23 | `child_milestone_checks` | *(milestone)* | Caregiver | Clinical |
| 24 | `child_followup_visits` | `FollowupVisitChecklist` | Caregiver | Clinical |
| 25 | `child_followup_visit_templates` | `FollowupVisitModules` | server | Clinical config |
| 26 | `child_growth_periods` (+`_translations`) | — | server | Clinical config |
| 27 | `pregnancy_records` | `PregnancyRecord` | Caregiver | Clinical |
| 28 | `pregnancy_week_logs` | *(week log)* | Caregiver | Clinical |
| 29 | `pregnancy_weeks` (+`_translations`) | — | server | Clinical config |
| 30 | `daily_tips` (+`_translations`) | `DailyTip` | server | Content |
| 31 | `app_version_doctors` / version policy | `AppVersionPolicy` | server | Ops |
| 32 | `payment_settings` / chapa settings | `PaymentSettings`, `ChapaPaymentSettings` | server | Payments |
| 33 | `user_profiles` | `UserIdentity` (auth) | both | Identity |

<span class="tag likely">LIKELY</span> additional lookup/translation tables exist for localisation (`*_translations` seen for growth periods, pregnancy weeks, daily tips). Exact set: partially UNKNOWN.

# 5. Entity-Relationship Model

Inferred relationships (keys marked `_id` are FKs; `id` is PK per PostgREST convention).

```mermaid
erDiagram
  AUTH_USER ||--o| DOCTOR_PROFILE : "is (doctor)"
  AUTH_USER ||--o{ CHILD : "guardian of (caregiver)"
  AUTH_USER ||--o| PATIENT_WALLET : owns
  DOCTOR_PROFILE ||--o{ DOCTOR_SERVICE : offers
  DOCTOR_PROFILE ||--o{ AVAILABILITY_SLOT : publishes
  DOCTOR_PROFILE }o--o{ HOSPITAL : "affiliated via AFFILIATION"
  DOCTOR_CATEGORY ||--o{ DOCTOR_SERVICE : classifies
  DOCTOR_PROFILE ||--o| DOCTOR_WALLET : owns
  DOCTOR_WALLET ||--o{ WALLET_TXN : records
  DOCTOR_PROFILE ||--o{ PAYOUT_REQUEST : requests
  DOCTOR_SERVICE ||--o{ BOOKING : "booked as"
  CHILD ||--o{ BOOKING : "for"
  AUTH_USER ||--o{ BOOKING : "patient"
  BOOKING ||--o| SERVICE_REVIEW : "reviewed by"
  BOOKING ||--o| CHAT_CONVERSATION : "may open"
  CHAT_CONVERSATION ||--o{ CHAT_MESSAGE : contains
  CHILD ||--o{ GROWTH_MEASUREMENT : has
  CHILD ||--o{ VACCINE_RECORD : has
  CHILD ||--o{ MILESTONE_CHECK : has
  CHILD ||--o{ FOLLOWUP_VISIT : has
  AUTH_USER ||--o{ PREGNANCY_RECORD : logs
  PREGNANCY_RECORD ||--o{ PREGNANCY_WEEK_LOG : has
  PATIENT_WALLET ||--o{ PATIENT_WALLET_TXN : records
  AUTH_USER ||--o| CARE_SUBSCRIPTION : holds
```

# 6. Detailed Schema (per domain)

### 6.1 Provider & catalog
`doctor_profiles`: `id`, `full_name`, `doctor_category`/`category_id`, `profile_photo_url`/`doctor_avatar`, `primary_hospital_id`, `hospital_id`, `review_count`, `review_sum`, `is_primary`, `deleted_at`. <span class="tag confirmed">columns C</span>
`doctor_services` / `booking_services`: `service_id`, `service_name`, `service_description`, `service_price`, `service_image`, `service_duration_minutes`, `slot_duration_minutes`, `category_id`.
`doctor_availability_slots`: `time_slot`, `slot_duration_minutes`, `sort_order`, doctor FK.

### 6.2 Appointments & payments
`doctor_bookings`: `appointment_id`, `appointment_date`, `doctor_id`, `service_id`, child/patient FK, status (`awaiting_patient_confirmation`, confirmed, `appointment_refund`), `appointment_earning`, and Chapa columns: `appointment_chapa_tx_ref`, `appointment_chapa_checkout_total`, `appointment_chapa_payment_amount`, `appointment_chapa_prepayment_amount`, `appointment_chapa_checkout_started_at`, `appointment_chapa_booking_payload`, `prepayment_mode`, `prepayment_percent`, `prepayment_amount`. <span class="tag confirmed">columns C</span>

### 6.3 Finance
Doctor: `doctor_wallets`, `wallet_transactions` (`wallet_history`, `wallet_topup`), `doctor_payout_methods`, `doctor_payout_requests` (`request_doctor_payout`), `bank_details` (`bank_code`, `bank_name`).
Caregiver: `patient_wallets`, `patient_wallet_transactions`, `care_subscriptions` (`care_subscription_id`, `payment_history`).

### 6.4 Messaging
`chat_conversations` (`conversation_id`), `chat_messages` — served over both PostgREST and Realtime.

### 6.5 Clinical (caregiver)
`children` (`child_local_id` suggests an offline-created local id reconciled to server id — see §9), `child_avatar`, birth fields (`birth_hospital`, birth date, sex, `birth_weight`, `gestational_age`).
`child_growth_measurements`: `child_id`, `weight_kg`, `height_cm`, head circumference, `recorded_at` (see clinical engine §11).
`child_vaccine_records`: `vaccine_key`, `vaccine_name`, `vaccine_dose_schedule`, `vaccine_timing`, `vaccine_catchup`, `vaccines_done`, mark state.
`child_milestone_checks`, `child_followup_visits`, `pregnancy_records` (`pregnancy_number`, `is_first_pregnancy`, `pregnancy_week`), `pregnancy_week_logs`.

# 7. Repository & Service Layer

<span class="tag confirmed">CONFIRMED</span> Clean layering: **Controller (GetX) → Repository → Service → Supabase SDK**.

| Layer | Doctor app | Caregiver app |
|-------|-----------|---------------|
| Repository | `SupabaseRepository`, `ChatRepository`, `review_repository` | `DoctorRepository`, `ChatRepository`, `PatientWalletRepository` |
| Service | `AuthService`, `DoctorService`, `DoctorDataService`, `ChapaBanksService`, `LegalDocumentsService`, `PushNotificationService`, `AppUpdateService`, `AppVersionPolicyService`, `TVDataService`, `TVRadioService` | `AuthService`, `DoctorService`, `DoctorBookingService`, `ChildrenService`, `ChildGrowthService`, `DailyTipService`, `ContentTranslationService`, `LocalizationService`, `PaymentService`, `PaymentSettingsService`, `PatientWalletService`, `ChapaPaymentService`, `GuestDemoService` |

```mermaid
graph LR
  C[GetxController] --> R[Repository]
  R --> S[Service]
  S --> SDK[Supabase SDK]
  SDK --> PG[(Postgres)]
  S -->|Dio| EXT[admin / SMS / Chapa]
```

# 8. Data Flow & State Management

<span class="tag confirmed">CONFIRMED</span> **GetX** reactive state (`get_rx`, `Rx`, `Obx`). Controllers expose observable state; Bindings perform DI (`Get.lazyPut`) per route.

```mermaid
graph TD
  UI[Widget/Page] -->|user action| CTRL[GetxController]
  CTRL -->|call| REPO[Repository]
  REPO --> SVC[Service] --> SB[(Supabase)]
  SB --> SVC --> REPO --> CTRL
  CTRL -->|update Rx state| UI
  RT[Realtime stream] --> CTRL
```

# 9. Offline & Local Persistence

<span class="tag likely">LIKELY limited offline.</span> Findings:

- No Room/SQLite/Realm/Drift → **no full offline datastore**. <span class="tag confirmed">absence C</span>
- `child_local_id` and `dedup_instructions`/`vaccine_record_lookup` hint at **client-generated IDs reconciled to server** — a lightweight optimistic/queue pattern for child & clinical records. <span class="tag likely">L</span>
- `GuestDemoService` (caregiver) provides an **offline demo/guest mode** with sample data before login. <span class="tag likely">L</span>
- The **WHO LMS dataset is bundled** so growth z-scores/percentiles compute fully offline once measurements exist locally. <span class="tag confirmed">C</span>
- `shared_data` / `shared_preferences` cache session + light UI state. <span class="tag confirmed">C</span>

<div class="callout warn">
<b>Gap.</b> Chat, bookings, wallet, doctor catalog all require connectivity. There is no evidence of a robust write-behind sync queue. Offline-first is a recommended future enhancement (§15).
</div>

# 10. Realtime & Synchronisation

<span class="tag confirmed">CONFIRMED</span> `RealtimeClient` + WebSocket channels. <span class="tag likely">LIKELY</span> usage:

| Feature | Mechanism | Confidence |
|---------|-----------|-----------|
| Live chat messages | Realtime channel on `chat_messages` | <span class="tag likely">L</span> |
| Presence (online status) | `Presence.fromJson` | <span class="tag likely">L</span> |
| Booking status updates | Realtime on `doctor_bookings` | <span class="tag likely">L</span> |
| Push (out-of-app) | FCM via icaremc-admin | <span class="tag confirmed">C</span> |

# 11. The WHO Clinical Growth Engine

<span class="tag confirmed">CONFIRMED</span> The caregiver app bundles real **WHO Child Growth Standards** as LMS parameters in `assets/who_lms/who_lms.json`.

```
source: "WHO Child Growth Standards LMS (via nutriverse/zscorer wgsData/wgsrData)"
sex_coding: "male/female"   age_unit: "months"   wfh_unit: "cm"
```

| Key | Metric | Rows | X-axis |
|-----|--------|:----:|--------|
| `wfa` | Weight-for-age | 61 (0–60 mo) | age (months) |
| `hfa` | Height/Length-for-age | 61 | age (months) |
| `bfa` | BMI-for-age | 61 | age (months) |
| `hca` | Head-circumference-for-age | 61 | age (months) |
| `wfh` | Weight-for-height | 151 | height (cm) |

Each row is `[x, L, M, S]` (Box-Cox LMS). Example (`wfa` male): `[0, 0.3487, 3.3464, 0.14602]`, `[1, 0.2297, 4.4709, 0.13395]`. The app computes the **z-score** with the standard WHO formula:

```
z = ((value / M)^L − 1) / (L · S)          (L ≠ 0)
percentile = Φ(z)                           (standard normal CDF)
```

Confirmed engine symbols: `GrowthStandards`, `GrowthReferenceCurve`, `GrowthMetricResult`, `GrowthMetrics`, `GrowthStatus`, `GrowthStatusLevel`, `GrowthTrendFlag`, `GrowthChartMetric`, `who_growth_reference`. Status categories include `Growth faltering` (trend flag) and metric-specific labels.

<div class="callout info">
This makes the growth chart a genuine <b>clinical decision-support</b> feature, not cosmetic. It is calculated on-device from bundled WHO reference tables, so it works offline and is deterministic/auditable.
</div>

# 12. Clinical Logic: Vaccines, Milestones, Pregnancy

<span class="tag confirmed">CONFIRMED presence</span> (exact rule tables are server/asset data):

- **Vaccine scheduling**: `vaccine_dose_schedule`, `vaccine_timing`, `vaccine_catchup` (catch-up logic), due/overdue banners ("`@count overdue vaccine(s)`", "`1 vaccine due now`"), `FollowupVaccineAlertBanner`. Schedule keyed by `vaccine_key` + child age.
- **Milestones**: age-banded developmental checklists ("Birth through 8 years"), `MilestoneCategory`, `MilestoneItem.fromDynamic`, `MilestoneStageAccess`, per-visit linkage (`MilestoneVaccineEntry`). Example items: *"Asks who/what/where/why questions"*, *"Comforts others who are hurt"*.
- **Pregnancy**: `pregnancy_calculator` (due date + gestational age from LMP; ultrasound fallback), `pregnancy_weeks` content, folic-acid guidance strings (*"folic acid 0.4 mg daily until week 12"*, higher-dose caveats). These are **educational content strings**, not a dosing calculator.
- **Follow-up visits**: `child_followup_visit_templates` drive `FollowupVisitChecklist`/`FollowupVisitModules` with `red_flags_reviewed` gating.

<div class="callout warn">
<b>Clinical safety note.</b> Vaccine schedules, milestone age bands, and folic-acid text are configuration/content shipped to the client. They MUST be reviewed against the national (Ethiopian EPI) and WHO schedules by a clinician before release. Do not treat inferred rules as validated. The exact schedule tables are <b>Unknown from available artifacts</b> beyond field names.
</div>

# 13. Row-Level Security & Data Governance

| Concern | Observation | Confidence |
|---------|-------------|-----------|
| RLS enforced | Implied (multi-tenant, anon-key client) | <span class="tag likely">L</span> |
| Policy content | Server-side | <span class="tag unknown">UNKNOWN</span> |
| Service-role key in client | **Present in caregiver `.env`** — bypasses RLS | <span class="tag confirmed">C — critical</span> |
| Soft delete | `deleted_at`, `soft_delete_doctor_account` | <span class="tag confirmed">C</span> |
| Audit columns | `recorded_at`, `checkout_started_at` timestamps | <span class="tag confirmed">C</span> |

<div class="callout sec">
<b>Governance priority.</b> (1) Remove/rotate the service-role key. (2) Author explicit RLS on every clinical table so a guardian sees only their own children and a doctor sees only linked patients. (3) Add DB-level audit triggers for clinical writes (growth, vaccines) to support traceability (§14).
</div>

# 14. Clinical Validation Framework

| Item | Requirement |
|------|-------------|
| Growth z-score engine | Unit-test against WHO reference z-scores at known L/M/S points; verify Φ(z) percentile mapping; validate boundary ages (0, 60 mo) and `wfh` domain (45–110 cm range). |
| Growth status thresholds | Confirm cutoffs (e.g. < −2 SD wasting/stunting, > +2 SD) with a clinician; document source. |
| Vaccine schedule | Traceable mapping from `vaccine_key` → recommended age → source (EPI/WHO); versioned; clinician sign-off. |
| Milestone bands | Cite developmental source (e.g. CDC/WHO); mark inferred vs validated. |
| Pregnancy dosing text | Legal/medical review of folic-acid statements; add disclaimers. |
| Audit trail | Immutable log of who recorded/edited each clinical value and when. |
| Change control | ADR + changelog entry for any clinical rule/data change. |

# 15. Future Database & Server Guidelines

1. **Schema conventions** — keep `snake_case`, UUID PKs, `created_at`/`updated_at`/`deleted_at` on every table; foreign keys named `<entity>_id`.
2. **Migrations** — manage via Supabase migrations in version control; never hand-edit prod; one migration per PR; record in changelog.
3. **RLS-first** — every table ships with explicit policies + tests; deny by default.
4. **Reference data** — move vaccine/milestone/growth-period rules into versioned config tables (`*_templates`, `*_translations` already exist) with an effective-date column for auditable clinical updates.
5. **Backups & PITR** — enable Supabase point-in-time recovery; scheduled logical backups of clinical tables; test restores.
6. **Caching** — cache read-heavy catalog (`doctor_categories`, `doctor_services`) and localisation tables; invalidate on write.
7. **Scalability** — add indexes on `doctor_id`, `child_id`, `appointment_date`, `conversation_id`; paginate list endpoints.
8. **Offline-first (roadmap)** — introduce a local store (Drift/Isar) + write-behind sync queue keyed on the existing `*_local_id` reconciliation pattern.
9. **Monitoring** — Supabase logs + alerting on auth failures, RLS denials, slow queries; correlate with admin-API push delivery.

<div class="callout info">Cross-references: How these tables are read/written over the network → <b>Document 1 (API Architecture)</b>. Which screens create/display each entity → <b>Document 3 (User Interface Architecture)</b>.</div>
