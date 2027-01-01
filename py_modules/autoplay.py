# Shelfcloud project - https://shelfcloud.cc - bart@schelstraete.org
"""Autoplay constants: JS templates, provider profiles, and word lists."""

CLICK_PLAY_JS = """
(() => {
  const words = %(words)s;
  const selectors = %(selectors)s;

  // After Install there can be a dialog over the page. The click goes to a place
  // and not to an element, so then the button must be really on top there.
  const onTop = %(on_top)s;
  const visible = (el) => {
    const box = el.getBoundingClientRect();
    if (!(box.width > 0 && box.height > 0)) return false;
    return !onTop || el.contains(document.elementFromPoint(
      box.x + box.width / 2, box.y + box.height / 2));
  };

  // A play control's label is its FIRST LINE. Providers hang a second line off
  // the same button — Xbox renders
  //     "NU SPELEN\\nInbegrepen in je abonnement"
  // (play now / included in your subscription) — so matching the whole text
  // fails, and a length cap on the whole text fails again. Both did.
  const firstLine = (el) =>
    (el.innerText || '').split('\\n')[0].trim().toLowerCase();

  // Match a WORD inside that line, not the whole line. "nu spelen",
  // "play now", "jetzt spielen" and "jouer maintenant" all carry a word from
  // the list; none of them equals one.
  //
  // `limit` is how many leading words to consider. A play control puts the
  // verb first, so looking only at the opening words is what separates
  // "NU SPELEN Inbegrepen in je abonnement" from a sentence that merely
  // mentions playing. It also covers providers that render the sub-label
  // inline, where innerText collapses to a single long line and a length cap
  // would throw the button away.
  const CJK = /[\\u3000-\\u9fff\\uac00-\\ud7af]/;

  // Split on separators BETWEEN words, never inside them. Splitting on every
  // non-alphanumeric character turned GeForce NOW's "Free-to-Play" filter chip
  // into ["free","to","play"], so the launcher clicked the filter and landed
  // on the games browser instead of the game. A hyphenated compound is one
  // word; only whitespace and list punctuation separate words.
  const wordsOf = (line) => line
    .split(/[\\s,;:|/·•—–]+/u)
    .map((t) => t.replace(/^[^\\p{L}\\p{N}]+|[^\\p{L}\\p{N}]+$/gu, ''))
    .filter(Boolean);

  // Labels that mean "spend money" or "manage your account", whatever else
  // they say. Boosteroid offers "Subscribe and Play", which contains a play
  // word and is not a play button: clicking it opened the account page.
  // A control carrying one of these is skipped outright — no play word can
  // redeem it.
  const deny = %(deny)s;

  // Phrases that are a category, not an instruction. "Free to Play" is a genre
  // filter; its words are individually innocent, so only the phrase catches
  // it. Hyphens are folded to spaces first, so "Free-to-Play" and
  // "Free to Play" are the same thing — GeForce NOW writes it both ways, in
  // the visible label and in the aria-label.
  const denyPhrases = %(deny_phrases)s;
  const flatten = (line) => line.replace(/[-_]+/g, ' ').replace(/\\s+/g, ' ').trim();

  const hits = (line, limit) => {
    if (!line) return false;
    if (denyPhrases.some((p) => flatten(line).includes(p))) return false;
    // Judge only the words being read, not the whole label. Xbox's button
    // says "NU SPELEN Inbegrepen in je abonnement" — "abonnement" is the
    // sub-label explaining the game is included, not an offer to subscribe,
    // and denying on it would break the very button this all started with.
    // Boosteroid's "Subscribe and Play" is refused because "subscribe" is one
    // of the leading words, which is where intent actually lives.
    const tokens = wordsOf(line).slice(0, limit);
    if (tokens.some((t) => deny.includes(t))) return false;
    return words.some((w) => CJK.test(w)
      ? line.slice(0, 12).includes(w)
      : tokens.includes(w));
  };

  // A provider's own selector is a hint, not a warrant.
  //
  // GeForce NOW's is button[aria-label*='Play' i], and its "Free to Play"
  // filter chip carries that in its aria-label too. querySelector returns the
  // FIRST match in the document, which was the chip — so the launcher opened
  // the games browser, and because the selector round ran before any text
  // rule, neither the deny list nor the tokeniser ever got a look.
  //
  // Every match is now read the same way a text match is: take its accessible
  // name, hold it to the same words, and skip it if it fails. The selector
  // narrows where to look; the label still has to say "play".
  for (const selector of selectors) {
    for (const el of document.querySelectorAll(selector)) {
      if (!visible(el)) continue;
      const label = ((el.getAttribute('aria-label') || '') || firstLine(el))
        .split('\\n')[0].trim().toLowerCase();
      if (!hits(label, 4)) continue;
      const r = el.getBoundingClientRect();
      return JSON.stringify({clicked: selector + ' [' + label.slice(0, 30) + ']', x: r.x + r.width/2, y: r.y + r.height/2});
    }
  }

  // Precision before reach, in two rounds.
  //
  // Round one takes only a control whose label IS a play instruction: the
  // first line is short and one of its words is a play word. "Play",
  // "NU SPELEN", "Jouer maintenant" all qualify.
  //
  // Round two is the fallback for a provider that hangs a sub-label off the
  // same control, giving one long line like
  //     "NU SPELEN Inbegrepen in je abonnement"
  //
  // The rounds exist because reach alone caused a regression: widening the
  // rule so Xbox's two-line button matched also let a stray long-labelled
  // button on other providers match FIRST, and the first match wins. Running
  // the tight rule across the whole page before the loose one means a real
  // "Play" button is always preferred over something that merely contains the
  // word, wherever each sits in the document.
  //
  // Within a round, buttons before anchors. The play control is a <button> on
  // every provider checked, while a game page is full of anchors — footer
  // navigation, legal links, a store link. Anchors are also held to their
  // first word: verified on the live Xbox page, "Google Play Store" is an
  // anchor whose SECOND word is "play".
  const ROUNDS = [
    // [maxLineLength, buttonWords, anchorWords]
    //
    // Two words, not three, in the tight round. A play instruction puts the
    // verb first or second — "Play", "Play now", "NU SPELEN", "JETZT
    // SPIELEN". At three, Boosteroid's "Subscribe and Play" qualified, and it
    // is exactly 18 characters so the length cap did not save it either.
    [18, 2, 1],      // a label that is itself an instruction
    [Infinity, 4, 1] // ... or one carrying a sub-label after it
  ];

  for (const [maxLen, buttonWords, anchorWords] of ROUNDS) {
    for (const [group, limit] of [['button, [role=button]', buttonWords], ['a', anchorWords]]) {
      for (const el of document.querySelectorAll(group)) {
        if (!visible(el)) continue;
        const line = firstLine(el);
        if (line.length > maxLen) continue;
        if (!hits(line, limit)) continue;
        const r = el.getBoundingClientRect();
        return JSON.stringify({clicked: line.slice(0, 40), x: r.x + r.width/2, y: r.y + r.height/2});
      }
    }
  }
  return 'not-found';
})()
"""

# Play words per language. xbox.com localises by IP, so a english-only list
# silently fails: a Belgian browser gets "NU SPELEN", not "PLAY". Single words
# only, matched inside the button's first line, shared by every provider.
PLAY_WORDS = [
    # English, Dutch, French, German, Spanish, Italian, Portuguese
    "play", "spelen", "speel", "jouer", "spielen", "jugar", "juega",
    "gioca", "giocare", "jogar", "jogue",
    # Nordic, both infinitive and imperative (Xbox uses "Spill nå", not "Spille")
    "spela", "spille", "spill", "spil", "pelaa",
    # Central and Eastern Europe
    "graj", "zagraj", "hrát", "hrat", "hrať", "joacă", "joaca", "játék",
    "играть", "играй", "грати", "igraj",
    # Turkish, Greek
    "oyna", "παίξε", "παιξε",
    # CJK — matched as substrings, since these scripts have no word breaks
    "遊ぶ", "プレイ", "开始游戏", "立即游戏", "玩", "플레이", "게임하기",
]

# Words that disqualify a control whatever else it says. Boosteroid's
# "Subscribe and Play" carries a play word but takes money, and clicking the
# wrong thing can start a purchase. Any of these anywhere in the label rejects.
DENY_WORDS = [
    # subscribing
    "subscribe", "subscription", "subscriptions", "abonneren", "abonnement",
    "abonnieren", "abonner", "abonnement", "suscribirse", "suscripción",
    "abbonati", "abbonamento", "assinar", "assinatura", "prenumerera",
    "tilaa", "subskrybuj", "подписка", "подписаться", "abone", "abonelik",
    # buying
    "buy", "purchase", "kopen", "koop", "acheter", "comprar", "comprare",
    "kaufen", "köp", "kjøp", "køb", "osta", "kup", "купить", "satın",
    "checkout", "cart", "winkelwagen",
    # upgrading and pricing
    "upgrade", "premium", "trial", "plans", "pricing", "prijzen", "tarifs",
    "preise", "precios",
    # accounts
    "account", "profile", "profiel", "signin", "signup", "register",
    "registreren", "inloggen", "aanmelden", "connexion", "anmelden",
    # Central and Eastern Europe, and Greek. These languages had a play word in
    # PLAY_WORDS and nothing here, so the lists disagreed about which markets
    # exist: a "Buy and play" was refused in English and clicked in Czech. The
    # providers localise by IP, so which list applies is decided by where the
    # user is, not by anything we control.
    "koupit", "předplatné", "predplatne", "nákup", "nakup",
    "kúpiť", "kupit", "predplatné",
    "cumpără", "cumpara", "abonament",
    "vásárlás", "vasarlas", "vásárol", "előfizetés", "elofizetes",
    "купити", "підписка", "передплата",
    "kupi", "kupite", "pretplata", "naročnina", "narocnina",
    "αγορά", "αγορα", "συνδρομή", "συνδρομη", "εγγραφή", "εγγραφη",
    # Membership tiers, whatever a provider calls its own. GeForce NOW sells
    # these beside the Play button on the same page.
    "membership", "lidmaatschap", "mitgliedschaft", "adhésion", "adhesion",
    "membresía", "membresia", "medlemskap", "członkostwo",
]

# Phrases that name a category, not a "play" action. "Free to Play" is a genre
# filter on GeForce NOW: each word is fine on its own, only the phrase catches
# it. Checked with hyphens turned into spaces, so one entry covers both spellings.
DENY_PHRASES = [
    "free to play", "play to earn", "pay to play", "cross play",
    "couch play", "local play", "online play", "co op play",
    "play store", "google play", "play pass", "play together",
    # what comes when the storage is full, that is a shop
    "storage", "opslag", "speicher", "stockage", "almacenamiento",
    "archiviazione", "armazenamento", "lagring", "tallennus", "pamięci",
    "depolama", "хранилищ", "сховищ", "ストレージ", "存储", "儲存", "저장",
    "how to play", "ways to play", "learn to play", "ready to play",
    "gratis spelen", "samen spelen", "hoe te spelen",
    # Luna's top nav is a <div role=button>, so it lands in the button group.
    # "Remote Play" matched on "play" and took us away from the game. English
    # on every market.
    "remote play",
    # Signed out, Luna shows "Play free with Prime" which goes to a signup. Third
    # layer of defence, the signed-out check and :not(_log_in) also stop it.
    "free with prime", "gratis met prime",
    # The same genre filter, in the other languages the providers serve. Every
    # one of these carries its own play word, so the English phrase alone left
    # the chip clickable everywhere else — the bug that sent the launcher to the
    # games browser was only ever fixed for an English Deck.
    "kostenlos spielen", "gratis spielen", "jouer gratuitement",
    "juega gratis", "jugar gratis", "juegos gratis",
    "gioca gratis", "giochi gratis", "jogar grátis", "jogue grátis",
    "spela gratis", "spill gratis", "spil gratis", "pelaa ilmaiseksi",
    "graj za darmo", "darmowe gry", "hrát zdarma", "hrat zdarma",
    "играть бесплатно", "ücretsiz oyna",
    # CJK commerce. These CANNOT go in DENY_WORDS: that list is compared by
    # whole token, and a script with no word breaks gives one token for the
    # entire line, which never equals a single word. Phrases are matched as
    # substrings, which is the only form that catches them at all.
    "購入", "定期購入", "サブスク",
    "购买", "購買", "订阅", "訂閱", "充值",
    "구매", "구독", "결제",
    # Subscription products by name. Brand names go untranslated on every
    # market, so one entry each covers all of them. Deliberately the JOIN/GET
    # forms and not "game pass" alone: Xbox's real Play button reads
    # "PLAY Included with Game Pass Ultimate", and denying the bare name would
    # throw away the button this whole matcher exists to press.
    "join game pass", "get game pass", "buy game pass",
    "subscribe to luna", "luna+",
]

# Is the game really running yet? Not just "is there a <video>": Luna's page has
# a paused 0x0 trailer, so that check said yes before we clicked anything. A real
# stream is playing and has real width and height
IS_STREAMING_JS = """
(() => {
  if (location.href.includes('streaming')) return true;
  return [...document.querySelectorAll('video')].some(
    (v) => !v.paused && !v.ended && v.videoWidth > 1 && v.videoHeight > 1);
})()
"""

# The real stream size next to what the window asked for.
# --force-device-scale-factor makes the UI bigger but shrinks the CSS viewport
# (1280x720 at 1.25 reads as 1024x576), and only the provider knows if that
# costs quality. We only log it: `css` means we lose resolution, `physical`
# means the bigger UI was free.
STREAM_STATS_JS = """
(() => {
  const v = [...document.querySelectorAll('video')].find(
    (el) => el.videoWidth > 1 && el.videoHeight > 1);
  if (!v) return null;
  return JSON.stringify({
    stream: v.videoWidth + 'x' + v.videoHeight,
    css: window.innerWidth + 'x' + window.innerHeight,
    physical: Math.round(window.innerWidth * window.devicePixelRatio) + 'x' +
              Math.round(window.innerHeight * window.devicePixelRatio),
    dpr: window.devicePixelRatio,
  });
})()
"""

# What the page had, logged when nothing matched. Providers change their Play
# button without warning, and a bare "not found" means a trip to the device.
LIST_CANDIDATES_JS = """
(() => {
  const out = [];
  for (const el of document.querySelectorAll('button, [role=button]')) {
    // the menu on top has the name of the person in it
    if (el.closest('header, nav, [role=banner], [role=navigation]')) continue;
    const box = el.getBoundingClientRect();
    if (box.width <= 0 || box.height <= 0) continue;
    const line = (el.innerText || '').split('\\n')[0].trim();
    if (!line || line.length > 40 || line.includes('@')) continue;
    out.push(el.tagName.toLowerCase() + ':' + line);
  }
  return out;
})()
"""

# Provider profiles. The signed_out checks look at the URL or the DOM, not the
# text on purpose: the wording is localised, but the login URL and routing are not.
# GeForce NOW has games you install first, on your storage there. Their page has
# Install in the place of Play. The whole first line has to be this word, much
# stricter than for Play: "Upgrade storage" is the button next to it, and that one
# sells. A price on the button is a no too.
INSTALL_WORDS = [
    "install", "install now", "installeren", "installer", "installieren",
    "instalar", "installa", "installera", "installér", "installere", "asenna",
    "zainstaluj", "instaluj", "nainstalovat", "instalovat", "instalează",
    "telepítés", "yükle", "kur", "установить", "встановити",
    "インストール", "安装", "安裝", "설치",
]

# This one presses by itself, and gives no place back to click on. Between looking
# and clicking the page can move, and then the click was on the button that sells.
# Two Install buttons is a no as well: one of them is for an other game.
CLICK_INSTALL_JS = """
(() => {
  const words = %(words)s;
  const deny = %(deny_phrases)s;
  const found = [...document.querySelectorAll('button, [role=button]')].filter((el) => {
    const r = el.getBoundingClientRect();
    if (!(r.width > 0 && r.height > 0)) return false;
    if (el.disabled || el.getAttribute('aria-disabled') === 'true') return false;
    if (el.checkVisibility
        && !el.checkVisibility({checkOpacity: true, checkVisibilityCSS: true})) return false;
    const text = (el.innerText || '').trim().toLowerCase();
    if (!words.includes(text.split('\\n')[0].trim())) return false;
    return !/[€$£¥]|\\d[.,]\\d\\d(?!\\d)|upgrade/.test(text) && !deny.some((p) => text.includes(p));
  });
  if (found.length !== 1) return 'not-found';
  const el = found[0];
  el.scrollIntoView({block: 'center', behavior: 'instant'});
  const r = el.getBoundingClientRect();
  if (!el.contains(document.elementFromPoint(r.x + r.width/2, r.y + r.height/2))) {
    return 'not-found';
  }
  el.click();
  return JSON.stringify({clicked: 'install'});
})()
"""

# After Install comes a window with two kinds of storage: for one session, or one
# that stays and costs money. Continue is the first one. That word is on a lot of
# windows, so it only counts in a box that is really about this choice, and the
# caller only looks after it pressed Install.
STORAGE_WORDS = [
    "continue", "doorgaan", "verder", "verdergaan", "weiter", "fortfahren", "continuer",
    "continuar", "continua", "fortsätt", "fortsett", "fortsæt", "jatka", "kontynuuj",
    "pokračovat", "pokračovať", "continuă", "folytatás", "devam", "devam et",
    "продолжить", "продовжити", "続行", "続ける", "继续", "繼續", "계속",
]

CLICK_STORAGE_JS = """
(() => {
  const words = %(words)s;
  const deny = %(deny_phrases)s;
  const about = (text) => (/single[\\s-]*session/.test(text) && /persistent/.test(text))
    || (/\\d\\s*(gb|go|гб)\\s*$/m.test(text) && /\\d\\s*(tb|to|тб)\\s*$/m.test(text));
  // the button has to be in the column of the small storage alone. One button for
  // the two of them can go on with the one that costs money
  const small = /single[\\s-]*session|\\d\\s*(gb|go|гб)\\s*$/m;
  const costs = /persistent|\\d\\s*(tb|to|тб)\\s*$|upgrade|[€$£¥₹₩₺₽₴]|\\d[.,]\\d\\d(?!\\d)|zł|\\d\\s*kr/m;
  const inChoice = (el) => {
    let own = false;
    for (let box = el.parentElement; box && box !== document.body; box = box.parentElement) {
      const text = (box.innerText || '').toLowerCase();
      if (text.length > 1200) return false;
      if (own && about(text)) return !box.querySelector('input[type=radio], [role=radio]');
      if (!own && small.test(text)) {
        if (costs.test(text)) return false;
        own = true;
      }
    }
    return false;
  };
  const proceed = [...document.querySelectorAll('button, [role=button]')].filter((el) => {
    const r = el.getBoundingClientRect();
    if (!(r.width > 0 && r.height > 0)) return false;
    if (el.disabled || el.getAttribute('aria-disabled') === 'true') return false;
    if (el.checkVisibility
        && !el.checkVisibility({checkOpacity: true, checkVisibilityCSS: true})) return false;
    const text = (el.innerText || '').trim().toLowerCase();
    if (!words.includes(text)) return false;
    return !deny.some((p) => text.includes(p)) && inChoice(el);
  });
  if (proceed.length !== 1) return 'not-found';
  const el = proceed[0];
  el.scrollIntoView({block: 'center', behavior: 'instant'});
  const r = el.getBoundingClientRect();
  if (!el.contains(document.elementFromPoint(r.x + r.width/2, r.y + r.height/2))) {
    return 'not-found';
  }
  el.click();
  return JSON.stringify({clicked: 'continue'});
})()
"""

PROVIDERS = {
    "boosteroid": {
        "label": "Boosteroid",
        "signed_out": "!!document.querySelector('a[href*=\"/login\"], input[type=password]')",
        "selectors": [],
        "setup_url": "https://cloud.boosteroid.com/",
    },
    "xbox_cloud": {
        "label": "Xbox Cloud",
        # signed out shows /auth/msa and no Play control. Locale prefix varies.
        "signed_out": "!!document.querySelector('a[href*=\"/auth/msa\"]')",
        # signed in, the Play control links into the launch route.
        "selectors": ["a[href*='/play/launch/']"],
        "setup_url": "https://www.xbox.com/play",
    },
    "geforce_now": {
        # the deeplink jumps to #/loginwall when not signed in, so no DOM check.
        "label": "GeForce NOW",
        "signed_out": "location.hash.includes('loginwall')",
        "selectors": ["button[aria-label*='Play' i]"],
        "install": True,
        "setup_url": "https://play.geforcenow.com/",
    },
    "amazon_luna": {
        "label": "Amazon Luna",
        # Luna refuses to play on Linux, but the browser can do it: it has the
        # codecs, MediaSource and EME. Luna reads the platform from the
        # User-Agent alone, so faking the UA string is enough (it ignores
        # navigator.userAgentData). Same Edge version we really are, only the
        # platform is different.
        "user_agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
            "(KHTML, like Gecko) Chrome/153.0.0.0 Safari/537.36 Edg/153.0.0.0"
        ),
        # saying we are Windows makes Luna poke "luna://" to look for a desktop
        # app, which Chromium shows as an xdg-open prompt. See below.
        "startup_js": "NEUTRALISE_APP_HANDOFF_JS",
        # Luna sends the launch URL to the viewer's own country: luna.amazon.de,
        # luna.amazon.co.uk, luna.amazon.com.be. Matching the full host only
        # works in some markets, so we match the "luna.amazon." start.
        "page_match": "luna.amazon.",
        # Element ids, not text: Luna localises by IP, a Belgian browser gets
        # "Inloggen". This check matters most, becaue signed out Luna's main
        # button "Speel gratis met Prime" has a play word and goes to Prime.
        "signed_out": (
            "!!document.querySelector('#item_secondary_nav_button_sign_in, "
            "[data-test-id=\"primary_entitled_button_log_in\"]')"
        ),
        # Both states share the same prefix and differ only in the suffix:
        #   ..._purchase_detail  signed in  -> "Play now"
        #   ..._log_in           signed out -> "Play free with Prime"
        # The :not(_log_in) is the important half: without it an expired session
        # would press the Prime signup button.
        "selectors": [
            'button[data-test-id^="primary_entitled_button"]'
            ':not([data-test-id$="_log_in"])'
        ],
        "setup_url": "https://luna.amazon.com/",
        # The header of Luna is min-width 1200px and the page does not scroll
        # sideways, so with less room the settings are off the screen. A bit
        # more than 1200, for the scrollbar.
        "min_page_width": 1216,
    },
}


def provider_profile(key: str) -> dict:
    return PROVIDERS.get(key or "", {
        "label": key or "the provider",
        "signed_out": "false",
        "selectors": [],
        "setup_url": "",
    })
