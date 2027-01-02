# Everything Remote Job — ERJ Website

This repository contains the current **Everything Remote Job (ERJ) website** at **everythingremotejob.com**.

This repository is the current website source, not a changelog. This README describes only the website and commercial structure represented by the files currently present.

## Business

**Everything Remote Job** is a career-outcomes company operated by **Business Play Limited**.

- Brand: Everything Remote Job
- Tagline: **Work Beyond Borders.**
- Primary domain: **everythingremotejob.com**
- Official WhatsApp line: **+234 803 292 5957**
- Core method: **The Five-Finger Model — Capacity · Supply · Representation · Aim · Conversion**
- Primary conversion instruction: **Find the problem. Fix it.**

The public website combines free diagnostic resources, a book, self-paced learning, live training, done-for-you job application services and private 1:1 support.

### One official line

**+234 803 292 5957** is the official ERJ line. It appears on every public page, in the diagnostic PDF, and in every template.

A separate founder personal line exists for direct conversation. It must never be printed on a published page, in a job post template, or in any asset that scales.

## The Five-Finger Model

Every diagnostic surface, product page and piece of routing copy on this site runs on five parts, tested in this order. Capacity is first.

| # | Part | The line used on the site |
|---|------|---------------------------|
| 01 | **Capacity** | You can't be hired for work you can't yet do. |
| 02 | **Supply** | You can't apply for a job you never saw. |
| 03 | **Representation** | If your CV can't be read, you were never really in the running. |
| 04 | **Aim** | Applying everywhere isn't the same as applying where you'd get hired. |
| 05 | **Conversion** | Interviews don't pay you. A signed offer does. |

The teaching metaphor is a hand — thumb Capacity through to little finger Conversion. The finger assignment is a design convention only and does not rank the parts.

Diagnose the earliest evidenced constraint. Ties resolve upstream. A person may have more than one gap; record the others rather than forcing a single answer.

**Any surface still describing a four-part model is out of date and must be corrected, not left in place.**

## Current first-contact journey

Cold or uncertain visitors should not be asked to choose among ERJ products first. The current acquisition path is:

1. **Your Starting Line** — `starthere.html` is the default cold-traffic destination for social posts, ads, QR codes, generic learn-more links and first-contact campaigns.
2. **Find the problem** — the free five-part diagnostic at `/diagnose/` identifies the earliest failing point and returns a branded PDF report. The result page says the diagnosis and the Launchpad are free and that personal help is paid, from ₦30,000.
3. **Free first action** — the visitor receives a useful next move before any paid recommendation.
4. **The Launchpad** — `/masterclass/`, free every Saturday at 4:00 PM WAT on WhatsApp, where CVs are audited live; people who cannot make it are sent to the free CV Scan, diagnosis and Capacity Audit. There is no free CV review on WhatsApp: the WhatsApp buttons on the public pages say personal help is paid (`messages.paidHelp`). Every job on the board, the diagnosis result and its PDF send people here. A private AUDIT is no longer free: it is a feature for Foundation Training participants and every programme above it.
   The CV Scan's WhatsApp messages (`scanHelp`, `scanChoose` in `erj-config.js`) end by asking if the person is ready to pay now, ready to pay in parts (Foundation Training only), or wants to do it alone for now.
5. **Correct ERJ door** — only after diagnosis should the smallest suitable paid route be introduced.
6. **Register / payment** — `register.html` supports a decision already made. It is not the default first-contact page.

The homepage remains the institutional ERJ ecosystem and leads with the main promise, not the diagnostic. Its order is: promise → founder welcome → proof, the Five-Finger Model, free resources and paid routes → story, pledge and FAQs → the diagnosis block ("Still unsure where to start?") → the cohort timer and enrolment. A small Free Diagnosis button stays in the opening screen for visitors ready to act immediately.

## Current Cohort 14 campaign

- **Enrolment opened:** Monday, 30 November 2026 (the previous cohort's enrolment closed Sunday 29 November and it began on Monday 30 November)
- **Enrolment closes:** Sunday, 3 January 2027 · 8:00 PM WAT
- **Cohort 14 begins:** Monday, 4 January 2027 · 8:00 PM WAT
- **Foundation Training fee:** ₦250,000

### Next: Cohort 15 (in `cohort.upcoming`)

- **Early bird (instalment window) closes:** Sunday, 24 January 2027 · ₦100,000 holds a seat until then (any amount until Saturday 2 January); full payment after
- **Enrolment closes:** Sunday, 31 January 2027 · 8:00 PM WAT
- **Cohort 15 begins:** Monday, 1 February 2027 · 8:00 PM WAT
- **Fee:** ₦250,000 (unchanged)

### After that: Cohorts 16 and 17 (in `cohort.upcoming`)

- **Cohort 16:** early bird to Sunday, 21 February 2027 · enrolment closes Sunday, 28 February, 8:00 PM WAT · begins Monday, 1 March 2027, 8:00 PM WAT
- **Cohort 17:** early bird to Sunday, 21 March 2027 · enrolment closes Sunday, 28 March, 8:00 PM WAT · begins Monday, 29 March 2027, 8:00 PM WAT. Only the blog names it so far.

The blog has one post scheduled for every day up to 23 March 2027. Each points to the cohort that is open on its date.

The countdowns on the home page, the store and the Foundation Training page count down to 3 January 2027. When Cohort 14 closes, promote the next cohort in canon (`cohort.number`, or `cohort.upcoming` while it is still ahead) and update the pages that name it.

Class access runs from the owner's private "ERJ Students" Google Sheet: Paystack payers are added by its script, bank-transfer payers are typed in by name and email. The script tells the server who has access and emails each person a random personal code. Codes are stored only as a hash and are never written in this repo or in the sheet.

### Instalment route

`earlybird.html` carries the instalment route for Foundation Training. It **changes the payment timing, not the price** — the fee remains ₦250,000 either way.

The Cohort 14 instalment window runs from 30 November to Saturday 19 December 2026, 11:59 PM WAT (`instalmentWindowCloses` in canon). Any amount paid by then holds a seat, and the balance can be paid in instalments until enrolment closes on Sunday 3 January 2027, 8:00 PM WAT. Balances close at that gate, the Sunday before the Monday class, for every cohort. Refunds are after Stage 1, before Stage 2 begins: what was paid, minus ₦70,000 for Stage 1. After the window, new seats are full payment only.

Any page still advertising an open instalment window after that date is stale and must be corrected.

> **Note for future cohorts:** the seat reservation fee used by an earlier cohort has been retired. Do not bring it back.

## The store — what is on sale (until 22 March 2027)

Only **Remote Job Foundation Training** (₦250,000), **CV Fix** (₦30,000) and **The Job Hunter** (One Hunt ₦65,000, Hunt Month ₦120,000) are on sale (`canon.onSale`). Every other product below is off the public site: no menu, card, blog post or footer names it. Nothing was redesigned or deleted. Each product page is unchanged at its own address, and the original shop is at `register-full.html`; send those links by hand when a product suits someone. They carry `noindex`, are not in `sitemap.xml`, and anyone holding a link can still open and buy.

The whole site as it stood is on the branch `original-site-2026-12-22`. To bring a product back: put its card in `register.html`, its line in `erj-nav.js` and its id in `canon.onSale`, switch its page back to `index,follow` and add it to `sitemap.xml`. Nine blog posts written about these products are unlisted the same way; their entries are in that branch's `blog.html`.

- **Retired:** the Placement Engine and the Dream Job Offer. ERJ prepares applications and LinkedIn drafts; the buyer submits and edits. `/jobapplication/` sends visitors to `/jobhunter/`.
- **Job Hunter credit:** the full ₦65,000 (One Hunt) comes off Foundation Training when the buyer joins within 30 days.
- **CV Fix credit:** the full ₦30,000 comes off Foundation Training when the buyer joins within 7 days. At most 10 CV Fixes a month.
- **Proof line:** the site states how many people were trained (462+). It states no placed count unless a list of names backs it.

## The full catalogue — seventeen doors

This is the full catalogue, shown at `register-full.html`.


`register-full.html` presents the full catalogue with a basket, in three groups: **DIY — Do It Yourself** (the books, The CV Engine, the Self-Learn Pack, Mentorine Year Partner), **DWY — Done With You** (the live Foundation Training courses, Stages 1–4 individually or all four together, the Interview Sprint, and the Inner Circle 1:1) and **DFY — Done For You** (The Job Hunter, CV Fix, the Placement Engine and Get Your Dream Job Offer). A buyer can add several items or buy any one outright. Every price is a one-time payment unless the product states otherwise.

| Door | Price | Part addressed |
|------|-------|----------------|
| Google Search: Best Kept Open Secret (book) | ₦5,000 | Supply — carries the **Start here** badge |
| The CV Engine | ₦5,000 / month | Representation — the instrument, operated by you |
| From Intent to Offer (book) | ₦15,000 | The whole method — eighteen chapters, six appendices, instant download |
| The Job Hunter — One Hunt | ₦65,000 | Aim and Supply — up to 25 roles open to Nigeria scored against the CV, application packs for the top 3 and a LinkedIn draft; ERJ prepares, the buyer submits |
| The Job Hunter — Hunt Month | ₦120,000 | The same, weekly for 30 days, up to 20 packs; one payment, no auto-renew |
| Mentorine Year Partner | ₦15,000 | Capacity — every course at The Mentorine School for 365 days; paid on Mentorine's Paystack, code emailed by Mentorine |
| CV Fix — one CV, one field | ₦30,000 | Representation — the same work, done for you once |
| The Self-Learn Pack — Stages 1–4 | ₦100,000 | Capacity and Representation — the twenty video lessons, their scripts, the slides and the workbooks on the student platform, 12 months, no instructor |
| The Legacy Pack | ₦35,000 | Capacity and Representation — the earlier Self-Learn download (manual, slides, kit, prompts, a past workbook); files sent after payment |
| The Interview Sprint | ₦40,000 | Conversion — two one-to-one sessions before a booked remote interview, test or trial task; paid by transfer, confirmed on WhatsApp |
| Stage 1 — Remote Mindset Blueprint | ₦70,000 | Capacity |
| Stage 3 — Async Communication Mastery | ₦70,000 | Capacity |
| Stage 4 — Start Your Remote Career | ₦100,000 | Representation and Aim |
| Stage 2 — The Digital Toolkit | ₦130,000 | Capacity |
| Remote Job Foundation Training (Cohort 14) | ₦250,000 | Capacity, Supply, Representation, Aim |
| The Inner Circle — 12 months 1:1, Foundation alumni only | ₦250,000 a year | Conversion |

Struck-through figures are genuine separate-purchase totals, not invented anchors. They may only be shown where the higher figure is what the same contents actually cost bought individually.

### The Self-Learn credit

The full **₦100,000** paid for the Self-Learn Pack is credited against Remote Job Foundation Training when the buyer upgrades **within 90 days** of purchase. Foundation then costs **₦150,000** more.

- Applies to Foundation Training only — never the Inner Circle
- One per person, non-transferable, evidenced by the payment receipt
- Combines with the instalment route, which changes timing rather than price
- Always described as a **credit**, never as a discount

This is published on the Self-Learn card, the Self-Learn product page and the comparison page. It is not a concession offered privately during a negotiation.

### What the Self-Learn Pack is

From January 2027 it is a place on the student platform, not a download: the twenty video lessons, the script of each lesson, the stage slides, the workbooks and the templates, for 12 months, on one person's own sign-in. It leaves out an instructor, marking, the certificate, the private audit, the class group, the CV Engine and the Mentorine benefit. In the owner's sheet the person's Role is `Self-Learn`; the server then sends only what the pack includes. The earlier download is now **The Legacy Pack** (₦35,000, its own Paystack page). Its files are sent by hand after payment, and its ₦35,000 credit runs 90 days. People who already bought it keep their files and credit.

## Partnership — The Mentorine School

Write the partner exactly as **The Mentorine School — thementorineschool.com**. The details live in `erj-config.js` under `canon.partners.mentorine`.

There are two routes:

| Route | Payment | Delivery |
|---|---|---|
| Remote Job Foundation Training, Stages 1–4 | The Foundation fee; the benefit is included | ERJ training plus a 3-month Mentorine partnership (every course, ₦5,000 value) |
| Mentorine Year Partner | ₦15,000, separately | Every course for a year, through the learning portal at The Mentorine School |

- **Who gets the included benefit:** everyone who pays for Foundation Training. Single stages and the Self-Learn Pack do not include it.
- **The assessment decides the use, not the eligibility.** A capacity gap gets assigned learning and practical work; sufficient capacity means ERJ prioritises the other gaps and the access stays available.
- **Scope:** every course at The Mentorine School, with roadmaps and practical exercises. Live mentoring is not promised.
- **Clock:** 3 months (90 days) from the participant's first activation; the Mentorine dashboard shows the days left.
- **Flow (Foundation benefit):** the participant goes to thementorineschool.com/access.html?via=erj and enters their name, the email they paid with and the personal ERJ code emailed to them. `erj-passcode.js`, loaded there from this site, asks the server whether that email and code belong together and records it. No second payment, no Registrar step.
- **Flow (Year Partner):** paid on Mentorine's Paystack page; Mentorine confirms with Paystack and emails the access code.
- **Ownership:** ERJ owns Foundation enrolment, the assessment and next steps. The Mentorine School owns track access and materials. Both keep one shared record of payment verification, assigned track, code issue, activation and expiry.
- **Distinct from the Self-Learn Pack:** Career Development builds the skills of the role; Self-Learn teaches ERJ's remote-job process.
- **Where it appears:** the Foundation Training page (`#careerdev`, beside pricing, with its FAQ), the store card (`register.html#careerdev`, with the track picker; the card's choice travels into the basket and the WhatsApp confirmation), "How payment works", the participant dashboard, the home FAQ, the comparison page, and the Capacity Audit's below-threshold result where a matching track exists.

## Commercial rules the site must keep true

- **Diagnosis before prescription.** The register page is never the first thing a cold visitor is sent to.
- **The smallest correct door.** Where a free route fixes the weak point, the site says so.
- **No guaranteed placement and no guaranteed timeline.** ERJ is accountable for the work it sells. The public promise is persistence — *we will not let you go until you're hired* — never a date.
- **Never estimate an undisclosed salary, and never estimate eligibility.**
- **Remote does not mean Nigeria-eligible.** Any job surface states eligibility explicitly.
- **Campaign dates live on the pages that carry them**, and are removed when the campaign ends. They do not accumulate.

## Payment routes

Depending on the product, the website uses:

- **Paystack** — cards, bank transfer and USSD
- **Selar** — *From Intent to Offer*
- **Business Play Ltd bank transfer** — GTBank 0761646755, receipt confirmed through the official WhatsApp line

Access or download arrives within 24 hours of confirmed payment.

## Website structure

The site is a static HTML/CSS/JavaScript website hosted on **GitHub Pages** with the custom domain defined in `CNAME`.

**Public pages**

- `/` — main website
- `/starthere.html` — first-contact routing gateway, the default cold-traffic destination
- `/register.html` — the store: Foundation Training and CV Fix, basket, enrolment
- `/free.html` — the free layer in one place
- `/diagnose/` — the five-part Job Search Diagnostic and branded PDF result
- `/capacityscan/` — the Capacity Audit: fourteen role families, ten questions, scored out of ten, runs entirely in the browser. **The gate for the other four fingers.**
- `/cvscan/` — the CV Scan, runs entirely in the browser
- `/cvbuilder/` — the CV Engine
- `/fromintenttooffer/` — *From Intent to Offer*, the book
- `/launch/` — the September 2026 book launch has passed; the page now forwards to `/fromintenttooffer/` (kept so shared links still work, `noindex`, not in the sitemap)
- `/selflearn/` — the self-paced Stages 1–4 pack: videos, scripts, slides and workbooks on the student platform (unlisted, `noindex`)
- `/foundationtraining/` — live Foundation Training
- `/beforeyoupay/` — ten questions to ask any remote job service, with our own answers; keep its prices, refund and 90-day terms the same as the product pages
- `/remotecv/` — the Remote CV Guide: how to write a CV for a remote role from Nigeria; its example is invented and says so
- `/remoteroles/` — role guides for experienced people: finance, operations, projects, HR, teaching, customer success
- `/erj-vs-workremote/`, `/trainingprices/` — dated comparisons with other companies' published prices (checked 31 December 2026); re-check their sites and update the date before changing anything
- `/jobapplication/` — retired; sends visitors to `/jobhunter/`
- `/interviewsprint/` — The Interview Sprint: two one-to-one sessions before a booked interview or test (₦40,000, transfer + WhatsApp)
- `/gift/` — Enrol someone else: a sponsor pays Foundation Training for another person; stage updates to the sponsor only with the participant's permission
- `/jobhunter/` — The Job Hunter: roles scored against the CV and applications prepared, checked by a person; the buyer submits. both plans are paid on Paystack or by transfer; confirmed on WhatsApp
- `/innercircle/` — the Inner Circle: twelve months one to one, open only to Foundation Training graduates
- `/masterclass/` — The Remote Job Launchpad: the free weekly Saturday walkthrough (4:00 PM WAT) and its WhatsApp event link, plus the free CV Scan and a paid-help chat for people who cannot come; the countdown rolls to the next Saturday by itself
- `/self-learn-vs-foundation-training.html` — the honest seller-written comparison
- `/about.html` — who runs ERJ, the published figures, what we promise and won't, and how to reach us (linked from every footer as "About ERJ", not from the main menu)
- `/earlybird.html` — the Foundation Training instalment route
- `/blog.html` — Remote Career Blog
- `/blog/` — blog archive
- `/testimonials.html` — documented outcomes
- `/terms.html`, `/privacy.html` — legal

**Private operational surfaces**

- `/login.html` — one sign-in for students, instructors and admins (email and personal code)
- `/dashboard.html` — class videos, workbooks, progress, certificates
- `/admin.html` — people, progress, message to students, class group link
- `/instructor.html` — manuals, session guides, class progress
- `/participant.html`, `/admin-login.html`, `/instructor-login.html` — old addresses that forward
- `/blog-admin.html` — blog publishing
- `/erj-surge-console.html` — campaign console
- `/offline.html`, `/404.html` — utility

**Shared modules**

`erj-theme.js` · `erj-nav.js` · `erj-product.js` · `erj-config.js` · `erj-capture.js` · `erj-schema.js` · `erj-cart.js` · `erj-passcode.js` · `erj-portal.js` · `erj-portal.css` · `erj-track.js` · `product.css` · `erj-buttons.css` · `sw.js` · `manifest.json`

## Remote Job Board (`/jobs/`)

A public board of remote roles open to Nigeria, each written in the ERJ
channel post format with a **Copy post** button. It runs itself:

- **Twice a day (about 6am and 8pm WAT)** `.github/workflows/jobboard.yml` runs. GitHub starts its own scheduled runs hours late, so a Claude scheduled task starts the workflow on demand at 5:45am and 7:45pm WAT (no Firecrawl; it only presses "Run workflow"); the cron in the workflow stays as a backup. Each run
  `python3 jobboard.py daily`: imports sheets dropped into `jobs/inbox/`,
  pulls new roles from the public feeds and employer job boards listed in
  `jobs/data/config.json`, re-opens every live apply link, takes down closed
  and expired roles, and rebuilds `jobs/index.html`. The run report is in the
  Actions log.
- **The seven rules.** Every role, from a feed or a sheet, passes the same gate
  (`cmd_confirm` in `jobboard.py`) once before it shows:
  1. The employer's own page says Nigeria, Africa or worldwide. "Remote" alone
     is not enough, for micro1 too.
  2. No other country limit in the title, location or requirements (foreign
     licence, security clearance and veteran status included).
  3. English only, plus Yoruba, Igbo, Hausa and Pidgin.
  4. Posted within 7 days when it goes up, by the employer's own date. No company has an
     exception, and a role with no posting date does not go up (send it in a sheet with its date).
  5. It stays only while it is open, and 30 days at most.
  6. The apply link opens that exact job.
  7. What cannot be confirmed is not shown. A page that could not be read waits
     off the board (`pending` in `listings.json`) and is tried again each run.
- **New** means the employer posted the role in the last 7 days. New roles come first, grouped by the day they went onto the site ("Today"); older ones that are still open follow under "Older, still open", for 30 days at most. Each card shows the employer's own date ("Posted 12 Oct").
- **A role comes off** when its deadline passes, its page closes, nobody could
  confirm it is open for more than 3 days, or it is 30 days past its posting date.
- **Sources pulled on every run:** Remotive, We Work Remotely, Remotiko, BrightBeam, the
  company career pages under `sitepages`, and the Greenhouse / Lever / Ashby /
  Breezy / Workable / BambooHR / JazzHR / Workday company boards listed in
  `config.json`, all free to read. There is no daily cap: every role that passes the rules goes up.
  Add a company by putting its board name in the right list in `config.json`.
- **Nigerian and remote job boards:** MyJobMag, Moledao (`boards`) and Tezera
  (under `sitepages`, because employers post there themselves). On MyJobMag and
  Moledao only the advert's own words count, never the board's "Remote" or
  "Worldwide" label. When a MyJobMag role is applied for on a careers site in
  `sitepages`, the card links to that site and the role is checked there.
- **micro1** roles come in through the daily run and carry ERJ's referral code.
  micro1 refuses GitHub's servers, so its list and job pages are read through
  Firecrawl (`FIRECRAWL_API_KEY` Actions secret). Most of its pages only say
  "Remote" or name the US, so most do not pass the gate.
- **Sheets:** upload to `jobs/inbox/`; every row goes through the seven rules. Blank template:
  `jobs/ERJ_Job_Board_Upload_Template.xlsx`. The Master, All Fields, monthly
  and dated search sheets work as they are.
- **Take one role down by hand:** `python3 jobboard.py remove <id or apply URL>`
  (the id is the card's `#job-…` anchor).
- Sign-up-to-apply boards and search-result pages are never used (list in
  `config.json` → `blocked_domains`). `validate-facts.py` treats `jobs/` as
  third-party text: employer pay in naira only warns; the one-phone-line check
  still applies, and `jobboard.py` strips phone numbers from employer text.

## Blog publishing

`sitemap.xml` is maintained by `generate-sitemap.py`: every post at `blog/<slug>/index.html` whose `datePublished` has arrived (WAT) is listed, and deleted, noindexed or future-dated posts are left out. The GitHub Action in `.github/workflows/sitemap.yml` runs it on every push to `main` and daily at 00:05 WAT, and commits the result. Nobody needs to edit the sitemap by hand for a blog post.

The archive page (`blog/index.html`) is maintained the same way by `generate-blog-archive.py`, which adds every post in `blog.html` that has a page under `blog/`. Future-dated posts are listed ahead of time and the archive shows each one on its date.

To publish posts, upload the new `blog/<slug>/` folders and the updated `blog.html` **to the repository root**. If `blog.html` or `sitemap.xml` is uploaded into the `blog/` folder by mistake, the Action moves it back.

The blog archive follows the **Africa/Lagos (WAT)** daily publication schedule. The archive exposes posts according to their scheduled date rather than displaying every pre-generated article file at once.

Each article carries one conversion job — diagnosis, CV scan, Launchpad registration, a named product or the correct post-diagnosis route — rather than sending every reader to the same place.

Future-dated posts ship unpublished and are released on their date, either automatically or from the blog admin surface.

## Private-content treatment

Participant, admin and instructor surfaces are treated as private operational pages and use search-engine exclusion and no-cache controls where applicable.

Paid participant material carries ERJ licensing and ownership notices together with participant-facing resource controls. Public website content remains normal accessible HTML; public pages are not presented as technically "uncopyable."

Access codes for gated tooling carry a hard expiry month. Never write a specimen code into markup or into an HTML comment — a comment explaining that a code was removed still publishes the code.

## Page tour

Long public pages show the reader where they are. On computers, dots down the right side mark the sections; on phones, a short label under the menu names the section in view. The home page draws its own from the globe; every other page gets the same look from `erj-nav.js`.

## Brand assets

Use the official supplied ERJ artwork. **Do not redraw the logo.**

Primary masters in this repository:

- `erj-mark-dark.png`
- `erj-mark-light.png`
- `erj-lockup-dark.png`

A light lockup master is not in this repository yet. Add the supplied artwork before referencing it; do not generate one.

Small interface derivatives such as the 128px marks, favicons and app icons exist only where the website actually uses them.

### Brand system

- Night canvas: `#000000`
- Day canvas: `#FAFAF8`
- Brand orange: `#FF5722`
- Day fill accent: `#E8470F`
- Day small accent text: `#AD350A`
- Display: Space Grotesk
- Body: Inter

### Social preview images

Open Graph and Twitter card images must stay **evergreen**. No cohort numbers and no dates — social platforms cache these for months, and a stale preview outlives the campaign that created it.

Replacing an image's contents requires a **new filename**. Browser and service-worker caches ignore content changes at the same URL.

## Deployment

This package contains the current ERJ Website and is intended to be uploaded to the GitHub Pages repository root.

1. Extract the package.
2. Upload/commit the extracted website files to the repository root.
3. Keep `CNAME` in the root so the custom domain remains attached.
4. Bump the service-worker cache version and the `?v=` query on shared modules when those files change.
5. Generate the service-worker precache list from the real file list — one missing entry aborts the entire precache.
6. Do not add internal campaign notes, historical patch notes, test reports or old versioned deployment files to the public website repository.
7. Keep this `README.md` current when the website structure or commercial architecture changes.

There is no required build step for ordinary deployment; the repository contains the current static website files.

## Single source of truth

Every commercial fact on this site — prices, cohort dates, product names, the
diagnostic model, the official phone line, published credits — lives in one
place and is enforced by one script.

**`erj-config.js` → `canon`** holds the facts.
**`validate-facts.py`** fails the build when any file disagrees.

### Pages state facts as real text

Every page carries its prices, dates and names as ordinary HTML text, so they
are visible to search engines and to readers without JavaScript. **Changing
canon does not change a page by itself.** To change a fact: edit canon, update
every page that states it, then run the gate below. Anything missed fails.

### The gate

```bash
python3 validate-facts.py          # exits 1 on failure — run before every deploy
python3 validate-facts.py --warn   # report only
```

Nine checks: retired terms, the official line, money figures outside canon,
the cohort in play, an expired window still advertised as open, the model
enumerated without Capacity, README drift, payment links in canon that
appear on no page, and published blog posts missing from `sitemap.xml`.

- Retiring a term is a one-line addition to `canon.retired`. It is enforced
  from that moment.
- Portal surfaces keep cohort history and are exempt from the cohort check.
- `blog.html` and `testimonials.html` are dated archives: drift there is
  reported as a warning rather than blocking a deploy.
- A line carrying `canon-ok` is exempt from every check. Use it rarely, and
  only where the exception is genuinely correct.

### Why it exists

This README previously described a four-part model and a retired cohort for
weeks after both had changed, because the same facts were written into a
dozen files and only some of them were updated. A config nobody checks is
just another document that goes stale. The gate is what makes the single
source of truth permanent.

Change a price in `erj-config.js`, update the pages that state it, and run the
gate. Anything that did not follow is caught before it ships.

## Repository documentation rule

`README.md` is the business and structure reference for this website package. `CLAUDE.md` holds the working rules for code changes. No other Markdown documents belong here.

It should always describe **what the website is now**. Historical implementation notes, patch records and temporary campaign-working documents belong outside the website repository.

When the commercial architecture changes — a price, a product, the diagnostic model, a cohort — this file is updated in the same commit as the pages it describes. A README describing a retired model is worse than no README, because it is read as current.

---

**Everything Remote Job** · Work Beyond Borders.
Trading as Everything Remote Job · Business Play Limited
