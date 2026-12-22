# KlikAngin — Market Research and Competitive Analysis

| Field | Value |
| --- | --- |
| Document version | 1.1 |
| Research date | December 21, 2026 |
| Revision and brand screening date | December 22, 2026 |
| Product | KlikAngin — AI Motion Controller |
| Product owner | Johannes Christian Pratama Sitorus |
| Market | Indonesia |
| Platform | Windows 11 desktop, marketing website, interactive browser demo |
| Related document | `docs/PRD.md` (v1.1) |
| Status | Desk research completed; primary user validation and definitive brand clearance pending |

## 1. Executive summary

Publicly available evidence confirms that webcam-based computer interaction is an existing software category. Competing products already provide pointer control, presentation navigation, media controls, local inference, configurable shortcuts, and in some cases user-recorded hand poses. These capabilities establish technical precedent, while limiting the novelty of a general gesture controller.

KlikAngin should initially target Indonesian students and educators who present regularly, with general Windows users as a secondary audience. The recommended product proposition combines a permanently usable Free tier, dependable presentation and pointer modes, Indonesian and English interfaces, local camera processing, clear safety controls, a browser-based demonstration, and optional personalized Pro features. Superior reliability and convenient onboarding must be demonstrated through actual tests.

The proposed prepaid Pro subscriptions remain viable hypotheses for testing. Existing free and one-time-purchase alternatives create a material risk that users will decline recurring payment for basic actions. The commercial launch should follow evidence of feature demand and validated payment-provider eligibility, pricing, and operating costs.

## 2. Method and limitations

The research examined public product websites and developer-maintained repositories, government statistics, official payment-provider documentation, hosting and distribution documentation, and preliminary name/domain checks. Sources are listed in Section 14. Features reflect publicly described capabilities and have not been independently tested. Undocumented features or prices are marked accordingly.

No user interviews, product usage telemetry, software installation tests, live payments, or sales took place during this research. The results do not establish actual demand, obtainable market size, conversion rates, willingness to pay, trademark ownership, or technical superiority. The primary research plan in Section 9 addresses these gaps.

## 3. Indonesian market context

According to a Kemdiktisaintek publication referencing April 2026 BPS/PDDikti data, Indonesia had 4,303 higher education institutions and approximately 10.75 million students. [S01] BPS reported that 18.52% of Indonesian households owned or controlled a computer in 2024. [S02]

These figures provide useful context, but neither defines KlikAngin's addressable customer base. A potential customer needs a compatible Windows 11 device, a suitable webcam, a task that benefits from gesture control, and sufficient interest to install the software. The student count and household computer-ownership percentage refer to different populations and must not be multiplied to estimate market size.

### Market segmentation

| Segment | Representative need | Initial relevance | Recommended acquisition channel |
| --- | --- | --- | --- |
| University students | Slide navigation during assignments, seminars, and thesis discussions | Primary | Campus peers, student organizations, classroom demonstrations |
| Lecturers and educators | Presentation navigation and media control during teaching | Primary | Educator feedback, demonstrations, academic communities |
| Office users | Meetings, training, and presentation convenience | Secondary | LinkedIn, professional communities, tutorials |
| General PC users | Hands-free media and pointer interaction | Secondary | Product website, short demo videos, organic search |
| Creators and shortcut-heavy users | Configurable shortcuts and application-specific mappings | Later premium segment | Developer communities and creator tutorials |

### Initial market boundaries

- Beachhead users are volunteers at Institut Teknologi Del and nearby student or educator communities.
- The initial public market remains Indonesia. The product interface supports Indonesian and English.
- Compatible Windows 11 devices and functioning webcams are essential eligibility criteria.
- No nationwide sales forecast is defensible until actual distribution, compatibility, retention, and conversion evidence is collected.

The initial funnel will measure reachable qualified people, downloads, successful installation, activation, completion of the first task, repeat use, and paid conversion separately. This provides a defensible bottom-up basis for future sizing.

## 4. Competitive analysis

### Direct competitors

| Product | Publicly described capabilities | Price or access observed | Key implication for KlikAngin |
| --- | --- | --- | --- |
| [Airwave Pro](https://getjotech.com/apps/airwave-pro) [S03] | Windows webcam control, ten gestures, media/presentation/reading profiles, custom shortcuts, application-specific rules, confirmation feedback, local processing and practice mode. | One-time purchase with a one-day trial; amount was not confirmed. | Closest documented commercial competitor for presentation and media control. Profile support and false-trigger prevention are established expectations. |
| [NonMouse](https://nonmouse.com/) [S04] | Webcam pointer control, local video processing, global hotkey, Windows/macOS downloads and keyboard coexistence. | Download links and optional project support; no required purchase price was identified on the reviewed page. | Basic cursor control and local inference already exist in an accessible alternative. Pointer quality and comfort are critical. |
| [GesturePresent](https://hussaynzaidi.itch.io/gesturepresent) [S05] | Focused Windows slide navigation through hand rotation, local webcam use and no account requirement. | USD 9 minimum one-time price as displayed. | Presentation-only software can deliver a narrow value proposition. Low-priced Free presentation controls may attract users, but Pro must add recurring value. |
| [Chirodex](https://www.virtuoturing.eu/chirodex.html) [S06] | Windows PowerPoint navigation, live annotations, local computer vision, and professional presentation use. | Free demo release; no commercial price established. | Annotation is a potential later differentiator, yet it already exists elsewhere. Documented lighting and background limitations are important to user trust. |
| [Hand Gesture Control](https://github.com/Agni-glitch/HandGestureSoftware) [S07] | Webcam-based pointer/click actions, media, apps and websites, foreground-app rules, practice mode, selectable and recorded custom poses, local processing after model setup. | Public repository and downloadable Windows build; no subscription price confirmed. | Personalized hand poses and application rules already exist. KlikAngin needs a tested, understandable customization experience and reproducible AI evaluation. |
| [Gesture Controller](https://github.com/amanprajapati5/Gesture-Controller) [S08] | Python-based webcam interaction for slides and media, app detection on Windows and configurable gesture-to-key mapping. | Public repository; no commercial price confirmed. | Free implementations reduce the defensibility of the core implementation alone. Packaging, support, safety, and experience matter. |

### Indirect competitors and substitutes

| Alternative | Strength | Product implication |
| --- | --- | --- |
| Physical presentation clicker | Familiar, tactile, deliberate controls and established presentation workflow. | Compare reliability, setup time, and user comfort during a real presentation. |
| Keyboard and mouse | Already available, predictable and precise. | KlikAngin should coexist with conventional inputs and allow instant pause. |
| [GestureSign](https://gesturesign.win/) [S09] | Free Windows gesture automation for drawn touch, pen, and mouse gestures with various OS commands. | Shortcut automation has existing substitutes even without webcam recognition. |
| Built-in application keyboard shortcuts | No additional software or subscription required. | KlikAngin should simplify meaningful workflows that benefit from touchless use. |

No competitor has been independently benchmarked. A missing feature in public documentation is insufficient evidence that a product lacks it. The research does not support claims of being the first, fastest, most accurate, or only customizable webcam controller.

## 5. Product positioning and value proposition

### Recommended positioning

KlikAngin is a Windows 11 gesture controller designed for Indonesian presentations and everyday computer interaction, providing a Free local-first experience and optional personalized Pro controls.

| Proposed product strength | Evidence from competitor review | Validation needed |
| --- | --- | --- |
| Indonesian-first onboarding, instructions, and support | Reviewed commercial competitor Airwave Pro lists English and Arabic; this is evidence of an opportunity for local usability, not a market-wide claim. | Observe Indonesian users completing setup and calibrating independently. |
| Permanent access to essential controls without an account | Free/public alternatives exist, while Airwave Pro advertises a trial and one-time purchase. | Determine whether Free onboarding and installation create meaningful adoption. |
| Interactive website demo | Offers a low-commitment path to experience the technology before download. | Measure demo starts, completions, and subsequent downloads. |
| Intentional, reliable control | Competitors already implement practice modes, hold confirmation, or hotkeys. | Compare accidental-input rate, stop/recovery, task success, and user comfort. |
| Personalized gesture training with understandable evaluation | A competitor already offers recorded poses. | Differentiate through tested calibration, rejection, repeatability, conflict feedback, and safe action mapping. |
| Flexible short-term Pro access in IDR | One-time-purchase and free alternatives present a challenge to subscriptions. | Test whether 14/30/90-day access fits student presentation schedules and whether premium capabilities justify payment. |

### Suggested messaging for public promotion

Primary Indonesian message: "Kendalikan presentasi dan komputer Windows dengan gerakan tangan melalui webcam."

Supporting message: "Coba demonstrasi langsung di browser, unduh aplikasinya, dan gunakan kontrol dasar tanpa akun."

Retain the tagline "Control Beyond Touch" as a working brand element. Use actual measured capability, camera requirements, limitations, and a recording of the working product in promotional material. Do not promote hypothetical features as implemented.

## 6. SWOT analysis

| Strengths | Weaknesses |
| --- | --- |
| Local inference reduces the need for continuous paid cloud inference. | Gesture accuracy, distance, lighting, camera availability, fatigue, and input errors remain unmeasured. |
| Focus on Windows 11 and Indonesia reduces scope. | Solo-developer time and budget limit testing breadth and support capacity. |
| Free usage without an account and a website demo reduce early adoption friction. | Many basic functions have free substitutes, reducing willingness to pay. |
| Open core supports transparent development and portfolio credibility. | Distributable premium client code cannot be assumed to be immune to reverse engineering or modification. |

| Opportunities | Threats |
| --- | --- |
| Campus trials offer accessible early user feedback and demonstrations. | Direct competitors already offer many planned features, including custom poses and profiles. |
| Indonesian language and student-focused guidance may improve onboarding. | Users may prefer familiar physical clickers, mouse controls, or one-time-purchase apps. |
| Short-term Pro pricing may fit occasional student tasks. | Accidental commands during presentations may quickly undermine trust. |
| Organic social media and a browser demo can create a low-cost acquisition funnel. | Brand conflict, unsigned installer warnings, merchant onboarding restrictions, and free-tier changes may disrupt launch. |

## 7. Monetization and payment feasibility

### Pricing hypothesis

| Plan | Proposed duration | Proposed price |
| --- | --- | ---: |
| Free | Ongoing | IDR 0 |
| Pro Starter | 14 days | IDR 9,000 |
| Pro Monthly | 30 days (proposed) | IDR 15,000 |
| Pro Quarterly | 90 days (proposed) | IDR 39,000 |

The quarterly plan is IDR 6,000 cheaper than three monthly purchases, assuming equivalent 30-day validity periods. Pro plans offer the same available premium features during their validity. The Free tier remains useful without login. These prices and exact monthly durations are draft proposals from the PRD.

Because presentation, media and mouse functionality exists in free alternatives, users need a practical reason to pay. Proposed commercial value includes verified custom gestures, configurable profiles, advanced shortcuts and macros, and other useful implemented Pro workflows. Do not artificially reduce Free safety controls. Test demand for these capabilities before prioritizing a large premium feature set.

### Payment-provider comparison

| Provider | Relevant findings | Recommendation |
| --- | --- | --- |
| Midtrans | Official documentation lists individual domestic merchants and requires owner identification and NPWP. It also provides a payment sandbox. Its public pricing lists IDR 4,000 for virtual accounts and 0.7% for regular QRIS, while warning that digital-product categories may have different fees. [S10–S13] | First candidate for later sandbox testing, subject to confirming digital-software merchant eligibility, actual fees, settlement, terms, and documentation. |
| Xendit | The English-language help article updated November 17, 2026 states that individual businesses are currently not accommodated for account creation and recommends a recognized legal entity. [S14] | Defer while operating individually unless current onboarding rules change or the business becomes eligible. |

### Illustrative fee comparison

The following calculation uses Midtrans's public example rates of 0.7% QRIS for regular merchants and IDR 4,000 virtual account fees. It excludes taxes on fees, refunds, chargebacks, additional category-specific charges, settlement costs, operational expenses, and any other applicable costs. KlikAngin's actual digital-product merchant rates have not been confirmed.

| Price | Example QRIS fee (0.7%) | Amount after example QRIS fee | Example VA fee | VA fee as share of price |
| ---: | ---: | ---: | ---: | ---: |
| IDR 9,000 | IDR 63 | IDR 8,937 | IDR 4,000 | 44.4% |
| IDR 15,000 | IDR 105 | IDR 14,895 | IDR 4,000 | 26.7% |
| IDR 39,000 | IDR 273 | IDR 38,727 | IDR 4,000 | 10.3% |

Percentage-based methods could be substantially more suitable for low-value paid plans than a fixed-fee method if the provider confirms favorable merchant-specific rates. Prioritize evaluating QRIS checkout and compare actual net receipts before offering real payments. Keep payment-provider integration behind a backend abstraction, use test mode first, and verify production eligibility and terms before launch.

## 8. Brand and domain screening

### Historical naming decisions

The project used two preliminary working names during discovery. Both were reconsidered after direct checks revealed existing software brands.

| Former candidate | Observed evidence | Decision |
| --- | --- | --- |
| Gestora | A software platform at mygestora.com uses the name for operational intelligence. A separate GestoraPOS product also appears on Google Play. [S15–S16] | Rejected because of identical or similar software branding. |
| Gestora domain screening | The PANDI registry returned RDAP 404 for gestora.id on December 21, 2026. The .com and Pages subdomain status remained unverified. [S17] | Historical evidence only; this name is no longer the project's working identity. |
| TanganIn | Direct inspection of tanganin.id revealed an active Indonesian business-software product using the name Tanganin for online booking, WhatsApp automation, and AI. Its PANDI RDAP record returned HTTP 200 with active registration. [S21–S22] | Rejected to reduce potential software-brand confusion. |

### Selected working name — KlikAngin

The product owner selected KlikAngin on December 22, 2026. The name combines the Indonesian words klik (click) and angin (air), playfully describing clicking or controlling a computer through mid-air hand gestures. The spelling KlikAngin is the display brand; use klikangin for lowercase repository slugs, package namespaces where appropriate, and domain candidates.

| Item | Current finding on December 22, 2026 | Assessment |
| --- | --- | --- |
| Exact name KlikAngin | Preliminary exact-name web searches returned no indexed results. | Favorable initial screen, not proof that no competing business or similar name exists. |
| klikangin.id | Official PANDI WHOIS displayed the name as unregistered, and its RDAP endpoint returned HTTP 404. [S23] | Promising initial domain candidate; registrar availability, registration eligibility, price, and reservation status remain subject to confirmation. |
| klikangin.com | Registration status not verified. | Alternative domain candidate only. |
| klikangin.pages.dev | Availability has not been tested in a Cloudflare account. | Candidate free hosting subdomain only. |
| Indonesian trademark database | DJKI provides PDKI for registered and pending marks. Direct access to the registry was blocked during research. [S18] | Formal trademark clearance and checks for similar pronunciations and related software/service categories remain unresolved. |

Retain KlikAngin as the working product identity and the existing tagline "Control Beyond Touch". The playful Indonesian promotional line "Angin doang, klik beneran." is an optional messaging candidate and should be evaluated with users. All core technical and business requirements remain unchanged.

Before committing to a public commercial brand, paid domain, or trademark registration, verify the selected domain with an accredited registrar and complete an appropriate search of relevant exact and similar marks. Seek qualified review if a material conflict appears. No domain has been purchased or reserved and no trademark application has been filed.

## 9. Primary market validation plan

### Research design

| Activity | Recommended initial sample | Objective | Timing |
| --- | --- | --- | --- |
| Short survey | 20–30 qualified respondents, including students, educators and general Windows users. | Identify relevant tasks, current controls, concerns, willingness to try, and price sensitivity. | During design |
| Semi-structured interviews | 5–8 likely users with actual presentation or media tasks. | Understand real behavior, frequency, existing alternatives, and obstacles. | During design |
| Prototype usability pilot | At least 5 users; expand where practical. | Measure first-use onboarding, slide commands, safety and recovery. | After prototype |
| Beta pilot | Expand to multiple devices, lighting conditions and user profiles. | Examine task success, repeat use, comfort and reliability. | Before public beta |

The sample is a convenience pilot and is not representative of all Indonesians. Recruit through existing campus contacts with voluntary participation. Avoid collecting unnecessary names, contact details, or camera recordings. Obtain separate consent for any data used in AI training.

### Copy-ready research questionnaire (Indonesian)

The following question set can be transferred into a survey tool when recruitment begins. Show the copy-neutral product concept only after asking about existing problems to reduce leading questions.

1. Apa peran utama Anda? (Mahasiswa, dosen/guru, pekerja, pengguna umum, lainnya.)
2. Apakah Anda memiliki atau rutin menggunakan komputer Windows 11? (Ya, tidak, tidak yakin.)
3. Apakah perangkat tersebut memiliki webcam yang berfungsi? (Ya, tidak, tidak yakin.)
4. Seberapa sering Anda melakukan presentasi menggunakan komputer dalam satu bulan terakhir? (Tidak pernah, 1 kali, 2–3 kali, 4 kali atau lebih.)
5. Bagaimana cara Anda biasanya mengganti slide atau mengontrol media? (Keyboard, mouse, clicker, bantuan orang lain, lainnya.)
6. Ceritakan pengalaman terakhir ketika cara tersebut terasa merepotkan atau mengganggu kegiatan Anda. Jika tidak ada kendala, tuliskan tidak ada.
7. Seberapa besar kendala itu memengaruhi aktivitas Anda? (Tidak mengganggu sampai sangat mengganggu, skala 1–5.)
8. Jika aplikasi opsional dapat mengenali gerakan tangan melalui webcam dan menjalankan perintah Windows, tugas apa yang paling ingin Anda coba? (Presentasi, kursor, klik, kontrol media, volume, shortcut, tidak tertarik, lainnya.)
9. Apa kekhawatiran utama Anda saat menggunakan aplikasi seperti ini? (Akurasi, performa, privasi kamera, gerakan tidak sengaja, kelelahan tangan, instalasi, lainnya.)
10. Apakah Anda bersedia mencoba versi dasar secara gratis tanpa membuat akun? (Ya, mungkin, tidak.)
11. Fitur tambahan manakah yang akan memberi manfaat nyata jika berfungsi dengan baik? (Custom gesture, profil aplikasi, macro/shortcut lanjutan, air drawing, multi-monitor, tidak ada, lainnya.)
12. Jika versi dasar tetap gratis, apakah Anda akan mempertimbangkan membayar untuk fitur tambahan yang benar-benar Anda gunakan? (Ya, mungkin, tidak.)
13. Pilihan akses premium mana yang menurut Anda paling sesuai? (14 hari Rp9.000, 30 hari Rp15.000, 90 hari Rp39.000, pembayaran sekali seumur hidup jika tersedia, hanya versi gratis, tidak tertarik.)
14. Berapa total maksimum yang bersedia Anda bayar untuk fitur tambahan yang Anda inginkan, dan mengapa? (Jawaban terbuka, boleh Rp0.)
15. Apa yang akan membuat Anda berhenti menggunakan aplikasi ini? (Jawaban terbuka.)

Do not interpret selecting a price as a purchase commitment. Ask for reasons and compare behavior after users experience the prototype.

### Prototype task protocol

- Start from an installed app with a working camera and an inactive controller.
- Observe completion of onboarding, calibration, recognition practice, and controller activation.
- Ask the participant to advance and return slides in a documented compatible application, pause, resume, and use emergency stop.
- Observe pointer and media tasks separately where supported. Include an idle/non-command scenario and loss-of-tracking recovery.
- Record successful intentional commands, unintended actions, completion time, assistance needed, device and lighting conditions, perceived comfort, and user feedback.
- Keep optional research data consented and minimize identifiable data.

### Preliminary evaluation gates

| Hypothesis | Evidence to collect | Initial decision rule |
| --- | --- | --- |
| Presentation is an important initial use case. | Reported recent tasks and observed difficulties. | Retain presentation-first messaging if it is among the most relevant recurring workflows; revise positioning if other problems are demonstrably stronger. |
| Users can complete the initial workflow. | Completion without developer assistance. | Target at least 4 of the first 5 qualified pilot users, consistent with the PRD. |
| Control is sufficiently safe and dependable for a trial. | Repeated intentional actions, negative scenarios, pause and stop. | Resolve critical unintended-input or stuck-input defects before public beta. Measure and report deviations from quality targets. |
| Premium value exists beyond free controls. | Interview reasoning, actual repeat use of candidate premium capabilities, and price responses. | Proceed with payment development after recurring Pro use cases are supported by evidence. Avoid a mandatory numerical conversion threshold before adequate sample size. |

## 10. Go-to-market strategy

Start with a narrow demonstration of a useful task and expand based on behavior. The acquisition funnel is designed to minimize cost and make the product experience observable.

| Stage | Action | Measurement |
| --- | --- | --- |
| Awareness | Share short Indonesian-language demonstrations and development progress. | Visits from attributable content links. |
| Product interest | Present use cases, requirements and honest limitations on the site. | Relevant landing-page visits and demo starts. |
| Trial | Offer Gesture Playground with explicit camera control and a simple simulated task. | Demo completion and download intent. |
| Activation | Publish installer, checksum, documentation, and onboarding. | Successful voluntary installation and first-task completion. |
| Retention | Collect feedback and improve recurring presentation/media workflows. | Repeat use based on opt-in feedback or consented aggregate metrics. |
| Monetization | Offer confirmed Pro features and prepaid choices after commercial readiness. | Verified paid transactions, renewal and support outcomes. |

In the beta, prioritize campus demonstrations, LinkedIn project updates, GitHub documentation, and short-form video demonstrations. Paid ads are not required for initial validation. Build analytics around minimal data and user consent; avoid collecting camera footage or sensitive input events.

## 11. Hosting, distribution, and budget

Cloudflare Pages documents 500 monthly builds on its Free plan and a maximum size of 25 MiB for an individual static site asset. [S19] GitHub documents a per-release-asset limit below 2 GiB. [S20] A marketing site hosted on Pages can therefore link to a versioned installer asset hosted separately in GitHub Releases, assuming the project qualifies under the applicable service terms and fits quotas. Use a free provider subdomain if available.

| Item | Initial approach | Expected upfront spending |
| --- | --- | ---: |
| Local development and AI | Existing laptop and webcam; validate dependency licenses. | IDR 0 |
| Website hosting | Free Pages project and subdomain, subject to availability and limits. | IDR 0 |
| Beta installer distribution | GitHub Releases with version and checksum. | IDR 0 |
| Payment testing | Provider sandbox at the commercialization phase. | IDR 0 for sandbox transactions |
| Promotion and early validation | Organic channels and voluntary local testing. | IDR 0 planned |
| Custom domain, code signing, commercial services | Defer pending price, eligibility, licensing and launch-readiness confirmation. | Unconfirmed |

The initial planned cash spend is IDR 0 with the existing hardware and selected free-tier assumptions. Ongoing service costs, provider fees, taxes, support, legal/brand review, and signing costs have not been budgeted as zero. Maintain the user's below-IDR-100,000 development budget and review any paid commitment separately.

## 12. Recommended PRD refinements

| PRD reference | Proposed refinement | Reason |
| --- | --- | --- |
| Product scope and personas | Make presentation the primary launch demonstration, while retaining the agreed Free pointer/media MVP. | Strong fit with reachable campus pilot users and a clear task for competitive comparison. |
| FR-SAFE-01/04/05 and FR-APP-02 | Specify a dedicated practice mode with visible recognition and zero OS action dispatch. Include confirmation and cancellation feedback. | Competitors show that safe onboarding and false-trigger prevention are practical product expectations. |
| FR-AI-01 and FR-SAFE-03/06 | Define camera contention, recovery, and release behavior for video calls and other camera users. | Users may need their webcams for other applications; a busy camera must not leave control active. |
| FR-WEB-03/04 | Demonstrate one use case with a simulated slide or button task, explicit camera start/stop, and a non-camera fallback. | A purposeful demo measures activation and builds trust. |
| FR-AI-07/08 and FR-APP-07 | Evaluate custom gestures against baseline alternatives using repeatability, rejection, conflict detection, and explicit practice. | Recorded poses already exist in competing software. |
| FR-BIZ-03/04 and BR-01 | Keep 14-day, 1-month and 3-month prepaid choices as draft plans. Prefer evaluating Midtrans and QRIS first, conditional on approved merchant/pricing terms. | Individual merchant eligibility and low-value transaction fees materially affect feasibility. |
| Risks and release gates | Preserve name-conflict and signing risks. Add unresolved PDKI/domain screening and willingness-to-pay evidence as commercial readiness checks. | Desk research does not clear a brand or validate paid demand. |

These are recommendations for the next design and architecture phases. The existing PRD baseline is left unchanged until requirement revisions are adopted and recorded through version control.

## 13. Phase 2 conclusion

Proceed to system architecture with Windows 11 as the sole native application platform, a separate website for discovery and distribution, and an optional Pro platform built after the Free beta. Design practice mode, safe state management, camera lifecycle, and local data handling early because they directly affect trust and usability.

The desk-research work is complete. Primary market validation, pricing acceptance, merchant-specific fee approval, trademark clearance, and end-user hardware benchmarks remain open. User feedback can refine architecture and priorities without blocking the initial prototype. Public branding and commercial transactions must await the appropriate confirmations.

## 14. Sources

Original sources were consulted on December 21, 2026. Brand-screening sources S21–S23 were consulted on December 22, 2026. Commercial terms and availability are time-sensitive.

| ID | Source |
| --- | --- |
| S01 | [Kemdiktisaintek — FORPIMAWA 2026 and April 2026 education statistics](https://www.dikti.go.id/en/news/article/forpimawa-2026-kampus-harus-kolaborasi-untuk-hadirkan-solusi-masyarakat-dan-pembangunan) |
| S02 | [BPS — Telecommunication Statistics Indonesia 2024](https://www.bps.go.id/id/publication/2025/08/29/beaa2be400eda6ce6c636ef8/telecommunication-statistics-indonesia-2024.html) |
| S03 | [Jotech — Airwave Pro](https://getjotech.com/apps/airwave-pro) |
| S04 | [NonMouse — product overview](https://nonmouse.com/) |
| S05 | [GesturePresent — product listing](https://hussaynzaidi.itch.io/gesturepresent) |
| S06 | [Virtuo Turing — Chirodex](https://www.virtuoturing.eu/chirodex.html) |
| S07 | [Agni-glitch — Hand Gesture Control](https://github.com/Agni-glitch/HandGestureSoftware) |
| S08 | [Aman Prajapati — Gesture Controller](https://github.com/amanprajapati5/Gesture-Controller) |
| S09 | [GestureSign — official product site](https://gesturesign.win/) |
| S10 | [Midtrans — pricing](https://midtrans.com/id/biaya) |
| S11 | [Midtrans — QRIS transaction fees](https://docs.midtrans.com/docs/berapa-biaya-transaksi-untuk-qris) |
| S12 | [Midtrans — required merchant registration documents](https://docs.midtrans.com/docs/apa-saja-dokumen-legalitas-yang-diperlukan-untuk-registrasi-akun-midtrans) |
| S13 | [Midtrans — payment sandbox](https://docs.midtrans.com/docs/testing-payment-on-sandbox) |
| S14 | [Xendit — individual business eligibility](https://help.xendit.co/hc/en-us/articles/360035083911-Can-Individual-businesses-use-Xendit-s-services) |
| S15 | [Gestora — operational insights platform](https://mygestora.com/) |
| S16 | [Google Play — GestoraPOS](https://play.google.com/store/apps/details?id=com.gestora_pos) |
| S17 | [PANDI — WHOIS query for gestora.id](https://pandi.id/whois/gestora.id), [official RDAP query](https://rdap.pandi.id/rdap/domain/gestora.id) (browser observation) |
| S18 | [DJKI — trademark publication FAQ](https://dgip.go.id/faq/daftar-faq/merek/Merek-Publikasi), [PDKI registry](https://pdki-indonesia.dgip.go.id/) (direct access blocked during the research) |
| S19 | [Cloudflare Pages — platform limits](https://developers.cloudflare.com/pages/platform/limits/) |
| S20 | [GitHub Docs — about releases and asset limits](https://docs.github.com/en/repositories/releasing-projects-on-github/about-releases) |
| S21 | [Tanganin — active Indonesian business-software website](https://tanganin.id/) (direct browser observation) |
| S22 | [PANDI — RDAP record for tanganin.id](https://rdap.pandi.id/rdap/domain/tanganin.id) (HTTP 200 and active status observed) |
| S23 | [PANDI — WHOIS query for klikangin.id](https://pandi.id/whois/klikangin.id), [official RDAP query](https://rdap.pandi.id/rdap/domain/klikangin.id) (HTTP 404 observed) |

## 15. Document control

Store this report at `docs/MARKET_RESEARCH.md` in the project repository after setup. Version 1.1 records the product-name decision on December 22, 2026 and preserves the historical evidence explaining why earlier names were rejected. Preserve the research date, source URLs, unresolved questions, and distinction between verified public evidence and hypotheses. Add primary research results and update the findings as evidence becomes available.
