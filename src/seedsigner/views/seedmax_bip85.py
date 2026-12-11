"""
Seed Max (0038): the words of a BIP-85 child seed on one screen, numbered in columns
(gui/screens/seedmax_words.SeedMaxChildWordsScreen), instead of SeedSigner's 4-word pages.
SeedWordsView (pinned to SeedSigner 0.8.8) is unchanged: `View.run_screen()` hands its
pages here when it shows a BIP-85 child on the Max.

SeedWordsView pages through the words (page 1 -> 2 -> 3, then the backup test prompt).
Here page 1 shows all the words; "Done" answers "Next" (index 0, the page's only button),
and the following pages answer "Next" at once, without showing, until the last one
answers "Done" (also index 0): the View then goes on exactly as after its last page.
Going Back from after the words steps back through those pages silently to page 1,
which shows the words again. Back on the words: SeedSigner's Back (the warning before).
A page is skipped only while `controller.seedmax_child_pages` names that same child and
that page; anything else clears it.

0045: "Load into session" next to "Done", then a confirmation
(SeedMaxBIP85LoadView: child, words, fingerprint, parent; Load or Cancel). On Load
the child becomes the pending seed and the flow goes on to SeedSigner's SeedFinalizeView
(fingerprint, optional passphrase, Done), as for a seed typed in: it joins the seeds in
memory, RAM only, lost at power-off like every other seed. So a child can be a cosigner
in the multisig coordinator and sign. A child already loaded is not added twice
(SeedStorage.finalize_pending_seed). The history is cleared: Back never leads to the
words again. A flow left half-done (a PSBT waiting for its seed, the address explorer)
is dropped, as the Tools menu does, so it can't take over the child (review P2).
SeedWordsView stays unchanged: the hook sets `view.seedmax_after_run`, which Destination
returns in place of the View's own next step.

Where a child comes from (review P1): the backup of the parent also backs up
every child, so a multisig wallet with the parent and its child, or two children of one
parent, can be spent with that one backup. The coordinator warns about it
(views/seedmax_multisig.py), and so does a scanned multisig descriptor
(views/seedmax_wallets.py). The keys are compared by fingerprint, so a key whose seed
was discarded (or was never loaded, like a scanned xpub) is still recognised if the Max
knows its place in the family (second review N1). `origin()` knows a child loaded from here (the Max keeps,
in RAM, the SHA-256 of its words and where it comes from) and also a child typed in by
hand, if its parent is loaded: the children #0-#20 of 12 and 24 words of every loaded
seed are derived once (only the SHA-256 of their words, and their fingerprints, are
kept).
"""
import hashlib
import hmac

PAGES_ATTR = "seedmax_child_pages"
ORIGINS_ATTR = "seedmax_bip85_origins"          # SHA-256 of the words -> (parent fp, index, words)
CHILDREN_ATTR = "seedmax_bip85_children"        # SHA-256 of a seed -> {SHA-256 of a child's words: (index, words)}
FAMILY_ATTR = "seedmax_bip85_family"            # fingerprint of a child -> fingerprint of its parent
CHILD_FPS_ATTR = "seedmax_bip85_child_fps"      # SHA-256 of a seed -> {fingerprint of a child: (index, words)}
SEARCH_INDEXES = range(21)                      # children #0-#20
SEARCH_LENGTHS = (12, 24)                       # SeedSigner's BIP-85 lengths
_HARDENED = 0x80000000


def words_hash(words) -> bytes:
    return hashlib.sha256(" ".join(words).encode()).digest()


def remember_origin(controller, words, parent_fingerprint: str, index: int, num_words: int,
                    child_fingerprint: str = None):
    origins = getattr(controller, ORIGINS_ATTR, None)
    if not isinstance(origins, dict):
        origins = {}
        setattr(controller, ORIGINS_ATTR, origins)
    origins[words_hash(words)] = (parent_fingerprint, index, num_words)
    if child_fingerprint:
        _family(controller)[child_fingerprint] = parent_fingerprint


def _family(controller) -> dict:
    family = getattr(controller, FAMILY_ATTR, None)
    if not isinstance(family, dict):
        family = {}
        setattr(controller, FAMILY_ATTR, family)
    return family


def child_fingerprints(controller, seed, network: str) -> dict:
    """
    {fingerprint: (index, words)} of the children #0-#20 of 12 and 24 words of `seed`,
    without passphrase. Kept per seed in RAM (fingerprints only). The slow part (PBKDF2
    and a master key per child, about 2 s per seed on a Pi Zero, estimated), so it is
    only called when a wallet is checked, once per seed.
    """
    from seedsigner.models.seed import Seed
    cache = getattr(controller, CHILD_FPS_ATTR, None)
    if not isinstance(cache, dict):
        cache = {}
        setattr(controller, CHILD_FPS_ATTR, cache)
    key = hashlib.sha256(seed.seed_bytes).digest()
    if key not in cache:
        found = {}
        for num_words in SEARCH_LENGTHS:
            for index in SEARCH_INDEXES:
                words = seed.get_bip85_child_mnemonic(index, num_words).split()
                found[Seed(words).get_fingerprint(network)] = (index, num_words)
        cache[key] = found
    return cache[key]


def learn_family(controller, network: str) -> dict:
    """
    Second review N1, by fingerprint, added to what the Max already knows (a seed loaded
    from the BIP-85 screen stays known after it, or its parent, is discarded):
    * the parent of every loaded seed known to be a BIP-85 child;
    * the children #0-#20 of 12 and 24 words (without passphrase) of every loaded seed,
      so that the xpub of such a child is recognised even if it was never loaded here.
    Fingerprints only.
    """
    family = _family(controller)
    cache = getattr(controller, CHILD_FPS_ATTR, None)
    missing = [s for s in controller.storage.seeds if getattr(s, "bip85_supported", False)
               and not (isinstance(cache, dict) and hashlib.sha256(s.seed_bytes).digest() in cache)]
    loading = _start_loading() if missing else None
    try:
        _learn(controller, family, network)
    finally:
        _stop_loading(loading)
    return family


def _start_loading():
    """ third review R1: the first check of a seed takes seconds on a Pi Zero: say so """
    try:
        from gettext import gettext as _
        from seedsigner.gui.screens.screen import LoadingScreenThread
        thread = LoadingScreenThread(text=_("Checking BIP-85 keys..."))
        thread.start()
        return thread
    except Exception:
        return None


def _stop_loading(thread):
    if thread is None:
        return
    try:
        thread.stop()
        thread.join(timeout=2)      # bounded: a spinner must never hold the flow
    except Exception:
        pass


def _learn(controller, family: dict, network: str):
    for seed in controller.storage.seeds:
        if not getattr(seed, "bip85_supported", False):
            continue
        fp = seed.get_fingerprint(network)
        found = origin(controller, seed, network)
        if found:
            family[fp] = found[0]
        for child_fp in child_fingerprints(controller, seed, network):
            if child_fp != fp:
                family.setdefault(child_fp, fp)


def fingerprint_ancestors(controller, fingerprint: str) -> list:
    family = _family(controller)
    chain = []
    current = fingerprint
    for _ in range(5):
        parent = family.get(current)
        if not parent or parent in chain or parent == fingerprint:
            break
        chain.append(parent)
        current = parent
    return chain


def common_backup(controller, fa: str, fb: str):
    """
    By fingerprint, loaded or not: the fingerprint of the seed whose backup alone covers
    both (one is the other's BIP-85 ancestor, or they share one), else None. Call
    learn_family() first.
    """
    if not fa or not fb or fa == fb:
        return None
    up_a, up_b = fingerprint_ancestors(controller, fa), fingerprint_ancestors(controller, fb)
    if fa in up_b:
        return fa
    if fb in up_a:
        return fb
    for fp in up_a:
        if fp in up_b:
            return fp
    return None


def same_backup_pair(controller, fingerprints, network: str):
    """
    (a, b, common) for the first two of `fingerprints` covered by one backup, else None.
    The same fingerprint twice (one seed at two accounts) counts too (third review R3).
    """
    fps = list(fingerprints)
    for i, a in enumerate(fps):
        if a in fps[i + 1:]:
            return a, a, a
    learn_family(controller, network)
    for i, a in enumerate(fps):
        for b in fps[i + 1:]:
            common = common_backup(controller, a, b)
            if common:
                return a, b, common
    return None


def children_of(controller, seed) -> dict:
    """
    {SHA-256 of the words: (index, words)} of the children #0-#20 of 12 and 24 words of
    `seed` (same derivation as Seed.get_bip85_child_mnemonic, the common path derived
    once). Kept per seed in RAM.
    """
    from embit import bip32, bip39
    cache = getattr(controller, CHILDREN_ATTR, None)
    if not isinstance(cache, dict):
        cache = {}
        setattr(controller, CHILDREN_ATTR, cache)
    key = hashlib.sha256(seed.seed_bytes).digest()
    if key not in cache:
        root = bip32.HDKey.from_seed(seed.seed_bytes)
        app = root.derive([_HARDENED + 83696968, _HARDENED + 39, _HARDENED + 0])
        found = {}
        for num_words in SEARCH_LENGTHS:
            branch = app.derive([_HARDENED + num_words])
            for index in SEARCH_INDEXES:
                node = branch.derive([_HARDENED + index])
                entropy = hmac.new(b"bip-entropy-from-k", node.secret, digestmod="sha512").digest()
                words = bip39.mnemonic_from_bytes(entropy[:num_words * 4 // 3]).split()
                found[words_hash(words)] = (index, num_words)
        cache[key] = found
    return cache[key]


def origin(controller, seed, network: str):
    """ (parent fingerprint, index, words) if `seed` is a BIP-85 child the Max knows of, else None """
    if not getattr(seed, "bip85_supported", False):
        return None
    h = words_hash(seed.mnemonic_list)
    origins = getattr(controller, ORIGINS_ATTR, None)
    if isinstance(origins, dict) and h in origins:
        return origins[h]
    for parent in controller.storage.seeds:
        if parent is seed or not getattr(parent, "bip85_supported", False):
            continue
        hit = children_of(controller, parent).get(h)
        if hit:
            return (parent.get_fingerprint(network),) + hit
    return None


def ancestors(controller, seed, network: str) -> list:
    """ fingerprints of the parent, the grandparent, ... as far as the Max knows them """
    chain = []
    current = seed
    for _ in range(5):
        found = origin(controller, current, network)
        if not found or found[0] in chain:
            break
        chain.append(found[0])
        current = next((s for s in controller.storage.seeds if s.get_fingerprint(network) == found[0]), None)
        if current is None:
            break
    return chain


def common_origin(controller, a, b, network: str):
    """
    The fingerprint of the seed whose backup alone covers both `a` and `b` (one is the
    other's BIP-85 ancestor, or they share one), else None.
    """
    fa, fb = a.get_fingerprint(network), b.get_fingerprint(network)
    up_a, up_b = ancestors(controller, a, network), ancestors(controller, b, network)
    if fa in up_b:
        return fa
    if fb in up_a:
        return fb
    for fp in up_a:
        if fp in up_b:
            return fp
    return None


def applies(view, Screen_cls) -> bool:
    from seedsigner.hardware import hw_profile
    if not hw_profile.is_max_profile():
        return False
    from seedsigner.gui.screens import seed_screens
    from seedsigner.views.seed_views import SeedWordsView
    return (Screen_cls is seed_screens.SeedWordsScreen and isinstance(view, SeedWordsView)
            and getattr(view, "bip85_data", None) is not None)


def run(view, kwargs: dict):
    from seedsigner.gui.screens.screen import RET_CODE__BACK_BUTTON
    from seedsigner.gui.screens.seedmax_words import SeedMaxChildWordsScreen
    from seedsigner.models.settings_definition import SettingsConstants

    controller = view.controller
    data = view.bip85_data
    # v6: SeedSigner 0.8.8 passes the Seed itself, no longer its number in the list
    child = (id(view.seed), data["child_index"], data["num_words"])
    page, pages = view.page_index, kwargs["num_pages"]
    pending = getattr(controller, PAGES_ATTR, None)
    setattr(controller, PAGES_ATTR, None)

    if page > 0:
        if pending == (child, page):
            # forward after "Done" on the words: next page, or the end
            if page < pages - 1:
                setattr(controller, PAGES_ATTR, (child, page + 1))
            return 0
        return RET_CODE__BACK_BUTTON            # coming back: down to page 1, the words

    words = view.seed.get_bip85_child_mnemonic(data["child_index"], data["num_words"]).split()
    network = view.settings.get_value(SettingsConstants.SETTING__NETWORK)
    from gettext import gettext as _
    view.screen = SeedMaxChildWordsScreen(
        title=_("Child #{}").format(data["child_index"]),
        words=words,
        parent_fingerprint=view.seed.get_fingerprint(network),
        button_label=_("Done"),
        load_label=_("Load into session"),
    )
    result = view.screen.display()
    if result == RET_CODE__BACK_BUTTON:
        return result
    if result == SeedMaxChildWordsScreen.LOAD:
        from seedsigner.views.view import Destination
        view.seedmax_after_run = Destination(SeedMaxBIP85LoadView, view_args=dict(
            seed=view.seed, child_index=data["child_index"], num_words=data["num_words"]))
        return 0
    if pages > 1:
        setattr(controller, PAGES_ATTR, (child, 1))
    return 0



from seedsigner.views.view import View as _View


class SeedMaxBIP85LoadView(_View):
    """
    0045 (review P3): "Load into session" asks once more, with what is about to be loaded:
    Load or Cancel (Cancel and Back return to the words). A stray tap on the words screen
    loads nothing.
    """
    def __init__(self, seed: "Seed", child_index: int, num_words: int):
        super().__init__()
        self.seed = seed
        self.child_index = child_index
        self.num_words = num_words


    def run(self):
        from gettext import gettext as _
        from seedsigner.gui.components import GUIConstants, SeedSignerIconConstants
        from seedsigner.gui.screens.screen import ButtonOption, LargeIconStatusScreen
        from seedsigner.models.seed import Seed
        from seedsigner.models.settings_definition import SettingsConstants
        from seedsigner.views.seed_views import SeedFinalizeView
        from seedsigner.views.view import BackStackView, Destination

        parent = self.seed
        network = self.settings.get_value(SettingsConstants.SETTING__NETWORK)
        words = parent.get_bip85_child_mnemonic(self.child_index, self.num_words).split()
        child = Seed(words)
        parent_fp = parent.get_fingerprint(network)
        load, cancel = ButtonOption("Load"), ButtonOption("Cancel")
        selected = self.run_screen(
            LargeIconStatusScreen,
            title=_("BIP-85"),
            status_icon_name=SeedSignerIconConstants.FINGERPRINT,
            status_color=GUIConstants.INFO_COLOR,
            status_headline=_("Load child #{} into session?").format(self.child_index),
            text=_("{n} words · {fp}\nfrom {parent}\nIn memory until power-off.").format(
                n=self.num_words, fp=child.get_fingerprint(network), parent=parent_fp),
            button_data=[load, cancel],
        )
        if not (isinstance(selected, int) and not isinstance(selected, bool) and selected == 0):
            return Destination(BackStackView)

        # A flow left half-done must not take over the child (review P2), as in Tools
        self.controller.resume_main_flow = None
        self.controller.address_explorer_data = None
        self.controller.unverified_address = None
        remember_origin(self.controller, words, parent_fp, self.child_index, self.num_words,
                        child_fingerprint=child.get_fingerprint(network))
        self.controller.storage.set_pending_seed(child)
        return Destination(SeedFinalizeView, clear_history=True)
