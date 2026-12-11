"""
Seed Max (0037): the Max's own menus, through SeedSigner's FlowTest (the Controller's
real routing, screens mocked).
"""
from base import FlowTest, FlowStep

from seedsigner.models.seed import Seed
from seedsigner.views.view import MainMenuView
from seedsigner.views import seed_views, seedmax_tools, settings_views


class TestSeedMaxFlows(FlowTest):

    def test_tools_bip85_from_a_loaded_seed(self):
        seed = Seed(["abandon"] * 11 + ["about"])
        self.controller.storage.set_pending_seed(seed)
        self.controller.storage.finalize_pending_seed()
        self.run_sequence([
            FlowStep(MainMenuView, button_data_selection=MainMenuView.TOOLS),
            FlowStep(seedmax_tools.SeedMaxToolsMenuView, button_data_selection=seedmax_tools.SeedMaxToolsMenuView.BIP85),
            FlowStep(seedmax_tools.SeedMaxBIP85SelectSeedView, screen_return_value=0),
            FlowStep(seed_views.SeedBIP85SelectNumWordsView, button_data_selection=seed_views.SeedBIP85SelectNumWordsView.WORDS_12),
            FlowStep(seed_views.SeedBIP85SelectChildIndexView, screen_return_value=0),
            FlowStep(seed_views.SeedWordsWarningView),
        ])

    def test_tools_bip85_without_seed_loads_one(self):
        self.run_sequence([
            FlowStep(MainMenuView, button_data_selection=MainMenuView.TOOLS),
            FlowStep(seedmax_tools.SeedMaxToolsMenuView, button_data_selection=seedmax_tools.SeedMaxToolsMenuView.BIP85),
            FlowStep(seedmax_tools.SeedMaxBIP85SelectSeedView, button_data_selection=seedmax_tools.SeedMaxBIP85SelectSeedView.LOAD),
            FlowStep(seed_views.LoadSeedView),
        ])

    def test_seed_options_offer_bip85(self):
        """ BIP-85 fixed on: the parent's seed options also offer it """
        seed = Seed(["abandon"] * 11 + ["about"])
        self.controller.storage.set_pending_seed(seed)
        self.controller.storage.finalize_pending_seed()
        self.run_sequence([
            FlowStep(seed_views.SeedOptionsView, button_data_selection=seed_views.SeedOptionsView.BIP85_CHILD_SEED),
            FlowStep(seed_views.SeedBIP85SelectNumWordsView),
        ], initial_destination_view_args=dict(seed=self.controller.storage.seeds[0]))

    def test_tools_back_to_home(self):
        from seedsigner.gui.screens.screen import RET_CODE__BACK_BUTTON
        self.run_sequence([
            FlowStep(MainMenuView, button_data_selection=MainMenuView.TOOLS),
            FlowStep(seedmax_tools.SeedMaxToolsMenuView, screen_return_value=RET_CODE__BACK_BUTTON),
            FlowStep(MainMenuView),
        ])

    def test_tools_clears_a_half_done_flow(self):
        """ review of 0037: Address explorer > enter a seed > Back to Tools > BIP-85 > Load a seed """
        from seedsigner.controller import Controller
        from seedsigner.gui.screens.screen import RET_CODE__BACK_BUTTON
        from seedsigner.views import tools_views
        self.run_sequence([
            FlowStep(MainMenuView, button_data_selection=MainMenuView.TOOLS),
            FlowStep(seedmax_tools.SeedMaxToolsMenuView, button_data_selection=seedmax_tools.SeedMaxToolsMenuView.ADDRESS_EXPLORER),
            FlowStep(tools_views.ToolsAddressExplorerSelectSourceView, button_data_selection=tools_views.ToolsAddressExplorerSelectSourceView.TYPE_12WORD),
            FlowStep(seed_views.SeedMnemonicEntryView, screen_return_value=RET_CODE__BACK_BUTTON),
            FlowStep(tools_views.ToolsAddressExplorerSelectSourceView, screen_return_value=RET_CODE__BACK_BUTTON),
            FlowStep(seedmax_tools.SeedMaxToolsMenuView, button_data_selection=seedmax_tools.SeedMaxToolsMenuView.BIP85),
            FlowStep(seedmax_tools.SeedMaxBIP85SelectSeedView, button_data_selection=seedmax_tools.SeedMaxBIP85SelectSeedView.LOAD),
            FlowStep(seed_views.LoadSeedView),
        ])
        assert self.controller.resume_main_flow is None and self.controller.address_explorer_data is None


from base import BaseTest


class TestSeedMaxChildWords(BaseTest):
    """
    0038: a BIP-85 child's words on one screen. Run with the real View.run_screen and the
    Controller's back-stack rules; only the screen's display() is scripted.
    """
    def setup_method(self):
        super().setup_method()
        from seedsigner.gui.renderer import Renderer
        self.renderer = Renderer.get_instance()
        self.saved_size = (self.renderer.canvas_width, self.renderer.canvas_height)
        self.renderer.canvas_width, self.renderer.canvas_height = 480, 320

    def teardown_method(self):
        self.renderer.canvas_width, self.renderer.canvas_height = self.saved_size
        super().teardown_method()

    def drive(self, start, answers, stop_at):
        """ the Controller's loop; `answers` feed the child-words screen, in order """
        from unittest.mock import patch
        from seedsigner.gui.screens.seedmax_words import SeedMaxChildWordsScreen
        from seedsigner.views.view import BackStackView
        shown, visited = [], []
        controller = self.controller

        def display(screen):
            shown.append(list(screen.words))
            return answers.pop(0)

        controller.back_stack = [start]
        destination = start
        with patch.object(SeedMaxChildWordsScreen, "display", display), \
                patch.object(SeedMaxChildWordsScreen, "_render", lambda self: None):
            for _ in range(50):
                visited.append((destination.View_cls.__name__, (destination.view_args or {}).get("page_index")))
                if destination.View_cls.__name__ == stop_at:
                    return shown, visited
                nxt = destination.run()
                if nxt.View_cls is BackStackView:
                    nxt = controller.pop_prev_from_back_stack()
                if not controller.back_stack or controller.back_stack[-1] != nxt:
                    controller.back_stack.append(nxt)
                destination = nxt
        raise AssertionError(visited)

    def child(self, num_words=12, index=0):
        from seedsigner.views.view import Destination
        seed = Seed(["abandon"] * 11 + ["about"])
        self.controller.storage.set_pending_seed(seed)
        self.controller.storage.finalize_pending_seed()
        return Destination(seed_views.SeedWordsView, view_args=dict(
            seed=self.controller.storage.seeds[0], page_index=0, bip85_data=dict(child_index=index, num_words=num_words)))

    def test_all_words_on_one_screen_then_on(self):
        for num_words, pages in ((12, 3), (24, 6)):
            shown, visited = self.drive(self.child(num_words), [0], "SeedWordsBackupTestPromptView")
            expected = Seed(["abandon"] * 11 + ["about"]).get_bip85_child_mnemonic(0, num_words).split()
            assert shown == [expected], "all the child's words, once"
            assert [p for v, p in visited if v == "SeedWordsView"] == list(range(pages))
            assert getattr(self.controller, "seedmax_child_pages", None) is None
        # a fixed BIP-85 case (not the BIP-85 spec vector): abandon x11 about, child #0, 12 words
        twelve = Seed(["abandon"] * 11 + ["about"]).get_bip85_child_mnemonic(0, 12).split()
        assert twelve == "prosper short ramp prepare exchange stove life snack client enough purpose fold".split()

    def test_back_from_after_the_words_shows_them_again(self):
        """ Back from the backup prompt: the silent pages step back, the words come again """
        from seedsigner.gui.screens.screen import RET_CODE__BACK_BUTTON
        from unittest.mock import patch
        from seedsigner.views.view import BackStackView
        start = self.child(12)
        shown, visited = self.drive(start, [0], "SeedWordsBackupTestPromptView")
        # now Back from the prompt, as the Controller does
        controller = self.controller
        prev = controller.pop_prev_from_back_stack()
        answers = [RET_CODE__BACK_BUTTON]
        from seedsigner.gui.screens.seedmax_words import SeedMaxChildWordsScreen
        seen = []

        def display(screen):
            seen.append(len(screen.words))
            return answers.pop(0)

        destination = prev
        trail = []
        with patch.object(SeedMaxChildWordsScreen, "display", display), \
                patch.object(SeedMaxChildWordsScreen, "_render", lambda self: None):
            for _ in range(10):
                trail.append((destination.View_cls.__name__, (destination.view_args or {}).get("page_index")))
                nxt = destination.run()
                if nxt.View_cls is BackStackView:
                    nxt = controller.pop_prev_from_back_stack()
                destination = nxt
                if seen:
                    break
        assert seen == [12], f"the words shown again after Back: {trail}"
        assert trail[0] == ("SeedWordsView", 2) and trail[-1] == ("SeedWordsView", 0), trail

    def test_stale_page_marker_never_skips_a_seed_words_page(self):
        """ a marker for another child or page is ignored: the words are shown """
        for stale in [((0, 5, 12), 1), ((0, 0, 24), 1), ((0, 0, 12), 2), "x", None]:
            self.controller.seedmax_child_pages = stale
            shown, visited = self.drive(self.child(12), [0], "SeedWordsBackupTestPromptView")
            assert len(shown) == 1 and len(shown[0]) == 12, stale

    def test_normal_seed_words_keep_seedsigners_pages(self):
        """ the parent's own words (no BIP-85): SeedSigner's screen, 4 words a page """
        from seedsigner.views import seedmax_bip85
        from seedsigner.gui.screens import seed_screens
        self.child(12)
        view = seed_views.SeedWordsView(seed=self.controller.storage.seeds[0], page_index=0)
        assert not seedmax_bip85.applies(view, seed_screens.SeedWordsScreen)


class TestSeedMaxChildLoad(TestSeedMaxChildWords):
    """
    0045: "Load into session" on the child's words, a confirmation,
    then SeedSigner's SeedFinalizeView: the child joins the seeds in memory (RAM only), once.
    """
    PARENT = ["abandon"] * 11 + ["about"]
    CHILD0 = "prosper short ramp prepare exchange stove life snack client enough purpose fold".split()

    def _child_dest(self, num_words, index, seed_num=0):
        from seedsigner.views.view import Destination
        return Destination(seed_views.SeedWordsView, view_args=dict(
            seed=self.controller.storage.seeds[seed_num], page_index=0, bip85_data=dict(child_index=index, num_words=num_words)))

    def to_confirm(self, num_words=12, index=0, seed_num=0):
        from seedsigner.gui.screens.seedmax_words import SeedMaxChildWordsScreen
        start = self.child(num_words, index) if not self.controller.storage.seeds else \
            self._child_dest(num_words, index, seed_num)
        shown, visited = self.drive(start, [SeedMaxChildWordsScreen.LOAD], "SeedMaxBIP85LoadView")
        return shown, visited

    def confirm(self, answer=0, num_words=12, index=0, seed_num=0):
        """ the confirmation screen; returns (destination, screen kwargs) """
        from seedsigner.views.seedmax_bip85 import SeedMaxBIP85LoadView
        seen = {}
        view = SeedMaxBIP85LoadView(seed=self.controller.storage.seeds[seed_num], child_index=index, num_words=num_words)
        view.run_screen = lambda cls, **kw: (seen.update(kw), answer)[1]
        return view.run(), seen

    def load(self, num_words=12, index=0, seed_num=0):
        self.to_confirm(num_words, index, seed_num)
        return self.confirm(0, num_words, index, seed_num)

    def finalize(self):
        from unittest.mock import patch
        view = seed_views.SeedFinalizeView()
        with patch.object(seed_views.SeedFinalizeView, "run_screen", lambda self, cls, **kw: 0):
            return view.run()

    def test_load_asks_first_and_loads_nothing_until_confirmed(self):
        shown, visited = self.to_confirm()
        assert shown == [self.CHILD0], "the words are shown once, before loading"
        assert [v for v, _p in visited] == ["SeedWordsView", "SeedMaxBIP85LoadView"], visited
        assert self.controller.storage.get_pending_seed() is None, "nothing pending before Load"
        assert getattr(self.controller, "seedmax_child_pages", None) is None

    def test_confirmation_shows_what_is_loaded(self):
        self.child(12)
        dest, kw = self.confirm(1)
        child_fp = Seed(self.CHILD0).get_fingerprint("M")
        assert "#0" in kw["status_headline"]
        assert "12 words" in kw["text"] and child_fp in kw["text"] and "73c5da0a" in kw["text"]
        assert [b.button_label for b in kw["button_data"]] == ["Load", "Cancel"]

    def test_cancel_and_back_load_nothing(self):
        from seedsigner.gui.screens.screen import RET_CODE__BACK_BUTTON
        from seedsigner.views.view import BackStackView
        self.child(12)
        for answer in (1, RET_CODE__BACK_BUTTON, None, "x", False, 0.0):
            dest, _kw = self.confirm(answer)
            assert dest.View_cls is BackStackView
            assert self.controller.storage.get_pending_seed() is None
            assert len(self.controller.storage.seeds) == 1

    def test_load_goes_to_finalize_with_the_child_pending(self):
        self.child(12)
        dest, _kw = self.load()
        assert dest.View_cls is seed_views.SeedFinalizeView and dest.clear_history
        pending = self.controller.storage.get_pending_seed()
        assert pending is not None and pending.mnemonic_list == self.CHILD0
        assert pending.passphrase == ""
        assert len(self.controller.storage.seeds) == 1, "nothing in memory before Done on Finalize"

    def test_load_drops_a_half_done_flow(self):
        """ review P2: a PSBT waiting for its seed must not take over the child """
        from seedsigner.controller import Controller
        self.child(12)
        self.controller.resume_main_flow = Controller.FLOW__PSBT
        self.controller.address_explorer_data = {"x": 1}
        self.controller.unverified_address = "bc1q..."
        self.load()
        assert self.controller.resume_main_flow is None
        assert self.controller.address_explorer_data is None and self.controller.unverified_address is None
        self.finalize()
        from seedsigner.gui.screens.screen import RET_CODE__BACK_BUTTON
        for flow in (Controller.FLOW__PSBT, Controller.FLOW__ADDRESS_EXPLORER, Controller.FLOW__SIGN_MESSAGE):
            self.controller.resume_main_flow = flow
            self.controller.storage.seeds[:] = self.controller.storage.seeds[:1]
            self.load()
            self.finalize()
            view = seed_views.SeedOptionsView(seed=self.controller.storage.seeds[1])
            view.run_screen = lambda cls, **kw: RET_CODE__BACK_BUTTON
            dest = view.run()
            assert dest.View_cls.__name__ not in ("PSBTOverviewView", "SeedExportXpubScriptTypeView",
                                                  "SeedSignMessageConfirmMessageView"), (flow, dest)

    def test_finalize_adds_the_child_once(self):
        self.child(12)
        self.load()
        dest = self.finalize()
        seeds = self.controller.storage.seeds
        assert len(seeds) == 2 and seeds[1].mnemonic_list == self.CHILD0
        assert dest.View_cls is seed_views.SeedOptionsView and dest.view_args == {"seed": self.controller.storage.seeds[1]}
        assert dest.clear_history
        # the same child again: no duplicate, its own options open
        self.load()
        dest = self.finalize()
        assert len(self.controller.storage.seeds) == 2
        assert dest.view_args == {"seed": self.controller.storage.seeds[1]}
        # another index or length: another seed
        self.load(24, 3)
        self.finalize()
        seeds = self.controller.storage.seeds
        assert len(seeds) == 3
        assert seeds[2].mnemonic_list == Seed(self.PARENT).get_bip85_child_mnemonic(3, 24).split()

    def test_load_is_remembered_with_its_parent(self):
        from seedsigner.views import seedmax_bip85
        self.child(12)
        self.load(12, 7)
        self.finalize()
        child = self.controller.storage.seeds[1]
        assert seedmax_bip85.origin(self.controller, child, "M") == ("73c5da0a", 7, 12)

    def test_done_still_goes_on_as_before(self):
        shown, visited = self.drive(self.child(12), [0], "SeedWordsBackupTestPromptView")
        assert [v for v, _p in visited][:2] == ["SeedWordsView", "SeedWordsView"]
        assert "SeedMaxBIP85LoadView" not in [v for v, _p in visited]
        assert self.controller.storage.get_pending_seed() is None
        assert len(self.controller.storage.seeds) == 1

    def test_loaded_child_can_cosign(self):
        """ the multisig coordinator offers the loaded child as a key """
        from seedsigner.views.seedmax_multisig import seed_can_cosign
        self.child(12)
        self.load()
        self.finalize()
        child = self.controller.storage.seeds[1]
        assert seed_can_cosign(child)
        assert child.get_fingerprint("M") != self.controller.storage.seeds[0].get_fingerprint("M")


class TestSeedMaxChildWordsScreenButtons:
    """ 0045: the two buttons of the child's words, and the 20 px gap between them """

    def screen(self, load_label):
        from unittest.mock import MagicMock
        from seedsigner.gui.screens.seedmax_words import SeedMaxChildWordsScreen
        s = SeedMaxChildWordsScreen.__new__(SeedMaxChildWordsScreen)
        s.load_label = load_label
        s.pending = None
        s.is_back_touch = lambda x, y: y < 40 and x < 60
        return s

    def tap(self, s, x, y):
        from unittest.mock import MagicMock
        s.pending = None
        ev = MagicMock(is_tap=True, x=x, y=y)
        s.handle_touch(ev)
        return s.pending

    def test_two_buttons(self):
        from seedsigner.gui.screens.seedmax_words import CHILD_LOAD_BUTTON, CHILD_DONE_BUTTON
        s = self.screen("Load into session")
        assert self.tap(s, 100, 287) == "load"
        assert self.tap(s, 380, 287) == "done"
        assert self.tap(s, 240, 287) is None, "the gap does nothing"
        dead = [x for x in range(200, 281) if self.tap(s, x, 287) is None]
        assert dead == list(range(231, 251)), f"20 px of no effect between the buttons: {dead}"
        assert self.tap(s, 230, 287) == "load" and self.tap(s, 251, 287) == "done"
        assert self.tap(s, 100, 200) is None, "the words are not buttons"

    def test_without_load_one_button(self):
        s = self.screen(None)
        assert self.tap(s, 100, 287) == "done"
        assert self.tap(s, 380, 287) == "done"
