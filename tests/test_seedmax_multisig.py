"""
Seed Max (0040): the multisig coordinator (views/seedmax_multisig.py).

* the keys: SeedSigner's own xpub exports (static text and UR:CRYPTO-ACCOUNT) are accepted,
  every key that can't be a P2WSH cosigner of this network is refused;
* the descriptor: the bench vector (the QR that Sparrow and Nunchuk
  imported) comes out byte for byte, and the copy kept in RAM is the same wallet;
* the flows, through SeedSigner's FlowTest (the Controller's real routing).
"""
import pytest
from base import BaseTest, FlowTest, FlowStep

from embit import bip32
from embit.descriptor import Descriptor
from embit.networks import NETWORKS

from seedsigner.models.seed import Seed, ElectrumSeed
from seedsigner.models.settings_definition import SettingsConstants
from seedsigner.views import seedmax_multisig as ms
from seedsigner.views import seedmax_tools
from seedsigner.views.view import MainMenuView, ErrorView

MAIN, TEST = SettingsConstants.MAINNET, SettingsConstants.TESTNET

SEED_A = "abandon abandon abandon abandon abandon abandon abandon abandon abandon abandon abandon about"
SEED_B = "zoo zoo zoo zoo zoo zoo zoo zoo zoo zoo zoo wrong"
SEED_C = "legal winner thank year wave sausage worth useful legal winner thank yellow"

# The descriptor of the bench test: imported by Sparrow and by Nunchuk from
# a static plain-text QR code (version 14), receive #0 bc1qea2g...kkll
BENCH_DESCRIPTOR = (
    "wsh(sortedmulti(2,"
    "[73c5da0a/48h/0h/0h/2h]xpub6DkFAXWQ2dHxq2vatrt9qyA3bXYU4ToWQwCHbf5XB2mSTexcHZCeKS1VZYcPoBd5X8yVcbXFHJR9R8UCVpt82VX1VhR28mCyxUFL4r6KFrf/<0;1>/*,"
    "[3f635a63/48h/0h/0h/2h]xpub6FHZCoNb3tg3o1GAJQxSwgFNF8mLRtTk2GgkF7n5rwzoxBhUEdFWa8cyZRHqytAzKZWsKz8627cQEMCCfR5GDSv6yXegqirpgDUX41Pxybr/<0;1>/*,"
    "[b8688df1/48h/0h/0h/2h]xpub6FQya7zGhR92kacYsNnjreouvnHJMpXYsUXnW6NJJAJRCKsa26TzDy4LdnGhEurr3d6y1J8PJ7EEMKQp74XTqYvmGJNogYXSKDszYHtF8mX/<0;1>/*"
    "))#d9p6ar8k")
BENCH_RECEIVE = ["bc1qea2gkgeszr7wm66x2ejkgdxm9nhg9462sszn75zmkhazev0t02vs70kkll",
                 "bc1qa0sj5tjwunnxyhmkgd85548gwqv2r0tc6vjs9c3yy2j7gjea72hs9dvptd",
                 "bc1qmes7qgkj4fedgj86er5z2yx2hyfjwaw9rmhsap30ul42xl4eayrsx3qsm0"]
BENCH_CHANGE_0 = "bc1qc6p3lpt2e2wv0vukgyykx3ca8fhy6pvlfg7sgv8e3qej473jjmxs29860y"


def seed(words):
    return Seed(words.split())


def static_export(words, network=MAIN, derivation="m/48h/0h/0h/2h"):
    """ what SeedSigner's own Export Xpub (static) shows for a multisig key """
    from seedsigner.models.encode_qr import StaticXpubQrEncoder
    return StaticXpubQrEncoder(seed=seed(words), derivation=derivation, network=network,
                               sig_type=SettingsConstants.MULTISIG).next_part()


def ur_export_parts(words, network=MAIN, derivation="m/48h/0h/0h/2h"):
    """ every part of SeedSigner's own UR:CRYPTO-ACCOUNT xpub export """
    from seedsigner.models.encode_qr import UrXpubQrEncoder
    enc = UrXpubQrEncoder(seed=seed(words), derivation=derivation, network=network,
                          sig_type=SettingsConstants.MULTISIG, qr_density=SettingsConstants.DENSITY__LOW)
    return [enc.next_part() for _ in range(3 * enc.seq_len() + 5)]


def decode(parts):
    d = ms.SeedMaxKeyDecodeQR()
    for p in parts:
        d.add_data(p)
        if d.is_complete:
            break
    return d



class TestKeys:
    def test_seedsigner_static_export_accepted(self):
        text = static_export(SEED_A)
        assert text.startswith("[73c5da0a/48h/0h/0h/2h]Zpub")
        c = ms.parse_key_expression(text, MAIN)
        assert c.fingerprint_hex == "73c5da0a" and c.account == 0 and not c.from_seed
        assert c == ms.Cosigner(c.fingerprint, 0, ms.cosigner_from_seed(seed(SEED_A), MAIN).xpub, False)
        assert c.xpub.startswith("xpub") and c.key_expression(MAIN) in BENCH_DESCRIPTOR

    def test_seedsigner_static_export_testnet(self):
        text = static_export(SEED_A, TEST, "m/48h/1h/0h/2h")
        assert "Vpub" in text
        c = ms.parse_key_expression(text, TEST)
        assert c.xpub.startswith("tpub") and c.key_expression(TEST).startswith("[73c5da0a/48h/1h/0h/2h]tpub")
        assert c.xpub == ms.cosigner_from_seed(seed(SEED_A), TEST).xpub

    def test_seedsigner_ur_export_accepted(self):
        d = decode(ur_export_parts(SEED_B))
        assert d.is_complete and d.qr_type == "account__ur"
        c = ms.cosigner_from_decoder(d, MAIN)
        assert c == ms.Cosigner(bytes.fromhex("3f635a63"), 0, ms.cosigner_from_seed(seed(SEED_B), MAIN).xpub, False)

    def test_ur_account_with_several_outputs_takes_the_p2wsh_multisig_key(self):
        """ an account export listing single-sig keys first (Keystone, Passport style) """
        from urtypes.crypto import Account, Output, HDKey, Keypath, PathComponent, SCRIPT_EXPRESSION_TAG_MAP
        from seedsigner.helpers.ur2.ur import UR
        from seedsigner.helpers.ur2.ur_encoder import UREncoder
        root = bip32.HDKey.from_seed(seed(SEED_C).seed_bytes)

        def hd(path):
            k = root.derive(path).to_public()
            comps = [PathComponent(int(p[:-1]), True) for p in path.split("/")[1:]]
            return HDKey({"key": k.key.serialize(), "chain_code": k.chain_code,
                          "origin": Keypath(comps, root.my_fingerprint, len(comps)),
                          "parent_fingerprint": k.fingerprint, "use_info": None})
        outputs = [Output([SCRIPT_EXPRESSION_TAG_MAP[404]], hd("m/84h/0h/0h")),
                   Output([SCRIPT_EXPRESSION_TAG_MAP[400], SCRIPT_EXPRESSION_TAG_MAP[401]], hd("m/48h/0h/0h/1h")),
                   Output([SCRIPT_EXPRESSION_TAG_MAP[401]], hd("m/48h/0h/0h/2h"))]
        enc = UREncoder(UR("crypto-account", Account(root.my_fingerprint, outputs).to_cbor()), 60)
        c = ms.cosigner_from_decoder(decode([enc.next_part().upper() for _ in range(20)]), MAIN)
        assert c.fingerprint_hex == "b8688df1" and c.xpub == ms.cosigner_from_seed(seed(SEED_C), MAIN).xpub
        # an account with only single-sig keys: refused
        enc = UREncoder(UR("crypto-account", Account(root.my_fingerprint, outputs[:2]).to_cbor()), 60)
        with pytest.raises(ms.CosignerError, match="No P2WSH multisig key"):
            ms.cosigner_from_decoder(decode([enc.next_part().upper() for _ in range(20)]), MAIN)

    def test_ur_single_key_output_accepted_full_descriptor_refused(self):
        from urtypes.crypto import Output, MultiKey, HDKey, Keypath, PathComponent, SCRIPT_EXPRESSION_TAG_MAP
        from seedsigner.helpers.ur2.ur import UR
        from seedsigner.helpers.ur2.ur_encoder import UREncoder
        keys = []
        for words in (SEED_A, SEED_B):
            root = bip32.HDKey.from_seed(seed(words).seed_bytes)
            k = root.derive("m/48h/0h/0h/2h").to_public()
            comps = [PathComponent(i, True) for i in (48, 0, 0, 2)]
            keys.append(HDKey({"key": k.key.serialize(), "chain_code": k.chain_code,
                               "origin": Keypath(comps, root.my_fingerprint, 4),
                               "parent_fingerprint": k.fingerprint, "use_info": None}))
        one = Output([SCRIPT_EXPRESSION_TAG_MAP[401]], keys[0])
        enc = UREncoder(UR("crypto-output", one.to_cbor()), 60)
        c = ms.cosigner_from_decoder(decode([enc.next_part().upper() for _ in range(20)]), MAIN)
        assert c.fingerprint_hex == "73c5da0a"
        multi = Output([SCRIPT_EXPRESSION_TAG_MAP[401], SCRIPT_EXPRESSION_TAG_MAP[407]], MultiKey(2, [], keys))
        enc = UREncoder(UR("crypto-output", multi.to_cbor()), 60)
        with pytest.raises(ms.CosignerError):
            ms.cosigner_from_decoder(decode([enc.next_part().upper() for _ in range(20)]), MAIN)

    def test_ur_testnet_key_refused_on_mainnet(self):
        d = decode(ur_export_parts(SEED_A, TEST, "m/48h/1h/0h/2h"))
        with pytest.raises(ms.CosignerError, match="another network"):
            ms.cosigner_from_decoder(d, MAIN)
        assert ms.cosigner_from_decoder(d, TEST).xpub == ms.cosigner_from_seed(seed(SEED_A), TEST).xpub

    @pytest.mark.parametrize("make, why", [
        (lambda: static_export(SEED_A).split("]")[1], "origin"),                                   # no origin
        (lambda: static_export(SEED_A, derivation="m/84h/0h/0h"), "P2WSH"),                       # single-sig (zpub)
        (lambda: static_export(SEED_A, derivation="m/48h/0h/0h/1h"), "P2WSH"),                    # nested multisig
        (lambda: static_export(SEED_A, derivation="m/45h/0h/0h/2h"), "multisig"),                 # purpose 45
        (lambda: static_export(SEED_A, TEST, "m/48h/1h/0h/2h"), "network"),                       # testnet key
        (lambda: static_export(SEED_A, derivation="m/48h/1h/0h/2h"), "network"),                  # coin 1 on mainnet
        (lambda: static_export(SEED_A).replace("/48h/0h/0h/2h", "/48h/0h/0/2h"), "path"),        # not hardened
        (lambda: "[73c5da0a/48h/0h/0h/2h]" + bip32.HDKey.from_seed(seed(SEED_A).seed_bytes).derive("m/48h/0h/0h").to_public().to_base58(), "match"),
        (lambda: "[73c5da0a/48h/0h/0h/2h]" + bip32.HDKey.from_seed(seed(SEED_A).seed_bytes).derive("m/48h/0h/0h/2h").to_base58(), "PRIVATE"),
        (lambda: "[73c5da0a/48h/0h/0h/2h]xpub" + "1" * 107, "not valid"),
        (lambda: "hello", "origin"),
    ])
    def test_refused(self, make, why):
        with pytest.raises(ms.CosignerError, match=why):
            ms.parse_key_expression(make(), MAIN)

    def test_other_account_is_shown(self):
        """ the account can't be checked against the xpub (no parent key): it is shown with the fingerprint """
        c = ms.parse_key_expression(static_export(SEED_A).replace("/48h/0h/0h/2h", "/48h/0h/1h/2h"), MAIN)
        assert c.account == 1 and c.label == "73c5da0a#1"
        assert ms.cosigner_from_seed(seed(SEED_A), MAIN).label == "73c5da0a"

    def test_private_key_never_reaches_a_cosigner(self):
        xprv = bip32.HDKey.from_seed(seed(SEED_A).seed_bytes).derive("m/48h/0h/0h/2h").to_base58()
        d = decode(["[73c5da0a/48h/0h/0h/2h]" + xprv])
        with pytest.raises(ms.CosignerError) as e:
            ms.cosigner_from_decoder(d, MAIN)
        assert xprv not in str(e.value) and "xprv" not in str(e.value)

    def test_decoder_text_and_other_qr(self):
        d = decode([static_export(SEED_A).encode()])
        assert d.is_complete and d.qr_type == ms.KEY_TEXT_QR_TYPE
        d = decode(["bc1qar0srrr7xfkvy5l643lydnw9re59gtzzwf5mdq"])
        assert d.is_complete and d.qr_type == "bitcoin_address"
        with pytest.raises(ms.CosignerError, match="Expected an xpub"):
            ms.cosigner_from_decoder(d, MAIN)
        d = ms.SeedMaxKeyDecodeQR()
        d.add_data(b"\xff\xfe\x00 not text and not a key")
        assert not d.is_complete

    def test_electrum_seeds_cant_cosign(self):
        e = ElectrumSeed("regular reject rare profit once math fringe chase until ketchup century escape".split())
        assert not ms.seed_can_cosign(e) and ms.seed_can_cosign(seed(SEED_A))

    def test_passphrase_changes_the_key(self):
        s = Seed(SEED_A.split(), passphrase="TREZOR")
        c = ms.cosigner_from_seed(s, MAIN)
        assert c.fingerprint_hex == s.get_fingerprint(MAIN) != "73c5da0a"
        assert c.xpub == bip32.HDKey.from_seed(s.seed_bytes).derive("m/48h/0h/0h/2h").to_public().to_base58()



class TestDescriptor:
    def keys(self, network=MAIN):
        return [ms.cosigner_from_seed(seed(w), network) for w in (SEED_A, SEED_B, SEED_C)]

    def test_bench_vector_byte_for_byte(self):
        export_text, descriptor = ms.build_descriptors(2, self.keys(), MAIN)
        assert export_text == BENCH_DESCRIPTOR
        assert [ms.receive_address(descriptor, MAIN, i) for i in range(3)] == BENCH_RECEIVE
        assert descriptor.derive(0, branch_index=1).address(NETWORKS["main"]) == BENCH_CHANGE_0

    def test_ram_copy_is_the_same_wallet(self):
        """ the {0,1} copy kept in RAM and the exported <0;1> text: same addresses everywhere """
        export_text, descriptor = ms.build_descriptors(2, self.keys(), MAIN)
        exported = Descriptor.from_string(export_text)
        for branch in (0, 1):
            for i in list(range(30)) + [1000, 2 ** 31 - 1]:
                assert exported.derive(i, branch_index=branch).address(NETWORKS["main"]) == \
                    descriptor.derive(i, branch_index=branch).address(NETWORKS["main"])

    def test_scanned_back_by_seedsigner_gives_the_same_wallet(self):
        """ the exported text, read by SeedSigner's own descriptor scan, is the same wallet """
        from seedsigner.models.decode_qr import DecodeQR
        export_text, descriptor = ms.build_descriptors(2, self.keys(), MAIN)
        d = DecodeQR()
        d.add_data(export_text)
        assert d.is_complete and d.is_wallet_descriptor
        scanned = Descriptor.from_string(d.get_wallet_descriptor())
        assert scanned.is_basic_multisig
        for branch in (0, 1):
            for i in range(5):
                assert scanned.derive(i, branch_index=branch).address(NETWORKS["main"]) == \
                    descriptor.derive(i, branch_index=branch).address(NETWORKS["main"])

    def test_policy_and_key_order(self):
        from seedsigner.helpers.embit_utils import get_multisig_policy
        keys = self.keys()
        export_text, descriptor = ms.build_descriptors(3, keys, MAIN)
        assert get_multisig_policy(descriptor) == ("3", "3")
        # sortedmulti: the order the keys were entered in does not change the wallet
        _t, swapped = ms.build_descriptors(3, keys[::-1], MAIN)
        assert ms.receive_address(swapped, MAIN) == ms.receive_address(descriptor, MAIN)

    def test_testnet(self):
        export_text, descriptor = ms.build_descriptors(2, self.keys(TEST), TEST)
        assert "/48h/1h/0h/2h]tpub" in export_text and ms.receive_address(descriptor, TEST).startswith("tb1q")

    def test_limits(self):
        keys = self.keys()
        for m, n in ((1, 3), (4, 3)):
            with pytest.raises(ValueError):
                ms.build_descriptors(m, keys[:n], MAIN)
        with pytest.raises(ValueError):
            ms.build_descriptors(2, [keys[0], keys[0]], MAIN)
        assert ms.POLICIES[0] == (2, 2) and ms.POLICIES[-1] == (5, 5) and len(ms.POLICIES) == 10
        assert all(2 <= m <= n <= 5 for m, n in ms.POLICIES)

    def test_five_keys_qr_fits(self):
        """ 3 of 5: the QR code the Max shows is still a static QR (ECC L, as SeedSigner draws it) """
        import qrcode
        words = [SEED_A, SEED_B, SEED_C,
                 "letter advice cage absurd amount doctor acoustic avoid letter advice cage above",
                 "void come effort suffer camp survey warrior heavy shoot primary clutch crush open amazing screen patrol group space point ten exist slush involve unfold"]
        keys = [ms.cosigner_from_seed(seed(w), MAIN) for w in words]
        export_text, _d = ms.build_descriptors(3, keys, MAIN)
        q = qrcode.QRCode(error_correction=qrcode.constants.ERROR_CORRECT_L)
        q.add_data(export_text)
        q.make(fit=True)
        assert len(export_text) < 800 and q.version <= 20, (len(export_text), q.version)



class TestMultisigFlows(FlowTest):
    def load(self, words):
        self.controller.storage.set_pending_seed(seed(words))
        self.controller.storage.finalize_pending_seed()

    def scan(self, text):
        def before_run(view):
            view.decoder.add_data(text)
        return before_run

    def test_two_of_three_seed_and_two_scans_creates_the_wallet(self):
        """ 0042: the review creates the wallet; its menu opens; the export is the bench vector """
        from seedsigner.views import seedmax_wallets as mw
        self.load(SEED_A)
        self.run_sequence([
            FlowStep(MainMenuView, button_data_selection=MainMenuView.TOOLS),
            FlowStep(seedmax_tools.SeedMaxToolsMenuView, button_data_selection=seedmax_tools.SeedMaxToolsMenuView.MULTISIG),
            FlowStep(ms.SeedMaxMultisigPolicyView, screen_return_value=ms.POLICIES.index((2, 3))),
            FlowStep(ms.SeedMaxMultisigKeyView, screen_return_value=0),                 # the loaded seed
            FlowStep(ms.SeedMaxMultisigKeyView, button_data_selection=ms.SeedMaxMultisigKeyView.SCAN),
            FlowStep(ms.SeedMaxMultisigScanKeyView, before_run=self.scan(static_export(SEED_B))),
            FlowStep(ms.SeedMaxMultisigKeyView, button_data_selection=ms.SeedMaxMultisigKeyView.SCAN),
            FlowStep(ms.SeedMaxMultisigScanKeyView, before_run=self.scan(static_export(SEED_C))),
            FlowStep(ms.SeedMaxMultisigReviewView, button_data_selection=ms.SeedMaxMultisigReviewView.CREATE),
            FlowStep(mw.SeedMaxWalletView),
        ])
        store = mw.wallets(self.controller)
        assert len(store) == 1 and store[0].export_text() == BENCH_DESCRIPTOR
        assert store[0].label == "2 of 3 · 73c5 3f63 b868"
        assert self.controller.seedmax_multisig is None
        assert ms.receive_address(store[0].descriptor, MAIN) == BENCH_RECEIVE[0]

    def test_key_list_leaves_out_used_and_electrum_seeds(self):
        from unittest.mock import patch
        from seedsigner.views.view import View
        self.load(SEED_A)
        self.controller.storage.seeds.append(ElectrumSeed("regular reject rare profit once math fringe chase until ketchup century escape".split()))
        self.load(SEED_B)
        self.controller.seedmax_multisig = dict(m=2, n=3, keys=[ms.cosigner_from_seed(seed(SEED_A), MAIN)])
        shown = {}

        def capture(view, cls, **kw):
            shown.update(kw)
            return 0
        with patch.object(View, "run_screen", capture):
            dest = ms.SeedMaxMultisigKeyView(slot=1).run()
        assert [b.button_label for b in shown["button_data"]] == ["3f635a63", "Scan xpub"]
        assert shown["title"] == "Key 2 of 3"
        assert dest.View_cls is ms.SeedMaxMultisigKeyView and dest.view_args == {"slot": 2}
        assert [k.fingerprint_hex for k in self.controller.seedmax_multisig["keys"]] == ["73c5da0a", "3f635a63"]

    def test_duplicate_scan_refused_back_to_the_slot(self):
        self.load(SEED_A)
        self.run_sequence([
            FlowStep(ms.SeedMaxMultisigPolicyView, screen_return_value=ms.POLICIES.index((2, 2))),
            FlowStep(ms.SeedMaxMultisigAllKeysWarningView, screen_return_value=0),
            FlowStep(ms.SeedMaxMultisigKeyView, screen_return_value=0),
            FlowStep(ms.SeedMaxMultisigKeyView, button_data_selection=ms.SeedMaxMultisigKeyView.SCAN),
            FlowStep(ms.SeedMaxMultisigScanKeyView, before_run=self.scan(static_export(SEED_A))),
            FlowStep(ErrorView, screen_return_value=0),
            FlowStep(ms.SeedMaxMultisigKeyView),
        ])
        assert [k.fingerprint_hex for k in self.controller.seedmax_multisig["keys"]] == ["73c5da0a"]

    def test_wrong_key_refused_back_to_the_slot(self):
        self.run_sequence([
            FlowStep(ms.SeedMaxMultisigPolicyView, screen_return_value=ms.POLICIES.index((2, 3))),
            FlowStep(ms.SeedMaxMultisigKeyView, button_data_selection=ms.SeedMaxMultisigKeyView.SCAN),
            FlowStep(ms.SeedMaxMultisigScanKeyView, before_run=self.scan(static_export(SEED_A, derivation="m/84h/0h/0h"))),
            FlowStep(ErrorView, screen_return_value=0),
            FlowStep(ms.SeedMaxMultisigKeyView),
        ])
        assert self.controller.seedmax_multisig["keys"] == []

    def test_back_from_a_slot_drops_its_key(self):
        from seedsigner.gui.screens.screen import RET_CODE__BACK_BUTTON
        self.load(SEED_A)
        self.load(SEED_B)
        self.run_sequence([
            FlowStep(ms.SeedMaxMultisigPolicyView, screen_return_value=ms.POLICIES.index((2, 3))),
            FlowStep(ms.SeedMaxMultisigKeyView, screen_return_value=0),             # A
            FlowStep(ms.SeedMaxMultisigKeyView, screen_return_value=RET_CODE__BACK_BUTTON),
            FlowStep(ms.SeedMaxMultisigKeyView, screen_return_value=1),             # slot 0 again: B
            FlowStep(ms.SeedMaxMultisigKeyView),
        ])
        assert [k.fingerprint_hex for k in self.controller.seedmax_multisig["keys"]] == ["3f635a63"]

    def test_all_keys_warning_back(self):
        from seedsigner.gui.screens.screen import RET_CODE__BACK_BUTTON
        self.run_sequence([
            FlowStep(seedmax_tools.SeedMaxToolsMenuView, button_data_selection=seedmax_tools.SeedMaxToolsMenuView.MULTISIG),
            FlowStep(ms.SeedMaxMultisigPolicyView, screen_return_value=ms.POLICIES.index((3, 3))),
            FlowStep(ms.SeedMaxMultisigAllKeysWarningView, screen_return_value=RET_CODE__BACK_BUTTON),
            FlowStep(ms.SeedMaxMultisigPolicyView),
        ])

    def test_odd_choices_are_back(self):
        from seedsigner.gui.screens.screen import RET_CODE__BACK_BUTTON, RET_CODE__POWER_BUTTON
        from unittest.mock import patch
        from seedsigner.views.view import View
        for odd in (10, 99, -1, True, None, RET_CODE__BACK_BUTTON, RET_CODE__POWER_BUTTON):
            with patch.object(View, "run_screen", lambda view, cls, **kw: odd):
                assert ms.SeedMaxMultisigPolicyView().run().View_cls.__name__ == "BackStackView"
                self.controller.seedmax_multisig = dict(m=2, n=3, keys=[])
                assert ms.SeedMaxMultisigKeyView(slot=0).run().View_cls.__name__ == "BackStackView"

    def test_cancelled_scan_goes_back(self):
        self.run_sequence([
            FlowStep(ms.SeedMaxMultisigPolicyView, screen_return_value=ms.POLICIES.index((2, 3))),
            FlowStep(ms.SeedMaxMultisigKeyView, button_data_selection=ms.SeedMaxMultisigKeyView.SCAN),
            FlowStep(ms.SeedMaxMultisigScanKeyView, screen_return_value=None),
            FlowStep(ms.SeedMaxMultisigKeyView),
        ])

    def test_home_and_tools_drop_everything(self):
        from unittest.mock import patch
        from seedsigner.views.view import View
        self.controller.seedmax_multisig = dict(m=2, n=3, keys=[])
        with patch.object(View, "run_screen", lambda view, cls, **kw: None):
            seedmax_tools.SeedMaxToolsMenuView().run()
        assert self.controller.seedmax_multisig is None
        # views reached without a wallet in progress go Home instead of failing
        for v in (ms.SeedMaxMultisigKeyView(slot=0), ms.SeedMaxMultisigReviewView(), ms.SeedMaxMultisigAllKeysWarningView()):
            assert v.run().View_cls is MainMenuView



"""****************************************************************************
    Review of 0040: every finding and every surviving mutation
****************************************************************************"""
def reserialize(xpub, parent=b"\xca\xfe\xba\xbe", version=None):
    k = bip32.HDKey.from_string(xpub)
    return bip32.HDKey(k.key, k.chain_code, version=version or k.version, depth=k.depth,
                       fingerprint=parent, child_number=k.child_number).to_base58()


def ur_parts(item, ur_type):
    from seedsigner.helpers.ur2.ur import UR
    from seedsigner.helpers.ur2.ur_encoder import UREncoder
    enc = UREncoder(UR(ur_type, item.to_cbor()), 60)
    return [enc.next_part().upper() for _ in range(30)]


def ur_hdkey(words, path="m/48h/0h/0h/2h", source_fp="root", parent="real", **extra):
    from urtypes.crypto import HDKey, Keypath, PathComponent
    root = bip32.HDKey.from_seed(seed(words).seed_bytes)
    k = root.derive(path).to_public()
    comps = [PathComponent(int(p[:-1]), True) for p in path.split("/")[1:]]
    props = {"key": k.key.serialize(), "chain_code": k.chain_code,
             "origin": Keypath(comps, root.my_fingerprint if source_fp == "root" else source_fp, len(comps)),
             "parent_fingerprint": k.fingerprint if parent == "real" else parent, "use_info": None}
    props.update(extra)
    return HDKey(props)


class TestReviewFindings:
    def test_1_same_key_with_another_parent_fingerprint_is_a_duplicate(self):
        a = ms.cosigner_from_seed(seed(SEED_A), MAIN)
        fake = ms.parse_key_expression("[cafebabe/48h/0h/0h/2h]" + reserialize(a.xpub), MAIN)
        assert fake.xpub != a.xpub and fake.pubkey == a.pubkey
        c = ms.cosigner_from_seed(seed(SEED_C), MAIN)
        with pytest.raises(ValueError, match="duplicate"):
            ms.build_descriptors(2, [a, fake, c], MAIN)

    def test_1_ur_without_parent_fingerprint_is_still_a_duplicate(self):
        from urtypes.crypto import Output, SCRIPT_EXPRESSION_TAG_MAP
        hd = ur_hdkey(SEED_A, source_fp=bytes.fromhex("cafebabe"), parent=None)
        c = ms.cosigner_from_decoder(decode(ur_parts(Output([SCRIPT_EXPRESSION_TAG_MAP[401]], hd), "crypto-output")), MAIN)
        assert c.pubkey == ms.cosigner_from_seed(seed(SEED_A), MAIN).pubkey

    def test_2_scanned_key_cant_take_the_fingerprint_of_a_loaded_seed(self):
        b = ms.cosigner_from_seed(seed(SEED_B), MAIN)
        spoof = ms.parse_key_expression("[73c5da0a/48h/0h/0h/2h]" + b.xpub, MAIN)
        with pytest.raises(ms.CosignerError, match="not that seed's key"):
            ms.check_against_loaded_seeds(spoof, [seed(SEED_A)], MAIN)
        # the seed's real key, scanned: accepted, and counted as the seed's own key
        real = ms.parse_key_expression(static_export(SEED_A), MAIN)
        assert not real.from_seed and ms.check_against_loaded_seeds(real, [seed(SEED_A)], MAIN).from_seed
        # account 1 of a loaded seed: checked at that account
        acct1 = ms.parse_key_expression(static_export(SEED_A, derivation="m/48h/0h/1h/2h"), MAIN)
        assert ms.check_against_loaded_seeds(acct1, [seed(SEED_A)], MAIN).from_seed
        # an Electrum seed is not a cosigner and is not used to check
        e = ElectrumSeed("regular reject rare profit once math fringe chase until ketchup century escape".split())
        assert ms.check_against_loaded_seeds(spoof, [e], MAIN) == spoof

    def test_6_key_without_origin_gets_the_origin_message(self):
        a = ms.cosigner_from_seed(seed(SEED_A), MAIN)
        for text in (a.xpub, static_export(SEED_A).split("]")[1], a.key_expression(MAIN) + "/0/*",
                     a.key_expression(MAIN) + "/<0;1>/*"):
            d = decode([text])
            assert d.is_complete and d.qr_type == ms.KEY_TEXT_QR_TYPE, text
            with pytest.raises(ms.CosignerError, match="origin"):
                ms.cosigner_from_decoder(d, MAIN)

    def test_fingerprint_zero_refused(self):
        a = ms.cosigner_from_seed(seed(SEED_A), MAIN)
        with pytest.raises(ms.CosignerError, match="origin"):
            ms.parse_key_expression("[00000000/48h/0h/0h/2h]" + a.xpub, MAIN)

    def test_depth_and_child_number_each_checked(self):
        a = bip32.HDKey.from_string(ms.cosigner_from_seed(seed(SEED_A), MAIN).xpub)
        wrong_depth = bip32.HDKey(a.key, a.chain_code, version=a.version, depth=3, fingerprint=a.fingerprint, child_number=a.child_number)
        wrong_child = bip32.HDKey(a.key, a.chain_code, version=a.version, depth=4, fingerprint=a.fingerprint, child_number=0x80000001)
        for k in (wrong_depth, wrong_child):
            with pytest.raises(ms.CosignerError, match="match"):
                ms.parse_key_expression("[73c5da0a/48h/0h/0h/2h]" + k.to_base58(), MAIN)

    def test_script_type_checked_on_an_xpub(self):
        """ the nested path with a plain xpub version (not Ypub): refused by the path """
        k = bip32.HDKey.from_seed(seed(SEED_A).seed_bytes).derive("m/48h/0h/0h/1h").to_public().to_base58()
        with pytest.raises(ms.CosignerError, match="P2WSH"):
            ms.parse_key_expression("[73c5da0a/48h/0h/0h/1h]" + k, MAIN)

    def test_ypub_refused(self):
        a = ms.cosigner_from_seed(seed(SEED_A), MAIN)
        ypub = reserialize(a.xpub, parent=bip32.HDKey.from_string(a.xpub).fingerprint, version=NETWORKS["main"]["Ypub"])
        assert ypub.startswith("Ypub")
        with pytest.raises(ms.CosignerError, match="P2WSH"):
            ms.parse_key_expression("[73c5da0a/48h/0h/0h/2h]" + ypub, MAIN)

    def test_index_out_of_range_refused(self):
        a = ms.cosigner_from_seed(seed(SEED_A), MAIN)
        with pytest.raises(ms.CosignerError, match="not valid"):
            ms.parse_key_expression("[73c5da0a/48h/0h/2147483648h/2h]" + a.xpub, MAIN)

    def test_ur_private_flag_refused(self):
        from urtypes.crypto import Output, SCRIPT_EXPRESSION_TAG_MAP
        hd = ur_hdkey(SEED_A)
        hd.private_key = True
        with pytest.raises(ms.CosignerError, match="PRIVATE"):
            ms.cosigner_from_decoder(decode(ur_parts(Output([SCRIPT_EXPRESSION_TAG_MAP[401]], hd), "crypto-output")), MAIN)

    def test_ur_two_multisig_keys_refused(self):
        from urtypes.crypto import Account, Output, SCRIPT_EXPRESSION_TAG_MAP
        root = bip32.HDKey.from_seed(seed(SEED_A).seed_bytes)
        outs = [Output([SCRIPT_EXPRESSION_TAG_MAP[401]], ur_hdkey(SEED_A, "m/48h/0h/0h/2h")),
                Output([SCRIPT_EXPRESSION_TAG_MAP[401]], ur_hdkey(SEED_A, "m/48h/0h/1h/2h"))]
        with pytest.raises(ms.CosignerError, match="More than one"):
            ms.cosigner_from_decoder(decode(ur_parts(Account(root.my_fingerprint, outs), "crypto-account")), MAIN)

    def test_ur_fingerprint_from_the_account_when_the_key_has_none(self):
        from urtypes.crypto import Account, Output, SCRIPT_EXPRESSION_TAG_MAP
        root = bip32.HDKey.from_seed(seed(SEED_A).seed_bytes)
        hd = ur_hdkey(SEED_A, source_fp=None)
        c = ms.cosigner_from_decoder(decode(ur_parts(Account(root.my_fingerprint, [Output([SCRIPT_EXPRESSION_TAG_MAP[401]], hd)]), "crypto-account")), MAIN)
        assert c.fingerprint_hex == "73c5da0a"
        with pytest.raises(ms.CosignerError, match="origin"):
            ms.cosigner_from_decoder(decode(ur_parts(Output([SCRIPT_EXPRESSION_TAG_MAP[401]], hd), "crypto-output")), MAIN)

    def test_ur_network_coin_depth_and_hardened_checked(self):
        from urtypes.crypto import Output, CoinInfo, SCRIPT_EXPRESSION_TAG_MAP
        def out(hd):
            return decode(ur_parts(Output([SCRIPT_EXPRESSION_TAG_MAP[401]], hd), "crypto-output"))
        with pytest.raises(ms.CosignerError, match="another network"):
            ms.cosigner_from_decoder(out(ur_hdkey(SEED_A, use_info=CoinInfo(None, 1))), MAIN)
        with pytest.raises(ms.CosignerError, match="bitcoin"):
            ms.cosigner_from_decoder(out(ur_hdkey(SEED_A, use_info=CoinInfo(2, 0))), MAIN)
        hd = ur_hdkey(SEED_A)
        hd.origin.depth = 7
        with pytest.raises(ms.CosignerError, match="match"):
            ms.cosigner_from_decoder(out(hd), MAIN)
        hd = ur_hdkey(SEED_A)
        hd.origin.components[2].hardened = "no"
        with pytest.raises(ms.CosignerError):
            ms.cosigner_from_decoder(decode(ur_parts(Output([SCRIPT_EXPRESSION_TAG_MAP[401]], hd), "crypto-output")), MAIN)

    def test_descriptor_checks_policy_shape(self):
        """ build_descriptors refuses a script that is not a basic multisig (mutation of is_basic_multisig) """
        from unittest.mock import patch
        keys = [ms.cosigner_from_seed(seed(w), MAIN) for w in (SEED_A, SEED_B)]
        with patch.object(Descriptor, "is_basic_multisig", property(lambda self: False)):
            with pytest.raises(ValueError):
                ms.build_descriptors(2, keys, MAIN)



class TestReviewFlows(FlowTest):
    def load(self, words):
        self.controller.storage.set_pending_seed(seed(words))
        self.controller.storage.finalize_pending_seed()

    def scan(self, data):
        def before_run(view):
            for d in (data if isinstance(data, list) else [data]):
                view.decoder.add_data(d)
        return before_run

    def test_2_spoofed_fingerprint_refused_seed_still_listed(self):
        from unittest.mock import patch
        from seedsigner.views.view import View
        self.load(SEED_A)
        b = ms.cosigner_from_seed(seed(SEED_B), MAIN)
        self.run_sequence([
            FlowStep(ms.SeedMaxMultisigPolicyView, screen_return_value=ms.POLICIES.index((2, 3))),
            FlowStep(ms.SeedMaxMultisigKeyView, button_data_selection=ms.SeedMaxMultisigKeyView.SCAN),
            FlowStep(ms.SeedMaxMultisigScanKeyView, before_run=self.scan("[73c5da0a/48h/0h/0h/2h]" + b.xpub)),
            FlowStep(ErrorView, screen_return_value=0),
            FlowStep(ms.SeedMaxMultisigKeyView),
        ])
        assert self.controller.seedmax_multisig["keys"] == []
        shown = {}
        with patch.object(View, "run_screen", lambda view, cls, **kw: shown.update(kw) or None):
            ms.SeedMaxMultisigKeyView(slot=0).run()
        assert [x.button_label for x in shown["button_data"]] == ["73c5da0a", "Scan xpub"]

    def test_2_review_tells_own_keys_from_scanned_ones(self):
        from unittest.mock import patch
        from seedsigner.views.view import View
        self.load(SEED_A)
        self.controller.seedmax_multisig = dict(m=2, n=3, keys=[
            ms.cosigner_from_seed(seed(SEED_A), MAIN),
            ms.parse_key_expression(static_export(SEED_B), MAIN),
            ms.parse_key_expression(static_export(SEED_C), MAIN)])
        seen = {}
        with patch.object(View, "run_screen", lambda view, cls, **kw: seen.update(kw) or 0):
            ms.SeedMaxMultisigReviewView().run()
        assert seen["own_keys"] == ["73c5da0a"] and seen["scanned_keys"] == ["3f635a63", "b8688df1"]

    def test_3_ur_account_without_outputs_error_not_crash(self):
        """ UR:CRYPTO-ACCOUNT {1: fp} without outputs: an error screen, not UnhandledExceptionView """
        import io
        from urtypes.cbor import encoder
        from seedsigner.helpers.ur2.ur import UR
        from seedsigner.helpers.ur2.ur_encoder import UREncoder
        e = encoder.Encoder(io.BytesIO())
        e.encode({1: 0x73c5da0a, 9: "x" * 20})
        part = UREncoder(UR("crypto-account", bytearray(e.output.getvalue())), 200).next_part().upper()
        self.run_sequence([
            FlowStep(ms.SeedMaxMultisigPolicyView, screen_return_value=ms.POLICIES.index((2, 3))),
            FlowStep(ms.SeedMaxMultisigKeyView, button_data_selection=ms.SeedMaxMultisigKeyView.SCAN),
            FlowStep(ms.SeedMaxMultisigScanKeyView, before_run=self.scan(part)),
            FlowStep(ErrorView, screen_return_value=0),
            FlowStep(ms.SeedMaxMultisigKeyView),
        ])

    def test_5_home_drops_the_wallet_in_progress(self):
        self.controller.seedmax_multisig = dict(m=2, n=3, keys=[])
        self.run_sequence([FlowStep(MainMenuView)])
        assert self.controller.seedmax_multisig is None

    def test_5_slot_drops_old_descriptor(self):
        from unittest.mock import patch
        from seedsigner.views.view import View
        keys = [ms.cosigner_from_seed(seed(w), MAIN) for w in (SEED_A, SEED_B)]
        text, descriptor = ms.build_descriptors(2, keys, MAIN)
        self.controller.seedmax_multisig = dict(m=2, n=2, keys=list(keys), export_text=text, descriptor=descriptor)
        self.controller.multisig_wallet_descriptor = descriptor
        with patch.object(View, "run_screen", lambda view, cls, **kw: None):
            ms.SeedMaxMultisigKeyView(slot=1).run()
        state = self.controller.seedmax_multisig
        assert "descriptor" not in state and "export_text" not in state and len(state["keys"]) == 1
        assert self.controller.multisig_wallet_descriptor is None

    def test_policy_drops_a_loaded_descriptor(self):
        from unittest.mock import patch
        from seedsigner.views.view import View
        self.controller.multisig_wallet_descriptor = "something"
        with patch.object(View, "run_screen", lambda view, cls, **kw: None):
            ms.SeedMaxMultisigPolicyView().run()
        assert self.controller.multisig_wallet_descriptor is None

    def test_invalid_scan_is_an_error(self):
        self.run_sequence([
            FlowStep(ms.SeedMaxMultisigPolicyView, screen_return_value=ms.POLICIES.index((2, 3))),
            FlowStep(ms.SeedMaxMultisigKeyView, button_data_selection=ms.SeedMaxMultisigKeyView.SCAN),
            FlowStep(ms.SeedMaxMultisigScanKeyView, before_run=self.scan("this is not a key")),
            FlowStep(ErrorView, screen_return_value=0),
            FlowStep(ms.SeedMaxMultisigKeyView),
        ])

    def test_slot_out_of_order_goes_home(self):
        self.controller.seedmax_multisig = dict(m=2, n=3, keys=[])
        assert ms.SeedMaxMultisigKeyView(slot=2).run().View_cls is MainMenuView
        assert ms.SeedMaxMultisigKeyView(slot=3).run().View_cls is MainMenuView


class TestDuplicates(FlowTest):
    def test_add_key_same_public_key_other_fingerprint(self):
        a = ms.cosigner_from_seed(seed(SEED_A), MAIN)
        fake = ms.parse_key_expression("[cafebabe/48h/0h/0h/2h]" + reserialize(a.xpub), MAIN)
        self.controller.seedmax_multisig = dict(m=2, n=3, keys=[a])
        assert ms.add_key(self.controller, 1, fake).View_cls is ErrorView
        assert self.controller.seedmax_multisig["keys"] == [a]

    def test_add_key_same_fingerprint_other_key(self):
        a = ms.cosigner_from_seed(seed(SEED_A), MAIN)
        other = ms.parse_key_expression("[73c5da0a/48h/0h/0h/2h]" + ms.cosigner_from_seed(seed(SEED_B), MAIN).xpub, MAIN)
        self.controller.seedmax_multisig = dict(m=2, n=3, keys=[a])
        assert ms.add_key(self.controller, 1, other).View_cls is ErrorView

    def test_build_refuses_a_repeated_fingerprint(self):
        a = ms.cosigner_from_seed(seed(SEED_A), MAIN)
        other = ms.parse_key_expression("[73c5da0a/48h/0h/0h/2h]" + ms.cosigner_from_seed(seed(SEED_B), MAIN).xpub, MAIN)
        with pytest.raises(ValueError, match="duplicate"):
            ms.build_descriptors(2, [a, other], MAIN)


class TestReviewChoices(FlowTest):
    def test_review_odd_choices_are_back_and_create_twice_is_one_wallet(self):
        from unittest.mock import patch
        from seedsigner.gui.screens.screen import RET_CODE__BACK_BUTTON, RET_CODE__POWER_BUTTON
        from seedsigner.views.view import View
        from seedsigner.views import seedmax_wallets as mw
        keys = [ms.cosigner_from_seed(seed(w), MAIN) for w in (SEED_A, SEED_B)]
        for odd in (1, 3, 99, -1, True, None, RET_CODE__BACK_BUTTON, RET_CODE__POWER_BUTTON):
            self.controller.seedmax_multisig = dict(m=2, n=2, keys=list(keys))
            with patch.object(View, "run_screen", lambda view, cls, **kw: odd):
                assert ms.SeedMaxMultisigReviewView().run().View_cls.__name__ == "BackStackView", odd
        assert mw.wallets(self.controller) == []
        for _ in range(2):
            self.controller.seedmax_multisig = dict(m=2, n=2, keys=list(keys))
            with patch.object(View, "run_screen", lambda view, cls, **kw: 0):
                d = ms.SeedMaxMultisigReviewView().run()
            assert d.View_cls is mw.SeedMaxWalletView and d.view_args == {"wallet_num": 0}
        assert len(mw.wallets(self.controller)) == 1

    def test_review_with_memory_full(self):
        from unittest.mock import patch
        from seedsigner.views.view import View
        from seedsigner.views import seedmax_wallets as mw
        words = [SEED_A, SEED_B, SEED_C,
                 "letter advice cage absurd amount doctor acoustic avoid letter advice cage above",
                 "void come effort suffer camp survey warrior heavy shoot primary clutch crush open amazing screen patrol group space point ten exist slush involve unfold",
                 "army van defense carry jealous true garbage claim echo media make crunch"]
        keys = [ms.cosigner_from_seed(seed(w), MAIN) for w in words]
        for i in range(5):
            _t, d = ms.build_descriptors(2, [keys[i], keys[i + 1]], MAIN)
            assert mw.remember(self.controller, d)[0] == mw.ADDED
        self.controller.seedmax_multisig = dict(m=2, n=2, keys=[keys[0], keys[5]])
        with patch.object(View, "run_screen", lambda view, cls, **kw: 0):
            d = ms.SeedMaxMultisigReviewView().run()
        assert d.View_cls is ErrorView and "5 multisig wallets" in d.view_args["text"]



class TestBip85SameBackup(BaseTest):
    """
    0045, review P1 (warn, then allow): a key whose seed is a BIP-85
    parent or child of a key already in the wallet, or shares a BIP-85 parent with it, needs
    "Use anyway" held down. The parent's backup alone would spend the wallet.
    """
    PARENT = SEED_A

    def load(self, words, passphrase=""):
        s = Seed(words.split() if isinstance(words, str) else list(words), passphrase=passphrase)
        self.controller.storage.set_pending_seed(s)
        return self.controller.storage.seeds[self.controller.storage.finalize_pending_seed()]

    def child_words(self, index=0, n=12, parent=None):
        return (parent or seed(self.PARENT)).get_bip85_child_mnemonic(index, n).split()

    def key_view(self, slot, choice):
        from unittest.mock import patch
        from seedsigner.views.view import View
        shown = {}

        def capture(view, cls, **kw):
            shown.update(kw)
            labels = [b.button_label for b in kw["button_data"]]
            return labels.index(choice) if isinstance(choice, str) else choice
        with patch.object(View, "run_screen", capture):
            dest = ms.SeedMaxMultisigKeyView(slot=slot).run()
        return dest, [b.button_label for b in shown["button_data"]]

    def start(self, keys, m=2, n=3):
        self.controller.seedmax_multisig = dict(m=m, n=n, keys=list(keys))

    def test_children_of_matches_seedsigner_for_all_42(self):
        from seedsigner.views import seedmax_bip85 as b
        for words, pw in ((self.PARENT, ""), (SEED_B, "x"), (SEED_C, "Ünï")):
            parent = Seed(words.split(), passphrase=pw)
            found = b.children_of(self.controller, parent)
            assert len(found) == 42
            for n in (12, 24):
                for i in range(21):
                    w = parent.get_bip85_child_mnemonic(i, n).split()
                    assert found[b.words_hash(w)] == (i, n)

    def test_child_after_parent_warns_with_hold(self):
        parent = self.load(self.PARENT)
        child = self.load(self.child_words(0))
        child_fp = child.get_fingerprint(MAIN)
        self.start([ms.cosigner_from_seed(parent, MAIN)])
        dest, labels = self.key_view(1, f"{child_fp} from 73c5da0a #0")
        assert labels == [f"{child_fp} from 73c5da0a #0", "Scan xpub"], "the child shows its parent"
        assert dest.View_cls is ms.SeedMaxMultisigSameParentView
        assert dest.view_args["common"] == "73c5da0a" and dest.view_args["other"] == "73c5da0a"
        assert len(self.controller.seedmax_multisig["keys"]) == 1, "not added before the warning"

    def test_parent_after_child_warns(self):
        parent = self.load(self.PARENT)
        child = self.load(self.child_words(3, 24))
        self.start([ms.cosigner_from_seed(child, MAIN)])
        dest, _labels = self.key_view(1, "73c5da0a")
        assert dest.View_cls is ms.SeedMaxMultisigSameParentView and dest.view_args["common"] == "73c5da0a"

    def test_two_children_of_one_parent_warn_even_with_the_parent_unused(self):
        self.load(self.PARENT)
        c0 = self.load(self.child_words(0))
        c1 = self.load(self.child_words(1))
        self.start([ms.cosigner_from_seed(c0, MAIN)])
        dest, _ = self.key_view(1, f"{c1.get_fingerprint(MAIN)} from 73c5da0a #1")
        assert dest.View_cls is ms.SeedMaxMultisigSameParentView and dest.view_args["common"] == "73c5da0a"

    def test_grandchild_warns(self):
        parent = self.load(self.PARENT)
        child = self.load(self.child_words(0))
        grand = self.load(child.get_bip85_child_mnemonic(2, 12).split())
        self.start([ms.cosigner_from_seed(parent, MAIN)])
        dest, _ = self.key_view(1, next(l for l in self.key_view(1, 0)[1] if l.startswith(grand.get_fingerprint(MAIN))))
        assert dest.View_cls is ms.SeedMaxMultisigSameParentView, "the grandparent's backup covers the grandchild"

    def test_child_typed_by_hand_is_found_through_its_loaded_parent(self):
        self.load(self.PARENT)
        child = self.load(self.child_words(20, 24))   # loaded like any seed, not from BIP-85
        from seedsigner.views import seedmax_bip85 as b
        assert b.origin(self.controller, child, MAIN) == ("73c5da0a", 20, 24)

    def test_origin_remembered_from_the_bip85_load_even_if_the_parent_is_discarded(self):
        from seedsigner.views import seedmax_bip85 as b
        words = self.child_words(40)                  # beyond #20: only the record knows it
        b.remember_origin(self.controller, words, "73c5da0a", 40, 12)
        child = self.load(words)
        other = self.load(self.child_words(41))
        b.remember_origin(self.controller, self.child_words(41), "73c5da0a", 41, 12)
        assert b.origin(self.controller, child, MAIN) == ("73c5da0a", 40, 12)
        assert b.common_origin(self.controller, child, other, MAIN) == "73c5da0a"

    def test_unrelated_seeds_no_warning(self):
        a = self.load(self.PARENT)
        self.load(SEED_B)
        self.load(self.child_words(0, 12, parent=seed(SEED_C)))   # child of a seed not loaded: unknown
        self.start([ms.cosigner_from_seed(a, MAIN)])
        dest, labels = self.key_view(1, "3f635a63")
        assert dest.View_cls is ms.SeedMaxMultisigKeyView and dest.view_args == {"slot": 2}
        assert all("←" not in l for l in labels)

    def test_child_with_passphrase_of_parent_with_passphrase(self):
        parent = self.load(self.PARENT, passphrase="p")
        pfp = parent.get_fingerprint(MAIN)
        child = self.load(parent.get_bip85_child_mnemonic(0, 12).split())
        self.start([ms.cosigner_from_seed(parent, MAIN)])
        dest, _ = self.key_view(1, f"{child.get_fingerprint(MAIN)} from {pfp} #0")
        assert dest.View_cls is ms.SeedMaxMultisigSameParentView and dest.view_args["common"] == pfp

    def test_scanned_xpub_of_a_loaded_child_warns_too(self):
        parent = self.load(self.PARENT)
        child_words = " ".join(self.child_words(0))
        self.load(child_words)
        self.start([ms.cosigner_from_seed(parent, MAIN)])
        v = ms.SeedMaxMultisigScanKeyView(slot=1)
        v.decoder.add_data(static_export(child_words))
        v.run_screen = lambda cls, **kw: None
        dest = v.run()
        assert dest.View_cls is ms.SeedMaxMultisigSameParentView and dest.skip_current_view

    def warning(self, answer):
        from seedsigner.gui.screens.seedmax_multisig import SeedMaxSameParentWarningScreen
        parent = self.load(self.PARENT)
        child = self.load(self.child_words(0))
        self.start([ms.cosigner_from_seed(parent, MAIN)])
        cos = ms.cosigner_from_seed(child, MAIN)
        v = ms.SeedMaxMultisigSameParentView(slot=1, cosigner=cos, common="73c5da0a", other="73c5da0a")
        seen = {}
        v.run_screen = lambda cls, **kw: (seen.update(kw, cls=cls), answer)[1]
        return v.run(), seen, cos

    def test_use_anyway_adds_the_key(self):
        dest, seen, cos = self.warning(1)
        assert [b.button_label for b in seen["button_data"]] == ["Choose another key", "Use anyway"]
        assert "73c5da0a" in seen["text"] and cos.fingerprint_hex in seen["text"]
        assert [k.fingerprint_hex for k in self.controller.seedmax_multisig["keys"]] == ["73c5da0a", cos.fingerprint_hex]
        assert dest.View_cls is ms.SeedMaxMultisigKeyView and dest.view_args == {"slot": 2} and dest.skip_current_view

    def test_choose_another_or_back_adds_nothing(self):
        from seedsigner.gui.screens.screen import RET_CODE__BACK_BUTTON
        for answer in (0, RET_CODE__BACK_BUTTON, None, "x", True, 2):
            self.controller.storage.seeds.clear()
            dest, _seen, _cos = self.warning(answer)
            assert dest.View_cls.__name__ == "BackStackView"
            assert len(self.controller.seedmax_multisig["keys"]) == 1

    def scan_key(self, slot, words):
        v = ms.SeedMaxMultisigScanKeyView(slot=slot)
        v.decoder.add_data(static_export(words))
        v.run_screen = lambda cls, **kw: None
        return v.run()

    def test_N1_parent_discarded_then_its_xpub_scanned(self):
        """ second review N1: the child loaded from BIP-85, the parent discarded, its xpub scanned """
        from seedsigner.views import seedmax_bip85 as b
        parent = self.load(self.PARENT)
        words = self.child_words(0)
        b.remember_origin(self.controller, words, "73c5da0a", 0, 12, child_fingerprint=Seed(words).get_fingerprint(MAIN))
        child = self.load(words)
        self.controller.storage.seeds.remove(parent)
        self.start([ms.cosigner_from_seed(child, MAIN)])
        dest = self.scan_key(1, self.PARENT)
        assert dest.View_cls is ms.SeedMaxMultisigSameParentView and dest.view_args["common"] == "73c5da0a"

    def test_N1_child_discarded_then_its_xpub_scanned(self):
        parent = self.load(self.PARENT)
        child = self.load(self.child_words(5))
        self.start([ms.cosigner_from_seed(parent, MAIN)])
        from seedsigner.views import seedmax_bip85 as b
        b.learn_family(self.controller, MAIN)          # the Max saw the child while loaded
        self.controller.storage.seeds.remove(child)
        dest = self.scan_key(1, " ".join(self.child_words(5)))
        assert dest.View_cls is ms.SeedMaxMultisigSameParentView

    def test_N1_xpub_of_a_child_never_loaded_but_parent_loaded(self):
        parent = self.load(self.PARENT)
        self.start([ms.cosigner_from_seed(parent, MAIN)])
        dest = self.scan_key(1, " ".join(self.child_words(20, 24)))
        assert dest.View_cls is ms.SeedMaxMultisigSameParentView and dest.view_args["common"] == "73c5da0a"

    def test_N1_never_seen_child_is_not_known(self):
        """ the limit, stated to the user: a child of a parent never loaded is unknown """
        child_words = " ".join(self.child_words(0, 12, parent=seed(SEED_C)))
        self.load(SEED_B)
        self.start([ms.cosigner_from_seed(seed(SEED_B), MAIN)])
        dest = self.scan_key(1, child_words)
        assert dest.View_cls is ms.SeedMaxMultisigKeyView

    def test_warning_text_names_the_backup(self):
        assert ms.same_parent_text("02e8bff2", "73c5da0a", "73c5da0a") == \
            "02e8bff2 comes from 73c5da0a (BIP-85): the backup of 73c5da0a alone can spend this wallet."
        assert ms.same_parent_text("73c5da0a", "02e8bff2", "73c5da0a") == \
            "02e8bff2 comes from 73c5da0a (BIP-85): the backup of 73c5da0a alone can spend this wallet."
        assert ms.same_parent_text("02e8bff2", "11111111", "73c5da0a") == \
            "02e8bff2 and 11111111 both come from 73c5da0a (BIP-85): the backup of 73c5da0a alone can spend this wallet."

    def test_use_anyway_needs_a_hold(self):
        from seedsigner.gui.screens.seedmax_multisig import SeedMaxSameParentWarningScreen
        s = SeedMaxSameParentWarningScreen.__new__(SeedMaxSameParentWarningScreen)
        assert s.button_requires_hold(1) and not s.button_requires_hold(0)


class TestBip85CheckCost(BaseTest):
    """ third review R1: the slow check shows a spinner, only once per seed, never for the first key """

    def test_spinner_only_when_something_is_to_derive(self):
        from unittest.mock import patch
        from seedsigner.views import seedmax_bip85 as b
        self.controller.storage.set_pending_seed(seed(SEED_A))
        self.controller.storage.finalize_pending_seed()
        started = []
        with patch.object(b, "_start_loading", lambda: started.append(1) or None):
            b.learn_family(self.controller, MAIN)
            b.learn_family(self.controller, MAIN)
        assert started == [1], "spinner the first time, cached after"

    def test_first_key_derives_nothing(self):
        from unittest.mock import patch
        from seedsigner.views import seedmax_bip85 as b
        self.controller.storage.set_pending_seed(seed(SEED_A))
        self.controller.storage.finalize_pending_seed()
        self.controller.seedmax_multisig = dict(m=2, n=3, keys=[])
        with patch.object(b, "learn_family", side_effect=AssertionError("derived for the first key")):
            assert ms.bip85_clash(self.controller, 0, ms.cosigner_from_seed(seed(SEED_A), MAIN), MAIN) is None

    def test_spinner_is_stopped_even_if_the_check_fails(self):
        from unittest.mock import MagicMock, patch
        from seedsigner.views import seedmax_bip85 as b
        self.controller.storage.set_pending_seed(seed(SEED_B))
        self.controller.storage.finalize_pending_seed()
        spinner = MagicMock()
        with patch.object(b, "_start_loading", lambda: spinner), \
                patch.object(b, "_learn", side_effect=RuntimeError("boom")):
            with pytest.raises(RuntimeError):
                b.learn_family(self.controller, MAIN)
        spinner.stop.assert_called_once()
