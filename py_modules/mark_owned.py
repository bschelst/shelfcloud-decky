# Shelfcloud project - https://shelfcloud.cc - bart@schelstraete.org
"""GeForce NOW keeps its own list of the games somebody has. A game that is not in it
has "Mark as owned" in the place of Play, and a few windows after that.

Only pressed for a game that is free or that is theirs on Steam. The app has the same
script and words, a test over there looks if they are still the same.
"""

import json

# A click can get lost, but it must not go on forever
MAX_TRIES = 3

# From the translations of their own page
OWNED_WORDS = {
    "mark": [
        "als in besitz markieren",
        "assinalar como adquirido",
        "edinmiş olarak işaretle",
        "marcar como adquirido",
        "marcar como propio",
        "marcați ca fiind în posesia dvs.",
        "mark as owned",
        "marker som eid",
        "markera som ägd",
        "markeren als in bezit",
        "markér som ejet",
        "marquer comme possédé",
        "megjelölés beszerzettként",
        "merkitse omistetuksi",
        "oznacz jako posiadaną",
        "označit jako již zakoupené",
        "označite da posjedujete",
        "označite kot lastništvo",
        "označiť ako vlastnené",
        "segna come posseduto",
        "επισήμανση ως ιδιοκτησία",
        "маркиране като притежавано",
        "позначити як отриману",
        "пометить как приобретенное",
        "تحديد كمملوكة",
        "ทำเครื่องหมายว่าเป็นเจ้าของแล้ว",
        "所有済みとしてマーク",
        "标记为已拥有",
        "標示為已擁有",
        "보유함으로 표시",
    ],
    "skip": [
        "hopp over nå",
        "hoppa över nu",
        "ignorar por agora",
        "ignorer pour l’instant",
        "most kihagyom",
        "ohita toistaiseksi",
        "omitere pentru moment",
        "omitir por ahora",
        "pomiń na razie",
        "preskoči za sada",
        "preskočo za zdaj",
        "prozatím přeskočit",
        "salta per ora",
        "skip for now",
        "spring over indtil videre",
        "voorlopig overslaan",
        "vorerst überspringen",
        "zatiaľ preskočiť",
        "şimdilik atla",
        "παράλειψη για τώρα",
        "наразі пропустити",
        "пока пропустить",
        "пропускане за момента",
        "تخطي الآن",
        "ข้ามในตอนนี้",
        "今はスキップ",
        "暂不处理",
        "暫時略過",
        "지금은 건너뛰기",
    ],
    "proceed": [
        "continua",
        "continuar",
        "continuare",
        "continue",
        "continuer",
        "devam et",
        "doorgaan",
        "folytatás",
        "fortsett",
        "fortsätt",
        "fortsæt",
        "jatka",
        "kontynuuj",
        "nadaljuj",
        "nastavi",
        "pokračovat",
        "pokračovať",
        "weiter",
        "συνεχεια",
        "продовжити",
        "продолжить",
        "продължаване",
        "متابعة",
        "ดำเนินการต่อ",
        "続行",
        "繼續",
        "继续",
        "계속",
    ],
    "done": [
        "completado",
        "concluído",
        "done",
        "fatto",
        "fertig",
        "færdig",
        "gotovo",
        "gotowe",
        "hotovo",
        "klaar",
        "klart",
        "končano",
        "kész",
        "listo",
        "tamamlandı",
        "terminat",
        "terminé",
        "utført",
        "valmis",
        "τέλος",
        "готово",
        "تم",
        "เสร็จสิ้น",
        "完了",
        "完成",
        "완료",
    ],
}

MARK_OWNED_JS = r"""
(() => {
  const words = __OWNED__;
  const label = (el) => (el.textContent || '').replace(/\s+/g, ' ').trim().toLowerCase();
  const usable = (el) => {
    const r = el.getBoundingClientRect();
    if (!(r.width > 0 && r.height > 0)) return false;
    if (el.disabled || el.getAttribute('aria-disabled') === 'true') return false;
    return !el.checkVisibility
      || el.checkVisibility({checkOpacity: true, checkVisibilityCSS: true});
  };
  // one and only one, else we do not know which it is
  const press = (step, found) => {
    if (found.length !== 1) return 'not-found';
    const el = found[0];
    el.scrollIntoView({block: 'center', behavior: 'instant'});
    const r = el.getBoundingClientRect();
    const x = r.x + r.width/2, y = r.y + r.height/2;
    if (!el.contains(document.elementFromPoint(x, y))) return 'not-found';
    return JSON.stringify({step, x, y});
  };
  const buttons = (root, list) => [...root.querySelectorAll('button')]
    .filter((el) => list.includes(label(el)) && usable(el));

  // Play can be under the window, so waiting is not the same as nothing there
  const inWindow = (step, found) => {
    const answer = press(step, found);
    return answer === 'not-found' ? 'busy' : answer;
  };

  const dialog = document.querySelector('gfn-ownership-dialog');
  if (!dialog) return press('open', buttons(document, words.mark));

  const stores = dialog.querySelector('gfn-platform-selection-content');
  if (stores) {
    return inWindow('store', [...stores.querySelectorAll('button.platform-option')].filter((el) => {
      const name = el.querySelector('.platform-option__name');
      return name && label(name) === 'steam' && usable(el);
    }));
  }
  const footer = dialog.querySelector('.stage-layout__footer-actions');
  if (!footer) return 'busy';
  if (dialog.querySelector('.stage-layout__header-check')) {
    return inWindow('done', buttons(footer, words.done));
  }
  // we only know what somebody has on Steam, so never say it about an other store
  const tags = dialog.querySelector('.stage-layout__platform-tags');
  if (![...(tags ? tags.querySelectorAll('span') : [])].some((el) => label(el) === 'steam')) {
    return 'busy';
  }
  // never Connect, that gives the account of Steam to them
  const skip = buttons(footer, words.skip);
  if (skip.length) return inWindow('skip', skip);
  // a free game has the same words on it again, the others have Continue
  const message = dialog.querySelector('gfn-message-content');
  return inWindow('confirm', buttons(footer, message ? words.proceed : words.mark));
})()
"""


def script() -> str:
    return MARK_OWNED_JS.replace("__OWNED__", json.dumps(OWNED_WORDS))


def is_theirs(game: dict, owned: list, provider: str) -> bool:
    """Free or bought, and on Steam. False when we do not know for sure."""
    if game.get("chosen_storefront") not in (None, "", "steam"):
        return False
    routes = game.get("providers")
    on_steam = any(
        isinstance(route, dict) and route.get("provider") == provider
        and route.get("storefront") == "steam"
        for route in (routes if isinstance(routes, list) else []))
    app_id = game.get("steam_app_id")
    bought = bool(app_id) and str(app_id) in {str(one) for one in owned}
    return on_steam and (game.get("is_free") is True or bought)


class Marker:
    """What was pressed already, and if we may press at all."""

    def __init__(self, ask, log) -> None:
        self._ask, self._log = ask, log
        self._allowed = None
        self._pressed = []
        self._page = None

    def stay_on(self, page, there: bool) -> None:
        """The answer is about the game of this page, an other one needs its own."""
        if self._page is None:
            # the address still changes while the page loads, so from the button on
            self._page = page if there else None
            return
        if self._page != page and self._allowed is not False:
            self._log("the page is an other one now, so Mark as owned is up to you")
            self._allowed = False

    def read(self, answer):
        """The button that is there, "busy" when their window has nothing for us,
        or None when there is no window and no button."""
        if answer == "busy":
            return "busy"
        try:
            hit = json.loads(answer) if isinstance(answer, str) else None
        except ValueError:
            return None
        if not isinstance(hit, dict) or not {"step", "x", "y"} <= hit.keys():
            return None
        # a window that we did not open, so somebody is busy there
        if hit["step"] != "open" and not self._pressed:
            return "busy"
        return hit

    def may_press(self, step: str) -> bool:
        """Asks only when the button is there, most games never need it."""
        if self._allowed is None:
            self._allowed = bool(self._ask())
            if not self._allowed:
                self._log("not sure that you have this game, so Mark as owned is up to you")
        if not self._allowed or self._pressed.count(step) >= MAX_TRIES:
            return False
        self._pressed.append(step)
        return True
