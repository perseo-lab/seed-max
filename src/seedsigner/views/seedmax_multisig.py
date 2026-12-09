"""
Seed Max (0040): the multisig coordinator, in the Max's Tools.

The Max puts together a multisig wallet descriptor from the keys of its cosigners, shows it
as a QR code for Sparrow / Nunchuk, and leaves it loaded (in RAM) for SeedSigner's own
Address explorer and Verify address. Nothing here signs, and nothing is written anywhere.

Fixed choices:
  * policy M of N with N from 2 to 5 and M from 2 to N (N of N only after a warning);
  * P2WSH only: wsh(sortedmulti(M, ...)), keys at m/48'/coin'/account'/2';
  * a seed loaded on the Max contributes its key at account 0'.
Each key is either a loaded seed (the Max derives the xpub) or a scanned xpub:
  * "[fingerprint/48h/0h/0h/2h]xpub..." as text (SeedSigner's own static export; Zpub/Vpub
    are accepted and turned into xpub/tpub);
  * UR:CRYPTO-ACCOUNT (Sparrow, Keystone, Passport, SeedSigner) or UR:CRYPTO-OUTPUT with one
    key: the P2WSH multisig key in it.
A scanned key is refused without its origin (or with fingerprint 00000000), with a path
other than 48'/coin'/account'/2', for the other network, with a depth or child number that
does not match its path, if it is a private key, or if its public key or its fingerprint is
already in the wallet (review of 0040: duplicates are found by public key, not by the xpub
string, which a changed parent fingerprint would change). A scanned key that gives the
fingerprint of a seed loaded on the Max must be that seed's key: else it is refused; if it
is, it counts as the seed's own key. A key of a seed loaded on the Max (at the account it
declares) under another fingerprint is refused too (0043).

BIP-85 (0045: warn, then allow): a key whose
seed is loaded and is a BIP-85 parent or child of a seed already in the wallet, or shares
a BIP-85 parent with it, needs "Use anyway" held down on a warning: the one backup of
that parent can spend the wallet. In the list of loaded seeds a known child shows its
parent: "02e8bff2 from 73c5da0a #0". Keys are compared by fingerprint: a scanned key or
the key of a seed since discarded counts too, if the Max knows its family.

The review ends with "Create wallet" (0042): the wallet joins the multisig wallets in
memory (views/seedmax_wallets.py) and its menu opens: Export descriptor (the descriptor
as plain text, static, with its checksum, wsh(sortedmulti(M,[fp/48h/0h/0h/2h]xpub.../<0;1>/*,
...))#checksum, the one format that both Sparrow and Nunchuk imported in the bench
test), Receive #0, Address explorer, Verify address, Remove wallet. The
descriptor kept in RAM is the same wallet in the /{0,1}/* form that SeedSigner's own views
use (checked address by address before it is kept).
"""
import re
from binascii import hexlify, unhexlify
from dataclasses import dataclass, replace
from gettext import gettext as _

from embit import bip32
from embit.descriptor import Descriptor
from embit.descriptor.checksum import add_checksum
from embit.ec import PublicKey
from embit.networks import NETWORKS

from seedsigner.gui.components import SeedSignerIconConstants
from seedsigner.gui.screens import ButtonListScreen, WarningScreen
from seedsigner.gui.screens.screen import ButtonOption
from seedsigner.models.decode_qr import DecodeQR, DecodeQRStatus
from seedsigner.models.qr_type import QRType
from seedsigner.models.settings_definition import SettingsConstants
from seedsigner.views.view import BackStackView, Destination, ErrorView, MainMenuView, View


MIN_N = 2
MAX_N = 5
# Every policy offered, in menu order: 2 of 2, 2 of 3, 3 of 3, 2 of 4 ... 5 of 5
POLICIES = [(m, n) for n in range(MIN_N, MAX_N + 1) for m in range(2, n + 1)]

HARDENED = 0x80000000
PURPOSE = 48                # BIP-48 multisig
SCRIPT_P2WSH = 2            # BIP-48 script type 2' = native segwit (P2WSH)
OWN_ACCOUNT = 0             # account of the keys the Max derives from its own seeds

KEY_TEXT_QR_TYPE = "seedmax__xpub_text"
_KEY_EXPRESSION = re.compile(r"^\[([0-9a-fA-F]{8})((?:/[0-9]{1,10}[hH']?)+)\]([1-9A-HJ-NP-Za-km-z]{100,120})$")
# Anything that looks like an extended public key, with or without an origin or a /0/* tail:
# read as a key so that a key without its origin gets the right message (review of 0040)
_KEY_LIKE = re.compile(r"^(\[[^\]]{0,80}\])?[xtyzuvYZUV]pub[1-9A-HJ-NP-Za-km-z]{100,120}(/[0-9<>;*hH'/]{0,40})?$")


class CosignerError(ValueError):
    """ a key that can't be a cosigner of this wallet; str(e) is shown on the screen """


def coin_type(network: str) -> int:
    return 0 if network == SettingsConstants.MAINNET else 1


def embit_network(network: str) -> dict:
    return NETWORKS[SettingsConstants.map_network_to_embit(network)]


@dataclass(frozen=True)
class Cosigner:
    fingerprint: bytes          # master fingerprint, 4 bytes
    account: int                # the account' in m/48'/coin'/account'/2'
    xpub: str                   # base58, xpub/tpub version of the network
    from_seed: bool             # derived here from a loaded seed (else scanned)

    @property
    def fingerprint_hex(self) -> str:
        return hexlify(self.fingerprint).decode()

    def key_expression(self, network: str) -> str:
        return "[{}/{}h/{}h/{}h/{}h]{}".format(
            self.fingerprint_hex, PURPOSE, coin_type(network), self.account, SCRIPT_P2WSH, self.xpub)

    @property
    def pubkey(self) -> bytes:
        """ the public key itself (33 bytes): two cosigners are the same key if this is equal """
        return bip32.HDKey.from_string(self.xpub).key.sec()

    @property
    def label(self) -> str:
        """ the fingerprint; with the account when it is not 0 """
        if self.account == OWN_ACCOUNT:
            return self.fingerprint_hex
        return f"{self.fingerprint_hex}#{self.account}"


def _normalized_xpub(key: bip32.HDKey, network: str) -> str:
    """ the same public key, written with the xpub/tpub version of the network """
    net = embit_network(network)
    return bip32.HDKey(key.key, key.chain_code, version=net["xpub"], depth=key.depth,
                       fingerprint=key.fingerprint, child_number=key.child_number).to_base58()


def _check_path(components: list, network: str) -> int:
    """ components: [(index, hardened)]; must be 48'/coin'/account'/2'. Returns the account. """
    if len(components) != 4 or not all(h for _i, h in components):
        raise CosignerError(_("The key's path must be m/48'/{}'/account'/2'.").format(coin_type(network)))
    purpose, coin, account, script = (i for i, _h in components)
    if purpose != PURPOSE:
        raise CosignerError(_("Not a multisig key: its path is {}'.").format(purpose))
    if coin != coin_type(network):
        raise CosignerError(_("The key is for another network."))
    if script != SCRIPT_P2WSH:
        raise CosignerError(_("The key is not for P2WSH (native segwit) multisig."))
    return account


def parse_key_expression(text: str, network: str) -> Cosigner:
    """ "[fingerprint/48h/0h/0h/2h]xpub..." -> Cosigner, or CosignerError """
    match = _KEY_EXPRESSION.match(text.strip()) if isinstance(text, str) else None
    if not match:
        raise CosignerError(_("Expected a key with its origin: [fingerprint/48h/...]xpub."))
    fingerprint = unhexlify(match.group(1))
    if fingerprint == b"\x00" * 4:
        raise CosignerError(_("Expected a key with its origin: [fingerprint/48h/...]xpub."))
    components = []
    for part in match.group(2).split("/")[1:]:
        hardened = part[-1] in "hH'"
        index = int(part[:-1] if hardened else part)
        if index >= HARDENED:
            raise CosignerError(_("The key's path is not valid."))
        components.append((index, hardened))
    try:
        key = bip32.HDKey.from_string(match.group(3))
    except Exception:
        raise CosignerError(_("The xpub is not valid."))
    if key.is_private:
        # never shown nor kept
        raise CosignerError(_("This is a PRIVATE key: not accepted."))
    net = embit_network(network)
    allowed = (net["xpub"], net["Zpub"])
    if key.version not in allowed:
        other = [v for name, n in NETWORKS.items() for k, v in n.items() if k in ("xpub", "Zpub") and n is not net]
        if key.version in other:
            raise CosignerError(_("The key is for another network."))
        raise CosignerError(_("The key is not for P2WSH (native segwit) multisig."))
    account = _check_path(components, network)
    if key.depth != len(components) or key.child_number != HARDENED + SCRIPT_P2WSH:
        raise CosignerError(_("The key does not match the path it declares."))
    return Cosigner(fingerprint=fingerprint, account=account, xpub=_normalized_xpub(key, network), from_seed=False)


def _ur_hdkey_to_cosigner(hd, master_fingerprint, network: str) -> Cosigner:
    """ an urtypes HDKey (from UR:CRYPTO-ACCOUNT / UR:CRYPTO-OUTPUT) -> Cosigner """
    if getattr(hd, "private_key", None) or getattr(hd, "master", None):
        raise CosignerError(_("This is a PRIVATE key: not accepted."))
    origin = hd.origin
    if origin is None or not origin.components:
        raise CosignerError(_("Expected a key with its origin: [fingerprint/48h/...]xpub."))
    fingerprint = origin.source_fingerprint if origin.source_fingerprint is not None else master_fingerprint
    if isinstance(fingerprint, int):
        fingerprint = fingerprint.to_bytes(4, "big")
    if not fingerprint or len(fingerprint) != 4:
        raise CosignerError(_("Expected a key with its origin: [fingerprint/48h/...]xpub."))
    if hd.use_info is not None and hd.use_info.type not in (None, 0):
        raise CosignerError(_("Not a bitcoin key."))
    if origin.depth is not None and origin.depth != len(origin.components):
        raise CosignerError(_("The key does not match the path it declares."))
    if hd.use_info is not None and hd.use_info.network is not None:
        is_mainnet = hd.use_info.network == 0
        if is_mainnet != (network == SettingsConstants.MAINNET):
            raise CosignerError(_("The key is for another network."))
    components = []
    for c in origin.components:
        if not isinstance(c.index, int) or isinstance(c.index, bool) or c.hardened not in (True, False):
            raise CosignerError(_("The key's path is not valid."))
        components.append((c.index, c.hardened))
    _check_path(components, network)
    parent = hd.parent_fingerprint
    if isinstance(parent, int):
        parent = parent.to_bytes(4, "big")
    try:
        key = bip32.HDKey(PublicKey.parse(hd.key), hd.chain_code, version=embit_network(network)["xpub"],
                          depth=len(components), fingerprint=parent or b"\x00" * 4,
                          child_number=HARDENED + components[-1][0])
    except Exception:
        raise CosignerError(_("The xpub is not valid."))
    path = "".join("/{}h".format(i) for i, _h in components)
    return parse_key_expression("[{}{}]{}".format(hexlify(fingerprint).decode(), path, key.to_base58()), network)


def _is_p2wsh_key(output) -> bool:
    from urtypes.crypto import HDKey as URHDKey
    tags = [s.tag for s in output.script_expressions]
    return tags == [401] and isinstance(output.crypto_key, URHDKey)


def cosigner_from_decoder(decoder: "SeedMaxKeyDecodeQR", network: str) -> Cosigner:
    if decoder.qr_type == KEY_TEXT_QR_TYPE:
        return parse_key_expression(decoder.key_text, network)
    if decoder.qr_type in (QRType.ACCOUNT__UR, QRType.OUTPUT__UR):
        from urtypes.crypto import Account, Output
        try:
            cbor = decoder.decoder.result_message().cbor
            if decoder.qr_type == QRType.ACCOUNT__UR:
                account = Account.from_cbor(cbor)
                master, outputs = account.master_fingerprint, account.output_descriptors
            else:
                master, outputs = None, [Output.from_cbor(cbor)]
            candidates = [o for o in (outputs or []) if _is_p2wsh_key(o)]
        except Exception:
            raise CosignerError(_("The QR code could not be read as a key."))
        if not candidates:
            raise CosignerError(_("No P2WSH multisig key in this QR code."))
        if len(candidates) > 1:
            raise CosignerError(_("More than one multisig key in this QR code."))
        return _ur_hdkey_to_cosigner(candidates[0].crypto_key, master, network)
    raise CosignerError(_("Expected an xpub QR code."))


def cosigner_from_seed(seed, network: str, account: int = OWN_ACCOUNT) -> Cosigner:
    net = embit_network(network)
    root = bip32.HDKey.from_seed(seed.seed_bytes, version=net["xprv"])
    path = [HARDENED + PURPOSE, HARDENED + coin_type(network), HARDENED + account, HARDENED + SCRIPT_P2WSH]
    key = root.derive(path).to_public()
    return Cosigner(fingerprint=root.my_fingerprint, account=account,
                    xpub=_normalized_xpub(key, network), from_seed=True)


def check_against_loaded_seeds(cosigner: Cosigner, seeds, network: str) -> Cosigner:
    """
    A scanned key that gives the fingerprint of a seed loaded on the Max must be that seed's
    key (review of 0040: else it would pass for the Max's own key and hide the seed from the
    list). If it is, it counts as the seed's key.
    """
    for seed in seeds:
        if not seed_can_cosign(seed):
            continue
        own = cosigner_from_seed(seed, network, cosigner.account)
        if seed.get_fingerprint(network) == cosigner.fingerprint_hex:
            if own.pubkey != cosigner.pubkey:
                raise CosignerError(_("The key gives the fingerprint {} of a seed on this Max, but it is not that seed's key.").format(cosigner.fingerprint_hex))
            return replace(cosigner, from_seed=True)
        if own.pubkey == cosigner.pubkey:
            # 0043: a key of a seed on this Max under another fingerprint (the same signer
            # could then hold two keys of the wallet without it being seen)
            raise CosignerError(_("This is a key of the seed {} on this Max, but it gives another fingerprint.").format(seed.get_fingerprint(network)))
    return cosigner


def seed_can_cosign(seed) -> bool:
    """ BIP-39 seeds only (an Electrum seed has no BIP-32 multisig key) """
    from seedsigner.models.seed import ElectrumSeed
    return not isinstance(seed, ElectrumSeed)


def build_descriptors(m: int, keys: list, network: str):
    """
    (export_text, descriptor): the text for the QR code (<0;1> form, with checksum) and the
    embit Descriptor kept in RAM ({0,1} form, as SeedSigner's own views use it). The two are
    checked to give the same receive and change addresses.
    """
    n = len(keys)
    if not (MIN_N <= n <= MAX_N and 2 <= m <= n):
        raise ValueError(f"policy {m} of {n} not allowed")
    if len({k.fingerprint for k in keys}) != n or len({k.pubkey for k in keys}) != n:
        raise ValueError("duplicate key")
    expressions = [k.key_expression(network) for k in keys]
    export_text = add_checksum("wsh(sortedmulti({},{}))".format(m, ",".join(e + "/<0;1>/*" for e in expressions)))
    descriptor = Descriptor.from_string("wsh(sortedmulti({},{}))".format(m, ",".join(e + "/{0,1}/*" for e in expressions)))
    exported = Descriptor.from_string(export_text)
    net = embit_network(network)
    for branch in (0, 1):
        for index in (0, 1, 2, 99):
            if exported.derive(index, branch_index=branch).address(net) != descriptor.derive(index, branch_index=branch).address(net):
                raise ValueError("descriptor mismatch")
    if not descriptor.is_basic_multisig:
        raise ValueError("not a basic multisig descriptor")
    for branch in (0, 1):
        derived = descriptor.derive(0, branch_index=branch)
        if len({k.get_public_key().sec() for k in derived.keys}) != n:
            raise ValueError("duplicate key in the script")
    return export_text, descriptor


def receive_address(descriptor: Descriptor, network: str, index: int = 0) -> str:
    return descriptor.derive(index, branch_index=0).address(embit_network(network))


class SeedMaxKeyDecodeQR(DecodeQR):
    """
    SeedSigner's DecodeQR, plus the plain-text key "[fingerprint/path]xpub" (SeedSigner's own
    static xpub export), which DecodeQR does not recognize.
    """
    key_text: str = None

    def add_data(self, data):
        if data is None:
            return DecodeQRStatus.FALSE
        if self.qr_type is None:
            try:
                text = data.decode("utf-8") if isinstance(data, bytes) else data
            except UnicodeDecodeError:
                text = None
            if isinstance(text, str) and (_KEY_EXPRESSION.match(text.strip()) or _KEY_LIKE.match(text.strip())):
                self.qr_type = KEY_TEXT_QR_TYPE
                self.key_text = text.strip()
                self.complete = True
                return DecodeQRStatus.COMPLETE
        if self.qr_type == KEY_TEXT_QR_TYPE:
            return DecodeQRStatus.COMPLETE
        return super().add_data(data)


def _state(controller) -> dict:
    return getattr(controller, "seedmax_multisig", None)


"""****************************************************************************
    Views
****************************************************************************"""
class SeedMaxMultisigPolicyView(View):
    """ Tools > Multisig coordinator: the policy (M of N) """

    def run(self):
        self.controller.seedmax_multisig = None
        self.controller.multisig_wallet_descriptor = None
        button_data = [ButtonOption(_("{m} of {n}").format(m=m, n=n)) for m, n in POLICIES]
        selected = self.run_screen(
            ButtonListScreen,
            title=_("Multisig policy"),
            is_button_text_centered=True,
            button_data=button_data,
        )
        if not (isinstance(selected, int) and not isinstance(selected, bool) and 0 <= selected < len(POLICIES)):
            return Destination(BackStackView)
        m, n = POLICIES[selected]
        self.controller.seedmax_multisig = dict(m=m, n=n, keys=[])
        if m == n:
            return Destination(SeedMaxMultisigAllKeysWarningView)
        return Destination(SeedMaxMultisigKeyView, view_args=dict(slot=0))



class SeedMaxMultisigAllKeysWarningView(View):
    def run(self):
        state = _state(self.controller)
        if not state:
            return Destination(MainMenuView)
        selected = self.run_screen(
            WarningScreen,
            title=_("Caution"),
            status_headline=_("{m} of {n}").format(m=state["m"], n=state["n"]),
            text=_("Every key is needed to spend. If one key is lost, the funds are lost."),
            button_data=[ButtonOption(_("I understand"))],
        )
        if selected != 0:
            return Destination(BackStackView)
        return Destination(SeedMaxMultisigKeyView, view_args=dict(slot=0))



class SeedMaxMultisigKeyView(View):
    """ the key of one slot: a loaded seed, or a scanned xpub """
    SCAN = ButtonOption("Scan xpub", SeedSignerIconConstants.QRCODE)

    def __init__(self, slot: int):
        super().__init__()
        self.slot = slot

    def run(self):
        state = _state(self.controller)
        if not state or not (0 <= self.slot < state["n"]) or len(state["keys"]) < self.slot:
            return Destination(MainMenuView)
        # Coming back to this slot drops this key and the ones after it
        del state["keys"][self.slot:]
        state.pop("descriptor", None)
        state.pop("export_text", None)
        self.controller.multisig_wallet_descriptor = None

        network = self.settings.get_value(SettingsConstants.SETTING__NETWORK)
        used = {k.fingerprint_hex for k in state["keys"]}
        seeds = [(num, seed) for num, seed in enumerate(self.controller.storage.seeds)
                 if seed_can_cosign(seed) and seed.get_fingerprint(network) not in used]
        button_data = [ButtonOption(seed_label(self.controller, seed, network), SeedSignerIconConstants.FINGERPRINT, icon_color="blue")
                       for _num, seed in seeds]
        button_data.append(self.SCAN)

        selected = self.run_screen(
            ButtonListScreen,
            title=_("Key {i} of {n}").format(i=self.slot + 1, n=state["n"]),
            is_button_text_centered=False,
            button_data=button_data,
        )
        if not (isinstance(selected, int) and not isinstance(selected, bool) and 0 <= selected < len(button_data)):
            return Destination(BackStackView)
        if selected == len(button_data) - 1:
            return Destination(SeedMaxMultisigScanKeyView, view_args=dict(slot=self.slot))

        cosigner = cosigner_from_seed(seeds[selected][1], network)
        return add_key_checked(self.controller, self.slot, cosigner, network)



def add_key(controller, slot: int, cosigner: Cosigner, skip_current_view: bool = False) -> Destination:
    state = _state(controller)
    del state["keys"][slot:]
    for k in state["keys"]:
        if k.fingerprint == cosigner.fingerprint or k.pubkey == cosigner.pubkey:
            return Destination(ErrorView, skip_current_view=skip_current_view, view_args=dict(
                title=_("Error"),
                status_headline=_("Key already used"),
                text=_("The key {} is already in this wallet.").format(cosigner.label),
                button_text=_("Back"),
                next_destination=Destination(BackStackView),
            ))
    state["keys"].append(cosigner)
    if slot + 1 < state["n"]:
        return Destination(SeedMaxMultisigKeyView, view_args=dict(slot=slot + 1), skip_current_view=skip_current_view)
    return Destination(SeedMaxMultisigReviewView, skip_current_view=skip_current_view)



def seed_label(controller, seed, network: str) -> str:
    """ the seed's fingerprint; a known BIP-85 child also shows its parent and index """
    from seedsigner.views import seedmax_bip85
    fp = seed.get_fingerprint(network)
    found = seedmax_bip85.origin(controller, seed, network)
    if found:
        # second review N3: no arrow, the buttons' font has none
        return _("{fp} from {parent} #{index}").format(fp=fp, parent=found[0], index=found[1])
    return fp


def bip85_clash(controller, slot: int, cosigner: Cosigner, network: str):
    """
    (fingerprint of the common BIP-85 seed, fingerprint of the key already in the wallet)
    if the new key and a key of slots 0..slot-1 can both be spent with one backup, else None.
    By fingerprint: a scanned key, or the key of a seed since discarded, counts too (second
    review N1).
    """
    from seedsigner.views import seedmax_bip85
    earlier = _state(controller)["keys"][:slot]
    if not earlier:
        return None                     # the first key: nothing to compare, nothing to derive
    seedmax_bip85.learn_family(controller, network)
    for key in earlier:
        common = seedmax_bip85.common_backup(controller, cosigner.fingerprint_hex, key.fingerprint_hex)
        if common:
            return common, key.fingerprint_hex
    return None


def add_key_checked(controller, slot: int, cosigner: Cosigner, network: str, skip_current_view: bool = False) -> Destination:
    """ add_key, after the BIP-85 warning when the new key shares a backup with another (P1) """
    clash = bip85_clash(controller, slot, cosigner, network)
    if clash:
        return Destination(SeedMaxMultisigSameParentView, skip_current_view=skip_current_view, view_args=dict(
            slot=slot, cosigner=cosigner, common=clash[0], other=clash[1]))
    return add_key(controller, slot, cosigner, skip_current_view=skip_current_view)



def same_parent_text(new: str, other: str, common: str) -> str:
    if new == other:
        return _("{a} is in this wallet twice: the backup of {a} alone can spend it.").format(a=new)
    if common == other:
        return _("{a} comes from {b} (BIP-85): the backup of {b} alone can spend this wallet.").format(a=new, b=other)
    if common == new:
        return _("{a} comes from {b} (BIP-85): the backup of {b} alone can spend this wallet.").format(a=other, b=new)
    return _("{a} and {b} both come from {c} (BIP-85): the backup of {c} alone can spend this wallet.").format(
        a=new, b=other, c=common)



class SeedMaxMultisigSameParentView(View):
    """
    0045 (review P1): two keys of the wallet come from one seed through BIP-85. "Choose
    another key" (first, selected) goes back to the choice of the key; "Use anyway"
    (second) must be held down (warn, then allow).
    """
    USE = ButtonOption("Use anyway")
    BACK = ButtonOption("Choose another key")

    def __init__(self, slot: int, cosigner: Cosigner, common: str, other: str):
        super().__init__()
        self.slot = slot
        self.cosigner = cosigner
        self.common = common
        self.other = other

    def run(self):
        from seedsigner.gui.screens.seedmax_multisig import SeedMaxSameParentWarningScreen
        state = _state(self.controller)
        if not state or not (0 <= self.slot < state["n"]):
            return Destination(MainMenuView)
        selected = self.run_screen(
            SeedMaxSameParentWarningScreen,
            title=_("Caution"),
            status_headline=_("One backup, two keys"),
            text=same_parent_text(self.cosigner.fingerprint_hex, self.other, self.common),
            button_data=[self.BACK, self.USE],
        )
        if isinstance(selected, int) and not isinstance(selected, bool) and selected == 1:
            return add_key(self.controller, self.slot, self.cosigner, skip_current_view=True)
        return Destination(BackStackView)



class SeedMaxMultisigScanKeyView(View):
    instructions_text = "Scan xpub"

    def __init__(self, slot: int):
        super().__init__()
        self.slot = slot
        self.decoder = SeedMaxKeyDecodeQR(
            wordlist_language_code=self.settings.get_value(SettingsConstants.SETTING__WORDLIST_LANGUAGE))

    def run(self):
        from seedsigner.gui.screens.scan_screens import ScanScreen
        state = _state(self.controller)
        if not state:
            return Destination(MainMenuView)
        self.run_screen(ScanScreen, instructions_text=_(self.instructions_text), decoder=self.decoder)
        self.controller.reset_screensaver_timeout()

        if not self.decoder.is_complete:
            if self.decoder.is_invalid:
                return self._error(_("Expected an xpub QR code."))
            return Destination(BackStackView)
        network = self.settings.get_value(SettingsConstants.SETTING__NETWORK)
        try:
            cosigner = cosigner_from_decoder(self.decoder, network)
            cosigner = check_against_loaded_seeds(cosigner, self.controller.storage.seeds, network)
        except CosignerError as e:
            return self._error(str(e))
        return add_key_checked(self.controller, self.slot, cosigner, network, skip_current_view=True)

    def _error(self, text):
        return Destination(ErrorView, skip_current_view=True, view_args=dict(
            title=_("Error"),
            status_headline=_("Key not accepted"),
            text=text,
            button_text=_("Back"),
            next_destination=Destination(BackStackView),
        ))



class SeedMaxMultisigReviewView(View):
    """ the wallet: policy and keys, then "Create wallet" (0042) """
    CREATE = ButtonOption("Create wallet")

    def run(self):
        from seedsigner.gui.screens.seedmax_multisig import SeedMaxMultisigReviewScreen
        state = _state(self.controller)
        if not state or len(state["keys"]) != state["n"]:
            return Destination(MainMenuView)
        network = self.settings.get_value(SettingsConstants.SETTING__NETWORK)
        export_text, descriptor = build_descriptors(state["m"], state["keys"], network)
        state["export_text"] = export_text
        state["descriptor"] = descriptor

        selected = self.run_screen(
            SeedMaxMultisigReviewScreen,
            title=_("Multisig wallet"),
            policy=_("{m} of {n}").format(m=state["m"], n=state["n"]) + " · P2WSH",
            own_keys=[k.label for k in state["keys"] if k.from_seed],
            scanned_keys=[k.label for k in state["keys"] if not k.from_seed],
            button_data=[self.CREATE],
        )
        if selected != 0:
            return Destination(BackStackView)
        from seedsigner.views import seedmax_wallets
        status, num = seedmax_wallets.remember(self.controller, descriptor)
        if status == seedmax_wallets.FULL:
            return seedmax_wallets.memory_full()
        if status == seedmax_wallets.CLASH:
            return seedmax_wallets.wallet_clash(self.controller, num)
        if num is None:
            raise ValueError("the wallet could not be kept in memory")
        self.controller.seedmax_multisig = None
        return Destination(seedmax_wallets.SeedMaxWalletView, view_args={"wallet_num": num}, clear_history=True)
