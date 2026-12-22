# KlikAngin — AI Motion Controller

Product Requirements Document (PRD)

| Field | Value |
| --- | --- |
| Version | 1.1 |
| Status | Initial requirements baseline, pending market validation |
| Date | December 22, 2026 |
| Product owner and developer | Johannes Christian Pratama Sitorus |
| Tagline | Control Beyond Touch |
| Initial market | Indonesia |
| Platform | Windows 11 |
| Distribution | Official marketing website and Windows installer |
| Business model | Freemium with prepaid Pro subscriptions |
| Development model | Open core |

## 1. Executive summary

KlikAngin is a desktop application that enables users to interact with their Windows 11 computers through intentional hand gestures captured by a webcam. Its local AI engine detects hands, recognizes gestures, and maps validated gestures to operating-system actions. The product includes a marketing website with an interactive browser demo and downloadable Windows installers. Free desktop controls are available without an account or an internet connection after installation. Pro features require an account and a valid subscription entitlement.

KlikAngin will be developed by an individual developer with an initial expenditure budget below IDR 100,000. The first release targets practical presentation, media, and pointer-control tasks. More complex recognition, customization, and commercial services will be introduced after core functionality and user demand have been validated.

## 2. Problem and opportunity

Common computer controls require a mouse, keyboard, touchscreen, or dedicated remote. In presentations, media viewing, and certain hands-free situations, using these devices may interrupt an activity. Webcam-based gesture interaction offers an additional input method using hardware many prospective users already own.

The product hypothesis is that Indonesian students, educators, and general computer users value an affordable controller that is easy to install, configurable, responsive, and private. The next research phase will validate this hypothesis and compare existing tools, user needs, and willingness to pay.

## 3. Vision, mission, and objectives

### Vision

Make natural, touchless computer interaction practical and accessible for everyday Windows users in Indonesia.

### Mission

- Provide reliable, intentional gesture-driven interaction through ordinary webcams.
- Make installation, onboarding, and calibration understandable to non-technical users.
- Process camera frames locally and give users direct control over activation and privacy.
- Build a sustainable product by combining useful free functionality with optional premium capabilities.

### Business objectives

| ID | Objective | Initial validation |
| --- | --- | --- |
| BO-01 | Establish a useful product for local educational and productivity tasks. | Observe presentation and media tasks with representative users. |
| BO-02 | Remove unnecessary installation and account barriers. | Complete first-use onboarding with a standard Windows user account. |
| BO-03 | Establish a low-operating-cost distribution model. | Publish a website and installer using available free-tier services. |
| BO-04 | Evaluate monetization potential. | Collect willingness-to-pay feedback before commercial activation. |
| BO-05 | Build a credible public engineering portfolio. | Maintain public core source, documentation, tests, release history, and reproducible setup instructions. |

## 4. Target audience and personas

The initial geographic scope is Indonesia, with early validation at Institut Teknologi Del and nearby student communities. Indonesia is the intended public market. The app remains available to general Windows users, while initial promotion emphasizes educational and productivity use cases.

| Persona | Context | Main need | Representative scenario |
| --- | --- | --- | --- |
| Student | Presents assignments, seminars, and projects. | Change slides reliably without returning to a laptop. | Performs the next-slide gesture while facing an audience. |
| Lecturer or teacher | Teaches with presentation software. | Control teaching materials while standing in front of a class. | Advances or reverses slides without interrupting the explanation. |
| Office user | Attends meetings and gives presentations. | Convenient presentation and media actions. | Pauses media or changes slides during a meeting. |
| General user | Uses a Windows laptop for browsing and entertainment. | Operate common controls in suitable hands-free situations. | Adjusts audio or pauses a video with an intentional gesture. |
| Creator or power user | Repeats shortcuts across applications. | Configure personalized gestures and application profiles. | Maps an approved gesture to a frequently used shortcut. |

These personas represent initial hypotheses. KlikAngin is an alternative input option and does not claim to meet every accessibility need or provide medical or assistive-device certification.

## 5. Product scope and release priorities

### Product components

| Component | Responsibility |
| --- | --- |
| KlikAngin Desktop | Computer vision, gesture recognition, calibration, local configuration, and Windows interaction. |
| KlikAngin Website | Product discovery, webcam demonstration, downloads, system requirements, documentation, support, and pricing when available. |
| KlikAngin Platform | Account, subscription, payment verification, entitlement, and administration services required for the commercial release. |

### Release levels

| Level | Purpose | Scope |
| --- | --- | --- |
| P0 — Prototype | Demonstrate feasibility on the reference laptop. | Camera acquisition, hand landmarks, gesture recognition, safe activation, and basic cursor or slide interaction. |
| P1 — Public beta (MVP) | Deliver a usable free Windows application and public website. | Core pointer controls, presentation mode, media mode, calibration, safety, installer, documentation, and interactive website demo. |
| P2 — Stable and commercial release | Deliver validated advanced features and Pro services. | Custom gestures, profiles, selected premium tools, authentication, payment, entitlement, support, and production release readiness. |
| P3 — Future development | Explore further product differentiation. | Advanced multimodal and personalization functions, experimental features, and additional ecosystem capabilities. |

### In scope for the MVP

- Windows 11 desktop application with real-time webcam hand tracking.
- Virtual mouse, left and right click, double click, drag and drop, and vertical scrolling.
- Presentation navigation, media playback commands, and volume control.
- Local calibration, cursor smoothing, gesture tutorial, pause and resume, emergency stop, and system tray.
- Offline core interaction, local settings, bilingual interface, and a Windows installer with uninstall support.
- Product website, downloadable installer, release notes, system requirements, documentation, and an interactive demo limited to website elements.

### Out of scope for the current product

- Native Android, iOS, macOS, and Linux applications.
- A browser-based replacement for Windows-wide desktop control.
- Mobile-camera integration and remote device control.
- Cloud-based video inference or continuous camera recording.
- International-market expansion at launch.
- Controls that bypass Windows permissions, secure desktop boundaries, or protected applications.

Advanced Windows functions remain in the roadmap and will be implemented as evidence and resources permit.

## 6. Functional requirements

The following identifiers are intended for issue tracking, acceptance tests, and release verification. P0 requirements are inherited by later releases. Exact gesture mappings will be selected during interaction design and usability testing.

### 6.1 Camera and recognition

| ID | Priority | Requirement | Acceptance criterion |
| --- | --- | --- | --- |
| FR-AI-01 | P0 | The system shall detect available webcams and let the user select an available camera. | A working camera can be selected. Missing, denied, or busy cameras produce an actionable message without a crash. |
| FR-AI-02 | P0 | The system shall detect hand landmarks in real time. | A visible hand produces landmark tracking in the preview under documented test conditions. |
| FR-AI-03 | P0 | The system shall distinguish supported gestures from unknown or low-confidence input. | An unknown or low-confidence pose does not trigger an action. |
| FR-AI-04 | P1 | The system shall support handedness and user calibration. | A left- or right-handed user can complete calibration, save preferences, and use the supported gesture set. |
| FR-AI-05 | P1 | The system shall filter cursor jitter and use gesture stabilization. | A stationary pointing gesture remains within the defined jitter tolerance in a controlled test. |
| FR-AI-06 | P1 | The system shall recognize intentional static and simple motion gestures when enabled. | Supported gestures execute correctly in the gesture test suite. |
| FR-AI-07 | P2 | The system shall allow recording, labeling, testing, and deleting personalized gestures. | A user can create a valid custom gesture, test it before activation, and remove it. |
| FR-AI-08 | P2 | The system shall support custom-model training and versioned evaluation. | A trained classifier has reproducible metrics, a version identifier, and a supported fallback when training fails. |

### 6.2 Windows interaction

| ID | Priority | Requirement | Acceptance criterion |
| --- | --- | --- | --- |
| FR-CTL-01 | P0 | Pointer mode shall map intentional hand movement to the Windows cursor. | Movement is bounded to the supported display area and stops when control is disabled. |
| FR-CTL-02 | P1 | Pointer mode shall support left click, right click, and double click. | Each action executes once per intentional gesture event in the reference test application. |
| FR-CTL-03 | P1 | Pointer mode shall support drag and drop. | A test object can be selected, moved, and released. Pausing, stopping, or losing tracking releases any held mouse button. |
| FR-CTL-04 | P1 | Pointer mode shall support vertical scrolling. | Scroll direction follows the intended command and stops when the gesture ends. |
| FR-CTL-05 | P1 | Presentation mode shall support next and previous slide commands. | Both commands function in a verified presentation application, including PowerPoint before claiming PowerPoint compatibility. |
| FR-CTL-06 | P1 | Media mode shall support common playback commands. | Play/pause and supported track navigation work in documented compatible applications. |
| FR-CTL-07 | P1 | Media mode shall support Windows volume adjustment. | An intentional increase or decrease changes the system volume without exceeding supported limits. |
| FR-CTL-08 | P1 | The application shall allow selection of control modes. | Only actions mapped to the active mode are dispatched. |
| FR-CTL-09 | P2 | The application shall support configurable keyboard shortcuts, application launching, and window/tab actions. | Approved commands execute in their configured context with unsupported actions reported clearly. |
| FR-CTL-10 | P2 | The application shall support application profiles and multi-monitor configuration. | A mapped gesture uses the selected or matching profile. Display selection and conflicting mappings are handled predictably. |
| FR-CTL-11 | P2 | The application shall support optional productivity tools. | Selected tools such as zoom, horizontal scroll, screenshot, virtual keyboard, air drawing, brightness control where supported, and gesture macros have dedicated acceptance tests before release. |

### 6.3 Activation, intervention, and safe failure

| ID | Priority | Requirement | Acceptance criterion |
| --- | --- | --- | --- |
| FR-SAFE-01 | P0 | The application shall start in a paused state and require explicit activation. | Launching the application or finishing calibration does not immediately dispatch system input. |
| FR-SAFE-02 | P0 | The user shall be able to stop input using a documented keyboard hotkey independent of camera recognition. | The hotkey stops dispatch while testing with the application in the foreground or minimized. |
| FR-SAFE-03 | P0 | Camera loss, stale frames, or tracking loss shall prevent continued action dispatch. | Simulated loss does not create ongoing clicks, cursor movement, scroll events, or held buttons. |
| FR-SAFE-04 | P1 | The application shall show an explicit active, paused, or fault status. | Users can identify whether KlikAngin is controlling their computer from the main interface and tray. |
| FR-SAFE-05 | P1 | Gesture activation and repetition shall use suitable confidence, timing, and cooldown controls. | Static held poses do not repeat one-shot actions unless repetition is explicitly part of the selected command. |
| FR-SAFE-06 | P1 | The user shall be able to disable the camera and quit the controller. | Stop or exit releases camera resources and held input. Closing the application has a documented behavior. |
| FR-SAFE-07 | P1 | The controller shall respect operating-system security boundaries. | Unsupported or restricted targets fail safely without requesting unnecessary administrative privileges or bypassing system protections. |
| FR-SAFE-08 | P2 | Custom shortcuts and macros shall have validation, conflict detection, and preview. | Invalid or conflicting mappings are flagged. Macros can be interrupted and stopped safely. |

### 6.4 Desktop experience

| ID | Priority | Requirement | Acceptance criterion |
| --- | --- | --- | --- |
| FR-APP-01 | P1 | A dashboard shall display camera preview, recognized gesture, mode, state, and performance indicators. | The user can see current controller status and choose to disable the preview. |
| FR-APP-02 | P1 | First-use onboarding shall explain camera permission, calibration, controls, and emergency stop. | A new user can complete onboarding without creating an account. |
| FR-APP-03 | P1 | The system shall persist supported local preferences. | Language, calibration, handedness, and mode settings are restored after a normal restart. |
| FR-APP-04 | P1 | The app shall support minimizing to the system tray with explicit control status and stop/exit commands. | The user can pause or exit from the tray and restore the application window. |
| FR-APP-05 | P1 | The interface shall support Indonesian and English. | All primary user-facing controls, instructions, and common errors appear in the selected language. |
| FR-APP-06 | P1 | The product shall provide documentation, version information, and support instructions. | A user can find installation, gesture, troubleshooting, and safety guidance. |
| FR-APP-07 | P2 | Users shall be able to manage gesture libraries and profiles in Gesture Studio. | Users can create, edit, validate, enable, disable, and delete supported mappings without corrupting other settings. |
| FR-APP-08 | P2 | The desktop app shall show available Pro features, subscription status, and upgrade options. | Account status is distinguishable from offline Free use, and expired users retain access to Free functionality. |

### 6.5 Website and distribution

| ID | Priority | Requirement | Acceptance criterion |
| --- | --- | --- | --- |
| FR-WEB-01 | P1 | The website shall describe the product, use cases, limitations, and system requirements. | Visitors can identify the Windows 11 requirement and understand the installation flow. |
| FR-WEB-02 | P1 | The website shall provide the current installer, version, file size, integrity checksum, and release notes. | The download links to the intended release asset and integrity information matches the published installer. |
| FR-WEB-03 | P1 | The website shall offer a webcam-based Gesture Playground. | A visitor can explicitly start hand tracking, see landmarks, and test a virtual button, cursor, or simulated slide interaction without installing the desktop app. |
| FR-WEB-04 | P1 | Webcam use in the demo shall be optional and removable. | Denying access shows a useful alternative or explanatory demo. Stopping the demo or leaving its view releases its camera stream. |
| FR-WEB-05 | P1 | The installer shall support installation and removal on the supported Windows 11 configuration. | A clean install can launch the app without manually installing Python or model dependencies. Uninstall removes installed application files and explains treatment of user settings. |
| FR-WEB-06 | P1 | The website shall include documentation, FAQ, feedback instructions, privacy information, and contact/support information. | Core information is reachable from the website on supported desktop and mobile browser layouts. |
| FR-WEB-07 | P2 | The website shall display available Pro plans and confirmed prices. | Visitors can understand included features, duration, fee, renewal behavior, and checkout terms before purchase. |
| FR-WEB-08 | P2 | The product shall provide a controlled update mechanism. | A new installer or update is versioned and integrity-checked, and the release procedure includes a documented rollback or recovery option. |

The interactive browser demo controls website elements only. Windows-wide input remains the responsibility of the installed desktop application.

### 6.6 Account, subscription, and payment

| ID | Priority | Requirement | Acceptance criterion |
| --- | --- | --- | --- |
| FR-BIZ-01 | P1 | Free desktop functionality shall be accessible without registration or login. | A new user can install, calibrate, and use core controls without creating an account and without an active network connection after installation. |
| FR-BIZ-02 | P2 | Users shall be able to register, sign in, recover access, and sign out for Pro use. | Successful and failed authentication are handled correctly on supported account flows. |
| FR-BIZ-03 | P2 | The platform shall support three prepaid subscription durations. | The available plans represent 14 days, 1 month, and 3 months, with exact validity displayed before checkout. |
| FR-BIZ-04 | P2 | A user shall be able to initiate a payment with an approved payment provider. | Checkout identifies the plan, amount, currency, and order status. |
| FR-BIZ-05 | P2 | The backend shall verify completed payments using trusted provider-side evidence. | A client-reported success, incorrect signature, mismatched amount, or duplicate event cannot activate a second or unauthorized entitlement. |
| FR-BIZ-06 | P2 | A successfully verified payment shall activate or extend the appropriate subscription. | Activation and renewal tests show the correct validity period. Concurrent or repeated events do not extend the entitlement twice. |
| FR-BIZ-07 | P2 | The desktop app shall validate Pro entitlements and support bounded offline use. | A valid cached entitlement enables supported offline premium capabilities until its validity limit or subscription expiry, whichever occurs first. |
| FR-BIZ-08 | P2 | Expired or invalid subscriptions shall revert to Free without deleting personal configurations. | Pro-only actions are disabled, Free features remain usable, and the user can renew. |
| FR-BIZ-09 | P2 | Users shall be able to view subscription status, expiry, and payment history. | Information reflects verified backend records, with dates displayed in a clear local time format. |
| FR-BIZ-10 | P2 | Authorized administrators shall be able to review orders, entitlement status, support cases, and provider reconciliation. | An ordinary customer cannot access administrative data or actions. |

## 7. Non-functional requirements and quality targets

These values are engineering targets and hypotheses to be measured. They are not current performance claims. The detailed test protocol will be refined after the proof of concept.

| ID | Quality attribute | Target or requirement | Verification |
| --- | --- | --- | --- |
| NFR-01 | Compatibility | Windows 11 x64; supported display, camera, and application configurations documented at release. | Clean installation and compatibility matrix. |
| NFR-02 | Camera throughput | Target 30 processed FPS under the reference camera and resolution, if the camera can supply 30 FPS. | Sustained frame-processing benchmark. |
| NFR-03 | Responsiveness | Target p95 capture-to-action-dispatch latency of 100 ms or less for immediate gestures, excluding deliberate activation/hold duration. | Timestamped measurement with documented clock points; physical motion-to-response latency measured separately if possible. |
| NFR-04 | Static recognition | Target macro-F1 of at least 0.95 for a trained static-gesture classifier on held-out participant data. | Reproducible test report and confusion matrix when the classifier is introduced. |
| NFR-05 | Dynamic recognition | Target macro-F1 of at least 0.90 for supported trained motion gestures. | Separate held-out evaluations when dynamic training is introduced. |
| NFR-06 | Resource usage | Stretch target of average CPU utilization at or below 25% and application-core working set at or below 500 MB on the reference laptop. | Sustained benchmark with preview state and workload recorded. |
| NFR-07 | False activation | Target at most one unintended action per 30-minute defined normal-use negative test session; no critical safety failures. | Repeated idle, conversation, non-command movement, and tracking-loss scenarios. |
| NFR-08 | Stability | Four-hour continuous-running test without an unhandled crash, stuck input, or unreleased camera after shutdown. | Soak and recovery test. |
| NFR-09 | Startup | Target usable desktop interface within five seconds on the reference device. | Repeat cold-start timing, report model readiness separately. |
| NFR-10 | Offline operation | Free core features remain available offline after installation. | Disable network and complete the core scenario suite. |
| NFR-11 | Usability | Target at least 80% of trial users completing onboarding and a selected first task without developer intervention. | Observed usability test, minimum five participants for the initial beta pilot. |
| NFR-12 | Privacy | Camera frames shall be processed locally by default, without routine upload or recording. | Data-flow review, network inspection, and camera lifecycle tests. |
| NFR-13 | Localization | Indonesian and English product interface, English technical documentation. | Translation and layout review of main flows. |
| NFR-14 | Maintainability | Modular separation of tracking, recognition, action mapping, platform control, interface, and premium services. | Architecture review and automated unit tests of critical behavior. |
| NFR-15 | Accessibility | Keyboard-operable primary settings, readable visual contrast, clear status, and an option to reduce non-essential interface motion. | Manual interface and keyboard navigation testing. |
| NFR-16 | Cost | Initial beta expenditure remains below IDR 100,000; commercial service costs are reviewed before launch. | Budget register and provider quota review. |

## 8. AI and computer vision requirements

| Stage | Capability | Validation approach |
| --- | --- | --- |
| Detection | Webcam input, hand tracking, landmarks, handedness and tracking quality. | Test different distances, left/right hands, lighting and backgrounds. |
| Feature extraction | Normalize coordinates and calculate gesture-relevant distances, angles, and temporal changes. | Verify invariance where appropriate and test synthetic landmark cases. |
| Recognition baseline | Use a pretrained tracker with geometric rules and temporal validation for practical core gestures. | Validate each gesture and an unknown-input test set. |
| Motion processing | Smooth pointer movement, manage state transitions, and prevent unintended commands. | Measure cursor jitter, latency, intentional actions, and false activations. |
| Custom training | Collect consented and labeled examples, compare appropriately sized classifiers, and store versioned models. | Evaluate using participant-separated train/validation/test data and report class-wise results. |
| Personalization | Adapt configurable thresholds or user-trained gestures when sufficient samples exist. | Compare performance to the baseline and retain a reversible configuration. |

Python, OpenCV, MediaPipe, NumPy, and scikit-learn are planned AI candidates. PyTorch and optimized inference formats may be evaluated for more complex motion tasks. The architecture phase and prototype will validate library compatibility, licensing, resource consumption, and packaging feasibility before dependencies are frozen.

### Dataset and evaluation principles

- Begin with a small, consented dataset suitable for the gesture set and available CPU resources.
- Prefer storing normalized landmarks and labels when sufficient for training. Raw camera examples, if necessary for research, require separate informed consent and controlled storage.
- Include diverse users, handedness, lighting, backgrounds, camera distances, valid gestures, and non-command movement.
- Separate users across evaluation splits where practicable. Do not mix adjacent frames or recordings of the same participant into both training and held-out test sets.
- Report sample counts, class distribution, precision, recall, macro-F1, confusion matrix, unknown rejection, and timing results where relevant.
- Do not present a rule-based gesture system as a newly trained classifier. Document which components are pretrained, rule-based, or trained by the developer.
- Do not publish participant recordings, private datasets, credentials, or personal identifiers in the public repository.

## 9. Hardware and software requirements

### Development reference device

| Component | Reference specification |
| --- | --- |
| Laptop | ASUS Vivobook M1405YA |
| CPU | AMD Ryzen 7 7730U, 8 cores and 16 logical processors |
| RAM | 15.4 GB reported usable memory |
| GPU | Integrated AMD Radeon Graphics |
| Webcam | USB2.0 HD UVC webcam; exact supported capture modes to be benchmarked |
| Available storage | Approximately 59.94 GB on C: and 50.95 GB on D: at discovery |
| OS target | Windows 11 x64 |

### Provisional end-user requirements

- Windows 11 x64 and a functioning webcam supported by the application.
- A supported display configuration, keyboard access for emergency stop, and sufficient processing resources for real-time inference.
- A compatible modern browser for the optional website demo.
- Internet access for downloading the installer and optional account, payment, subscription validation, and updates.
- CPU-based inference shall be supported without requiring a dedicated GPU.

Minimum and recommended CPU, RAM, disk space, and camera resolution will be published after benchmark and compatibility testing. The development laptop specification is a reference for measurement; it does not establish the end-user minimum.

## 10. User stories and acceptance criteria

| ID | User story | Acceptance scenario |
| --- | --- | --- |
| US-01 | As a visitor, I want to try gesture interaction before installing the app. | Given the demo page, when I grant camera permission and perform a supported gesture, then the page shows feedback and changes only its simulated control. |
| US-02 | As a student, I want to use KlikAngin without registration. | Given a clean installation, when I complete calibration and activate presentation mode, then I can advance and return slides without logging in. |
| US-03 | As a user, I want a stable virtual pointer. | Given a calibrated hand and active pointer mode, when I move my hand, then the cursor follows within the supported area and does not move after tracking is lost. |
| US-04 | As a presenter, I want to stop control immediately. | Given active control, when I press the configured emergency hotkey, then pending dispatch stops and held inputs are released. |
| US-05 | As a user, I want the right gesture mode. | Given active presentation mode, when I perform a recognized gesture, then only that mode's mapping is considered. |
| US-06 | As a user with no internet, I want core functionality. | Given the installed app and local models, when the network is disconnected, then supported Free interaction functions remain available. |
| US-07 | As a Pro user, I want to configure a personal gesture. | Given an active subscription, when I create, test, and save a custom mapping, then the gesture appears in my library and can be intentionally activated. |
| US-08 | As a customer, I want clear subscription terms. | Given the pricing page, when I select a plan, then the total price, duration, and renewal behavior are shown before payment. |
| US-09 | As a customer, I want access immediately after verified payment. | Given a successfully verified order, when I sign in or refresh entitlements, then the appropriate Pro features unlock. |
| US-10 | As an expired subscriber, I want to retain my Free controls. | Given expiry of my Pro entitlement, when the app refreshes status, then Free controls remain enabled and my saved premium configurations are preserved. |

## 11. Use case specifications

### UC-01 — First installation and calibration

**Actor:** First-time Free user.

**Precondition:** Compatible Windows 11 device and installer obtained from the official distribution channel.

**Main flow:** Download installer, verify release information, install application, start KlikAngin, select camera, choose interface language and dominant hand, review emergency stop, complete calibration, perform a practice gesture, select mode, and explicitly activate the controller.

**Alternative flows:** If the webcam is unavailable or blocked, show troubleshooting and remain paused. If calibration fails, allow a retry or exit. If the user declines camera access, no gesture input is dispatched.

**Postcondition:** Valid local configuration is saved. User can use supported Free features without an account.

### UC-02 — Gesture-driven presentation

**Actor:** Student, lecturer, or presenter.

**Precondition:** Successful calibration, verified compatible presentation software, and selected presentation mode.

**Main flow:** Open presentation, activate KlikAngin, perform next/previous slide gestures, recognize and validate each gesture, dispatch the corresponding command, show status feedback, and pause or stop after the presentation.

**Alternative flows:** Low confidence or lost tracking produces no action. An incorrect application context is handled according to the selected mode/profile and documented compatibility behavior.

**Postcondition:** Only intended validated commands are sent. No held input remains after stopping.

### UC-03 — Browser demo

**Actor:** Website visitor.

**Precondition:** Compatible browser and a usable webcam.

**Main flow:** Open Gesture Playground, read the camera notice, start camera voluntarily, test hand tracking and simulated interactions, then stop the demo or navigate away.

**Alternative flows:** If permission is denied or tracking is unavailable, present a video, instructions, or a troubleshooting message. No desktop-wide action is performed.

**Postcondition:** Camera stream is released when the demo stops, and no routine video upload occurs.

### UC-04 — Buy and activate KlikAngin Pro

**Actor:** Registered or prospective Pro customer.

**Precondition:** Commercial services and payment provider are configured and verified.

**Main flow:** View plans, register or sign in, select duration, review final price and terms, complete provider checkout, await verified payment, activate or extend entitlement, sign in to the desktop app, and unlock eligible features.

**Alternative flows:** Pending, canceled, failed, duplicated, expired, or mismatched payment events do not unlock Pro incorrectly. When network access is unavailable, use a previously valid offline entitlement within its allowed limit or remain in Free mode.

**Postcondition:** Payment and entitlement records are consistent. The user sees the corresponding validity period or order status.

## 12. Business rules and monetization

### Proposed plans

| Plan | Duration | Initial price hypothesis | Access |
| --- | --- | ---: | --- |
| KlikAngin Free | No subscription expiry | IDR 0 | Core controls and basic local features, no login. |
| KlikAngin Pro Starter | 14 days | IDR 9,000 | Enabled premium features during validity. |
| KlikAngin Pro Monthly | Proposed 30 days | IDR 15,000 | Same premium feature access. |
| KlikAngin Pro Quarterly | Proposed 90 days | IDR 39,000 | Same premium feature access. |

Exact monthly and quarterly validity is specified as a fixed 30 and 90 days for the initial design proposal to keep calculations and explanations predictable. The product owner may alternatively select calendar-month validity before checkout implementation. The checkout must clearly display whichever duration is selected. Prices are proposals pending user research, provider requirements, transaction costs, and commercial feasibility.

### Feature allocation after the commercial release

| Capability | Free | Pro |
| --- | --- | --- |
| Hand tracking, pointer, presentation, media, volume | Included | Included |
| Basic calibration, offline core operation, emergency stop | Included | Included |
| Custom gestures | Proposed limit of 3 | No plan-imposed count limit |
| Application profiles | Proposed limit of 2 | No plan-imposed count limit |
| Gesture Studio | Basic | Advanced, when released |
| Gesture macros, air drawing, virtual keyboard, advanced shortcuts | — | Selected features when released |
| Multi-monitor configuration, AI personalization, advanced analytics | — | Selected features when released |
| Account requirement | None for Free controls | Required for entitlement activation |

No plan-imposed count limit is subject to practical device capacity. This matrix describes intended commercial feature allocation. Unreleased features shall not be advertised as available.

### Subscription rules

| ID | Rule |
| --- | --- |
| BR-01 | Initial subscriptions use prepaid access with manual renewal and no automatic recurring charge. |
| BR-02 | Only a verified, matching payment can create a paid entitlement. |
| BR-03 | First activation begins at the verified payment time. An early renewal extends from the existing valid expiry, and an expired subscription renews from the new verified payment time. |
| BR-04 | All subscription times are stored using an unambiguous server time standard and displayed in a clearly labeled local timezone. |
| BR-05 | The app informs users of expiry and provides a renewal path. Free controls remain available after expiry. |
| BR-06 | Offline entitlement validity is bounded by both a configurable revalidation interval and subscription expiry. An initial candidate is a maximum 72-hour revalidation interval, subject to security and usability testing. |
| BR-07 | Premium configurations remain stored when access expires. Users can resume access after a valid renewal. |
| BR-08 | Payment cancellations, refunds, and disputes follow documented verified provider states and published commercial terms. |
| BR-09 | Account deletion, data handling, customer support, refund policies, and provider onboarding must be defined and reviewed before accepting real payments. |

## 13. Security and privacy

| ID | Requirement |
| --- | --- |
| SEC-01 | Obtain clear user intent before camera activation. Expose camera status and a stop control. |
| SEC-02 | Keep default camera inference local on desktop and browser. Do not routinely upload or store camera frames. |
| SEC-03 | Treat model training samples as separate, consented data. Provide a retention and deletion process for personal configurations and samples. |
| SEC-04 | Do not store payment credentials or raw card information. Use the approved provider's supported checkout and verification mechanisms. |
| SEC-05 | Store API secrets and payment verification credentials exclusively in appropriate server-side secret storage. Never include them in a public repo or distributable desktop code. |
| SEC-06 | Use secure transport for account and payment services. Enforce per-user access and separate administration privileges on the backend. |
| SEC-07 | Verify and deduplicate provider payment events. Subscription activation logic shall be transactional or otherwise protected from duplicate processing. |
| SEC-08 | Use an integrity-protected offline entitlement and validate relevant expiry, identity, and permissions. Review clock manipulation and copied-entitlement risks. Document client-side enforcement limits. |
| SEC-09 | Build distributable desktop artifacts from reviewed versioned source. Publish checksums, disclose unsigned beta installer status if applicable, and evaluate code signing before commercial distribution. |
| SEC-10 | Maintain a process for vulnerability reporting, dependency/license review, secure backups, incident response, and recovery before commercial launch. |
| SEC-11 | Local logs must avoid recording unnecessary personal data, raw camera frames, secrets, and sensitive keystrokes. Obtain explicit consent for optional diagnostics sent to support. |

## 14. Design and technical direction

The brand direction is Futuristic AI with a dark interface, cyan primary accent, purple secondary accent, visible control state, clear typography, and restrained animation. Indonesian is the recommended default for the initial audience, with an English language option. Design assets, gesture mappings, and final interaction states will be specified in the UI/UX phase.

| Layer | Candidate technology |
| --- | --- |
| Desktop and local AI | Python, OpenCV, MediaPipe, NumPy, scikit-learn |
| Advanced AI | PyTorch or optimized model inference if justified by testing |
| Interface | PySide6 and QML |
| Windows interaction | Native Windows APIs and suitable input libraries |
| Local data | SQLite and application configuration files |
| Installer | PyInstaller and Inno Setup candidates |
| Website | React, Vite, TypeScript, Tailwind CSS, MediaPipe Web |
| Account and platform | Supabase Auth, PostgreSQL, and additional secure backend functions if necessary |
| Payment | Provider candidates including Midtrans or Xendit, pending validation |
| Hosting and distribution | Cloudflare Pages and GitHub Releases candidates |
| Testing and automation | Pytest, Playwright, GitHub Actions, manual hardware and usability tests |

The intended repository strategy is public core desktop code, public marketing website code, and private commercial components. Premium modules may be integrated during official distribution builds. Licensing and dependency redistribution obligations must be reviewed before selecting a final open-core license. Public code must never contain production credentials, private customer data, or restricted premium source.

## 15. Success metrics

| Metric | Initial target | When evaluated |
| --- | --- | --- |
| Core feature success | At least 9 successful intentional executions out of 10 per supported gesture in the initial controlled scenario; improve using broader testing. | Prototype and beta |
| Safe recovery | 100% pass for required stop, tracking loss, and held-input release cases in the release test suite. | Every release |
| Onboarding completion | At least 4 of 5 initial trial users complete selected onboarding and first-use tasks without developer intervention. | Beta pilot |
| Presentation usefulness | At least 4 of 5 suitable pilot users successfully advance and return slides, including a stop/resume task. | Beta pilot |
| Installation usability | Verified clean install and uninstall on the documented supported Windows configurations. | Public beta |
| Market validation | Gather actionable feedback from an initial group of prospective users and identify recurring use cases. | Research and beta |
| Monetization validation | Collect willingness-to-pay responses and evaluate realistic transaction costs before activating payment. | Before commercial release |

These are initial validation goals, not claims about current users, revenue, accuracy, or commercial demand. Pilot findings must report the participant count, method, limitations, and observed problems.

## 16. Risks and mitigations

| Risk | Potential impact | Mitigation |
| --- | --- | --- |
| Accidental gesture execution | Unintended mouse/keyboard actions. | Default paused state, stabilization, mode gating, tracking-loss recovery, hotkey stop, and negative testing. |
| Lighting, occlusion, or webcam quality | Reduced recognition reliability. | Calibration, confidence thresholding, preview feedback, documented operating conditions, and diverse tests. |
| Integrated GPU and CPU limits | High resource consumption or latency. | CPU-first lightweight models, small input resolutions where justified, frame scheduling, and profiling. |
| Continuous gesture fatigue | Poor usability over time. | Short intentional gestures, configurable thresholds, task-specific modes, and observed user feedback. |
| Application incompatibility | Specific shortcuts or media commands fail. | Document tested application versions and supported actions, with safe fallback behavior. |
| Dataset bias or insufficient diversity | Unreliable results for new users. | Consented diverse samples, held-out participant tests, per-class results, and unknown rejection. |
| Webcam privacy concerns | Reduced trust and possible exposure. | Local processing, explicit camera control, no routine frame recording/upload, and opt-in research data. |
| Unsigned Windows installer | Security warnings and reduced download trust. | Clear beta disclosure, checksum, transparent release history, review signing options before commercial release. |
| Free-tier quota or transaction costs | Deployment or monetization feasibility issues. | Monitor service usage, estimate transaction costs, and review paid alternatives only after validation. |
| Subscription evasion or duplicate payment events | Revenue or entitlement inconsistency. | Verified server-side payments, idempotent processing, bounded signed entitlements, and reconciliation. |
| Third-party license restrictions | Distribution or commercial issues. | Review actual dependency and model licenses before finalizing packaging and license strategy. |
| Name or brand conflict | Rebranding or unavailable handles. | Check product names, domain/handle availability, and relevant registrations during market research. |
| Solo development and scope growth | Delayed delivery or reduced quality. | Release gates, explicit priorities, narrow P1 scope, and deferred experimental features. |

## 17. Release acceptance gates

### Prototype gate

- Webcam and hand landmarks work on the reference laptop.
- At least one controlled gesture produces the intended action after explicit activation.
- Unknown input, disabled control, and tracking loss do not continue dispatching actions.
- Emergency stop and resource cleanup are demonstrated.
- Basic FPS, latency, CPU, and memory measurements are recorded.

### Public beta gate

- All P1 functional requirements pass their release acceptance tests or any non-critical limitations are explicitly disclosed and the affected capability is removed from advertised scope.
- Core control and safety tests pass, including intentional and unintended movement, tracking loss, camera failure, repeated action, and recovery scenarios.
- The app passes a four-hour stability test with no critical safety failure. Quality target deviations are measured, reviewed, and documented with an improvement plan.
- A clean Windows 11 installation, offline core usage, uninstall, and release integrity check are verified.
- The marketing website and interactive webcam demo are deployed and tested. Installer, requirements, privacy guidance, troubleshooting, and feedback instructions are available.
- Initial external usability testing has been completed and critical problems resolved.
- Distribution and dependency license review is completed for the shipped artifacts.

### Commercial gate

- Public beta core remains stable and advertised Pro features are demonstrably available.
- Account, authorization, payment, duplicate-event handling, expiry, renewal, and offline entitlement scenarios pass controlled end-to-end tests, including provider test mode before live payment use.
- Confirmed provider requirements, fees, settlement, refund/support procedures, subscription terms, privacy handling, and operational security are reviewed.
- Plans, actual prices, included features, and validity dates are clear to users before checkout.
- Production configuration, monitoring, recovery, customer support, and release processes are ready.
- No critical unresolved security, payment-integrity, or unintended-input defects remain.

## 18. Development roadmap

| Phase | Deliverable | Release relationship |
| --- | --- | --- |
| 0 | Product discovery and approved scope | Completed |
| 1 | Product Requirements Document | Current baseline |
| 2 | Market research, competitor comparison, user validation, brand checks | Refine requirements |
| 3 | System architecture, interaction logic, data model, technology decisions | Design |
| 4 | UI/UX, gesture vocabulary, wireframes and prototypes | Design |
| 5 | Environment setup, repository, CI baseline | Implementation foundation |
| 6–10 | Camera, landmarks, feature extraction, recognition, smoothing, safe Windows controller | Prototype |
| 11–16 | Desktop UI, modes, settings, profiles, optional gesture capture and training work | MVP and advanced capability development |
| 17–22 | Functional and AI evaluation, optimization, security, installer and controlled beta testing | Beta preparation |
| 23–27 | Website, interactive demo, documentation, hosting and public beta | Public beta release |
| 28–33 | Authentication, subscription, payment, entitlement, administration, commercial release tests | Commercial release |
| 34–35 | Marketing, feedback, support, maintenance and future releases | Ongoing |

### Future feature backlog

Potential later work includes horizontal scrolling, zoom, window management, application launching, screenshots, virtual keyboard, air drawing, two-hand recognition, advanced custom training, smart profiles, macros, multi-monitor support, optional analytics, updates, stream-oriented profiles, and personalization. Prioritize these using market feedback and technical evidence.

Experimental work includes face or eye tracking, voice control, gesture prediction, gaming/streamer integrations, enhanced accessibility-oriented interaction, a plugin system, and gesture sharing. Each requires feasibility validation before it becomes a release commitment. Mobile, additional desktop operating systems, and international expansion are outside the current project scope.

## 19. Open decisions for subsequent phases

| Decision | Status | Resolution phase |
| --- | --- | --- |
| KlikAngin brand availability | Working name selected on December 22, 2026 after preliminary screening. PANDI RDAP returned 404 for klikangin.id; trademark, registrar availability, and final brand clearance remain unverified. | Before public branding and commercial release |
| Initial audience needs and willingness to pay | Hypotheses require evidence. | Market research and beta |
| Exact gesture vocabulary and action mapping | Examples exist; final mapping requires usability testing. | Architecture and UI/UX |
| Minimum device requirements and supported applications | Development reference known; minimum hardware unverified. | Prototype and testing |
| Dependency versions, packaging, and license strategy | Candidates selected. | Architecture and setup |
| Custom-training model architecture, dataset size, and quality thresholds | Initial approach and targets defined. | AI design and evaluation |
| Pricing, 30/90-day vs calendar-month periods, payment provider, and offline entitlement window | Draft business rules. | Research and commercial design |
| Beta installer signing and official distribution | Candidate approach; distribution risks require review. | Packaging and release |

## 20. Document control

Maintain this document in the main project repository at `docs/PRD.md` after repository setup. Track later revisions through version control. Requirements should be updated when market research, technical feasibility, usability testing, or commercial constraints provide new evidence. Keep requirement identifiers stable where possible and document changes to acceptance criteria and release scope.

Version 1.1 records the agreed product-name change to KlikAngin and the preliminary brand screening outcome. Existing product scope, features, technical candidates, and subscription assumptions remain unchanged. The initial baseline authorizes research and design work. It does not assert that KlikAngin has been implemented, tested, deployed, or commercially validated.
