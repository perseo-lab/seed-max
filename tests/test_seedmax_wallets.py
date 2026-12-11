"""
Seed Max (0042): multisig wallets kept in memory (views/seedmax_wallets.py).

* the list: added once (whatever path loads the descriptor), at most 5, only real multisig
  wallets with the origin of every key;
* signing: a PSBT whose inputs all belong to one wallet in memory gets that wallet for
  SeedSigner's change check (end to end with SeedSigner's PSBTParser); any other PSBT gets
  nothing, and a descriptor already loaded is never replaced;
* the menus, through SeedSigner's FlowTest (the Controller's real routing).
"""
import pytest
from base import BaseTest, FlowTest, FlowStep

from embit import bip32
from embit.descriptor import Descriptor
from embit.networks import NETWORKS
from embit.psbt import PSBT, DerivationPath
from embit.transaction import Transaction, TransactionInput, TransactionOutput

from seedsigner.models.seed import Seed
from seedsigner.models.settings_definition import SettingsConstants
from seedsigner.views import seedmax_multisig as ms
from seedsigner.views import seedmax_wallets as mw
from seedsigner.views.view import MainMenuView, ErrorView

from test_seedmax_multisig import SEED_A, SEED_B, SEED_C, BENCH_DESCRIPTOR, BENCH_RECEIVE, seed, static_export

MAIN = SettingsConstants.MAINNET
SEED_D = "letter advice cage absurd amount doctor acoustic avoid letter advice cage above"
SEED_E = "army van defense carry jealous true garbage claim echo media make crunch"
SEED_F = "void come effort suffer camp survey warrior heavy shoot primary clutch crush open amazing screen patrol group space point ten exist slush involve unfold"
SEED_G = "panda eyebrow bullet gorilla call smoke muffin taste mesh discover soft ostrich alcohol speed nation flash devote level hobby quick inner drive ghost inside"


def descriptor(m, *words):
    return ms.build_descriptors(m, [ms.cosigner_from_seed(seed(w), MAIN) for w in words], MAIN)[1]


def bench():
    return descriptor(2, SEED_A, SEED_B, SEED_C)


def wallet_psbt(desc, inputs=((0, 5),), change=(1, 3), other_inputs=(), change_desc=None):
    """ a PSBT spending outputs of `desc` (branch, index) as a coordinator makes it, with a
    change output back to `desc` and a payment to someone else """
    vin = [TransactionInput(bytes([i + 1]) * 32, 0) for i in range(len(inputs) + len(other_inputs))]
    pay = TransactionOutput(30000, descriptor(2, SEED_D, SEED_E).derive(0, branch_index=0).script_pubkey())
    change_desc = change_desc or desc
    vout = [pay, TransactionOutput(15000, change_desc.derive(change[1], branch_index=change[0]).script_pubkey())]
    psbt = PSBT(Transaction(vin=vin, vout=vout))

    def fill(scope, d, branch, index, utxo=True):
        derived = d.derive(index, branch_index=branch)
        if utxo:
            scope.witness_utxo = TransactionOutput(50000, derived.script_pubkey())
        scope.witness_script = derived.witness_script()
        if d.sh:
            # v6: SeedSigner 0.8.8 refuses an input that commits to a redeem script it does not supply
            scope.redeem_script = derived.redeem_script()
        for k in d.keys:
            child = k.key.derive([branch, index])
            scope.bip32_derivations[child.key] = DerivationPath(k.origin.fingerprint, list(k.origin.derivation) + [branch, index])

    for scope, (branch, index) in zip(psbt.inputs, inputs):
        fill(scope, desc, branch, index)
    for scope, (d, branch, index) in zip(psbt.inputs[len(inputs):], other_inputs):
        fill(scope, d, branch, index)
    fill(psbt.outputs[1], change_desc, change[0], change[1], utxo=False)
    return psbt



class TestStore(BaseTest):
    def test_added_once_whatever_the_form(self):
        d = bench()
        assert mw.remember(self.controller, d) == (mw.ADDED, 0)
        # the same wallet scanned as text (<0;1>), with the keys in another order (sortedmulti)
        scanned = Descriptor.from_string(BENCH_DESCRIPTOR)
        assert mw.remember(self.controller, scanned) == (mw.EXISTING, 0)
        _t, reordered = ms.build_descriptors(2, [ms.cosigner_from_seed(seed(w), MAIN) for w in (SEED_C, SEED_A, SEED_B)], MAIN)
        assert mw.remember(self.controller, reordered) == (mw.EXISTING, 0)
        # another threshold with the same keys is another wallet, but a twin: not kept (0043)
        assert mw.remember(self.controller, descriptor(3, SEED_A, SEED_B, SEED_C)) == (mw.CLASH, 0)
        assert mw.remember(self.controller, descriptor(2, SEED_A, SEED_B, SEED_D)) == (mw.ADDED, 1)
        w = mw.wallets(self.controller)[0]
        assert w.label == "2 of 3 · 73c5 3f63 b868" and w.script_name == "P2WSH" and w.policy == (2, 3)
        assert w.export_text() == BENCH_DESCRIPTOR

    def test_at_most_five(self):
        words = [SEED_A, SEED_B, SEED_C, SEED_D, SEED_E, SEED_F, SEED_G]
        for i in range(5):
            assert mw.remember(self.controller, descriptor(2, words[i], words[i + 1]))[0] == mw.ADDED
        assert mw.remember(self.controller, descriptor(2, words[5], words[6])) == (mw.FULL, None)
        assert mw.remember(self.controller, descriptor(2, words[0], words[1])) == (mw.EXISTING, 0)
        assert len(mw.wallets(self.controller)) == mw.MAX_WALLETS == 5

    @pytest.mark.parametrize("text", [
        "wpkh([73c5da0a/84h/0h/0h]xpub6CatWdiZiodmUeTDp8LT5or8nmbKNcuyvz7WyksVFkKB4RHwCD3XyuvPEbvqAQY3rAPshWcMLoP2fMFMKHPJ4ZeZXYVUhLv1VMrjPC7PW6V/<0;1>/*)",
        "wsh(sortedmulti(2,xpub6DkFAXWQ2dHxq2vatrt9qyA3bXYU4ToWQwCHbf5XB2mSTexcHZCeKS1VZYcPoBd5X8yVcbXFHJR9R8UCVpt82VX1VhR28mCyxUFL4r6KFrf/<0;1>/*,xpub6FHZCoNb3tg3o1GAJQxSwgFNF8mLRtTk2GgkF7n5rwzoxBhUEdFWa8cyZRHqytAzKZWsKz8627cQEMCCfR5GDSv6yXegqirpgDUX41Pxybr/<0;1>/*))",
        "wsh(sortedmulti(2,[73c5da0a/48h/0h/0h/2h]xpub6DkFAXWQ2dHxq2vatrt9qyA3bXYU4ToWQwCHbf5XB2mSTexcHZCeKS1VZYcPoBd5X8yVcbXFHJR9R8UCVpt82VX1VhR28mCyxUFL4r6KFrf/0/*,[3f635a63/48h/0h/0h/2h]xpub6FHZCoNb3tg3o1GAJQxSwgFNF8mLRtTk2GgkF7n5rwzoxBhUEdFWa8cyZRHqytAzKZWsKz8627cQEMCCfR5GDSv6yXegqirpgDUX41Pxybr/0/*))",
    ])
    def test_not_wallets(self, text):
        """ single sig, keys without origin, receive branch only: not kept """
        assert mw.remember(self.controller, Descriptor.from_string(text)) == (mw.UNSUPPORTED, None)
        assert mw.remember(self.controller, None) == (mw.UNSUPPORTED, None)

    def test_own_keys_any_path(self):
        """ review of 0042 #6: a seed's key in a nested (…/1h) wallet is the seed's own """
        self.controller.storage.set_pending_seed(seed(SEED_A))
        self.controller.storage.finalize_pending_seed()
        a, b = (bip32.HDKey.from_seed(seed(w).seed_bytes) for w in (SEED_A, SEED_B))
        keys = ",".join("[{}/48h/0h/0h/1h]{}/<0;1>/*".format(r.my_fingerprint.hex(), r.derive("m/48h/0h/0h/1h").to_public().to_base58())
                        for r in (a, b))
        mw.remember(self.controller, Descriptor.from_string("sh(wsh(sortedmulti(2,{})))".format(keys)))
        assert mw.own_keys(self.controller, mw.wallets(self.controller)[0], MAIN) == ["73c5da0a"]

    def test_labels_tell_script_and_multi(self):
        """ one at a time: with the same keys they are twins and never together (0043) """
        body = BENCH_DESCRIPTOR.split("#")[0]
        nested = "sh(" + body.replace("/2h]", "/1h]") + ")"
        expected = {body: "2 of 3 · 73c5 3f63 b868",
                    nested: "2 of 3 · 73c5 3f63 b868 · P2SH-P2WSH"}
        for text, label in expected.items():
            self.controller.seedmax_wallets = []
            assert mw.remember(self.controller, Descriptor.from_string(text))[0] == mw.ADDED
            assert mw.wallets(self.controller)[0].label == label
        # v6: multi() is never kept (SeedSigner 0.8.8 verifies only sortedmulti)
        for text in (body.replace("sortedmulti", "multi"), nested.replace("sortedmulti", "multi")):
            self.controller.seedmax_wallets = []
            assert mw.remember(self.controller, Descriptor.from_string(text))[0] != mw.ADDED
            assert mw.wallets(self.controller) == []

    def test_nested_multisig_kept(self):
        a, b = (bip32.HDKey.from_seed(seed(w).seed_bytes) for w in (SEED_A, SEED_B))
        keys = ",".join("[{}/48h/0h/0h/1h]{}/<0;1>/*".format(r.my_fingerprint.hex(), r.derive("m/48h/0h/0h/1h").to_public().to_base58())
                        for r in (a, b))
        d = Descriptor.from_string("sh(wsh(sortedmulti(2,{})))".format(keys))
        status, num = mw.remember(self.controller, d)
        assert status == mw.ADDED and mw.wallets(self.controller)[num].script_name == "P2SH-P2WSH"
        assert Descriptor.from_string(mw.wallets(self.controller)[num].export_text()).derive(0).address() == d.derive(0).address()

    def test_loading_a_descriptor_does_not_keep_it(self):
        """ review of 0042 #3: only an accepted descriptor becomes a wallet """
        self.controller.multisig_wallet_descriptor = bench()
        assert mw.wallets(self.controller) == []

    def test_only_standard_branches(self):
        """ review of 0042 #4 and cross review 0043: other branches or steps after the xpub
        are not wallets of the list (they share receive addresses with the standard one) """
        mw.remember(self.controller, bench())
        body = BENCH_DESCRIPTOR.split("#")[0]
        for other in (body.replace("<0;1>", "<1;0>"), body.replace("<0;1>", "<2;3>"), body.replace("<0;1>", "<0;5>"),
                      body.replace("/<0;1>/*", "/7/<0;1>/*"), body.replace("/<0;1>/*", "/<1;0>/*", 1),
                      body.replace("/<0;1>/*", "/<0;1>/5", 1)):
            d = Descriptor.from_string(other)
            assert mw.find(self.controller, d) is None, other
            assert mw.wallet_identity(d) is None and mw.why_not_a_wallet(d) == mw.NOT_STANDARD, other
            assert mw.remember(self.controller, d) == (mw.UNSUPPORTED, None)

    def test_own_keys(self):
        for w in (SEED_A, SEED_C):
            self.controller.storage.set_pending_seed(seed(w))
            self.controller.storage.finalize_pending_seed()
        mw.remember(self.controller, bench())
        assert mw.own_keys(self.controller, mw.wallets(self.controller)[0], MAIN) == ["73c5da0a", "b8688df1"]
        # a wallet with the fingerprint of a loaded seed but another key: not "own"
        self.controller.seedmax_wallets = []
        d_key = ms.cosigner_from_seed(seed(SEED_D), MAIN)
        fake = Descriptor.from_string(BENCH_DESCRIPTOR.split("#")[0].replace(
            "[3f635a63/48h/0h/0h/2h]xpub6FHZCoNb3tg3o1GAJQxSwgFNF8mLRtTk2GgkF7n5rwzoxBhUEdFWa8cyZRHqytAzKZWsKz8627cQEMCCfR5GDSv6yXegqirpgDUX41Pxybr",
            "[b8688df1/48h/0h/0h/2h]" + d_key.xpub).replace("[b8688df1/48h/0h/0h/2h]xpub6FQya", "[0a0b0c0d/48h/0h/0h/2h]xpub6FQya"))
        assert mw.remember(self.controller, fake)[0] == mw.ADDED
        assert mw.own_keys(self.controller, mw.wallets(self.controller)[0], MAIN) == ["73c5da0a"]



class TestSigning(BaseTest):
    def test_psbt_of_a_wallet_in_memory_loads_it_and_change_verifies(self):
        from seedsigner.models.psbt_parser import PSBTParser
        mw.remember(self.controller, bench())
        psbt = wallet_psbt(bench(), inputs=((0, 5), (1, 2)))
        self.controller.multisig_wallet_descriptor = None
        self.controller.psbt = psbt
        # v6 (SeedSigner 0.8.8): until SeedSigner's parser has verified it, the wallet is
        # only a candidate: nothing is loaded
        assert self.controller.multisig_wallet_descriptor is None
        assert self.controller._seedmax_psbt_wallet is mw.wallets(self.controller)[0].descriptor
        # SeedSigner's own parser and descriptor check, unchanged, with the seed A signing
        self.controller.psbt_seed = seed(SEED_A)
        self.controller.psbt_parser = PSBTParser(psbt, seed(SEED_A), MAIN)
        parser = self.controller.psbt_parser
        loaded = self.controller.multisig_wallet_descriptor
        assert loaded is mw.wallets(self.controller)[0].descriptor
        assert parser.is_multisig and parser.num_change_outputs == 1
        assert parser.verified_multisig_descriptor is loaded
        assert parser.verify_multisig_output(loaded, change_num=0) is True

    def test_change_to_another_wallet_fails_the_check(self):
        """ inputs from the wallet, the "change" sent to another 2-of-3 that shares two keys:
        SeedSigner takes it for change (same policy, script from its own witness script); the
        wallet in memory is loaded and its check says NO (PSBTAddressVerificationFailedView),
        where without it the screen would offer "Skip verification" """
        from seedsigner.models.psbt_parser import PSBTParser
        mw.remember(self.controller, bench())
        other = descriptor(2, SEED_A, SEED_B, SEED_D)
        psbt = wallet_psbt(bench(), change_desc=other)
        self.controller.psbt = psbt
        wallet = mw.wallets(self.controller)[0].descriptor
        assert self.controller._seedmax_psbt_wallet is wallet
        self.controller.psbt_seed = seed(SEED_A)
        self.controller.psbt_parser = PSBTParser(psbt, seed(SEED_A), MAIN)
        parser = self.controller.psbt_parser
        assert parser.num_change_outputs == 1
        # v6: SeedSigner's verify_multisig_descriptor() refused it on the change: nothing is
        # loaded or recorded as verified, and the failure is kept for the Controller's loop
        assert self.controller.multisig_wallet_descriptor is None
        assert parser.verified_multisig_descriptor is None
        assert self.controller._seedmax_change_mismatch == (parser, 0)
        assert parser.verify_multisig_output(wallet, change_num=0) is False

    def test_change_check_screens(self):
        """ through SeedSigner's own PSBTChangeDetailsView: verified with the wallet in memory;
        a foreign change goes to the failure view """
        from unittest.mock import patch
        from seedsigner.models.psbt_parser import PSBTParser
        from seedsigner.views import psbt_views
        from seedsigner.views.view import View
        for change_desc, expect in ((None, True), (descriptor(2, SEED_A, SEED_B, SEED_D), False)):
            BaseTest.reset_controller()
            self.controller = __import__("seedsigner.controller", fromlist=["Controller"]).Controller.get_instance()
            mw.remember(self.controller, bench())
            self.controller.psbt = wallet_psbt(bench(), change_desc=change_desc)
            self.controller.psbt_seed = seed(SEED_A)
            if expect:
                from seedsigner.gui.screens.psbt_screens import PSBTChangeDetailsScreen
                self.controller.psbt_parser = PSBTParser(self.controller.psbt, seed(SEED_A), MAIN)
                seen = {}
                with patch.object(View, "run_screen", lambda view, cls, **kw: seen.update(kw) or 0):
                    d = psbt_views.PSBTChangeDetailsView(change_address_num=0).run()
                assert seen["render_change_as"] == PSBTChangeDetailsScreen.RENDER_CHANGE_AS__VERIFIED
                assert [b.button_label for b in seen["button_data"]] == ["Next"]
                assert d.View_cls is not psbt_views.PSBTAddressVerificationFailedView
            else:
                # v6: through the Controller's loop, right after the view that parsed the
                # PSBT: SeedSigner's failure view, then Home; the transaction is discarded
                FlowTest.run_sequence(self, [
                    FlowStep(psbt_views.PSBTOverviewView, screen_return_value=0),
                    FlowStep(psbt_views.PSBTAddressVerificationFailedView, screen_return_value=0),
                    FlowStep(MainMenuView),
                ])
                assert self.controller.psbt is None and self.controller.psbt_parser is None
                assert self.controller._seedmax_change_mismatch is None

    def test_review_attack_script_of_another_wallet_in_memory(self):
        """
        Review of 0042 #1: the real input of X (witness script of X) presented with the
        scriptPubKey and a first derivation of W, another wallet in memory that has the
        signer's key A, and the change sent to W. With embit's owns() W was loaded and the
        change shown as verified. Now nothing is loaded: SeedSigner's own buttons.
        """
        from unittest.mock import patch
        from seedsigner.models.psbt_parser import PSBTParser
        from seedsigner.views import psbt_views
        from seedsigner.views.view import View
        X = bench()
        for W_words, nwu in (((SEED_A, SEED_D, SEED_E), False), ((SEED_A, SEED_D, SEED_E), True), ((SEED_D, SEED_E, SEED_F), False)):
            BaseTest.reset_controller()
            from seedsigner.controller import Controller
            self.controller = Controller.get_instance()
            W = descriptor(2, *W_words)
            mw.remember(self.controller, X)
            mw.remember(self.controller, W)
            psbt = wallet_psbt(X, change_desc=W)
            inp = psbt.inputs[0]
            real = inp.witness_utxo
            if nwu:
                prev = Transaction(vin=[TransactionInput(bytes(32), 0)], vout=[real])
                psbt.tx.vin[0].txid = prev.txid()
                psbt.tx.vin[0].vout = 0
                inp.non_witness_utxo = prev
            inp.witness_utxo = TransactionOutput(real.value, W.derive(5, branch_index=0).script_pubkey())
            old = dict(inp.bip32_derivations)
            inp.bip32_derivations.clear()
            k = W.keys[0]
            inp.bip32_derivations[k.key.derive([0, 5]).key] = DerivationPath(k.origin.fingerprint, list(k.origin.derivation) + [0, 5])
            inp.bip32_derivations.update(old)
            assert W.owns(inp), "the attack fools embit's owns()"
            self.controller.psbt = psbt
            assert self.controller.multisig_wallet_descriptor is None
            assert self.controller._seedmax_psbt_wallet is None, "the Max's own lock still holds"
            if SEED_A in W_words:
                # v6: SeedSigner 0.8.8 itself now refuses this PSBT while parsing it (the
                # input's script is not the one its scriptPubKey commits to)
                from seedsigner.models.psbt_parser import PSBTVerificationError
                import pytest
                with pytest.raises(PSBTVerificationError):
                    PSBTParser(psbt, seed(SEED_A), MAIN)

    def test_input_checks_one_by_one(self):
        X = bench()
        mw.remember(self.controller, X)
        good = wallet_psbt(X)
        assert mw.wallet_for_psbt(self.controller, good) is X
        for broken in ("witness_script", "no_witness_script", "no_derivation", "wrong_second_derivation", "utxo_mismatch"):
            p = wallet_psbt(X)
            inp = p.inputs[0]
            if broken == "witness_script":
                inp.witness_script = X.derive(6, branch_index=0).witness_script()
            elif broken == "no_witness_script":
                inp.witness_script = None
            elif broken == "no_derivation":
                inp.bip32_derivations.clear()
            elif broken == "wrong_second_derivation":
                last = list(inp.bip32_derivations)[-1]
                der = inp.bip32_derivations[last]
                inp.bip32_derivations[last] = DerivationPath(der.fingerprint, der.derivation[:-1] + [6])
            elif broken == "utxo_mismatch":
                inp.non_witness_utxo = Transaction(vin=[TransactionInput(bytes(32), 0)],
                                                   vout=[TransactionOutput(50000, X.derive(6, branch_index=0).script_pubkey())])
                p.tx.vin[0].vout = 0
            assert mw.wallet_for_psbt(self.controller, p) is None, broken

    def test_other_psbts_load_nothing(self):
        mw.remember(self.controller, bench())
        other = descriptor(2, SEED_A, SEED_B, SEED_D)
        cases = {
            "another wallet": wallet_psbt(other),
            "one input of another wallet": wallet_psbt(bench(), other_inputs=((other, 0, 1),)),
            "no inputs info": PSBT(Transaction(vin=[TransactionInput(bytes(32), 0)], vout=[TransactionOutput(1, bench().derive(0).script_pubkey())])),
        }
        no_utxo = wallet_psbt(bench())
        no_utxo.inputs[0].witness_utxo = None
        cases["input without its utxo"] = no_utxo
        lying = wallet_psbt(bench())
        lying.inputs[0].witness_utxo = TransactionOutput(50000, other.derive(5, branch_index=0).script_pubkey())
        cases["derivation of the wallet, script of another"] = lying
        for name, psbt in cases.items():
            self.controller.multisig_wallet_descriptor = None
            self.controller.psbt = psbt
            assert self.controller.multisig_wallet_descriptor is None, name
            assert self.controller._seedmax_psbt_wallet is None, name

    def test_a_loaded_descriptor_is_kept_only_for_its_transaction(self):
        """ 0043: was "never replaced" in 0042; a new transaction starts clean """
        mw.remember(self.controller, bench())
        mine = descriptor(2, SEED_D, SEED_E)
        p = wallet_psbt(bench())
        self.controller.psbt = p
        self.controller.multisig_wallet_descriptor = mine     # e.g. "Verify multisig change"
        self.controller.psbt = PSBT.parse(p.serialize())       # the same tx: kept
        assert self.controller.multisig_wallet_descriptor is mine
        self.controller.psbt = None
        self.controller.psbt = wallet_psbt(bench(), inputs=((0, 7),))   # another tx
        assert self.controller.multisig_wallet_descriptor is None       # v6: dropped; the wallet is a candidate again
        assert mw.wallet_identity(self.controller._seedmax_psbt_wallet) == mw.wallet_identity(bench())

    def test_single_sig_psbt_and_standard_profile(self):
        from unittest.mock import patch
        from seedsigner.hardware import hw_profile
        mw.remember(self.controller, bench())
        with patch.object(hw_profile, "is_max_profile", lambda: False):
            self.controller.psbt = wallet_psbt(bench())
        assert self.controller.multisig_wallet_descriptor is None
        assert self.controller._seedmax_psbt_wallet is None
        self.controller.psbt = None
        assert self.controller.psbt is None

    def test_home_unloads_but_keeps_the_wallets(self):
        mw.remember(self.controller, bench())
        from seedsigner.models.psbt_parser import PSBTParser
        self.controller.psbt = wallet_psbt(bench())
        self.controller.psbt_seed = seed(SEED_A)
        self.controller.psbt_parser = PSBTParser(self.controller.psbt, seed(SEED_A), MAIN)
        assert self.controller.multisig_wallet_descriptor is not None
        FlowTest.run_sequence(self, [FlowStep(MainMenuView)])
        assert self.controller.multisig_wallet_descriptor is None and self.controller.psbt is None
        assert self.controller._seedmax_psbt_wallet is None and self.controller.psbt_parser is None
        assert len(mw.wallets(self.controller)) == 1

    def stop_test(self):
        from base import StopFlowBasedTest
        raise StopFlowBasedTest()



class TestMenus(FlowTest):
    def load(self, words):
        self.controller.storage.set_pending_seed(seed(words))
        self.controller.storage.finalize_pending_seed()

    def test_seeds_lists_seeds_then_wallets(self):
        from unittest.mock import patch
        from seedsigner.views.view import View
        from seedsigner.views import seed_views
        self.load(SEED_A)
        mw.remember(self.controller, bench())
        shown = {}
        picks = [0, 1, 2, 3]
        dests = []
        with patch.object(View, "run_screen", lambda view, cls, **kw: shown.update(kw) or picks.pop(0)):
            for _ in range(4):
                if mw.wallets(self.controller) and len(mw.wallets(self.controller)) >= 5:
                    break
                dests.append(mw.SeedMaxSeedsMenuView().run())
        assert [b.button_label for b in shown["button_data"]] == ["73c5da0a", "2 of 3 · 73c5 3f63 b868", "Load a seed", "Scan multisig descriptor"]
        assert dests[0].View_cls is seed_views.SeedOptionsView and dests[0].view_args == {"seed": self.controller.storage.seeds[0]}
        assert dests[1].View_cls is mw.SeedMaxWalletView and dests[1].view_args == {"wallet_num": 0}
        assert dests[2].View_cls is seed_views.LoadSeedView
        assert dests[3].View_cls is mw.SeedMaxScanDescriptorView

    def test_home_seeds_opens_the_max_list(self):
        from unittest.mock import patch
        from seedsigner.hardware import hw_profile
        from seedsigner.views import seed_views
        self.run_sequence([
            FlowStep(MainMenuView, button_data_selection=MainMenuView.SEEDS),
            FlowStep(mw.SeedMaxSeedsMenuView),
        ])
        with patch.object(hw_profile, "is_max_profile", lambda: False):
            self.run_sequence([
                FlowStep(MainMenuView, button_data_selection=MainMenuView.SEEDS),
                FlowStep(seed_views.SeedsMenuView, is_redirect=True),
                FlowStep(seed_views.LoadSeedView),
            ])

    def test_wallet_menu(self):
        from unittest.mock import patch
        from seedsigner.views.view import View
        from seedsigner.views import tools_views
        from seedsigner.views.scan_views import ScanAddressView
        mw.remember(self.controller, bench())
        seen = {}

        def screen(pick):
            def run_screen(view, cls, **kw):
                seen[cls.__name__] = kw
                return pick
            return run_screen
        expected = [mw.SeedMaxWalletKeysView, mw.SeedMaxWalletExportView, mw.SeedMaxWalletReceiveView,
                    tools_views.ToolsAddressExplorerAddressTypeView, ScanAddressView, mw.SeedMaxWalletRemoveView]
        for pick, cls in enumerate(expected):
            self.controller.multisig_wallet_descriptor = None
            self.controller.resume_main_flow = "psbt"
            with patch.object(View, "run_screen", screen(pick)):
                d = mw.SeedMaxWalletView(wallet_num=0).run()
            assert d.View_cls is cls, pick
            if pick in (3, 4):
                assert self.controller.multisig_wallet_descriptor is mw.wallets(self.controller)[0].descriptor
                assert self.controller.resume_main_flow is None
        assert seen["ButtonListScreen"]["title"] == "Multisig 2 of 3"
        with patch.object(View, "run_screen", screen(0)):
            mw.SeedMaxWalletExportView(wallet_num=0).run()
            mw.SeedMaxWalletReceiveView(wallet_num=0).run()
            mw.SeedMaxWalletKeysView(wallet_num=0).run()
        assert seen["QRDisplayScreen"]["qr_encoder"].next_part() == BENCH_DESCRIPTOR
        assert seen["SeedMaxMultisigCheckScreen"]["address"] == BENCH_RECEIVE[0]
        assert seen["SeedMaxMultisigReviewScreen"]["scanned_keys"] == ["73c5da0a", "3f635a63", "b8688df1"]
        assert seen["SeedMaxMultisigReviewScreen"]["policy"] == "2 of 3 · P2WSH"

    def test_explorer_from_the_wallet_uses_it(self):
        from seedsigner.views import tools_views
        mw.remember(self.controller, bench())
        self.run_sequence([
            FlowStep(mw.SeedMaxWalletView, button_data_selection=mw.SeedMaxWalletView.ADDRESS_EXPLORER),
            FlowStep(tools_views.ToolsAddressExplorerAddressTypeView),
        ], initial_destination_view_args=dict(wallet_num=0))
        assert self.controller.address_explorer_data["wallet_descriptor"] is mw.wallets(self.controller)[0].descriptor

    def test_remove(self):
        from unittest.mock import patch
        from seedsigner.gui.screens.screen import RET_CODE__BACK_BUTTON
        from seedsigner.views.view import View
        mw.remember(self.controller, bench())
        mw.remember(self.controller, descriptor(2, SEED_D, SEED_E))
        with patch.object(View, "run_screen", lambda view, cls, **kw: RET_CODE__BACK_BUTTON):
            assert mw.SeedMaxWalletRemoveView(wallet_num=0).run().View_cls.__name__ == "BackStackView"
        assert len(mw.wallets(self.controller)) == 2
        self.controller.multisig_wallet_descriptor = mw.wallets(self.controller)[0].descriptor
        with patch.object(View, "run_screen", lambda view, cls, **kw: 0):
            d = mw.SeedMaxWalletRemoveView(wallet_num=0).run()
        assert d.View_cls is mw.SeedMaxSeedsMenuView and d.clear_history
        assert [w.label for w in mw.wallets(self.controller)] == [mw.MultisigWallet(descriptor(2, SEED_D, SEED_E), None).label]
        assert self.controller.multisig_wallet_descriptor is None

    def test_stale_wallet_number_goes_to_the_list(self):
        for v in (mw.SeedMaxWalletView(wallet_num=0), mw.SeedMaxWalletKeysView(wallet_num=0), mw.SeedMaxWalletExportView(wallet_num=0),
                  mw.SeedMaxWalletReceiveView(wallet_num=0), mw.SeedMaxWalletRemoveView(wallet_num=0), mw.SeedMaxWalletView(wallet_num=-1)):
            assert v.run().View_cls is mw.SeedMaxSeedsMenuView

    def test_odd_choices_are_back(self):
        from unittest.mock import patch
        from seedsigner.gui.screens.screen import RET_CODE__BACK_BUTTON, RET_CODE__POWER_BUTTON
        from seedsigner.views.view import View
        mw.remember(self.controller, bench())
        for odd in (6, 99, -1, True, None, RET_CODE__BACK_BUTTON, RET_CODE__POWER_BUTTON):
            with patch.object(View, "run_screen", lambda view, cls, **kw: odd):
                assert mw.SeedMaxSeedsMenuView().run().View_cls.__name__ == "BackStackView", odd
                d = mw.SeedMaxWalletView(wallet_num=0).run()
                assert d.View_cls is mw.SeedMaxSeedsMenuView and d.clear_history, odd

    def test_scan_multisig_descriptor(self):
        """ scanned, shown with "Add wallet"; kept only when added """
        from seedsigner.gui.screens.screen import RET_CODE__BACK_BUTTON

        def scan(view):
            view.decoder.add_data(BENCH_DESCRIPTOR)
        self.load(SEED_A)
        self.run_sequence([
            FlowStep(MainMenuView, button_data_selection=MainMenuView.SEEDS),
            FlowStep(mw.SeedMaxSeedsMenuView, button_data_selection=mw.SeedMaxSeedsMenuView.SCAN_DESCRIPTOR),
            FlowStep(mw.SeedMaxScanDescriptorView, before_run=scan),
            FlowStep(mw.SeedMaxAddWalletView, screen_return_value=RET_CODE__BACK_BUTTON),
            FlowStep(mw.SeedMaxSeedsMenuView),
        ])
        assert mw.wallets(self.controller) == [] and self.controller.multisig_wallet_descriptor is None
        self.run_sequence([
            FlowStep(mw.SeedMaxSeedsMenuView, button_data_selection=mw.SeedMaxSeedsMenuView.SCAN_DESCRIPTOR),
            FlowStep(mw.SeedMaxScanDescriptorView, before_run=scan),
            FlowStep(mw.SeedMaxAddWalletView, button_data_selection=mw.SeedMaxAddWalletView.ADD),
            FlowStep(mw.SeedMaxWalletView),
        ])
        assert len(mw.wallets(self.controller)) == 1 and mw.wallets(self.controller)[0].export_text() == BENCH_DESCRIPTOR

    def test_add_wallet_screen_and_existing(self):
        from unittest.mock import patch
        from seedsigner.views.view import View
        self.load(SEED_A)
        self.controller.multisig_wallet_descriptor = Descriptor.from_string(BENCH_DESCRIPTOR)
        seen = {}
        with patch.object(View, "run_screen", lambda view, cls, **kw: seen.update(kw) or None):
            assert mw.SeedMaxAddWalletView().run().View_cls.__name__ == "BackStackView"
        assert seen["own_keys"] == ["73c5da0a"] and seen["scanned_keys"] == ["3f635a63", "b8688df1"]
        assert seen["other_keys_label"] == "Other keys" and mw.wallets(self.controller) == []
        mw.remember(self.controller, bench())
        self.controller.multisig_wallet_descriptor = Descriptor.from_string(BENCH_DESCRIPTOR)
        d = mw.SeedMaxAddWalletView().run()
        assert d.View_cls is mw.SeedMaxWalletView and d.view_args == {"wallet_num": 0}

    def test_seeds_menu_unloads_and_redirects_when_empty(self):
        from unittest.mock import patch
        from seedsigner.views.view import View
        from seedsigner.views import seed_views
        self.controller.multisig_wallet_descriptor = bench()
        d = mw.SeedMaxSeedsMenuView().run()
        assert d.View_cls is seed_views.LoadSeedView and self.controller.multisig_wallet_descriptor is None
        mw.remember(self.controller, bench())
        with patch.object(View, "run_screen", lambda view, cls, **kw: 0):
            assert mw.SeedMaxSeedsMenuView().run().View_cls is mw.SeedMaxWalletView

    def test_scan_multisig_descriptor_memory_full(self):
        words = [SEED_A, SEED_B, SEED_C, SEED_D, SEED_E, SEED_F]
        for i in range(5):
            mw.remember(self.controller, descriptor(2, words[i], words[i + 1]))
        self.run_sequence([
            FlowStep(mw.SeedMaxSeedsMenuView, button_data_selection=mw.SeedMaxSeedsMenuView.SCAN_DESCRIPTOR),
            FlowStep(ErrorView),
        ])
        # full also when "Add wallet" is reached another way
        from unittest.mock import patch
        from seedsigner.views.view import View
        self.controller.multisig_wallet_descriptor = Descriptor.from_string(BENCH_DESCRIPTOR.replace("/2h]", "/1h]").split("#")[0])
        with patch.object(View, "run_screen", lambda view, cls, **kw: 0):
            d = mw.SeedMaxAddWalletView().run()
        assert d.View_cls is ErrorView and "5 multisig wallets" in d.view_args["text"]

    def test_home_scan_of_a_descriptor_kept_only_when_accepted(self):
        from seedsigner.gui.screens.screen import RET_CODE__BACK_BUTTON
        from seedsigner.views import scan_views, seed_views

        def scan(view):
            view.decoder.add_data(BENCH_DESCRIPTOR)
        self.run_sequence([
            FlowStep(MainMenuView, button_data_selection=MainMenuView.SCAN),
            FlowStep(scan_views.ScanView, before_run=scan),
            FlowStep(seed_views.VerifyMultisigWalletDescriptorView, is_redirect=True),   # v6: SeedSigner 0.8.8 checks the descriptor first
            FlowStep(seed_views.MultisigWalletDescriptorView, screen_return_value=RET_CODE__BACK_BUTTON),
            FlowStep(MainMenuView),
        ])
        assert mw.wallets(self.controller) == []
        self.run_sequence([
            FlowStep(MainMenuView, button_data_selection=MainMenuView.SCAN),
            FlowStep(scan_views.ScanView, before_run=scan),
            FlowStep(seed_views.VerifyMultisigWalletDescriptorView, is_redirect=True),   # v6: SeedSigner 0.8.8 checks the descriptor first
            FlowStep(seed_views.MultisigWalletDescriptorView, screen_return_value=0),
            FlowStep(MainMenuView),
        ])
        assert len(mw.wallets(self.controller)) == 1

    def test_psbt_change_check_descriptor_kept_when_returning(self):
        """ the descriptor loaded by "Verify multisig change" and "Return to transaction" """
        from seedsigner.controller import Controller
        from seedsigner.views import seed_views, psbt_views
        self.controller.resume_main_flow = Controller.FLOW__PSBT
        self.controller.multisig_wallet_descriptor = bench()
        self.run_sequence([
            FlowStep(seed_views.MultisigWalletDescriptorView, button_data_selection=seed_views.MultisigWalletDescriptorView.RETURN),
            FlowStep(psbt_views.PSBTChangeDetailsView),
        ])
        assert len(mw.wallets(self.controller)) == 1



"""****************************************************************************
    0043: cross review (red team on 0040-0042)
****************************************************************************"""
BODY = BENCH_DESCRIPTOR.split("#")[0]


def twin(kind):
    """ the bench wallet's keys in another shape (same xpubs, same origins) """
    return Descriptor.from_string(kind.format(BODY[len("wsh("):-1]))


class TestTwins(BaseTest):
    def test_twins_are_never_kept_together(self):
        """ F1: the same keys as P2SH-P2WSH, legacy P2SH, unsorted multi, another threshold """
        assert mw.remember(self.controller, bench()) == (mw.ADDED, 0)
        for kind in ("sh(wsh({}))", "sh({})", "wsh({})".replace("{}", "{}")):
            d = twin(kind)
            if kind == "wsh({})":
                # v6: a multi() twin is not even a wallet (SeedSigner 0.8.8 verifies only sortedmulti)
                d = Descriptor.from_string(BODY.replace("sortedmulti", "multi"))
                assert mw.remember(self.controller, d)[0] not in (mw.ADDED, mw.EXISTING), kind
                continue
            assert mw.remember(self.controller, d) == (mw.CLASH, 0), kind
        assert mw.remember(self.controller, descriptor(3, SEED_A, SEED_B, SEED_C)) == (mw.CLASH, 0)
        # the same keys declared under other fingerprints: same key set, a twin
        other_fps = BODY.replace("[3f635a63/", "[11111111/")
        assert mw.remember(self.controller, Descriptor.from_string(other_fps)) == (mw.CLASH, 0)
        assert len(mw.wallets(self.controller)) == 1

    def test_lookalike_with_the_same_shown_fingerprints(self):
        """ F3: other keys declaring the same fingerprints: shown the same in the list """
        mw.remember(self.controller, bench())
        d_key, e_key = (ms.cosigner_from_seed(seed(w), MAIN) for w in (SEED_D, SEED_E))
        look = "wsh(sortedmulti(2,{},{},{}))".format(
            Descriptor.from_string(BODY).keys[0], "[3f635a63/48h/0h/0h/2h]" + d_key.xpub + "/<0;1>/*",
            "[b8688df1/48h/0h/0h/2h]" + e_key.xpub + "/<0;1>/*")
        assert mw.remember(self.controller, Descriptor.from_string(look)) == (mw.CLASH, 0)

    def test_second_lock_twin_forced_in_memory(self):
        """ if a twin were in memory anyway, the PSBT loads nothing """
        X = bench()
        nested = twin("sh(wsh({}))")
        mw.remember(self.controller, X)
        mw.wallets(self.controller).append(mw.MultisigWallet(nested, mw.wallet_identity(nested)))
        for owner in (X, nested):
            self.controller.multisig_wallet_descriptor = None
            self.controller.psbt = wallet_psbt(owner)
            assert self.controller.multisig_wallet_descriptor is None
            assert self.controller._seedmax_psbt_wallet is None

    def test_red_team_attack_through_the_controller_loop(self):
        """ the e2e attack of the red team: a real X input described as the nested twin's,
        change to the twin. The twin can't be added; SeedSigner's own buttons appear """
        from seedsigner.views import psbt_views, seed_views, scan_views
        import base64
        X, nested = bench(), twin("sh(wsh({}))")
        self.controller.storage.set_pending_seed(seed(SEED_A))
        self.controller.storage.finalize_pending_seed()
        mw.remember(self.controller, X)
        assert mw.remember(self.controller, nested)[0] == mw.CLASH
        psbt = wallet_psbt(nested, inputs=((0, 5),), change=(1, 3))
        b64 = base64.b64encode(psbt.serialize()).decode()
        seen = []

        def scan(view):
            view.decoder.add_data(b64)

        def spy(view):
            orig = view.run_screen

            def rs(cls, **kw):
                seen.append((cls.__name__, kw))
                return orig(cls, **kw)
            view.run_screen = rs
        FlowTest.run_sequence(self, [
            FlowStep(MainMenuView, button_data_selection=MainMenuView.SCAN),
            FlowStep(scan_views.ScanView, before_run=scan),
            FlowStep(psbt_views.PSBTSelectSeedView, screen_return_value=0),
            FlowStep(psbt_views.PSBTOverviewView, screen_return_value=0),
            FlowStep(psbt_views.PSBTMathView, screen_return_value=0),
            FlowStep(psbt_views.PSBTAddressDetailsView, screen_return_value=0),
            FlowStep(psbt_views.PSBTChangeDetailsView, before_run=spy, screen_return_value=0),
            FlowStep(seed_views.LoadMultisigWalletDescriptorView),
        ])
        change = [kw for name, kw in seen if name == "PSBTChangeDetailsScreen"][0]
        from seedsigner.gui.screens.psbt_screens import PSBTChangeDetailsScreen
        assert change["render_change_as"] != PSBTChangeDetailsScreen.RENDER_CHANGE_AS__VERIFIED and len(change["button_data"]) == 2
        assert self.controller.psbt_parser.verified_multisig_descriptor is None

    def stop_test(self):
        from base import StopFlowBasedTest
        raise StopFlowBasedTest()



class TestInputRules(BaseTest):
    def test_legacy_p2sh_needs_the_whole_previous_tx(self):
        """ F1c: a legacy P2SH input with only a witness utxo is not the wallet's """
        legacy = twin("sh({})")
        mw.remember(self.controller, legacy)
        p = wallet_psbt(legacy)
        inp = p.inputs[0]
        # wallet_psbt fills a witness utxo and a witness script: fix it as a legacy input
        inp.witness_script = None
        inp.redeem_script = legacy.derive(5, branch_index=0).redeem_script()
        assert mw.wallet_for_psbt(self.controller, p) is None
        prev = Transaction(vin=[TransactionInput(bytes(32), 0)], vout=[inp.witness_utxo])
        inp.witness_utxo = None
        inp.non_witness_utxo = prev
        p.tx.vin[0].txid = prev.txid()
        p.inputs[0].txid = prev.txid()
        p.inputs[0].vout = 0
        assert mw.wallet_for_psbt(self.controller, p) is legacy
        # a witness script where a legacy wallet has none; the redeem script of another index
        inp.witness_script = nested_ws = legacy.derive(5, branch_index=0).redeem_script()
        assert mw.wallet_for_psbt(self.controller, p) is None
        inp.witness_script = None
        inp.redeem_script = legacy.derive(6, branch_index=0).redeem_script()
        assert mw.wallet_for_psbt(self.controller, p) is None
        inp.redeem_script = None
        assert mw.wallet_for_psbt(self.controller, p) is None

    def test_previous_tx_must_be_the_spent_one(self):
        X = bench()
        mw.remember(self.controller, X)
        p = wallet_psbt(X)
        inp = p.inputs[0]
        prev = Transaction(vin=[TransactionInput(bytes(32), 0)], vout=[inp.witness_utxo])
        inp.non_witness_utxo = prev
        assert mw.wallet_for_psbt(self.controller, p) is None, "txid of another transaction"
        inp.txid = prev.txid()
        inp.vout = 0
        assert mw.wallet_for_psbt(self.controller, p) is X

    def test_several_owners_load_nothing(self):
        """ WP03: with two wallets owning the inputs (only possible if forced), nothing """
        X = bench()
        mw.remember(self.controller, X)
        mw.wallets(self.controller).append(mw.MultisigWallet(X, ("forced",)))
        self.controller.psbt = wallet_psbt(X)
        assert self.controller.multisig_wallet_descriptor is None

    def test_too_many_derivations_load_nothing(self):
        X = bench()
        mw.remember(self.controller, X)
        p = wallet_psbt(X, inputs=tuple((0, i) for i in range(5)))
        assert mw.wallet_for_psbt(self.controller, p) is X
        k = X.keys[0]
        for i in range(mw.MAX_DERIVATIONS):
            child = k.key.derive([0, 1000 + i])
            p.inputs[0].bip32_derivations[child.key] = DerivationPath(b"\xde\xad\xbe\xef", [0, i])
        assert mw.wallet_for_psbt(self.controller, p) is None



class TestNotWallets(BaseTest):
    def test_repeated_key(self):
        """ F2: the same key under two fingerprints, or twice under the same """
        d_key = ms.cosigner_from_seed(seed(SEED_D), MAIN)
        a = Descriptor.from_string(BODY).keys[0]
        for fp2 in ("b8688df1", "3f635a63"):
            text = "wsh(sortedmulti(2,{},[3f635a63/48h/0h/0h/2h]{}/<0;1>/*,[{}/48h/0h/0h/2h]{}/<0;1>/*))".format(a, d_key.xpub, fp2, d_key.xpub)
            d = Descriptor.from_string(text)
            assert mw.why_not_a_wallet(d) == mw.REPEATED_KEY
            assert mw.remember(self.controller, d) == (mw.UNSUPPORTED, None)
            assert mw.not_a_wallet(d).view_args["status_headline"] == "Key repeated"

    def test_scan_refuses_repeated_key_and_clash(self):
        from unittest.mock import patch
        from seedsigner.views.view import View
        d_key = ms.cosigner_from_seed(seed(SEED_D), MAIN)
        a = Descriptor.from_string(BODY).keys[0]
        rep = "wsh(sortedmulti(2,{},[3f635a63/48h/0h/0h/2h]{}/<0;1>/*,[b8688df1/48h/0h/0h/2h]{}/<0;1>/*))".format(a, d_key.xpub, d_key.xpub)
        from embit.descriptor.checksum import add_checksum
        for text, headline in ((add_checksum(rep), "Key repeated"), (add_checksum("sh(" + BODY + ")"), "Wallet not added")):
            self.controller.seedmax_wallets = []
            mw.remember(self.controller, bench())
            v = mw.SeedMaxScanDescriptorView()
            v.decoder.add_data(text)
            with patch.object(View, "run_screen", lambda view, cls, **kw: None):
                d = v.run()
            if headline == "Wallet not added" and d.View_cls is not ErrorView:
                pytest.fail("clash not refused")
            assert d.View_cls is ErrorView and d.view_args["status_headline"] == headline, text
            assert self.controller.multisig_wallet_descriptor is None

    def test_add_wallet_refuses_clash(self):
        from unittest.mock import patch
        from seedsigner.views.view import View
        mw.remember(self.controller, bench())
        self.controller.multisig_wallet_descriptor = twin("sh(wsh({}))")
        with patch.object(View, "run_screen", lambda view, cls, **kw: 0):
            d = mw.SeedMaxAddWalletView().run()
        assert d.View_cls is ErrorView and d.view_args["status_headline"] == "Wallet not added"
        assert len(mw.wallets(self.controller)) == 1 and self.controller.multisig_wallet_descriptor is None

    def test_descriptor_loaded_screen_clash_not_kept(self):
        """ "Descriptor Loaded" accepted with a twin: SeedSigner uses it for this flow, the
        list doesn't keep it """
        mw.remember(self.controller, bench())
        self.controller.seedmax_remember_wallet(twin("sh(wsh({}))"))
        assert len(mw.wallets(self.controller)) == 1



class TestCoordinatorSameSigner(BaseTest):
    def test_seed_key_under_another_fingerprint(self):
        """ F4: the key of a loaded seed (any account) declared with another fingerprint """
        a1 = ms.cosigner_from_seed(seed(SEED_A), MAIN, 1)
        fake = ms.parse_key_expression("[deadbeef/48h/0h/1h/2h]" + a1.xpub, MAIN)
        with pytest.raises(ms.CosignerError, match="another fingerprint"):
            ms.check_against_loaded_seeds(fake, [seed(SEED_A)], MAIN)
        a0 = ms.cosigner_from_seed(seed(SEED_A), MAIN, 0)
        fake0 = ms.parse_key_expression("[deadbeef/48h/0h/0h/2h]" + a0.xpub, MAIN)
        with pytest.raises(ms.CosignerError, match="another fingerprint"):
            ms.check_against_loaded_seeds(fake0, [seed(SEED_A)], MAIN)
        # an honest external key is untouched
        b = ms.parse_key_expression(static_export(SEED_B), MAIN)
        assert ms.check_against_loaded_seeds(b, [seed(SEED_A)], MAIN) == b



class TestSeveralWallets(FlowTest):
    """ ST07 / ST10: with more wallets, every view acts on its own wallet """
    def test_each_wallet_its_own(self):
        from unittest.mock import patch
        from seedsigner.views.view import View
        ds = [descriptor(2, SEED_A, SEED_B), descriptor(2, SEED_C, SEED_D), descriptor(2, SEED_E, SEED_F)]
        for d in ds:
            assert mw.remember(self.controller, d)[0] == mw.ADDED
        for num in range(3):
            with patch.object(View, "run_screen", lambda view, cls, **kw: 3):     # Address explorer
                mw.SeedMaxWalletView(wallet_num=num).run()
            assert self.controller.multisig_wallet_descriptor is mw.wallets(self.controller)[num].descriptor
        self.controller.multisig_wallet_descriptor = None
        with patch.object(View, "run_screen", lambda view, cls, **kw: 0):
            mw.SeedMaxWalletRemoveView(wallet_num=1).run()
        assert [w.descriptor for w in mw.wallets(self.controller)] == [ds[0], ds[2]]



class TestStaleDescriptor(BaseTest):
    def test_new_transaction_drops_what_an_earlier_flow_left(self):
        """ 0043 (cross review, logic F1/F2): Seeds > W2 > Verify address leaves W2 loaded;
        a PSBT of W1 scanned afterwards must be checked against W1, not W2 """
        W1, W2 = descriptor(2, SEED_A, SEED_B, SEED_C), descriptor(2, SEED_A, SEED_D, SEED_E)
        mw.remember(self.controller, W1)
        mw.remember(self.controller, W2)
        self.controller.multisig_wallet_descriptor = W2
        self.controller.unverified_address = dict(address="bc1qcr8te4kr609gcawutmrza0j4xv80jy8z306fyu")
        p = wallet_psbt(W1)
        self.controller.psbt = p
        # v6: W2 is dropped at once; W1 is the candidate and is loaded only when SeedSigner's
        # parser has verified it against this PSBT
        assert self.controller.multisig_wallet_descriptor is None
        assert self.controller._seedmax_psbt_wallet is W1
        assert self.controller.unverified_address is None
        from seedsigner.models.psbt_parser import PSBTParser
        self.controller.psbt_seed = seed(SEED_A)
        self.controller.psbt_parser = PSBTParser(p, seed(SEED_A), MAIN)
        assert self.controller.multisig_wallet_descriptor is W1
        assert self.controller.psbt_parser.verified_multisig_descriptor is W1
        # the same transaction set again (trimmed after signing) keeps the wallet
        trimmed = PSBT.parse(p.serialize())
        self.controller.psbt = trimmed
        assert self.controller.multisig_wallet_descriptor is W1
        # a PSBT of no wallet in memory: nothing stays loaded
        self.controller.multisig_wallet_descriptor = W2
        self.controller.psbt = wallet_psbt(descriptor(2, SEED_C, SEED_D, SEED_E))
        assert self.controller.multisig_wallet_descriptor is None
        assert self.controller._seedmax_psbt_wallet is None



class TestSameBackupDescriptor(FlowTest):
    """
    0045, second review N1: a scanned multisig descriptor with two keys of one BIP-85
    backup (here: the loaded parent A and its child #0, never loaded) warns too.
    """
    def setup_method(self):
        super().setup_method()
        self.controller.storage.set_pending_seed(seed(SEED_A))
        self.controller.storage.finalize_pending_seed()
        self.child = " ".join(seed(SEED_A).get_bip85_child_mnemonic(0, 12).split())

    def family_desc(self):
        return descriptor(2, SEED_A, self.child, SEED_B)

    def test_detects_a_never_loaded_child_by_fingerprint(self):
        pair = mw.same_backup(self.controller, self.family_desc(), MAIN)
        assert pair is not None and pair[2] == "73c5da0a"
        assert mw.same_backup(self.controller, bench(), MAIN) is None

    def home_scan(self, answer):
        from seedsigner.views import scan_views, seed_views
        text = mw.MultisigWallet(descriptor=self.family_desc(), identity=mw.wallet_identity(self.family_desc())).export_text()

        def scan(view):
            view.decoder.add_data(text)
        self.run_sequence([
            FlowStep(MainMenuView, button_data_selection=MainMenuView.SCAN),
            FlowStep(scan_views.ScanView, before_run=scan),
            FlowStep(seed_views.VerifyMultisigWalletDescriptorView, is_redirect=True),   # v6: SeedSigner 0.8.8 checks the descriptor first
            FlowStep(seed_views.MultisigWalletDescriptorView, screen_return_value=0),
            FlowStep(mw.SeedMaxSameBackupNoticeView, screen_return_value=answer),
            FlowStep(MainMenuView),
        ])

    def test_home_scan_keep_wallet(self):
        self.home_scan(1)
        assert len(mw.wallets(self.controller)) == 1

    def test_home_scan_dont_keep_wallet(self):
        from seedsigner.gui.screens.screen import RET_CODE__BACK_BUTTON
        for answer in (0, RET_CODE__BACK_BUTTON):
            self.home_scan(answer)
            assert mw.wallets(self.controller) == [], "not kept, and the flow goes on"

    def test_psbt_change_check_goes_on_either_way(self):
        """ third review R2: the PSBT is never lost; only the list of wallets changes """
        from seedsigner.controller import Controller
        from seedsigner.views import seed_views, psbt_views
        for answer, kept in ((0, 0), (1, 1)):
            self.controller.resume_main_flow = Controller.FLOW__PSBT
            self.controller.multisig_wallet_descriptor = self.family_desc()
            self.run_sequence([
                FlowStep(seed_views.MultisigWalletDescriptorView, button_data_selection=seed_views.MultisigWalletDescriptorView.RETURN),
                FlowStep(mw.SeedMaxSameBackupNoticeView, screen_return_value=answer),
                FlowStep(psbt_views.PSBTChangeDetailsView),
            ])
            assert len(mw.wallets(self.controller)) == kept
            assert self.controller.multisig_wallet_descriptor is not None

    def test_Q1_back_after_keep_returns_to_the_descriptor(self):
        """ fourth review Q1: Back from the PSBT change details never reaches the warning again """
        from seedsigner.controller import Controller
        from seedsigner.views import seed_views, psbt_views
        self.controller.resume_main_flow = Controller.FLOW__PSBT
        self.controller.multisig_wallet_descriptor = self.family_desc()
        self.run_sequence([
            FlowStep(seed_views.MultisigWalletDescriptorView, button_data_selection=seed_views.MultisigWalletDescriptorView.RETURN),
            FlowStep(mw.SeedMaxSameBackupNoticeView, screen_return_value=1),
            FlowStep(psbt_views.PSBTChangeDetailsView),
        ])
        assert len(mw.wallets(self.controller)) == 1
        names = [d.View_cls.__name__ for d in self.controller.back_stack]
        assert "SeedMaxSameBackupNoticeView" not in names, f"the warning left the history: {names}"

    def test_notice_buttons(self):
        from seedsigner.gui.screens.screen import RET_CODE__BACK_BUTTON
        from seedsigner.views.view import Destination
        nxt = Destination(MainMenuView)
        for answer, kept in ((0, 0), (RET_CODE__BACK_BUTTON, 0), (True, 0), (None, 0), (1, 1)):
            self.controller.seedmax_wallets = []
            v = mw.SeedMaxSameBackupNoticeView(a="02e8bff2", b="73c5da0a", common="73c5da0a",
                                               descriptor=self.family_desc(), next_destination=nxt)
            seen = {}
            v.run_screen = lambda cls, **kw: (seen.update(kw, cls=cls), answer)[1]
            out = v.run()
            assert out == nxt and out.skip_current_view, "goes on, and leaves the history (Q1)"
            assert nxt.skip_current_view is False, "the original Destination is not changed"
            assert len(mw.wallets(self.controller)) == kept, answer
        assert seen["cls"].__name__ == "SeedMaxSameParentWarningScreen", "Keep wallet needs a hold"
        assert [b.button_label for b in seen["button_data"]] == ["Don't keep wallet", "Keep wallet"]
        assert "the backup of 73c5da0a alone" in seen["text"]

    def test_no_notice_for_an_unrelated_or_existing_wallet(self):
        from seedsigner.views.view import Destination
        nxt = Destination(MainMenuView)
        assert self.controller.seedmax_remember_wallet(bench(), nxt) is None
        assert len(mw.wallets(self.controller)) == 1
        notice = self.controller.seedmax_remember_wallet(self.family_desc(), nxt)
        assert notice is not None and len(mw.wallets(self.controller)) == 1, "not kept before the choice"
        mw.remember(self.controller, self.family_desc())
        assert self.controller.seedmax_remember_wallet(self.family_desc(), nxt) is None, "already in memory"

    def test_R3_same_seed_twice_warns(self):
        """ third review R3: one seed at accounts 0' and 1' in one descriptor """
        keys = [ms.cosigner_from_seed(seed(SEED_B), MAIN, account=0),
                ms.cosigner_from_seed(seed(SEED_B), MAIN, account=1),
                ms.cosigner_from_seed(seed(SEED_C), MAIN)]
        # the coordinator refuses this; a descriptor made elsewhere can have it
        twice = Descriptor.from_string("wsh(sortedmulti(2,{}))".format(
            ",".join(k.key_expression(MAIN) + "/{0,1}/*" for k in keys)))
        assert mw.same_backup(self.controller, twice, MAIN) == ("3f635a63", "3f635a63", "3f635a63")
        assert ms.same_parent_text("3f635a63", "3f635a63", "3f635a63") == \
            "3f635a63 is in this wallet twice: the backup of 3f635a63 alone can spend it."

    def add_view(self, answer, **args):
        self.controller.multisig_wallet_descriptor = self.family_desc()
        v = mw.SeedMaxAddWalletView(**args)
        seen = []
        v.run_screen = lambda cls, **kw: (seen.append((cls.__name__, kw)), answer)[1]
        return v.run(), seen

    def test_add_wallet_warns_first(self):
        dest, seen = self.add_view(1)
        assert seen[0][0] == "SeedMaxSameParentWarningScreen"
        assert [b.button_label for b in seen[0][1]["button_data"]] == ["Back", "Use anyway"]
        assert dest.View_cls is mw.SeedMaxAddWalletView and dest.view_args == {"same_backup_ok": True}
        assert mw.wallets(self.controller) == []
        dest, seen = self.add_view(0, same_backup_ok=True)
        assert seen[0][0] == "SeedMaxMultisigReviewScreen"
        assert len(mw.wallets(self.controller)) == 1

    def test_add_wallet_back_adds_nothing(self):
        from seedsigner.gui.screens.screen import RET_CODE__BACK_BUTTON
        for answer in (0, RET_CODE__BACK_BUTTON, True, None):
            dest, seen = self.add_view(answer)
            assert dest.View_cls.__name__ == "BackStackView" and len(seen) == 1
            assert mw.wallets(self.controller) == [] and self.controller.multisig_wallet_descriptor is None



class TestV6Review(BaseTest):
    """ Independent review of v6 (firma R3, R4) """

    def test_only_sortedmulti_becomes_a_wallet(self):
        # SeedSigner 0.8.8 verifies only sortedmulti: a multi() wallet is never kept in memory
        plain = Descriptor.from_string(str(bench()).split("#")[0].replace("sortedmulti(", "multi("))
        assert mw.why_not_a_wallet(bench()) is None
        assert mw.why_not_a_wallet(plain) == mw.NOT_MULTISIG
        assert mw.remember(self.controller, plain)[0] != mw.ADDED
        assert mw.wallets(self.controller) == []

    def test_change_mismatch_unloads_the_wallet(self):
        # a wallet left loaded (e.g. accepted for an earlier parser of the same transaction)
        # does not stay loaded when SeedSigner refuses it on a change output
        from seedsigner.models.psbt_parser import PSBTParser
        mw.remember(self.controller, bench())
        W = mw.wallets(self.controller)[0].descriptor
        foreign = wallet_psbt(bench(), change_desc=descriptor(2, SEED_A, SEED_B, SEED_D))
        self.controller.psbt = foreign
        assert self.controller._seedmax_psbt_wallet is W
        self.controller.multisig_wallet_descriptor = W          # the state left behind
        self.controller.psbt_seed = seed(SEED_A)
        parser = PSBTParser(foreign, seed(SEED_A), MAIN)
        self.controller.psbt_parser = parser
        assert self.controller._seedmax_change_mismatch == (parser, 0)
        assert self.controller.multisig_wallet_descriptor is None
        assert parser.verified_multisig_descriptor is None
