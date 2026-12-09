"""
Seed Max: menus of SeedSigner's Views that the Max shows differently, without changing
those Views (tools_views.py and seed_views.py stay pinned to SeedSigner 0.8.7).

`View.run_screen()` hands these menus here. The screen gets the list without the hidden
entries; the index the user picks is translated back to the View's own list, so the View
routes exactly as before. A choice that isn't in the list shown is BACK: never an entry
the user didn't see.

* Load a seed (0037): no "Create a seed" (it led to SeedSigner's Tools,
  with New seed from photo/dice). 0049: no "Enter Electrum seed" either (the Electrum
  setting is fixed off, settings_definition), and two entries of the Max at the end:
  "Scan multisig descriptor" when nothing is in memory (Seeds then opens this menu
  directly; otherwise the entry is in the Seeds list) and "Calc 12th/24th word",
  SeedSigner's own tool. An added entry is not in the View's list: the View is told
  BACK, so it stays in the history, and `seedmax_after_run` (0045) sends the flow on.
* SeedSigner's Tools (0036): no "New seed" from photo or dice. On the Max the Home opens
  the Max's own Tools (views/seedmax_tools.py); this stays as a second guard.
"""
from seedsigner.gui.screens.screen import RET_CODE__BACK_BUTTON, ButtonOption

CALC_FINAL_WORD = ButtonOption("Calc 12th/24th word")


def _max() -> bool:
    from seedsigner.hardware import hw_profile
    return hw_profile.is_max_profile()


def hidden_entries(view) -> list:
    if not _max():
        return []
    from seedsigner.views.tools_views import ToolsMenuView
    from seedsigner.views.seed_views import LoadSeedView
    if isinstance(view, ToolsMenuView):
        return [ToolsMenuView.IMAGE, ToolsMenuView.DICE]
    if isinstance(view, LoadSeedView):
        return [LoadSeedView.CREATE]
    return []


def applies(view, kwargs: dict) -> bool:
    return "button_data" in kwargs and _max() and bool(hidden_entries(view) or added_entries(view))


def added_entries(view) -> list:
    """ (entry, destination) pairs the Max adds at the end of a SeedSigner menu """
    if not _max():
        return []
    from seedsigner.views.seed_views import LoadSeedView
    if isinstance(view, LoadSeedView):
        from seedsigner.views import seedmax_wallets
        from seedsigner.views.tools_views import ToolsCalcFinalWordNumWordsView
        from seedsigner.views.view import Destination
        added = []
        from seedsigner.views.seedmax_tools import SeedMaxBIP85SelectSeedView
        for_bip85 = any(d.View_cls is SeedMaxBIP85SelectSeedView for d in view.controller.back_stack)
        if not view.controller.storage.seeds and not seedmax_wallets.wallets(view.controller) and not for_bip85:
            # nothing in memory: Seeds opens this menu directly, so the descriptor scan is here
            # too. Not when the menu was opened to load a BIP-85 parent (review of 0049)
            added.append((seedmax_wallets.SeedMaxSeedsMenuView.SCAN_DESCRIPTOR, Destination(seedmax_wallets.SeedMaxScanDescriptorView)))
        added.append((CALC_FINAL_WORD, Destination(ToolsCalcFinalWordNumWordsView)))
        return added
    return []


def run(view, Screen_cls, kwargs: dict):
    hidden = hidden_entries(view)
    full = list(kwargs["button_data"])
    shown = [b for b in full if b not in hidden]
    added = added_entries(view)
    view.screen = Screen_cls(**dict(kwargs, button_data=shown + [entry for entry, _dest in added]))
    selected = view.screen.display()
    if isinstance(selected, int) and not isinstance(selected, bool) and 0 <= selected < len(shown):
        return full.index(shown[selected])
    if isinstance(selected, int) and not isinstance(selected, bool) and len(shown) <= selected < len(shown) + len(added):
        # the View itself goes BACK and stays in the history; the flow goes on from here
        view.seedmax_after_run = added[selected - len(shown)][1]
    # anything else, POWER included (these Views don't handle it): BACK
    return RET_CODE__BACK_BUTTON
