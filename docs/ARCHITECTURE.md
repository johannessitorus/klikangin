# KlikAngin — System Architecture & Technical Design

| Field | Value |
| --- | --- |
| Version | 1.0 |
| Date | December 22, 2026 |
| Author / product owner | Johannes Christian Pratama Sitorus |
| Status | Proposed design; implementation and benchmark pending |
| Requirements baseline | PRD.md v1.1; MARKET_RESEARCH.md v1.1 |
| Platform | Windows 11 x64 |
| Initial market | Indonesia |

## 1. Scope and design objectives

KlikAngin converts intentional hand movements into Windows input using a webcam and local computer vision. Its downloadable desktop application is the product. A separate website explains the product, provides installer downloads and offers a browser-only gesture playground. Account, subscription and entitlement services support the later commercial release.

Design objectives:

- Run the Free application entirely offline after installation, without a login or dedicated GPU.
- Separate camera acquisition, inference, gesture interpretation, safety policy, operating-system input, storage and presentation.
- Make unintended input prevention a release-blocking requirement.
- Start with a pretrained hand-landmark model and transparent gesture rules; introduce custom training only when the baseline has been evaluated.
- Keep the public core independently buildable, with separate commercial modules and server-only secrets.
- Prefer low-operating-cost services and incremental releases appropriate to a solo developer.
- Process webcam images on the user's device. Store neither images nor recordings by default.

The development reference is an ASUS Vivobook M1405YA with an AMD Ryzen 7 7730U (8 cores, 16 threads), 15.4 GB usable RAM, integrated Radeon graphics and an HD UVC webcam. Its available storage at discovery was approximately 60 GB on C: and 51 GB on D:. This establishes the benchmark machine, not the minimum customer specification. CPU-first inference is the default.

Release priorities follow the PRD: P0 = controlled prototype; P1 = downloadable Free public beta and marketing website; P2 = stable release with advanced gestures and commercial services. No infrastructure for native mobile or additional operating systems is required. Exact operating thresholds, library versions and provider eligibility must be validated before release.

## 2. Architecture decisions

| ADR | Decision | Rationale / validation |
| --- | --- | --- |
| ADR-01 | Python 3.11 x64 candidate, CPU-first | Established computer vision ecosystem; confirm compatible binary wheels and freeze exact versions in the implementation milestone. |
| ADR-02 | OpenCV VideoCapture, MediaPipe Tasks Hand Landmarker, NumPy | Lightweight pretrained tracking and controllable feature extraction; verify camera backend, model license and packaging. |
| ADR-03 | Rule-based static gestures and time-based motion rules for P0/P1 | Transparent debugging, no initial dataset or expensive training; optional scikit-learn classifiers in P2. |
| ADR-04 | PySide6 with Qt Quick/QML | Separate responsive futuristic UI from Python logic; verify redistributable Qt modules and licensing before distribution. |
| ADR-05 | Native Windows adapter through ctypes and Win32 SendInput | Direct control of allowed input events with a testable adapter; no elevation or OS security bypass. |
| ADR-06 | Local SQLite plus managed resource files | Reliable offline preferences and data migrations; no database server on a user's computer. |
| ADR-07 | React, Vite, TypeScript and Tailwind CSS for website | Static distribution and separate browser demo; use MediaPipe Tasks Vision Web locally. |
| ADR-08 | Supabase Auth, PostgreSQL and Edge Functions (P2) | Managed identity, database and small TypeScript/Deno backend; no separate Python API server needed initially. |
| ADR-09 | Midtrans hosted checkout candidate (P2) | Local-market payment integration; production merchant eligibility, commercial fees and current API rules must be confirmed. |
| ADR-10 | PyInstaller onedir builds and separate installer | Easier debugging of native dependencies; Inno Setup is a candidate subject to commercial license and cost review. |
| ADR-11 | Cloudflare Pages and GitHub Releases candidates | Host static website separately from large downloadable installers; verify current limits, policies and free-tier quotas. |
| ADR-12 | Open-core release boundaries | Public Free core and public marketing/demo repository; private commercial source and backend; license compatibility review required. |

Stack choices are proposed baselines. Do not install or pin every future dependency at once. No LLM, cloud vision API, CUDA requirement, Kubernetes or Docker deployment is needed for the prototype. An alternative Windows installer can be selected if the candidate's distribution conditions exceed the budget.

## 3. System context

```mermaid
flowchart TD
    User["Windows 11 user"] --> Desktop["KlikAngin Desktop: installed application"]
    User --> Web["KlikAngin Website"]
    Camera["Local webcam"] --> Desktop
    Desktop --> OS["Windows input and supported applications"]
    Desktop --> Local["Local settings and model files"]
    BrowserCam["Browser webcam (optional permission)"] --> Demo["Gesture Playground: local browser inference"]
    Web --> Demo
    Web --> Releases["GitHub Releases: installer and SHA-256"]
    Releases --> Desktop
    Desktop -. "Pro account and entitlement only" .-> Platform["KlikAngin Platform (P2)"]
    Web -. "Pro checkout and account" .-> Platform
    Platform --> AuthDB["Supabase Auth and PostgreSQL"]
    Platform <--> Payment["Midtrans (candidate)"]
```

Solid desktop data paths work offline. Network failure must never block Free mode. The browser demo does not control the OS, call the desktop process or require installation. Neither vision engine sends video or landmarks to the Platform. Downloading and commercial account operations are independent from the camera pipeline.

## 4. Desktop component architecture

```mermaid
flowchart TD
    QML["Qt Quick views"] <--> VM["View models and application controller"]
    VM --> Supervisor["Session supervisor and safety state"]
    Capture["Camera worker"] --> Latest["Bounded latest-frame buffer"]
    Latest --> Vision["Inference worker: Hand Landmarker"]
    Vision --> Features["Feature extraction and smoothing"]
    Features --> Rules["Gesture recognizer and temporal state"]
    Rules --> Router["Mode mapping and typed action intents"]
    Router --> Gate["Safety gate and input dispatcher"]
    Supervisor --> Gate
    Hotkey["Independent hotkey and watchdog"] --> Supervisor
    Gate --> Adapter["Win32 input adapter"]
    Adapter --> Windows["Windows / supported foreground apps"]
    Vision --> Preview["Throttled copied preview snapshot"]
    Preview --> VM
    VM <--> Store["Settings and repository ports"]
    Store --> SQLite["SQLite and local resources"]
    VM -. "P2 optional" .-> Entitlements["Entitlement interface"]
```

| Component | Responsibility |
| --- | --- |
| Application controller | Manage startup, camera selection, calibration, explicit mode activation, state transitions and shutdown. |
| Camera worker | Own one capture handle; negotiate resolution and FPS, timestamp frames, detect errors and release the camera. |
| Vision worker | Own one MediaPipe model instance; transform the latest frame, return landmarks, report health. |
| Domain recognition | Pure feature extraction, static/motion recognition, unknown rejection and temporal event generation. |
| Action router | Resolve supported gesture events to allowlisted intents for the selected mode and enabled features. |
| Safety supervisor | Maintain session state, freshness, generation, emergency stop and heartbeat policy. |
| Input dispatcher | Serialize OS input, check safety immediately before dispatch, track only inputs owned by the controller. |
| Windows adapter | Convert intents to Win32 operations; report result counts and supported capability boundaries. |
| UI and view models | Present status and configuration; send requests to the controller instead of injecting input directly. |
| Storage adapters | Persist preferences and calibration transactionally; migrate local schema and manage versioned model resources. |
| Entitlement adapter (P2) | Expose resolved premium capabilities; reject invalid or unavailable authorizations without disabling Free. |

### 4.1 Concurrency and resource ownership

- Qt GUI thread renders QML and receives compact status snapshots. Camera reads, inference, network activity and storage operations must not block the UI.
- Camera acquisition and inference run in separate workers. A bounded buffer with capacity one replaces older frames when inference falls behind. No unbounded frame queue.
- Start with Hand Landmarker VIDEO mode and monotonic millisecond timestamps, enforcing strictly increasing values per model instance. Consider LIVE_STREAM mode only after measurement.
- Copy image data before crossing thread ownership boundaries. Publish preview via an appropriate Qt image provider, initially capped at 10–15 FPS; disabling preview does not disable recognition while active.
- Deliver coalesced pointer movement and bounded discrete intent queues. Never replay old movement or actions after a pause, mode change, camera change or session reset.
- An independent Windows message loop registers the emergency stop hotkey. A watchdog monitors frame/recognition heartbeat independently of inference. The dispatcher owns all OS input and prioritizes release/stop.
- Inference initializes and closes its model on its owning worker. Capture opens and closes on its owning worker. Shutdown uses bounded waits and a fault state if a driver fails to return. Do not forcibly terminate arbitrary worker threads.

### 4.2 Internal contracts

| Contract | Core fields |
| --- | --- |
| Frame | session_generation, frame_id, monotonic_capture_ns, width, height, BGR pixels (ephemeral) |
| HandObservation | frame_id, capture timestamp, 21 normalized landmarks per selected hand, handedness, tracker metadata |
| GestureCandidate | gesture_id or UNKNOWN, score and score_kind, hand_id, matching conditions, timestamp |
| GestureEvent | gesture_id, event type (START/UPDATE/END/ONE_SHOT), timestamp, generation |
| ActionIntent | typed action, bounded parameters, mode, originating event, deadline, generation |
| ControlSnapshot | camera health, session state, mode, recognized gesture, FPS, latency, pause/error reason |

Do not equate a handedness classification score with gesture certainty. Rule scores are explicitly heuristic; model probabilities require validation before being interpreted as confidence. Only validated current observations may generate action events. Use monotonic time for local deadlines and UTC wall time for server records.

## 5. AI and gesture-processing design

```mermaid
flowchart LR
    Image["Webcam BGR frame"] --> RGB["RGB and orientation"]
    RGB --> Landmarks["21 hand landmarks"]
    Landmarks --> Normalize["Wrist-relative and palm-scale features"]
    Normalize --> Recognition["Static rules and temporal motion window"]
    Recognition --> Reject{"Stable supported gesture?"}
    Reject -->|No| Unknown["UNKNOWN / neutral"]
    Reject -->|Yes| Event["Gesture event"]
    Event --> Policy["Mode, safety and cooldown"]
    Policy --> Action["Windows input or practice feedback"]
```

### 5.1 Tracking and calibration

- Begin with requested 640×480 at 30 FPS and measure actual camera negotiation. Test Media Foundation (CAP_MSMF) and DirectShow (CAP_DSHOW) on the reference webcam; provide a recoverable camera-selection flow.
- Convert BGR to RGB before inference. Define one view-to-control mirror transform and verify handedness and coordinate orientation; avoid double mirroring.
- Initially track one selected hand. If identity is ambiguous or the designated hand disappears, reject the observation rather than switch unexpectedly.
- Normalize by wrist reference and a nonzero palm scale. Derive folded/extended fingers from angles and relative positions, pinch distance from normalized landmarks, and directional movement from timestamped landmark histories.
- Calibrate a comfortable input region, dominant hand, sensitivity and selected display. Keep movement bounded to that display. Support Windows DPI scaling correctly and test virtual-desktop coordinates when multi-monitor support is introduced.
- Apply a configurable exponential moving average to cursor coordinates. Evaluate adaptive filtering if jitter/latency tradeoffs justify it. Reset filter state on invalid observations and mode transitions.

### 5.2 Intent recognition

Recognize poses and motion patterns against a finite vocabulary. Separate continuous actions (move, scroll, drag updates) from one-shot actions (click, next slide, play/pause).

- Require an observation of sufficient quality, allowed mode and a stable matching condition. Reject ambiguous, invalid and unknown poses.
- Track elapsed monotonic time, not frame count alone. Use dwell, hysteresis, neutral release and cooldown appropriately.
- One-shot actions trigger once per intentional gesture lifecycle. A maintained gesture does not repeatedly click, advance a slide or toggle playback.
- Cap continuous output rates, displacement and volume increments. End continuous actions on loss, release or explicit stop.
- Exact pose mappings, dwell durations, left/right hand instructions and feedback are Phase 4 interaction-design decisions and later usability test parameters.

### 5.3 Custom gestures and supervised training (P2)

Start from normalized hand-landmark samples plus labels rather than raw videos. Provide a guided sample-recording session with positive examples, neutral and confusing negatives. Check insufficient samples, ambiguous labels, conflicting mappings and incomplete motions. Require a practice test before a custom mapping is enabled.

Compare small scikit-learn classifiers such as logistic regression, k-nearest neighbors and random forest using participant-separated evaluation. Fixed-length temporal features are an initial candidate for dynamic gestures. Train/validation/test splits must avoid leakage between adjacent frames and recordings from the same person. Evaluate macro-F1, per-class precision/recall, confusion matrix, unknown rejection and false activations. Personal-device evaluation may use separated recording sessions, explicitly distinguished from generalization to new participants.

Version feature extraction, dataset provenance, gesture vocabulary and model artifacts. Persist threshold and feature-schema metadata. Reject untrusted model imports and avoid deserializing arbitrary pickle-based artifacts. Retain the stable rule baseline and revert safely if training, model loading or validation fails. More complex models or inference formats need an evidence-based reason; no training has been performed at this design stage.

## 6. Safety and Windows actions

```mermaid
stateDiagram-v2
    [*] --> IDLE
    IDLE --> PRACTICE: start camera / tutorial
    PRACTICE --> ARMED: explicit activate + safety ready
    ARMED --> ACTIVE: stable valid neutral
    ARMED --> PAUSED: stop or invalid session
    ACTIVE --> PAUSED: stop / stale tracking / mode change
    PRACTICE --> IDLE: stop camera
    PAUSED --> PRACTICE: explicit preview
    PAUSED --> ARMED: explicit rearm + safety ready
    ACTIVE --> FAULT: device or dispatcher failure
    PRACTICE --> FAULT: camera failure
    ARMED --> FAULT: initialization failure
    FAULT --> IDLE: recover / close resources
    PAUSED --> IDLE: stop camera
    IDLE --> [*]
```

| State | Camera | Windows input |
| --- | --- | --- |
| IDLE | Closed | Disabled (startup default; logical paused state) |
| PRACTICE | Open | Disabled, preview or simulated action only |
| ARMED | Open | Disabled until explicit activation and neutral readiness are satisfied |
| ACTIVE | Open, healthy | Only current, approved, fresh intents |
| PAUSED | Optional explicit preview | Disabled |
| FAULT | Close/recover as appropriate | Disabled, release controller-owned input |

### 6.1 Safety invariants

- Register and test a global keyboard emergency stop before allowing actual input. Ctrl+Alt+F10 is a candidate only, with conflict detection and configurable alternative. If no reliable hotkey is available, remain in Practice mode.
- A stop sets a shared cancellation gate, invalidates the session generation, discards obsolete intents and prioritizes release of all controller-owned held buttons/keys. Do not release keys merely because the physical user is holding them.
- Serialize input ownership. Check the cancellation gate and freshness immediately before each dispatch; avoid long blocking macros or locks spanning inference. A dispatch already handed to the OS may not be reversible.
- Missing or ambiguous tracking invalidates new actions immediately and releases holds. A candidate watchdog stale threshold of 250 ms triggers pause independently of new frames. Tune and verify thresholds rather than claim guaranteed response time.
- Require deliberate rearm after stop or sustained tracking loss. Never restore ACTIVE from persisted settings, startup, sleep/resume, a camera restart or a mode change.
- Device failure, camera permission denial, camera contention, failed hotkey registration, worker faults and loss of required entitlement fail closed for affected actions. No repeated reconnect attempts while controlling the OS.
- Shutdown and tray Exit disable dispatch, release owned input, unregister hotkeys and release camera/model resources. A hard process kill or system crash may prevent cleanup; test recovery and minimize long-lived held inputs.
- Run as a standard user. SendInput is subject to Windows User Interface Privilege Isolation (UIPI); do not bypass protected desktops, elevated targets, UAC or unavailable system controls. Report unsupported targets when identifiable.

### 6.2 Action adapters and provisional mode policy

| Mode | Allowed action families | Design requirements |
| --- | --- | --- |
| Practice | Feedback only | No operating-system dispatch, regardless of recognized pose. |
| Pointer (P0/P1) | MOVE, LEFT_CLICK, RIGHT_CLICK, DOUBLE_CLICK, DRAG_START/UPDATE/END, SCROLL_VERTICAL | Calibrated absolute position; bounded movement; click-versus-drag state; release holds on cancellation. |
| Presentation (P1) | NEXT_SLIDE, PREVIOUS_SLIDE | Tested discrete shortcuts, explicit target instructions; verify each advertised application including PowerPoint. |
| Media (P1) | PLAY_PAUSE, NEXT_TRACK, PREVIOUS_TRACK, VOLUME_UP/DOWN | Use supported Windows media-key and volume-key events with bounded repeat; document app compatibility. |
| Custom / productivity (P2) | Validated shortcut, app launch, tab/window action and selected tools | Typed allowlist, profile checks, preview, cancellation and capability checks before activation. |

Windows adapter uses correctly declared ctypes Win32 structures, checks SendInput result counts, maps normalized absolute coordinates using display geometry and DPI awareness, and exposes an independently testable HotkeyListener. Prefer key-based bounded volume changes initially. Evaluate Windows Core Audio only if exact volume levels become necessary. No arbitrary shell command or downloaded script is an accepted gesture action. Sensitive actions such as irreversible operations require explicit confirmation or are excluded.

## 7. Local storage

Use a per-user data location under %LOCALAPPDATA%\KlikAngin\, not the installation directory.

```text
%LOCALAPPDATA%\KlikAngin\
  settings.sqlite3
  models\                 # P2 local, versioned custom model artifacts
  logs\                   # bounded diagnostic logs, no video / key history
```

Bundled hand-landmark resources are versioned alongside the application; they must be available without a runtime download. Verify file integrity and redistribution permissions. Configuration writes and migrations use transactions, parameterized SQL and recoverable backups. Never store passwords, payment credentials or plaintext refresh tokens in SQLite.

```mermaid
erDiagram
    CALIBRATION_PROFILE ||--o{ GESTURE_PROFILE : applies_to
    GESTURE_PROFILE ||--o{ GESTURE_MAPPING : contains
    CUSTOM_GESTURE ||--o{ GESTURE_MAPPING : optionally_references
    CUSTOM_GESTURE ||--o{ MODEL_ARTIFACT : has
    APP_SETTING {
        string key PK
        string value_json
    }
    CALIBRATION_PROFILE {
        string id PK
        string camera_id
        string display_id
        string handedness
        string parameters_json
    }
    GESTURE_PROFILE {
        string id PK
        string calibration_id FK
        string mode
        string name
    }
    GESTURE_MAPPING {
        string id PK
        string profile_id FK
        string custom_gesture_id FK
        string gesture_key
        string action_json
        boolean enabled
    }
    CUSTOM_GESTURE {
        string id PK
        string label
        string feature_schema_version
    }
    MODEL_ARTIFACT {
        string id PK
        string gesture_id FK
        string path
        string sha256
        string version
    }
```

This is a conceptual schema. P0/P1 only need settings, calibration and migration metadata; profiles, custom gesture mappings, model artifacts and entitlement cache arrive in P2. Built-in mappings are shipped as versioned definitions initially. Use nullable relationships where mappings refer to built-ins rather than custom gestures. Actual SQL constraints, sample artifact formats and deletion behavior are defined with each implementation milestone. Session activation is memory-only.

## 8. Website and distribution architecture

The website is an independent static build. Recommended routes:

| Route | Purpose | Release |
| --- | --- | --- |
| / | Product landing, key uses and download entry | P1 |
| /features | Demonstrations and supported gesture modes | P1 |
| /demo | Browser-only Gesture Playground | P1 |
| /download | Supported OS, version, installer, checksum and instructions | P1 |
| /docs | Installation, gestures, safety, FAQ, troubleshooting | P1 |
| /changelog | Release history and limitations | P1 |
| /privacy | Camera and data handling policy | P1 |
| /pricing, /account | Plan comparison, sign-in and purchase history | P2 |

### 8.1 Interactive demo

Use browser getUserMedia in a secure context after explicit user action, requesting video without microphone. Stream frames to local MediaPipe Tasks Vision. Keep synchronous detectForVideo calls off the main UI thread where supported, using a worker and transferable images with a bounded workload. Test a throttled fallback or offer a prerecorded demonstration when the browser or device cannot run the model effectively. Show hands/landmarks and simulated pointer, button or slide interactions. Stop media tracks and dispose model/worker resources on Stop, navigation or page teardown. Do not start the camera automatically or upload frames. Explain clearly that the demo cannot operate other Windows applications.

### 8.2 Downloads and installation

Publish native Windows x64 artifacts to versioned GitHub Releases. Cloudflare Pages serves the frontend and release manifest, not the installer binaries. Manifest fields: stable release version, platform, release asset URL, SHA-256, byte size and release notes link. Publish the manifest only after the release asset and checksum have been verified.

Begin with a PyInstaller onedir bundle for inspectable native dependencies and QML imports. Create a Windows installer that includes required runtimes and model assets, launches without a separately installed Python environment, and supports uninstall. Prefer a per-user installation without elevation where feasible. Preserve user configuration on upgrade and make data removal explicit when uninstalling. Sign installers when resources and publisher eligibility allow; an unsigned beta can trigger Windows reputation or security warnings. Never instruct users to disable security software or bypass a suspicious download warning. Review commercial license obligations for the chosen installer (Inno Setup currently requests commercial licensing); evaluate a compliant alternative if needed.

## 9. Commercial platform (P2)

Supabase Auth, PostgreSQL and Edge Functions constitute the proposed managed backend. This phase begins only after the Free beta, user validation and approval of the commercial scope. No payment account or production service is provisioned by this design.

### 9.1 Authentication and boundaries

- Free desktop access never requires account creation or an online dependency.
- Pro registration, email verification and password recovery are handled by the website and managed Auth service.
- A desktop sign-in flow may use the supported managed Auth client and email/password over HTTPS, pending implementation review. Do not persist the password. Use a Windows user-protected secret store (for example DPAPI or Credential Manager) for refresh-token material, with sign-out cleanup.
- The public frontend and desktop use public client configuration only. Backend-only secrets, service credentials, Midtrans keys and signing private keys must stay on trusted server infrastructure.
- Verify session and authorization on every protected operation. PostgreSQL grants and Row Level Security constrain customer reads to their own rows. Client writes to orders, grants, payment statuses and entitlements are forbidden. Isolate admin and private event data. Never trust a user-editable role claim.

### 9.2 Proposed data model

```mermaid
erDiagram
    AUTH_USER ||--|| PROFILE : has
    AUTH_USER ||--o{ ORDER : purchases
    PLAN ||--o{ ORDER : priced_by
    ORDER ||--o{ PAYMENT_EVENT : reconciles
    ORDER ||--o| SUBSCRIPTION_GRANT : grants_once
    AUTH_USER ||--o| SUBSCRIPTION : has
    SUBSCRIPTION ||--o{ SUBSCRIPTION_GRANT : extended_by
    AUTH_USER {
        uuid id PK
    }
    PROFILE {
        uuid user_id PK
        string locale
    }
    PLAN {
        uuid id PK
        string code
        int duration_days
        int price_idr
        boolean active
    }
    ORDER {
        uuid id PK
        uuid user_id FK
        uuid plan_id FK
        int amount_idr
        int duration_days
        string currency
        string status
    }
    PAYMENT_EVENT {
        uuid id PK
        uuid order_id FK
        string provider_event_key
        string verified_status
    }
    SUBSCRIPTION {
        uuid user_id PK
        datetime expires_at
        string status
    }
    SUBSCRIPTION_GRANT {
        uuid order_id PK
        uuid user_id FK
        datetime granted_at
        datetime expiry_after
    }
```

Managed Auth owns user credentials. Plan catalog versions and order snapshots preserve the price and duration agreed at purchase. Amounts are integers in IDR, backed by a validated currency and gateway amount representation. One grant per order is enforced by the primary/unique key. Provider events have a validated idempotency key; unexpected events become reconciliation cases. Store provider transaction identifiers, server verification timestamps, audit metadata and refund state in the physical schema. A restricted administration path manages support and reconciliation. Minimize retention of payment payloads and exclude card data.

### 9.3 Proposed service interface

| Edge Function | Access | Responsibility |
| --- | --- | --- |
| create-checkout | Authenticated user | Resolve active server-side plan; create pending order and hosted checkout. |
| payment-webhook | Provider callback, separately authenticated | Verify notification, fetch trusted status, apply idempotent transaction. |
| get-order-status | Order owner or authorized admin | Read verified order state only. |
| get-subscription | Authenticated user | Retrieve current status and expiry. |
| issue-entitlement | Authenticated user | Generate signed, bounded desktop entitlement for eligible features. |
| admin-reconcile | Explicit administrator | Inspect verified state, resolve inconsistencies with audit trail. |

Endpoint names are design placeholders. Implement validation, error handling, retries, rate limits, restricted CORS where relevant and security tests before giving customers access.

### 9.4 Payment flow

Candidate prepaid plans: 14 days (IDR 9,000), 1 month (IDR 15,000), 3 months (IDR 39,000). These are research hypotheses, not approved prices. Use explicit 30-day and 90-day durations as a candidate definition for the monthly packages, display actual expiration and no automatic renewal, and confirm this definition and fees before publishing checkout.

```mermaid
sequenceDiagram
    actor User
    participant API as Edge Functions
    participant DB as PostgreSQL
    participant PG as Midtrans
    User->>API: Select plan with valid session
    API->>DB: Create pending order with amount and duration snapshot
    API->>PG: Request hosted checkout
    PG-->>API: Checkout URL
    API-->>User: Open hosted checkout
    User->>PG: Complete payment
    PG-->>API: HTTPS notification
    API->>PG: Verify transaction using status API
    PG-->>API: Trusted transaction state
    API->>DB: Idempotent transaction and subscription grant
    DB-->>API: Commit current expiry
    User->>API: Refresh order and entitlement
    API-->>User: Verified subscription status
```

Payment integration requirements:

- Server creates the provider order ID and price. Ignore client-supplied price, duration, role and purported payment success. Browser redirects are informational.
- Use the provider's documented HTTPS notification validation. Current Midtrans documentation distinguishes a dedicated Signature Secret Key from the API Server Key (introduced October 28, 2026); recheck current instructions and dashboard configuration. Validate the prescribed SHA-512 signature over the exact order ID, status code, gross amount and signature secret, comparing securely. Authenticate the provider status lookup with the designated API credential.
- Verify transaction status against the provider API; verify order identity, expected amount and currency, provider transaction identifier and fraud status when applicable. Grant access only for documented successful, eligible states. A notification alone never grants access.
- Apply payment transition and grant transaction atomically with appropriate row locks / conflict handling. An already granted order never extends expiry again. For an eligible new order, extend from the greater of the verified server time and the current active expiration, plus the purchased duration. Keep provider payment time separate for audit.
- Define explicitly tested transitions for pending, success, expiry, failure, cancellation, refund and disputes. Reconcile late or out-of-order events using trusted current provider state; do not blindly downgrade a verified record or duplicate a grant.
- Use sandbox only during development. Confirm merchant onboarding, settlement and fees, customer subscription/refund terms and production approval before accepting real payments.

### 9.5 Signed entitlement and offline grace

The server issues an asymmetrically signed, versioned token using a standard supported JWS algorithm (Ed25519 or ES256 candidate). Desktop contains verification public keys only. Claims include issuer, audience, user identity, product, feature set, issued time, validity start/end and key ID. Verify signature and all applicable claims before enabling premium capabilities. Token expiration is no later than subscription expiry or the proposed 72-hour offline revalidation interval, whichever is earlier.

Store cached entitlement separately from credential secrets. Re-evaluate expiry during active use and on resume. If invalid or expired, pause affected control, retain local settings and revert to Free. Use server time at refresh and monotonic elapsed time during the process; clock rollback mitigation is best effort on the user's device. Do not require an invasive device fingerprint. Revocation can be delayed during legitimate offline use. This reduces casual unauthorized activation; it is not a guarantee against local software modification. Key rotation and refund/revocation policy are design gates for commercial launch.

## 10. Repository and release boundaries

### Public desktop core (initial repository: klikangin)

```text
klikangin/
  src/klikangin/
    app/                 # application lifecycle, session supervisor
    domain/              # contracts, gestures, modes, safety rules
    vision/              # acquisition interfaces and MediaPipe adapter
    gestures/            # features, recognition and temporal processing
    control/             # router, dispatcher and input ports
    platform/windows/    # Win32 input and hotkey adapters
    storage/             # SQLite adapters and migrations
    ui/qml/              # views, localization and view models
    assets/              # reviewed and versioned runtime resources
  tests/
    unit/
    integration/
    fixtures/
  docs/
    PRD.md
    MARKET_RESEARCH.md
    ARCHITECTURE.md
  scripts/
  packaging/
  .github/workflows/
  pyproject.toml
  README.md
  LICENSE                # select after dependency and open-core review
```

Create only directories needed at each milestone. Pure domain modules cannot import Qt, OpenCV or Windows adapters. The application composition root supplies dependencies. Tests use fake capture, sample landmarks, monotonic fake clock and a recording input adapter to avoid unexpected OS control.

### Additional repositories (later)

| Repository | Visibility | Boundary |
| --- | --- | --- |
| klikangin | Public | Free desktop, core tests, official English technical docs and release assets. |
| klikangin-web | Public | Static website, browser demo and documentation presentation; no secrets. |
| klikangin-platform | Private | P2 backend, restricted admin logic and proprietary desktop feature modules, separated by directories/interfaces. |

Maintain a narrow, versioned plugin/capability interface for optional commercial modules. A Free build has no premium dependency or forced network access. A private commercial build uses a pinned public core revision and tested private modules. Do not expose unreleased commercial source, secret configuration, raw samples or private CI credentials in the public repository. The distribution/license strategy must be reviewed before accepting contributions or deploying a mixed-license commercial build.

## 11. Testing and quality strategy

| Test level | Scope |
| --- | --- |
| Unit | Normalization, gesture predicates, UNKNOWN rejection, dwell/cooldown, event lifecycle, mode routing, safety state transitions, input bounds, expiry arithmetic. |
| Synthetic integration | Fake camera and model observations, recorded input intents, generation invalidation, watchdog, camera errors and concurrency without any real OS input. |
| Windows integration | Explicitly supervised tests of hotkey, cursor, click, drag release, scroll, slides, media and volume in controlled target applications. |
| Hardware / usability | Camera backends, resolution, hand distances, lighting, left/right hand, clutter, low-performance devices, onboarding and calibration with representative Indonesian users. |
| Packaging | Clean Windows 11 x64 install with standard account, offline model load, restart, upgrade, uninstall, dependency completeness and verified release checksum. |
| Web | Responsive layout, camera permission success/denial/missing device, worker resource lifecycle, simulated controls, release manifest and fallback demonstration. |
| Commercial (P2) | Auth ownership and RLS tests, tampered checkout, invalid signature, wrong amount, duplicate/late events, concurrent purchases, refund reconciliation, expiry, token tampering and offline Free fallback. |

Minimum safety regression scenarios include a hotkey press while inference is delayed; pause during drag; camera unplugged; lost hand; invalid timestamps; rapid mode switches; unavailable hotkey; driver failure; sleep/resume; application minimized; UI responsiveness failure; shutdown; process restart. Observed effects on real Windows input are tested separately in a supervised environment, never by default in automated CI.

### 11.1 PRD quality target measurement

| PRD ID | Metric | Measurement plan |
| --- | --- | --- |
| NFR-02 | Target 30 processed FPS if camera supplies 30 | Count captured vs processed frames, drops and camera negotiation over repeated runs. |
| NFR-03 | Target p95 <=100 ms capture-to-dispatch | Monotonic timestamps for capture, model result, event and dispatch; report intentional dwell separately and physical response if measurable. |
| NFR-04/05 | Static macro-F1 >=0.95; trained motion >=0.90 | Held-out participant data for trained classifiers in P2; report uncertainty and confusion. Rule baseline has gesture-level success/rejection metrics instead. |
| NFR-06 | Stretch CPU <=25% average; core working set <=500 MB | Record device/OS, preview state, mode, workload, sample interval and process scope. |
| NFR-07 | <=1 unintended action per defined 30-minute negative session; no critical safety failure | Include conversation, idle, normal movement, ambiguous poses and camera loss; log counts without raw video. |
| NFR-08 | Four-hour continuous operation | Monitor resources, crashes, stuck inputs and camera release after ordinary shutdown. |
| NFR-09 | Target usable interface in <=5 seconds | Repeated cold starts; separately time model readiness. |
| NFR-10/12 | Offline Free use, local camera processing | Disable connectivity, execute Free scenarios, review network flows and logs. |
| NFR-11 | >=80% of initial trial users complete onboarding and first task independently | Observe at least five participants as initial usability pilot. |

Targets are not measured results. Unmet targets require documented remediation, scope adjustment or justified acceptance. Unsafe dispatch or unrecoverable input holds block release regardless of average accuracy.

## 12. Privacy, security and commercial readiness

| Risk | Mitigation |
| --- | --- |
| Unexpected motions and false actions | Practice, explicit activation, neutral gate, bounded commands, stop hotkey, watchdog and negative tests. |
| Busy camera or stalled inference | Single capture owner, latest-frame buffer, health monitoring, explicit safe recovery. |
| Camera privacy | Local processing, no audio request, no routine frame persistence, visible active state, permission and stop controls. |
| Sensitive logs / training samples | Opt-in minimal diagnostics, no raw frames or key history, consented landmark datasets and controlled deletion. |
| Payment fraud / duplicate notifications | Server-only checkout, provider signature and status verification, unique grant, transactional update and audit. |
| Authorization leakage | Least privilege, RLS and grants, server-side role checks, secret rotation, private admin data. |
| Modified models or releases | Trusted artifacts, SHA-256, safe loading, reproducible package checks, publisher signing where available. |
| Dependency licensing | Review Qt LGPL/GPL/commercial terms, model and wheel redistribution, installer licensing, third-party notices and core/premium license compatibility. |
| Cost / provider changes | Start with local core and static site; verify free-tier quotas, gateway eligibility, commercial fees, domain and signing costs before commitments. |

Do not make medical, universal accessibility or absolute privacy/security claims. Draft privacy information and commercial terms for review before public launch. No automatic telemetry or cloud camera service is required.

## 13. Delivery sequence and gate criteria

| Stage | Deliverable and gate |
| --- | --- |
| Phase 3 — Architecture | Review this document and confirm staged technology decisions. |
| Phase 4 — Product interaction and UI/UX | Define gesture vocabulary, user flows, wireframes, safety status, onboarding, desktop and website design system; test confusing gesture candidates. |
| Phase 5 — Development setup | Initialize public repository, verify Python 3.11/x64 environment and wheel compatibility, freeze initial dependencies and configure tests. |
| P0 — Proof of concept | Camera preview and landmarks first; rule recognition with fake actions; independent stop and stale-frame tests; guarded real pointer or slide command only after safety tests; benchmark reference laptop. |
| P1 — Public beta | Complete approved Free modes, calibration, onboarding, localization, tray and docs; clean installer, safe failure tests, offline verification, public website and local demo. |
| P2 — Commercial release | Validate user feedback and advanced recognition; approve pricing and plan validity; implement and test sandbox Auth/payment/entitlements; review licenses, security, production merchant approval and distribution costs. |
| Post-release | Publish demos, recruit local educational users, track opt-in feedback, resolve issues and iterate measured gesture reliability. |

Keep PRD identifiers in issues and test cases. FR-AI-01–03, FR-CTL-01 and FR-SAFE-01–03 are immediate prototype requirements. Remaining P1 and P2 requirements follow their PRD priorities; not all capabilities are prerequisites for the first experiment. Product decisions, benchmarks and acceptance evidence are committed alongside each milestone. Actual development starts after the interaction-design review.

## 14. Open decisions and validation gates

- Confirm Python and Qt/MediaPipe/OpenCV binary compatibility, runtime packaging and supported model licenses through a small smoke test before freezing versions.
- Determine camera resolution, tracking thresholds, gesture vocabulary, dwell/cooldown, stop latency and minimum supported hardware through measured experiments.
- Confirm Qt redistribution terms, public core license and premium boundary. Confirm installer licensing/alternative, signing approach and beta warning communication.
- Validate target users at IT Del and adjacent Indonesian communities; measure willingness to pay before choosing final prices or commercial features.
- Confirm actual domain availability, naming/trademark checks, service quotas, merchant onboarding, plan duration definition, refund/revocation and offline grace policy. No paid domain or provider commitment is assumed.
- Review platform endpoint contracts, authentication, physical database schema and transaction correctness when P2 begins.

## 15. Official technical references

References consulted during design, December 22, 2026. Use official documentation appropriate to the pinned implementation versions and recheck mutable services before launch.

| Topic | Reference |
| --- | --- |
| MediaPipe Python platform support | https://developers.google.com/edge/mediapipe/solutions/setup_python |
| Hand Landmarker Python | https://developers.google.com/edge/mediapipe/solutions/vision/hand_landmarker?tab=Python |
| OpenCV capture API | https://docs.opencv.org/4.x/d8/dfe/classcv_1_1VideoCapture.html |
| Qt worker threads | https://doc.qt.io/qtforpython-6/PySide6/QtCore/QThread.html |
| Qt Quick image provider | https://doc.qt.io/qtforpython-6/PySide6/QtQuick/QQuickImageProvider.html |
| Qt open-source licensing obligations | https://www.qt.io/development/open-source-lgpl-obligations |
| Win32 SendInput | https://learn.microsoft.com/en-us/windows/win32/api/winuser/nf-winuser-sendinput |
| Win32 RegisterHotKey | https://learn.microsoft.com/en-us/windows/win32/api/winuser/nf-winuser-registerhotkey |
| Windows DPAPI | https://learn.microsoft.com/en-us/windows/win32/api/dpapi/nf-dpapi-cryptprotectdata |
| Browser media permission | https://developer.mozilla.org/en-US/docs/Web/API/MediaDevices/getUserMedia |
| MediaPipe Web Hand Landmarker | https://developers.google.com/edge/mediapipe/solutions/vision/hand_landmarker?tab=Web |
| Supabase row-level security | https://supabase.com/docs/guides/database/postgres/row-level-security |
| Supabase Edge Functions | https://supabase.com/docs/guides/functions |
| Supabase function authentication | https://supabase.com/docs/guides/functions/auth |
| Midtrans access keys | https://docs.midtrans.com/docs/access-keys |
| Midtrans HTTPS notifications | https://docs.midtrans.com/docs/https-notification-webhooks |
| Midtrans transaction status API | https://docs.midtrans.com/docs/get-status-api-requests |
| Midtrans hosted Snap redirection | https://docs.midtrans.com/reference/window-redirection |
| PyInstaller operating modes | https://pyinstaller.org/en/stable/operating-mode.html |
| Inno Setup distribution and commercial licensing | https://jrsoftware.org/inno-setup/downloads |
| Cloudflare Pages limits | https://developers.cloudflare.com/pages/platform/limits/ |
| GitHub Releases asset distribution | https://docs.github.com/en/repositories/releasing-projects-on-github/about-releases |


## 16. Prototipe mesin inti tahap 7

SessionSupervisor membuka kamera dan HandTracker dalam kondisi nonaktif. CoreEngine menghubungkan CameraFrame ke hasil pelacakan dengan ID serta waktu tangkap yang sama. SafetyPipeline memilih satu tangan, mengekstrak fitur, menstabilkan pose, memeriksa izin dan memantau heartbeat. PipelineResult membawa koordinat mentah telunjuk, telapak dan empat jarak pinch. Preview dicerminkan setelah inferensi. Pemetaan kursor dan swipe masing-masing mencerminkan koordinat mentah satu kali.

GestureActionMapper membatasi satu ActionIntent per frame. ActionDispatcher memeriksa mode, generasi sesi, identitas tangan, izin keselamatan, usia dan parameter sebelum memanggil controller. Jalur latihan membentuk paket Windows di memori dan mengirimkannya ke PracticeBackend. WindowsInputBackend tetap terpisah dari jalur latihan. Tidak tersedia opsi CLI untuk mengaktifkan pengiriman asli.

Thread pintasan dan watchdog memanggil CoreEngine.interrupt untuk menutup gerbang, mengganti generasi dan mencoba melepas tombol simulasi tanpa menunggu hasil inferensi. Thread frame menyelaraskan status darurat. Hanya pemilik frame yang boleh mengubah mode, memulai sesi atau mereset pengenal. Kegagalan pemulihan mempertahankan blokir. Pengguna harus mengaktifkan ulang dan mengulangi pose aktivasi setelah reset.

Panduan pengujian dan batas verifikasi tersedia di [Progres pengembangan](DEVELOPMENT_PROGRESS.md#76-evaluasi-dan-dokumentasi).
