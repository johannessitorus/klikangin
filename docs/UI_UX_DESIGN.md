# KlikAngin — UI/UX & Interaction Design

| Field | Value |
| --- | --- |
| Version | 1.0 |
| Date | December 22, 2026 |
| Product owner | Johannes Christian Pratama Sitorus |
| Status | Proposed design; gesture and usability validation pending |
| Baseline | PRD.md v1.1, MARKET_RESEARCH.md v1.1, ARCHITECTURE.md v1.0 |
| Companion | KlikAngin_UI_Preview.html (simulated design preview) |

## 1. Design intent

KlikAngin is a Windows 11 desktop gesture controller, distributed through its website. Its first audience is Indonesian students, educators and general computer users. A first-time visitor should understand the product, try an optional browser demonstration and download the installer. A first-time desktop user should complete setup without an account and know exactly when Windows control is active. 

Design principles:

- Keep the experience modern and futuristic without sacrificing readable controls, keyboard use or predictable state.
- Teach gestures through visible demonstrations and local practice. Do not rely on memorizing a complex gesture vocabulary to start.
- Treat camera operation and Windows input as separate states. Make Stop available wherever a session can be active.
- Avoid unnecessary accounts, advertising interruptions and premium prompts in the Free experience.
- Make unsupported devices, unknown gestures and failed recognition understandable; never claim success before an action is actually dispatched.

## 2. Brand identity and visual system

| Property | Proposed direction |
| --- | --- |
| Product name | KlikAngin |
| Slug | klikangin |
| Category | AI Motion Controller |
| Tagline | Control Beyond Touch |
| Indonesian campaign phrase | Angin doang, klik beneran. |
| Brand personality | Playful, local, experimental, purposeful |
| Theme | Futuristic AI / dark graphite with restrained cyan and violet accents |
| Logo concept | A minimal K-shaped mark with a pointed cursor and two trailing wind strokes; recognizable in the tray at 16–32 px. The preview uses an illustrative CSS mark; final vector artwork is pending approval. |
| Default language | Bahasa Indonesia, with an English option |

Use the same core palette, typography hierarchy, icon language and states across Qt Quick and the website. The website can be more expressive. The operational application prioritizes clarity.

| Token | Hex | Role |
| --- | --- | --- |
| background | #0B1018 | App canvas |
| surface | #111925 | Main panels and sidebar |
| elevated | #182332 | Selected cards and raised controls |
| border | #2B394C | Panel outlines and subtle dividers |
| primary | #39DAF2 | Main action, camera focus and selected mode |
| secondary | #A78BFA | Secondary accents and advanced features |
| text | #F1F5F9 | Main text |
| muted | #AAB9CC | Secondary text |
| active | #5DDFAD | Active control status |
| warning | #FBBF68 | Paused, pending attention |
| danger | #FB7185 | Stop and errors |

Use dark text on a filled cyan button. Do not rely on color alone: state always includes a label and icon. Verify actual text/background contrast and focus indicators during implementation. Proposed font: system Segoe UI for Windows; system-ui for web. No external font dependency initially; a licensed brand typeface may be added after review. Use 14–16 logical pixels for ordinary desktop text, 20–28 for headings and 44–56 for web hero headings on larger screens. 

Layout uses 4/8 px base spacing with 8, 12, 16, 24 and 32 px increments, 12 px panel radius and 8 px control radius. Limit animation to short 120–200 ms transitions, respect reduced-motion preferences, avoid decorative scan lines behind readable text and avoid continuous high-cost animations. Use consistent line icons with labels for unfamiliar gestures.

## 3. Information architecture

### Desktop

| View | Content / actions | Priority |
| --- | --- | --- |
| Welcome and setup | Language, camera notice, camera selection, dominant hand, calibration, safety shortcut, practice | P0/P1 |
| Dashboard | Session status, mode, live preview/disabled placeholder, hand status, gesture feedback, FPS and latency if measured, start/pause/stop | P0/P1 |
| Gesture Library | Mode-filtered built-in gesture guide, motion illustration and practice | P1 |
| Calibration | Guided range-of-motion and pointer test, preview, retry/reset, save | P1 |
| Settings | Camera, preview, language, sensitivity, smoothing, hotkey, tray behavior, local data, version | P1 |
| Help | User guide, FAQs, error explanations, feedback and support | P1 |
| Gesture Studio | Record labeled samples, test, map, enable/disable and delete custom gestures | P2 |
| Profiles | Application/display mappings and conflict validation | P2 |
| Account & Pro | Sign in, verified plan/expiry, renewal, sign out, Free/Pro comparison | P2 |

The sidebar uses Dashboard, Pustaka Gestur, Kalibrasi, Pengaturan, and Bantuan in P1. Pro views appear when the corresponding release is available. Keep development-only diagnostics out of the default navigation.

### Website

| Route | Primary action | Priority |
| --- | --- | --- |
| / | Download KlikAngin, or try Gesture Playground | P1 |
| /features | Explore supported modes and use cases | P1 |
| /demo | Explicitly start a local, browser-only simulation | P1 |
| /download | Download the current verified release for Windows 11 x64 | P1 |
| /docs | Follow installation, calibration, gesture and troubleshooting instructions | P1 |
| /changelog | Review changes, limitations and release links | P1 |
| /privacy | Read camera and personal-data handling | P1 |
| /pricing | Compare currently available Free and Pro capabilities | P2 |
| /account | Register, sign in, manage orders, renew and view expiry | P2 |

The website supports mobile layouts for reading, but the installable product remains Windows 11 x64 only. Display OS requirements, verified file size, version and SHA-256 near the download action. No fictional download link or customer review. During private development, show truthful release status.

## 4. Key user flows

```mermaid
flowchart TD
    A["Website discovery"] --> B{"Try browser demo?"}
    B -->|Yes| C["Camera notice + optional permission"]
    C --> D["Simulated gesture interaction or fallback video"]
    D --> E["Stop demo"]
    B -->|No| F["Download page"]
    E --> F
    F --> G["Verified Windows installer"]
    G --> H["First launch: control and camera off"]
    H --> I["Choose language, camera and hand"]
    I --> J["Calibration and safety practice"]
    J --> K["Dashboard in safe state"]
    K --> L["Choose mode and explicitly activate"]
    L --> M["Neutral pose and readiness gate"]
    M --> N["Active control"]
    N --> O["Pause / emergency stop / fault"]
    O --> K
```

### Onboarding

| Step | Screen | Required interaction |
| --- | --- | --- |
| Welcome | "Kontrol komputer dengan gerakan tangan." | Choose Indonesian / English; continue without registering. |
| Camera | Explain local processing and status indicator. | Choose camera, explicitly start preview, show failure or retry if necessary. |
| Hand | Select left or right dominant hand; show mirrored preview. | Confirm orientation and valid tracking. |
| Calibration | Demonstrate comfortable motion range, camera position and pointer region. | Collect bounded movement; test using a simulated target; save or retry. |
| Safety | Explain active, practice and paused states; show current verified emergency hotkey. | Register and test stop; if unavailable, permit practice only. |
| Practice | Teach neutral pose and one supported gesture, then display simulated feedback. | Pass a simple practice task; continue to dashboard without system input. |

Allow skip or return for optional settings, but never skip safety readiness before Windows input. Camera denial leaves the application idle and supplies a way to retry. Returning from onboarding never auto-arms the controller.

### Desktop control session

Select Pointer, Presentation or Media. Start camera only by explicit action. Practice mode recognizes gestures but does not dispatch Windows input. Starting control requires a deliberate button or separately validated activation mechanism, a working emergency hotkey, calibration when required, healthy tracking and a stable neutral pose. Mode changes cancel pending actions, release holds and require a fresh activation. Stop, faults, camera loss, stale tracking or exit invalidate the session. Resuming after a stop is explicit.

### Browser demo

Show the permission notice before requesting camera: "Kamera digunakan untuk simulasi di halaman ini. Gambar diproses di perangkat Anda." Request video only. Display a preview, hand landmarks and a simulated cursor/target or slide panel. Denied permissions offer a tutorial video or illustrated instructions. Stop and navigation release camera resources. No browser gesture may send Windows-wide input. No camera request on landing or refresh.

### Pro purchase (P2)

```mermaid
flowchart LR
    A["Pricing"] --> B["Register or sign in"]
    B --> C["Review price, exact duration and terms"]
    C --> D["Provider checkout"]
    D --> E["Verified status"]
    E -->|Pending| F["Pending: refresh status"]
    E -->|Verified| G["View subscription and expiry"]
    G --> H["Sign in to desktop / refresh entitlement"]
    E -->|Failed| I["Cancel / retry safely"]
```

Use Indonesian currency formatting. Fixed 14, 30 and 90-day durations and the RP9,000 / RP15,000 / RP39,000 price hypotheses from the PRD remain proposals. All durations provide the same released premium capabilities. Manual renewal only. Display exact expiration and verified payment state. Pending payment must not look like successful activation. Expiry preserves settings and reverts affected controls to Free.

## 5. Desktop wireframes and behavior

### Dashboard — 1366 × 768 reference viewport

```text
+---------------------+-----------------------------------------------------+
| KlikAngin           | Dashboard                   Camera off | CONTROL OFF |
|---------------------+-----------------------------------------------------|
| > Dashboard         | Ready when you are                                 |
|   Gesture Library   | Choose a mode. Start the camera to practice.        |
|   Calibration       | [Pointer] [Presentation] [Media]                    |
|   Settings          +--------------------------------+--------------------+
|   Help              | CAMERA                         | SESSION            |
|                     |                                | Tracking: --       |
|                     |   Preview / empty state        | Gesture: --        |
|                     |                                | FPS: --            |
|                     | [Start camera] [Hide preview]   | Latency: --        |
|                     +--------------------------------+--------------------+
|                     | Current mode gesture guide | [Activate] [STOP]     |
| Free - no account   | Emergency stop: configured keyboard shortcut        |
+---------------------+-----------------------------------------------------+
```

Recommended sidebar width 216–232 logical px; main content uses two columns on wider screens and stacked panels on smaller windows. Target minimum usable window at 900 × 600 logical px, pending DPI/layout tests. The top status area remains visible and controls remain reachable. Avoid fixed-size layouts that clip at 125–150% Windows display scaling.

The camera panel shows Off, Opening, Practice/live video, Preview hidden, Unavailable, Busy, Permission denied or Lost tracking. Show real measured FPS and latency only when valid, and a dash when unavailable. A recognition score must be labeled heuristic or model score where applicable; do not present it as a guaranteed probability. A brief latest-action indicator may show an actual dispatched/blocked result; no routine recording of keystrokes.

| Session state | Label (ID) | Primary control | Feedback |
| --- | --- | --- | --- |
| IDLE | Kontrol nonaktif | Mulai kamera | Camera closed; Activate disabled. |
| PRACTICE | Mode latihan | Aktifkan kontrol | Camera running, Windows input off. |
| ARMED | Siap mengaktifkan | Batalkan | Show neutral-pose/readiness progress, no system dispatch yet. |
| ACTIVE | Kontrol aktif | Jeda / Stop | Green label, visible emergency shortcut, stop always available. |
| PAUSED | Dijeda | Aktifkan ulang | Explain cause; no dispatch; camera state shown separately. |
| FAULT | Gangguan | Coba pulihkan / Matikan kamera | Useful error and safe recovery; no input. |

Stop fully disables session and camera; Pause may retain the camera for an explicitly visible preview. Both immediately close the dispatch gate and release owned holds. The tray has explicit Open, Pause/Stop, and Exit actions and readable state. Minimize-to-tray is optional, with clear camera/controller status; never continue active control invisibly. Normal window close defaults to stopping and exiting, with a confirmation or explicit tray alternative when an active session exists.

### Gesture Library

Group by Pointer, Presentation and Media. Each entry includes a plain-language name, illustration or short demonstration, required pose, motion direction, release instruction and a Practice button. Practice has a simulated action surface and clear completion feedback, with no Windows dispatch. Mode switches do not arm control. Unknown pose is feedback, not an error dialog.

### Calibration

A guided stepper: camera position → dominant hand → stable neutral → comfortable reach → pointer target test → save. Show the selected display, mapping orientation, camera frame/region and sensitivity preview. Reset is explicit. Never store raw frames by default. Calibration values and mode preferences can persist; active state cannot.

### Settings and support

Group settings by Input (camera, resolution when supported, hand, sensitivity), Safety (shortcut registration/conflict, instructions), Interface (language, preview, reduced motion, tray preference), Data (reset preferences and optional diagnostic export), and About (version, documentation, feedback). Apply sensitive changes with a safe pause and rearm. Do not allow disabling all emergency stop mechanisms.

### Gesture Studio (P2)

Show a gesture collection with name, mode, action, validation status and enable/disable. Create flow: choose label → select approved action → record repeated positive and negative samples → review quality/conflicts → evaluate in Practice → save disabled by default → enable explicitly. Provide deletion and replace/reset behavior. Invalid or conflicting mappings cannot activate. Custom sample storage and training require separate consent; preserve configurations after Pro expiry, but gate premium-only actions.

## 6. Proposed gesture vocabulary

One selected hand initially; the same gestures should work for right and left-handed users after orientation calibration. Directions below refer to the user's mirrored preview coordinate system, not anatomical left/right. Use a visible stationary open-palm neutral pose as an initial readiness candidate. No-hand, uncertain and out-of-range states must never be treated as an executable gesture.

| ID | Mode | Candidate gesture | Result / lifecycle | Priority |
| --- | --- | --- | --- | --- |
| G-01 | Pointer | Extend index finger; other fingers curled | Continuous cursor movement inside calibrated display region. | P0 |
| G-02 | Pointer | Short thumb-to-index pinch then release | One left click at the captured target. | P1 |
| G-03 | Pointer | Thumb-to-middle pinch then release; index pose disqualified | One right click. | P1 |
| G-04 | Pointer | Thumb-to-ring pinch then release, other tips not pinched | Two consecutive clicks via tested double-click action; separate from single-click recognition. Ergonomics must be validated. | P1 |
| G-05 | Pointer | Thumb-to-index pinch held deliberately, then move; release pinch to finish | Freeze target at pinch onset. After drag dwell, hold controller-owned left button; move while held; release before any new gesture. | P1 |
| G-06 | Pointer | Index and middle fingers extended, no pinch; move vertically | Bounded scroll pulses, direction calibrated; stop on pose exit. | P1 |
| G-07 | Presentation | Open palm horizontal swipe toward preview right | Next slide, one event per swipe. | P1 |
| G-08 | Presentation | Open palm horizontal swipe toward preview left | Previous slide, one event per swipe. | P1 |
| G-09 | Media | Brief deliberate closed fist hold, then neutral | Toggle play/pause once. | P1 |
| G-10 | Media | Open palm swipe toward preview right | Next track once. | P1 |
| G-11 | Media | Open palm swipe toward preview left | Previous track once. | P1 |
| G-12 | Media | Open palm swipe upward | One bounded volume-up step. | P1 |
| G-13 | Media | Open palm swipe downward | One bounded volume-down step. | P1 |

The table is a design proposal, not a supported-feature claim. G-04 is a deliberately distinct candidate to avoid delaying G-02 while waiting for a possible second pinch. If ring-finger pinch is uncomfortable or confused, compare a different pose or a timed double-pinch design, including its single-click latency penalty. No confusing mapping is shipped without a safer validated alternative.

### Initial recognition parameters (tuning candidates)

| Parameter | Initial candidate | Purpose |
| --- | --- | --- |
| Readiness | 500 ms of valid stable neutral pose | Intentional activation |
| Static pose stability | 180 ms before recognition | Suppress transient finger poses |
| Short pinch | at least 120 ms and released before 550 ms | Single click, right click or double-click gesture lifecycle |
| Hold-to-drag | 550 ms sustained index pinch | Distinguish drag from click; once drag begins never produce a second release-click |
| One-shot cooldown | 350 ms minimum and neutral release | Prevent repeated command |
| Swipe window | 300–700 ms, displacement initially ≥0.8 palm widths with dominant axis | Reject tiny motions and diagonal collisions |
| Watchdog | Literature-free engineering hypothesis: 250 ms stale observation gate | Pause on sustained capture/recognition staleness |

All durations are provisional and must be tested. Use monotonic timestamps. Pinch onset and release use hysteresis and normalized distances. Clicks only on qualifying release; canceled, ambiguous or overlong non-drag pinches do not become clicks. Use a dedicated pinch stability check rather than applying the general static dwell twice. Horizontal/vertical swipes require sufficient dominant-axis separation, with diagonal/unclear motion rejected; stop/rearm and neutral release reset history. For scroll and volume, cap output rate; use no repeated action for a stationary pose. A missing hand closes the current action gate immediately and releases holds; sustained loss/staleness pauses and requires explicit rearm. An invalid/ambiguous pose cannot fall through to an unrelated gesture.

## 7. Website wireframe and content direction

```text
+--------------------------------------------------------------------------+
| KlikAngin      Fitur     Demo     Dokumentasi        ID/EN   [Download]   |
|                                                                          |
| Kendalikan komputer tanpa menyentuhnya.         [App dashboard preview]   |
| Motion control untuk Windows 11.               [Preview & mode cards]    |
| [Download untuk Windows] [Coba demo]                                      |
| Windows 11 x64 • Free core • No login                                    |
|                                                                          |
| Pointer           Presentasi               Media                          |
|                                                                          |
| Gesture Playground — optional webcam start + simulated interaction       |
|                                                                          |
| How it works — Download > Install > Calibrate > Activate                 |
| Download details + system requirements + known limitations               |
| FAQ / Documentation / Privacy / Support                                  |
+--------------------------------------------------------------------------+
```

Use a real screenshot or labeled product preview, not a fictional photo of finished features. Lead with the task outcome and two relevant CTAs. Explain the local desktop installation and distinct browser simulation before permission. Show known limitations (lighting, webcam availability and supported apps). Until a public beta exists, use an honest development status or release-notification invitation instead of a broken or invented installer. P2 pricing uses clear durations, capability comparison, final price and renewal terms; do not place premium lock screens in safety paths.

## 8. Localization and accessibility

Bahasa Indonesia is the default with a full English alternative. Prefer concise Indonesian actions; keep established technical terms where they aid comprehension (Pointer, FPS, Media, AI). Use resource keys rather than hard-coded view strings. Examples:

| Key | Indonesian | English |
| --- | --- | --- |
| camera.start | Mulai kamera | Start camera |
| camera.stop | Matikan kamera | Stop camera |
| session.practice | Mode latihan | Practice mode |
| session.activate | Aktifkan kontrol | Activate control |
| session.pause | Jeda kontrol | Pause control |
| session.stop | Hentikan kontrol | Stop control |
| session.tracking_lost | Tangan tidak terdeteksi. Kontrol dijeda. | Hand not detected. Control paused. |
| camera.busy | Kamera sedang digunakan aplikasi lain. Tutup aplikasi tersebut dan coba lagi. | Camera is in use. Close the other app and try again. |
| demo.notice | Simulasi ini hanya mengontrol halaman demo. | This simulation only controls the demo page. |

Keyboard navigation, visible focus, meaningful accessible names, text status instead of color alone, non-hover-only instructions, scalable layouts, optional reduced motion and plain-language recovery are required. Use touch-friendly web controls. Gesture operation is optional; users must be able to manage and stop the app with conventional input.

## 9. Feature availability and release design

| Capability | P1 public beta | P2 planned commercial release |
| --- | --- | --- |
| Pointer, Presentation, Media, calibration, safety, offline core | Free | Free |
| Basic custom gestures | Not released | Proposed Free limit of 3; Pro no plan-imposed count limit |
| Basic application profiles | Not released | Proposed Free limit of 2; Pro no plan-imposed count limit |
| Advanced Studio, macros, multi-monitor, personalization, selected productivity tools | Not released | Pro when validated |
| Account and billing | Not required / not released | Required only for Pro |

No plan-imposed limit does not mean zero practical storage or performance limits. The PRD split remains proposed until user feedback and costs are reviewed. Avoid rendering unavailable features as actionable controls in a public beta.

## 10. Design validation and handoff

| Validation | Acceptance |
| --- | --- |
| First use (minimum five pilot users) | At least four complete onboarding and first selected task without developer intervention; observe confusion and time to first success. |
| Gesture practice | Begin with 10 intentional attempts per gesture and target at least 9 successes; record failure modes, action accuracy, unknown rejection and participant conditions. |
| Confusion tests | Deliberately compare short pinch vs hold, adjacent finger pinches, pointer vs scroll, neutral vs swipe and horizontal vs vertical swipe. No unsafe events on ambiguous observations. |
| Negative sessions | Include ordinary hand movement, conversation, idle and loss of tracking. Target the PRD's at-most-one unintended action per defined 30-minute session and no critical safety failures. |
| Safety | Emergency keyboard stop and tray/desktop Stop are discoverable; no auto-arm on onboarding/launch/mode switch; held buttons release on loss or stopping; all required safety cases pass. |
| UI | Test 100%, 125%, 150% display scaling, keyboard focus, long translated strings, narrow desktop window, mobile web navigation and reduced motion. |
| Browser | Camera denial and explicit stop lead to understandable alternatives; pages release stream and never dispatch Windows actions. |
| Cost and product claims | No paid add-on, pricing publication or unverified installer link until reviewed. |

Deliverables for this phase are the interaction specification and an offline, click-through HTML preview for review. The preview is not the PySide6 application, a functioning browser camera demo, a payment service or a deployed marketing site. It uses simulated states only and sends no Windows input. No usability or accuracy tests have been completed yet.

Before Phase 5, review the palette, layout, proposed gesture mapping and default Indonesian labels. Phase 5 initializes the public desktop repository, confirms dependency compatibility and prepares tests. P0 then begins with camera preview, hand landmarks, safe gesture simulation and a supervised control experiment after safety tests. Build only that initial slice first.
