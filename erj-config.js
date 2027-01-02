/* ═══════════════════════════════════════════════════════════════
   EVERYTHING REMOTE JOB · CAPTURE CONFIG
   Single source of truth for everything the capture layer needs.
   Edit HERE only — erj-capture.js reads from this and nothing else
   hard-codes a number, a link, or a capacity figure.
   ═══════════════════════════════════════════════════════════════ */
(function () {
  window.ERJ_CONFIG = {

    /* ── The one WhatsApp line. Every capture lands here. ─────── */
    whatsapp: '2348032925957',
    whatsappDisplay: '+234 803 292 5957',

    /* ── The free broadcast channel (one-way: cannot receive replies,
          which is exactly why every mention of it needs a bridge). ── */
    channel: 'https://whatsapp.com/channel/0029Vaym4DE3mFY2wCrC713S',

    /* ── Push alerts (erj-alerts.js, push-alerts.py). The OneSignal App ID is
          public by design. Empty = alerts run on the device only, no push
          service. The REST API key is NOT a public value: it lives only in
          the repository's Actions secrets, never in any file. ────────── */
    push: { onesignalAppId: '388c7cab-d5d8-4857-b934-7d06b1f4f9f1' },

    /* ── Placement capacity. Real hours, not marketing scarcity.
          Update `taken` as engagements start and finish. ────────── */
    capacity: {
      placementTotal: 8,     // Job Application DFY engagements we can run at once
      placementTaken: 5,
      innerCircleTotal: 12,  // Inner Circle residency seats per intake
      innerCircleTaken: 7
    },

    /* ── The evergreen sentence. Shown under every countdown so a
          person who becomes ready mid-cycle is never told to wait. ── */
    evergreen: {
      lead: 'A cohort has a date. Your job hunt doesn\u2019t.',
      body: 'These doors open the day you walk through them \u2014 no gate, no waiting list.',
      doors: [
        { label: 'CV Fix \u2014 your CV rebuilt for one field, \u20a630,000', href: 'register.html#cvfix' },
        { label: 'The free stack \u2014 CV scan, blog, job board, Saturday Launchpad', href: 'free.html' }
      ]
    },

    /* ── Prefilled message templates. {tokens} are filled at runtime. ── */
    messages: {
      /* Home page "which is true for you?" answers */
      sprint: 'INTERVIEW SPRINT\n\nRole and company:\nInterview or test date:\nType (interview, test, trial task):\nMy CV: I will attach it here.\n\nPlease send me how to pay and book my two sessions.',
      shapeInterview: 'INTERVIEW SOON\n\nI have a remote interview or test coming up.\n\nRole and company:\nDate:\n\nI know personal help is paid, from \u20a630,000 to \u20a6250,000.\n1. I am ready to pay now\n2. I am ready, but I need to pay in parts (Foundation Training only)\n\nMy choice (1 or 2): ',
      shapeSponsor: 'ENROL SOMEONE\n\nI want to pay for someone else to join Foundation Training.\n\nTheir name:\nTheir field / current work:\nTheir WhatsApp number:\n\nPlease tell me how to enrol them.',
      /* CV scan result (erj-capture.js). {want} is the option the person tapped; {options} is the lettered list. */
      scanHelp: 'SCORE\n\nHello ERJ \u2014 I scored {score}/10 on the CV scan and I have a question about {want} before I decide.\n\nPoints I did not clear: {defaults}\n\nMy question:\n\nI know personal help is paid.\n1. I am ready to pay now\n2. I am ready, but I need to pay in parts (Foundation Training only)\n3. I want to do it myself for now\n\nMy choice (1, 2 or 3): ',
      scanChoose: 'SCORE\n\nHello ERJ \u2014 I scored {score}/10 on the CV scan and I am not sure which of these fits me:\n{options}\n\nPoints I did not clear: {defaults}\n\nMy question:\n\nI know personal help is paid.\n1. I am ready to pay now\n2. I am ready, but I need to pay in parts (Foundation Training only)\n3. I want to do it myself for now\n\nMy choice (1, 2 or 3): ',
      /* Paid help: every public page's WhatsApp button that is not for one product. {from} is where the person tapped. Prices must match canon. */
      paidHelp: 'PAID HELP\n\nHello ERJ \u2014 I want your help with my job search. I am writing from: {from}\n\nI know personal help is paid: CV Fix \u20a630,000, or Foundation Training \u20a6250,000.\n1. I am ready to pay now\n2. I am ready, but I need to pay in parts (Foundation Training only)\n\nMy choice (1 or 2): \nThe work I do now:\nThe role I want:',
      /* Blog post pages (blog/post.js): a reaction or a comment, sent to the official line. */
      blogReact: 'Hello ERJ \u2014 I just read "{title}" on the blog.\n\nMy reaction: {reaction}\n\n{url}',
      blogComment: 'BLOG COMMENT\n\nPost: {title}\n{url}\n\nMy comment: {comment}\n\nName (optional):',
      capacity: 'Hello ERJ \u2014 I would like one of the placement engagements. Are there still places open this month?',
      /* Mentorine Year Partner (register-full.html#careerdev): a question before buying. Payment is on Mentorine's Paystack page. */
      careerdev: 'Hello ERJ \u2014 I am looking at the Mentorine Year Partner (every course at The Mentorine School for a year) and I have a question first:\n\n',
      /* Foundation participants claiming the included access (dashboard.html). No payment is asked for. */
      /* Affiliate ambassador enquiries (home, testimonials, jobs pages): data-wa-msg="ambassador". */
      ambassador: 'AMBASSADOR\n\nHello ERJ \u2014 I would like to become an Everything Remote Job ambassador. Please tell me what it involves, how ambassadors are rewarded and how to get started.\n\nFull name:\nWhere I would share ERJ (WhatsApp groups, LinkedIn, school, church, community):\nRoughly how many people I reach:',
      /* Foundation Training page: hold a seat in a named cohort ({cohort} = 'Cohort 14, begins Mon 4 Jan 2027'). */
      ftSeat: 'FOUNDATION\n\nI want a seat in {cohort}.\n\nMy target role is:\nThe date I want to start applying:\nFull name:\nClass I can keep: 7 PM weekdays / 8 PM weekdays / weekends\n\nPlease send me how to pay and what happens next.',
      /* The Job Hunter (jobhunter/): {plan} = 'One Hunt \u00b7 \u20a665,000' or 'Hunt Month \u00b7 \u20a6120,000'. */
      jobHunter: 'THE JOB HUNTER\n\nPlan: {plan}\n\nFull name:\nTarget role(s):\nCountries / time zones I can work in:\nLowest monthly pay I will accept:\nMy CV: I will attach it here.\n\nPlease send me how to pay and when my shortlist will arrive.',
      jobHunterAsk: 'Hello ERJ \u2014 I am looking at The Job Hunter and I have a question first:\n\n',
      /* Foundation Training page: a question before enrolling. */
      ftAsk: 'Hello ERJ \u2014 I am looking at Foundation Training and I have a question before I enrol.\n\nI know the fee is \u20a6250,000.\n1. I am ready to pay now\n2. I am ready, but I need to pay in parts\n\nMy choice (1 or 2): \nMy question: ',
      careerdevIncluded: 'MENTORINE ACCESS\n\nI am in Foundation Training and I need help activating my included 3-month Mentorine partnership.\n\nFull name:\nEmail:\nWhat happened:'
    },

    /* CV scan result (erj-capture.js): the next-step card shown under the score. Highest matching `min` wins.
       Each option sells straight to its page (href is relative to the site root); the WhatsApp link under it is only
       for a question, built from messages.scanHelp. Prices must match canon. */
    scanHelp: {
      tiers: [
        { min: 8, head: 'Your CV is ready. Now the rest of you.',
          lead: 'A strong CV gets you read. The portfolio, profile and interview answer get you picked.',
          options: [
            { label: 'Foundation Training', price: '\u20a6250,000', cta: 'Join Foundation Training', href: 'foundationtraining/',
              what: 'Twenty live days where you build your CV, profile and portfolio, with your work marked by a person.' }
          ] },
        { min: 5, head: 'Let us help you represent yourself better.',
          lead: 'Choose the route that suits you.',
          options: [
            { label: 'CV Fix', price: '\u20a630,000', cta: 'Get my CV fixed', href: 'register.html#cvfix',
              what: 'We rewrite your CV for the remote roles you are aiming at.' },
            { label: 'Foundation Training', price: '\u20a6250,000', cta: 'Join Foundation Training', href: 'foundationtraining/',
              what: 'Twenty live days where you build your CV, profile and portfolio, with your work marked by a person.' }
          ] },
        { min: 3, head: 'Rebuild it with us.',
          lead: 'Choose the route that suits you.',
          options: [
            { label: 'CV Fix', price: '\u20a630,000', cta: 'Get my CV fixed', href: 'register.html#cvfix',
              what: 'We rewrite your CV for the remote roles you are aiming at.' },
            { label: 'Foundation Training', price: '\u20a6250,000', cta: 'Join Foundation Training', href: 'foundationtraining/',
              what: 'Twenty live days where you build your CV, profile and portfolio, with your work marked by a person.' }
          ] },
        { min: 0, head: 'Do not guess where to start.',
          lead: 'Find the first thing to fix before you pay for anything.',
          options: [
            { label: 'The free diagnosis', price: 'Free', cta: 'Find what is holding me back', href: 'diagnose/',
              what: 'Five questions, about ninety seconds, and one action you can take tonight.' }
          ] }
      ]
    },

    /* ═══════════════════════════════════════════════════════════
       CANON — the single source of truth for every commercial fact
       on this site. Prices, dates, product names, the diagnostic
       model and the figures all live HERE and nowhere else.

       Two rules make this permanent:
         1. No page states a price, a date or a product name that
            disagrees with this block. Pages carry the figure as real
            text — so it is in the HTML for search engines and for
            readers without JavaScript — and the check below is what
            keeps that text honest.
         2. validate-facts.py reads this block, scans every file, and
            FAILS the build when a surface disagrees with it or uses
            anything listed under `retired`.

       Changing a price or a cohort date is therefore a one-line edit
       in this file. Everything downstream follows, and anything that
       did not follow is caught before it ships.
       ═══════════════════════════════════════════════════════════ */
    canon: {

      org: {
        brand: 'Everything Remote Job',
        legal: 'Business Play Limited',
        tagline: 'Work Beyond Borders.',
        domain: 'everythingremotejob.com',
        pledge: 'We will not let you go until you\u2019re hired.',
        footerSignature: 'Built for global career scale.',
        bank: 'GTBank \u00b7 0761646755 (Business Play Ltd)'
      },

      /* The official line is the ONLY number that may appear on a
         published page or in any template. The founder's personal
         line is deliberately not recorded here, so it cannot be
         rendered by accident. */
      lines: {
        official: '2348032925957',
        officialDisplay: '+234 803 292 5957',
        /* The one public email address. */
        email: 'info@everythingremotejob.com'
      },

      figures: {
        trained: '462+',
        cohortsCompleted: 12
      },

      /* The diagnostic model. Capacity is first and the order is
         load-bearing \u2014 ties resolve upstream. */
      model: {
        name: 'The Five-Finger Model',
        instruction: 'Find the problem. Fix it.',
        parts: [
          { n: '01', key: 'capacity',       label: 'Capacity',       line: 'You can\u2019t be hired for work you can\u2019t yet do.' },
          { n: '02', key: 'supply',         label: 'Supply',         line: 'You can\u2019t apply for a job you never saw.' },
          { n: '03', key: 'representation', label: 'Representation', line: 'If your CV can\u2019t be read, you were never really in the running.' },
          { n: '04', key: 'aim',            label: 'Aim',            line: 'Applying everywhere isn\u2019t the same as applying where you\u2019d get hired.' },
          { n: '05', key: 'conversion',     label: 'Conversion',     line: 'Interviews don\u2019t pay you. A signed offer does.' }
        ]
      },

      cohort: {
        /* Cohort 13 began Mon 30 Nov 2026 and enrolment for it is closed.
           Cohort 14 is the cohort now enrolling. */
        number: 14,
        feeNaira: 250000,
        opens:   '2026-11-30',
        closes:  '2027-01-03T20:00:00+01:00',
        begins:  '2027-01-04T20:00:00+01:00',
        opensDisplay:  'Mon 30 Nov',
        closesDisplay: 'Sun 3 Jan 2027 \u00b7 8:00 PM WAT',
        beginsDisplay: 'Mon 4 Jan 2027 \u00b7 8:00 PM WAT',
        /* Cohort 14 instalment window (early bird): any amount holds a seat
           until Sat 19 Dec 2026, 11:59 PM WAT. After that, full payment only. */
        instalmentWindowCloses: '2026-12-19',
        instalmentHref: 'earlybird.html',
        instalmentNote: 'It changes the payment timing, not the price.',
        /* The cohorts after this one, already open for registration (people
           may register forward). Pages may name them; validate-facts.py accepts
           their numbers alongside the current one. Remove a cohort once it is current. */
        upcoming: [
          { number: 15,
            /* Early bird (instalment window): any amount holds a seat until
               Sun 24 Jan 2027; after that, full payment only. Same fee. */
            instalmentWindowCloses: '2027-01-24',
            closes:  '2027-01-31T20:00:00+01:00',
            begins:  '2027-02-01T20:00:00+01:00',
            closesDisplay: 'Sun 31 Jan 2027 \u00b7 8:00 PM WAT',
            beginsDisplay: 'Mon 1 Feb 2027 \u00b7 8:00 PM WAT' },
          { number: 16,
            instalmentWindowCloses: '2027-02-21',
            closes:  '2027-02-28T20:00:00+01:00',
            begins:  '2027-03-01T20:00:00+01:00',
            closesDisplay: 'Sun 28 Feb 2027 \u00b7 8:00 PM WAT',
            beginsDisplay: 'Mon 1 March 2027 \u00b7 8:00 PM WAT' },
          { number: 17,
            instalmentWindowCloses: '2027-03-21',
            closes:  '2027-03-28T20:00:00+01:00',
            begins:  '2027-03-29T20:00:00+01:00',
            closesDisplay: 'Sun 28 March 2027 \u00b7 8:00 PM WAT',
            beginsDisplay: 'Mon 29 March 2027 \u00b7 8:00 PM WAT' }
        ]
      },

      /* The store, cheapest first. `part` is the Five-Finger part the
         door addresses. `wasNaira` may only be set where that figure
         is a genuine separate-purchase total. */
      /* Shown on the site. Placement Engine and Dream Job Offer are retired: ERJ never applies for anyone.
         Every other product below keeps its price, link and
         page, but no public page may name or link to it. CV Fix is capped at 10 a month. */
      onSale: ['foundation', 'cvfix', 'jobhunt', 'jobhuntmonth'],
      products: [
        { id:'book',       name:'Google Search: Best Kept Open Secret', naira:5000,   unit:'one-time', part:'supply',
          href:'register-full.html#book', pay:'https://paystack.com/buy/google-search-best-kept-open-secret', badge:'Start here' },
        { id:'cvpass',     name:'The CV Engine',                       naira:5000,   unit:'monthly',  part:'representation',
          href:'cvbuilder.html', pay:'https://paystack.shop/pay/erjcvbuilder' },
        { id:'cvfix',      name:'CV Fix \u2014 one CV, one field',         naira:30000,  unit:'one-time', part:'representation',
          href:'register.html#cvfix', pay:'https://wa.me/2348032925957' },
        /* The Job Hunter: ERJ runs the hunt (career-ops method, MIT) for the
           buyer, a person checks every pack, the buyer presses Submit. No
           Paystack link yet, so paid by transfer and confirmed on WhatsApp. */
        { id:'jobhunt',    name:'The Job Hunter \u2014 One Hunt',          naira:65000,  unit:'one-time', part:'aim',
          href:'jobhunter/', pay:'https://paystack.shop/pay/erj-jobhunter', badge:'New' },
        { id:'jobhuntmonth', name:'The Job Hunter \u2014 Hunt Month',      naira:120000,  unit:'one-time', part:'aim',
          href:'jobhunter/', pay:'https://paystack.shop/pay/erj-jobhuntermonthly' },
        /* The Interview Sprint: two one-to-one sessions before a booked remote
           interview or test. Paid by transfer, confirmed on the official line
           (no Paystack link yet), like The Job Hunter. */
        { id:'sprint',     name:'The Interview Sprint',                naira:40000,  unit:'one-time', part:'conversion',
          href:'interviewsprint/', pay:'https://wa.me/2348032925957', badge:'New' },
        { id:'intentbook', name:'From Intent to Offer',               naira:15000,  unit:'one-time', part:'capacity',
          href:'fromintenttooffer/', pay:'https://selar.com/from_intent_to_offer', badge:'New' },
        { id:'selflearn',  name:'The Self-Learn Pack',                 naira:100000, unit:'one-time', part:'capacity',
          href:'selflearn/', pay:'https://paystack.shop/pay/Self-learn-pack', accessDays:365 },
        /* The earlier Self-Learn download (the manual, slides, kit and prompts of Cohorts 3 to 5), renamed January 2027. */
        { id:'legacy',     name:'The Legacy Pack',                     naira:35000,  unit:'one-time', part:'capacity',
          href:'register-full.html#legacy', pay:'https://paystack.shop/pay/Legacy-pack' },
        /* Sold and delivered by the partner school (see `partners.mentorine`):
           a Mentorine Year Partner, paid on Mentorine's own Paystack page.
           Mentorine confirms the payment with Paystack and emails the access
           code itself. Every course, 365 days. */
        { id:'careerdev',  name:'Mentorine Year Partner',  naira:15000,  unit:'one-time', part:'capacity',
          href:'register-full.html#careerdev', pay:'https://paystack.shop/pay/TMS-Quarterly', badge:'New',
          partner:'mentorine', accessDays:365,
          /* The stated value of the Foundation bonus: a 3-month Mentorine
             partnership, which Mentorine sells for ₦5,000. Never a
             strike-through on ERJ's own price. */
          valueNaira:5000 },
        /* Single stages are agreed on WhatsApp first: is it the right fit, and when does it run? */
        { id:'stage1',     name:'Stage 1 \u2014 Remote Mindset Blueprint',  naira:70000,  unit:'one-time', part:'capacity',
          href:'register-full.html#stage1', pay:'https://wa.me/2348032925957' },
        { id:'stage3',     name:'Stage 3 \u2014 Async Communication Mastery',naira:70000, unit:'one-time', part:'capacity',
          href:'register-full.html#stage3', pay:'https://wa.me/2348032925957' },
        { id:'stage4',     name:'Stage 4 \u2014 Start Your Remote Career',  naira:100000, unit:'one-time', part:'representation',
          href:'register-full.html#stage4', pay:'https://wa.me/2348032925957' },
        { id:'stage2',     name:'Stage 2 \u2014 The Digital Toolkit',       naira:130000, unit:'one-time', part:'capacity',
          href:'register-full.html#stage2', pay:'https://wa.me/2348032925957' },
        { id:'foundation', name:'Remote Job Foundation Training',      naira:250000, unit:'one-time', part:'capacity',
          href:'foundationtraining/', pay:'https://paystack.shop/pay/erj-foundationtraining', badge:'Most recommended' },
        { id:'inner',      name:'The Inner Circle',                    naira:250000, unit:'one-time', part:'conversion',
          href:'innercircle/', pay:'https://paystack.shop/pay/erj-innercircle' }
      ],

      /* Partners. Write the name and domain exactly as below, everywhere.
         `includedWith` is the list of ERJ products whose buyers receive the
         benefit automatically, with no second payment: Foundation Training.
         Single stages and the Self-Learn Pack do NOT include it. The days are
         counted from the day the participant activates, not the day they pay;
         the activation deadline is stated in the welcome email. */
      partners: {
        mentorine: {
          name: 'The Mentorine School',
          domain: 'thementorineschool.com',
          url: 'https://thementorineschool.com/',
          login: 'https://thementorineschool.com/login.html',
          benefitDays: 90,
          clockStarts: 'activation',
          includedWith: ['foundation'],
          /* Self-serve: name, email and the code from the ERJ dashboard. */
          activate: 'https://thementorineschool.com/access.html?via=erj',
          scope: 'A 3-month Mentorine partnership: every course, its roadmaps and practical exercises.'
        }
      },

      /* Published credits. A credit is never called a discount, and a
         credit that is not listed here does not exist \u2014 which is the
         whole point of recording it in one place. */
      credits: [
        { id:'selflearn-to-foundation', from:'selflearn', to:'foundation',
          naira:100000, days:90, word:'credit',
          line:'The full \u20a6100,000 comes off Foundation Training if you upgrade within 90 days.' },
        { id:'legacy-to-foundation', from:'legacy', to:'foundation',
          naira:35000, days:90, word:'credit',
          line:'The full \u20a635,000 comes off Foundation Training if you upgrade within 90 days.' },
        { id:'cvfix-to-foundation', from:'cvfix', to:'foundation',
          naira:30000, days:7, word:'credit',
          line:'The full \u20a630,000 comes off Foundation Training if you join within 7 days.' },
        { id:'jobhunt-to-foundation', from:'jobhunt', to:'foundation',
          naira:65000, days:30, word:'credit',
          line:'The full \u20a665,000 comes off Foundation Training if you join within 30 days.' }
      ],

      /* Every term that must never appear anywhere in this repository
         again. validate-facts.py fails the build on any of them.
         Retiring something is a one-line addition here. */
      /* NOTE: these ban the MODEL term only. The four-stage curriculum
         (Stages 1 to 4) is legitimate and must survive \u2014 never run a
         blanket find-and-replace on the word "four". */
      retired: [
        'Four-Point', 'Four Point', 'Four Problem', 'four-point diagnostic', 'Four-Point Job Search',
        '4-point', '4 point', '4-Point Model', '4 Question', 'Four Questions That',
        'Mastery Setup', 'Remote Job World Mastery', 'Mastery Training',
        'Private Remote Job Board',
        '2347033134979', '+234 703 313 4979',
        'Get A Remote Job \u2014 Stage 5',
        'Done-For-You, 7 Days', 'Done-For-You 7 Days'
      ]
    }
  };
})();

/* Public pages: the round WhatsApp button (and any a[data-wa-paid]) opens the paid-help message, not an empty chat.
   Portals and the unlisted product pages are left out on purpose. */
(function () {
  if (typeof document === 'undefined' || !/^\/(((jobs|diagnose|capacityscan|cvscan|foundationtraining|gift)\/.*)|(index|about|register|testimonials)(\.html)?)?$/.test(location.pathname)) return;
  document.addEventListener('DOMContentLoaded', function () {
    var msgs = window.ERJ_CONFIG.messages;
    var from = { diagnose: 'the diagnosis page', capacityscan: 'the Capacity Audit', cvscan: 'the CV Scan', foundationtraining: 'the Foundation Training page',
      about: 'the About page', register: 'the Shop', testimonials: 'the testimonials', index: 'the home page', '': 'the home page' }[location.pathname.split(/[/.]/)[1]]
      || (/^\/jobs\/[^/]+\//.test(location.pathname) ? 'this job page, ' + document.title.split(' | ')[0] + '\n' + location.origin + location.pathname
      : 'the job board');
    var text = /^\/gift\//.test(location.pathname) ? msgs.shapeSponsor : msgs.paidHelp.replace('{from}', function () { return from; });
    document.querySelectorAll('a.wa-float,a[data-wa-paid]').forEach(function (a) {
      a.href = a.href.split('?')[0] + '?text=' + encodeURIComponent(text);
      if (!a.classList.contains('wa-float')) return;
      a.title = msgs.shapeSponsor === text ? 'Chat about paying for someone' : 'Chat about paid help';
      a.setAttribute('aria-label', a.title + ' on WhatsApp');
    });
  });
})();
