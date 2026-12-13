"""
Seed Max (0042): multisig wallets kept in memory.

* Seeds lists what is in memory: the seeds, then the multisig wallets ("2 of 3 · 73c5 3f63
  b868": policy and the first 4 characters of each fingerprint), then "Load a seed" and
  "Scan multisig descriptor". RAM only, gone at power off, like the seeds; at most 5.
* A wallet's menu: Keys, Export descriptor, Receive #0, Address explorer, Verify address,
  Remove wallet.
* A multisig descriptor becomes a wallet of the list, without duplicates, only when the
  user ACCEPTS it (review of 0042: a descriptor refused with Back is not kept): "Create
  wallet" in the coordinator; "Add wallet" after Seeds > Scan multisig descriptor; any
  choice but Back on SeedSigner's "Descriptor Loaded" screen (Home scan, PSBT change check,
  address checks; the Controller calls remember() after that screen).
* Signing: when a PSBT is loaded and EVERY input is strictly a wallet's input (see
  input_belongs()), that one wallet is only a candidate. When SeedSigner's parser is ready,
  the Controller passes it to SeedSigner's own PSBTParser.verify_multisig_descriptor()
  (supported form, inputs, every change output), exactly as a scanned descriptor; only if
  it passes is it loaded and recorded by the parser as verified. If it derives the inputs
  but not a change output, the transaction ends on SeedSigner's "Address Verification
  Failed" (see change_mismatch_destination()). Any other refusal loads nothing and
  SeedSigner asks for the descriptor as it always does. The signing code (psbt_views.py,
  psbt_parser.py) is unchanged: see the Controller's psbt and psbt_parser setters.
* 0043 (cross review): a wallet of the list has N different keys, each with
  its origin and the standard /<0;1>/* branches; two wallets with the same keys, or shown
  with the same fingerprints, are never in memory together ("twins": a hostile PSBT could
  have a change to the twin shown as verified); a legacy P2SH input needs its whole
  previous transaction.
"""
from dataclasses import dataclass
from gettext import gettext as _
from typing import Optional

from embit.descriptor import Descriptor
from embit.descriptor.checksum import add_checksum

from seedsigner.gui.components import GUIConstants, SeedSignerIconConstants
from seedsigner.gui.screens import ButtonListScreen, WarningScreen
from seedsigner.gui.screens.screen import ButtonOption
from seedsigner.models.settings_definition import SettingsConstants
from seedsigner.views.scan_views import ScanWalletDescriptorView
from seedsigner.views.view import BackStackView, Destination, ErrorView, View


MAX_WALLETS = 5


@dataclass
class MultisigWallet:
    descriptor: Descriptor
    identity: tuple

    @property
    def policy(self) -> tuple:
        from seedsigner.helpers.embit_utils import get_multisig_policy
        m, n = get_multisig_policy(self.descriptor)
        return int(m), int(n)

    @property
    def fingerprints(self) -> list:
        return [k.origin.fingerprint.hex() for k in self.descriptor.keys]

    @property
    def script_name(self) -> str:
        if self.descriptor.is_wrapped:
            return "P2SH-P2WSH"
        if self.descriptor.is_segwit:
            return "P2WSH"
        return "P2SH"

    @property
    def kind(self) -> str:
        """ the script type, with "multi" when the keys are not sorted: P2SH-P2WSH · multi """
        return self.script_name + ("" if self.descriptor.is_sorted else " · multi")

    @property
    def label(self) -> str:
        m, n = self.policy
        label = _("{m} of {n}").format(m=m, n=n) + " · " + " ".join(fp[:4] for fp in self.fingerprints)
        return label if self.kind == "P2WSH" else label + " · " + self.kind

    @property
    def key_set(self) -> frozenset:
        return key_set(self.descriptor)

    @property
    def shown_fingerprints(self) -> tuple:
        """ the fingerprints as the list shows them (first 4 characters), sorted """
        return tuple(sorted(fp[:4] for fp in self.fingerprints))

    def export_text(self) -> str:
        """ the descriptor as text with its checksum, keys /<0;1>/* (the format Sparrow and
        Nunchuk imported in the bench test) """
        text = add_checksum(str(self.descriptor).split("#")[0])
        exported = Descriptor.from_string(text)
        for branch in (0, 1):
            for index in (0, 1, 99):
                if exported.derive(index, branch_index=branch).script_pubkey() != \
                        self.descriptor.derive(index, branch_index=branch).script_pubkey():
                    raise ValueError("exported descriptor is not the same wallet")
        return text


STANDARD_BRANCHES = [[0, 1], None]      # xpub/<0;1>/*: receive, change


def key_set(descriptor) -> frozenset:
    """ the keys themselves (public key and chain code), whatever origin they declare """
    return frozenset((k.key.key.sec(), k.key.chain_code) for k in descriptor.keys)


NOT_MULTISIG, NO_ORIGIN, NOT_STANDARD, REPEATED_KEY = "not_multisig", "no_origin", "not_standard", "repeated_key"


def why_not_a_wallet(descriptor) -> Optional[str]:
    """
    None if the descriptor can be a wallet of the list, else why not:
      * NOT_MULTISIG: not a basic multisig, taproot, or a form SeedSigner 0.8.8 does not
        verify (only sortedmulti);
      * NO_ORIGIN: a key without its origin, or with fingerprint 00000000;
      * NOT_STANDARD: a key that is not xpub/<0;1>/* (0043: other branches or steps after
        the xpub give a wallet with the same receive addresses as the standard one);
      * REPEATED_KEY: the same key twice (0043: its holder would count twice), also when
        the declared fingerprints differ.
    """
    try:
        if not isinstance(descriptor, Descriptor) or not descriptor.is_basic_multisig or descriptor.is_taproot:
            return NOT_MULTISIG
        for k in descriptor.keys:
            if not k.is_extended or k.key.is_private:
                return NOT_MULTISIG
            if k.origin is None or k.origin.fingerprint is None or k.origin.fingerprint == b"\x00" * 4:
                return NO_ORIGIN
            if k.allowed_derivation is None or k.allowed_derivation.indexes != STANDARD_BRANCHES:
                return NOT_STANDARD
        n = len(descriptor.keys)
        if len({k.key.key.sec() for k in descriptor.keys}) != n:
            return REPEATED_KEY
        for branch in (0, 1):
            derived = descriptor.derive(0, branch_index=branch)
            if len({k.get_public_key().sec() for k in derived.keys}) != n:
                return REPEATED_KEY
        # v6: only the forms SeedSigner 0.8.8 can verify (sortedmulti), whoever calls remember()
        from seedsigner.helpers import embit_utils
        if not embit_utils.is_supported_multisig_descriptor(descriptor):
            return NOT_MULTISIG
        return None
    except Exception:
        return NOT_MULTISIG


def wallet_identity(descriptor) -> Optional[tuple]:
    """
    What makes two descriptors the same wallet: the script type, the threshold and the keys
    (fingerprint, origin path, public key, chain code; in order for multi, as a set for
    sortedmulti). None if the descriptor can't be a wallet of the list (why_not_a_wallet).
    """
    if why_not_a_wallet(descriptor) is not None:
        return None
    try:
        keys = [(k.origin.fingerprint, tuple(k.origin.derivation), k.key.key.sec(), k.key.chain_code)
                for k in descriptor.keys]
        keys = tuple(sorted(keys)) if descriptor.is_sorted else tuple(keys)
        m = int(str(descriptor.miniscript.args[0]))
        return (descriptor.scriptpubkey_type(), bool(descriptor.is_wrapped), bool(descriptor.is_sorted), m, keys)
    except Exception:
        return None


def wallets(controller) -> list:
    if getattr(controller, "seedmax_wallets", None) is None:
        controller.seedmax_wallets = []
    return controller.seedmax_wallets


def find(controller, descriptor) -> Optional[int]:
    identity = wallet_identity(descriptor)
    if identity is None:
        return None
    for num, w in enumerate(wallets(controller)):
        if w.identity == identity:
            return num
    return None


ADDED, EXISTING, FULL, UNSUPPORTED, CLASH = "added", "existing", "full", "unsupported", "clash"


def clash(controller, descriptor) -> Optional[int]:
    """
    0043: the number of a wallet in memory that is NOT this wallet but has the same keys
    (whatever fingerprints or paths they declare, script type or threshold), or is shown
    with the same fingerprints. The two are never kept together: with a twin in memory a
    hostile PSBT could have a change to the twin shown as verified, and two wallets that
    look the same in the list can be mistaken for each other.
    """
    identity = wallet_identity(descriptor)
    if identity is None:
        return None
    keys = key_set(descriptor)
    shown = tuple(sorted(k.origin.fingerprint.hex()[:4] for k in descriptor.keys))
    for num, w in enumerate(wallets(controller)):
        if w.identity != identity and (w.key_set == keys or w.shown_fingerprints == shown):
            return num
    return None


def remember(controller, descriptor) -> tuple:
    """ (status, wallet_num): keep a multisig descriptor in the list, once. With CLASH the
    number is the one of the wallet in memory that it clashes with. """
    identity = wallet_identity(descriptor)
    if identity is None:
        return UNSUPPORTED, None
    store = wallets(controller)
    for num, w in enumerate(store):
        if w.identity == identity:
            return EXISTING, num
    other = clash(controller, descriptor)
    if other is not None:
        return CLASH, other
    if len(store) >= MAX_WALLETS:
        return FULL, None
    store.append(MultisigWallet(descriptor=descriptor, identity=identity))
    return ADDED, len(store) - 1


MAX_DERIVATIONS = 400       # of a PSBT, over all its inputs: above this nothing is loaded


def input_belongs(descriptor: Descriptor, inp) -> bool:
    """
    Review of 0042: embit's Descriptor.owns() looks only at the utxo's scriptPubKey and at
    the FIRST matching derivation, while the signature commits to the witness/redeem
    script. A hostile PSBT could pair the real input of one wallet with the scriptPubKey of
    another wallet in memory. So an input belongs to the wallet only if:
      * it has at least one bip32 derivation of a key of the wallet, and EVERY derivation
        of a wallet key rebuilds, from the wallet, exactly the input's scriptPubKey, and its
        witness script and redeem script (both, present or absent as the wallet's type says);
      * a previous transaction given whole (non_witness_utxo) is the one the input spends
        (its txid), and gives the same scriptPubKey as the witness utxo if both are there;
      * 0043: an input of a legacy P2SH wallet has its whole previous transaction (the
        legacy signature doesn't commit to the amount nor to the scriptPubKey of a witness
        utxo).
    """
    spk = inp.script_pubkey
    if spk is None:
        return False
    if inp.non_witness_utxo is not None:
        try:
            if inp.non_witness_utxo.txid() != inp.txid:
                return False
            if inp.witness_utxo is not None and \
                    inp.non_witness_utxo.vout[inp.vout].script_pubkey != inp.witness_utxo.script_pubkey:
                return False
        except Exception:
            return False
    elif not descriptor.is_segwit:
        return False
    found = False
    derived = {}
    for _pub, der in inp.bip32_derivations.items():
        for k in descriptor.keys:
            res = k.check_derivation(der) if k.is_extended else None
            if res is None:
                continue
            found = True
            if res not in derived:
                index, branch = res
                derived[res] = descriptor.derive(index, branch_index=branch)
            d = derived[res]
            if d.script_pubkey() != spk:
                return False
            ws = d.witness_script() if descriptor.is_segwit else None
            rs = d.redeem_script() if descriptor.sh else None
            if (ws is None) != (inp.witness_script is None) or (ws is not None and ws != inp.witness_script):
                return False
            if (rs is None) != (inp.redeem_script is None) or (rs is not None and rs != inp.redeem_script):
                return False
    return found


def wallet_for_psbt(controller, psbt) -> Optional[Descriptor]:
    """
    The descriptor of the one wallet in memory to which EVERY input of the PSBT belongs: a
    candidate only, see the Controller's psbt_parser setter.
    None with more than one such wallet, and (0043) when another wallet in memory has the
    same keys as that wallet: remember() doesn't keep such twins, this is a second lock.
    A PSBT with a huge number of derivations loads nothing (the check runs while the
    scan screen is still shown).
    """
    try:
        if psbt is None or not psbt.inputs:
            return None
        if sum(len(inp.bip32_derivations) for inp in psbt.inputs) > MAX_DERIVATIONS:
            return None
        store = wallets(controller)
        owners = [w for w in store if all(input_belongs(w.descriptor, inp) for inp in psbt.inputs)]
        if len(owners) != 1:
            return None
        owner = owners[0]
        if any(w is not owner and w.key_set == owner.key_set for w in store):
            return None
    except Exception:
        return None
    return owner.descriptor


def change_mismatch_destination(psbt_parser, change_num: int) -> Destination:
    """
    v6 (SeedSigner 0.8.8): where the flow goes when the wallet in memory derives the PSBT's
    inputs but not one of its change outputs. The same destination that SeedSigner's
    VerifyMultisigWalletDescriptorView returns for a scanned descriptor: the transaction is
    discarded, no Back.
    """
    from seedsigner.models.psbt_parser import PSBTParser
    from seedsigner.views.psbt_views import PSBTAddressVerificationFailedView
    change_data = psbt_parser.get_change_data(change_num)
    is_change = PSBTParser.is_change_branch(change_data["verified_derivation_path"])
    return Destination(PSBTAddressVerificationFailedView, view_args=dict(is_change=is_change), clear_history=True)


def own_keys(controller, wallet: MultisigWallet, network: str) -> list:
    """ the fingerprints of the wallet's keys that are keys of seeds loaded on the Max """
    from seedsigner.views.seedmax_multisig import seed_can_cosign
    out = []
    for k in wallet.descriptor.keys:
        fp = k.origin.fingerprint.hex()
        for seed in controller.storage.seeds:
            if not seed_can_cosign(seed) or seed.get_fingerprint(network) != fp:
                continue
            try:
                from embit import bip32
                root = bip32.HDKey.from_seed(seed.seed_bytes)
                if root.derive(list(k.origin.derivation)).to_public().key.sec() == k.key.key.sec():
                    out.append(fp)
            except Exception:
                pass
    return out


def _choice(selected, n: int):
    if isinstance(selected, int) and not isinstance(selected, bool) and 0 <= selected < n:
        return selected
    return None


def _wallet(controller, wallet_num) -> Optional[MultisigWallet]:
    store = wallets(controller)
    if isinstance(wallet_num, int) and 0 <= wallet_num < len(store):
        return store[wallet_num]
    return None


"""****************************************************************************
    Views
****************************************************************************"""
class SeedMaxSeedsMenuView(View):
    """ Seeds: the seeds and the multisig wallets in memory """
    LOAD = ButtonOption("Load a seed")
    SCAN_DESCRIPTOR = ButtonOption("Scan multisig descriptor", SeedSignerIconConstants.QRCODE)

    def run(self):
        # a wallet loaded for its Address explorer / Verify address stays out of the next
        # PSBT (review of 0042 #5): each wallet is loaded again when it is used
        self.controller.multisig_wallet_descriptor = None
        network = self.settings.get_value(SettingsConstants.SETTING__NETWORK)
        seeds = list(self.controller.storage.seeds)
        store = list(wallets(self.controller))
        if not seeds and not store:
            # as SeedSigner's own Seeds menu: nothing in memory, straight to Load a seed
            from seedsigner.views.seed_views import LoadSeedView
            return Destination(LoadSeedView, clear_history=True)
        button_data = [ButtonOption(seed.get_fingerprint(network), SeedSignerIconConstants.FINGERPRINT) for seed in seeds]
        # a wallet: the "derivation" icon in the info blue, not a seed's fingerprint
        button_data += [ButtonOption(w.label, SeedSignerIconConstants.DERIVATION, icon_color=GUIConstants.INFO_COLOR) for w in store]
        button_data += [self.LOAD, self.SCAN_DESCRIPTOR]
        selected = _choice(self.run_screen(
            ButtonListScreen,
            title=_("In-Memory Seeds"),
            is_button_text_centered=False,
            button_data=button_data,
        ), len(button_data))
        if selected is None:
            return Destination(BackStackView)
        if selected < len(seeds):
            from seedsigner.views.seed_views import SeedOptionsView
            return Destination(SeedOptionsView, view_args={"seed": seeds[selected]})
        if selected < len(seeds) + len(store):
            return Destination(SeedMaxWalletView, view_args={"wallet_num": selected - len(seeds)})
        if button_data[selected] == self.LOAD:
            from seedsigner.views.seed_views import LoadSeedView
            return Destination(LoadSeedView)
        if len(store) >= MAX_WALLETS:
            return memory_full()
        return Destination(SeedMaxScanDescriptorView)



def not_a_wallet(descriptor, skip_current_view: bool = False) -> Destination:
    reason = why_not_a_wallet(descriptor)
    headline, text = _("Not a wallet"), _("The descriptor is not a multisig wallet with the origin of every key.")
    if reason == REPEATED_KEY:
        headline, text = _("Key repeated"), _("The same key is in this descriptor more than once: its holder would count twice.")
    elif reason == NOT_STANDARD:
        text = _("Only wallets whose keys end with /<0;1>/* can be kept in memory.")
    return Destination(ErrorView, skip_current_view=skip_current_view, view_args=dict(
        title=_("Error"),
        status_headline=headline,
        text=text,
        button_text=_("Back"),
        next_destination=Destination(BackStackView),
    ))



def wallet_clash(controller, other_num: int) -> Destination:
    other = _wallet(controller, other_num)
    return Destination(ErrorView, view_args=dict(
        title=_("Error"),
        status_headline=_("Wallet not added"),
        text=_("The wallet {} in memory has the same keys or the same fingerprints, but it is not this wallet. Remove it first.").format(
            other.label if other else ""),
        button_text=_("Back"),
        next_destination=Destination(BackStackView),
    ))



def memory_full() -> Destination:
    return Destination(ErrorView, view_args=dict(
        title=_("Error"),
        status_headline=_("Memory full"),
        text=_("{} multisig wallets are already in memory. Remove one from Seeds.").format(MAX_WALLETS),
        button_text=_("Back"),
        next_destination=Destination(BackStackView),
    ))



class SeedMaxScanDescriptorView(ScanWalletDescriptorView):
    """
    Seeds > Scan multisig descriptor: SeedSigner's own descriptor scan, then the wallet's
    keys and "Add wallet" (nothing is kept before the user adds it).
    """
    def run(self):
        self.controller.multisig_wallet_descriptor = None
        destination = super().run()
        if destination.View_cls.__name__ == "VerifyMultisigWalletDescriptorView":
            # v6 (SeedSigner 0.8.8): a scanned descriptor first goes through SeedSigner's
            # own check (its form; against the PSBT when one is being reviewed). Run it
            # here: what it refuses is refused, with SeedSigner's own view.
            destination = destination.View_cls().run()
        descriptor = self.controller.multisig_wallet_descriptor
        if destination.View_cls.__name__ != "MultisigWalletDescriptorView" or descriptor is None:
            return destination
        if wallet_identity(descriptor) is None:
            self.controller.multisig_wallet_descriptor = None
            return not_a_wallet(descriptor, skip_current_view=True)
        if find(self.controller, descriptor) is None:
            other = clash(self.controller, descriptor)
            if other is not None:
                self.controller.multisig_wallet_descriptor = None
                d = wallet_clash(self.controller, other)
                d.skip_current_view = True
                return d
        return Destination(SeedMaxAddWalletView, skip_current_view=True)



def same_backup(controller, descriptor, network: str):
    """ 0045 (second review N1): (a, b, common) if two keys of `descriptor` share one BIP-85 backup """
    from seedsigner.views import seedmax_bip85
    try:
        fps = [k.origin.fingerprint.hex() for k in descriptor.keys]
    except Exception:
        return None
    return seedmax_bip85.same_backup_pair(controller, fps, network)


def same_backup_notice(controller, descriptor, next_destination: Destination) -> Optional[Destination]:
    """
    0045 (second review N1): a descriptor accepted through SeedSigner's own screen (Scan
    from Home, change verification of a PSBT), not yet among the wallets in memory. If
    two of its keys share one BIP-85 backup, the warning view (returned here) decides
    whether the wallet is kept; the flow then goes on to `next_destination` either way,
    so a PSBT is never lost (third review R2). None: keep it as usual.
    """
    from seedsigner.models.settings import Settings
    if find(controller, descriptor) is not None:
        return None
    network = Settings.get_instance().get_value(SettingsConstants.SETTING__NETWORK)
    pair = same_backup(controller, descriptor, network)
    if not pair:
        return None
    return Destination(SeedMaxSameBackupNoticeView, view_args=dict(
        a=pair[0], b=pair[1], common=pair[2], descriptor=descriptor, next_destination=next_destination))



class SeedMaxSameBackupNoticeView(View):
    """
    the warning of same_backup_notice(): "Don't keep wallet" (first, a tap; Back too) or
    "Keep wallet" (held down). Then the flow goes on as it was (third review R2): the
    descriptor stays loaded for SeedSigner's own checks either way; only the list of
    wallets in memory changes.
    """
    DONT_KEEP = ButtonOption("Don't keep wallet")
    KEEP = ButtonOption("Keep wallet")

    def __init__(self, a: str, b: str, common: str, descriptor, next_destination: Destination):
        super().__init__()
        self.a, self.b, self.common = a, b, common
        self.descriptor = descriptor
        self.next_destination = next_destination

    def run(self):
        from seedsigner.gui.screens.seedmax_multisig import SeedMaxSameParentWarningScreen
        from seedsigner.views.seedmax_multisig import same_parent_text
        selected = self.run_screen(
            SeedMaxSameParentWarningScreen,
            title=_("Caution"),
            status_headline=_("One backup, two keys"),
            text=same_parent_text(self.a, self.b, self.common),
            button_data=[self.DONT_KEEP, self.KEEP],
        )
        if isinstance(selected, int) and not isinstance(selected, bool) and selected == 1:
            remember(self.controller, self.descriptor)
        # Fourth review Q1: the warning leaves the history, as if it had never been there:
        # Back from what follows returns to the descriptor, never to a warning that would
        # offer again a choice already made
        import copy
        nxt = copy.copy(self.next_destination)
        nxt.skip_current_view = True
        return nxt



class SeedMaxAddWalletView(View):
    """
    the scanned descriptor's policy and keys, and "Add wallet". 0045 (second review N1): if
    two keys share one BIP-85 backup, a warning comes first: "Back" (tap) or "Use anyway"
    (held down).
    """
    ADD = ButtonOption("Add wallet")
    BACK = ButtonOption("Back")
    USE = ButtonOption("Use anyway")

    def __init__(self, same_backup_ok: bool = False):
        super().__init__()
        self.same_backup_ok = same_backup_ok

    def run(self):
        from seedsigner.gui.screens.seedmax_multisig import SeedMaxMultisigReviewScreen
        descriptor = self.controller.multisig_wallet_descriptor
        if wallet_identity(descriptor) is None:
            return Destination(SeedMaxSeedsMenuView, clear_history=True)
        num = find(self.controller, descriptor)
        if num is not None:
            return Destination(SeedMaxWalletView, view_args={"wallet_num": num}, skip_current_view=True)
        wallet = MultisigWallet(descriptor=descriptor, identity=wallet_identity(descriptor))
        network = self.settings.get_value(SettingsConstants.SETTING__NETWORK)
        if not self.same_backup_ok:
            pair = same_backup(self.controller, descriptor, network)
            if pair:
                from seedsigner.gui.screens.seedmax_multisig import SeedMaxSameParentWarningScreen
                from seedsigner.views.seedmax_multisig import same_parent_text
                selected = self.run_screen(
                    SeedMaxSameParentWarningScreen,
                    title=_("Caution"),
                    status_headline=_("One backup, two keys"),
                    text=same_parent_text(*pair),
                    button_data=[self.BACK, self.USE],
                )
                if isinstance(selected, int) and not isinstance(selected, bool) and selected == 1:
                    return Destination(SeedMaxAddWalletView, view_args={"same_backup_ok": True}, skip_current_view=True)
                self.controller.multisig_wallet_descriptor = None
                return Destination(BackStackView)
        m, n = wallet.policy
        own = set(own_keys(self.controller, wallet, network))
        selected = self.run_screen(
            SeedMaxMultisigReviewScreen,
            title=_("Multisig wallet"),
            policy=_("{m} of {n}").format(m=m, n=n) + " · " + wallet.kind,
            own_keys=[fp for fp in wallet.fingerprints if fp in own],
            scanned_keys=[fp for fp in wallet.fingerprints if fp not in own],
            other_keys_label=_("Other keys"),
            button_data=[self.ADD],
        )
        if selected != 0:
            self.controller.multisig_wallet_descriptor = None
            return Destination(BackStackView)
        status, num = remember(self.controller, descriptor)
        if status == FULL:
            self.controller.multisig_wallet_descriptor = None
            return memory_full()
        if status == CLASH:
            self.controller.multisig_wallet_descriptor = None
            return wallet_clash(self.controller, num)
        if num is None:
            self.controller.multisig_wallet_descriptor = None
            return Destination(SeedMaxSeedsMenuView, clear_history=True)
        return Destination(SeedMaxWalletView, view_args={"wallet_num": num}, clear_history=True)



class SeedMaxWalletView(View):
    """ a multisig wallet in memory: what can be done with it """
    KEYS = ButtonOption("Keys", SeedSignerIconConstants.FINGERPRINT)
    EXPORT = ButtonOption("Export descriptor", SeedSignerIconConstants.QRCODE)
    RECEIVE_0 = ButtonOption("Receive #0")
    ADDRESS_EXPLORER = ButtonOption("Address explorer")
    VERIFY_ADDRESS = ButtonOption("Verify address")
    REMOVE = ButtonOption("Remove wallet")

    def __init__(self, wallet_num: int):
        super().__init__()
        self.wallet_num = wallet_num

    def run(self):
        wallet = _wallet(self.controller, self.wallet_num)
        if wallet is None:
            return Destination(SeedMaxSeedsMenuView, clear_history=True)
        m, n = wallet.policy
        button_data = [self.KEYS, self.EXPORT, self.RECEIVE_0, self.ADDRESS_EXPLORER, self.VERIFY_ADDRESS, self.REMOVE]
        selected = _choice(self.run_screen(
            ButtonListScreen,
            title=_("Multisig {m} of {n}").format(m=m, n=n),
            is_button_text_centered=False,
            button_data=button_data,
        ), len(button_data))
        if selected is None:
            return Destination(SeedMaxSeedsMenuView, clear_history=True)
        choice = button_data[selected]
        args = {"wallet_num": self.wallet_num}
        if choice == self.KEYS:
            return Destination(SeedMaxWalletKeysView, view_args=args)
        if choice == self.EXPORT:
            return Destination(SeedMaxWalletExportView, view_args=args)
        if choice == self.RECEIVE_0:
            return Destination(SeedMaxWalletReceiveView, view_args=args)
        if choice == self.REMOVE:
            return Destination(SeedMaxWalletRemoveView, view_args=args)
        # SeedSigner's own Address explorer / Verify address use the loaded descriptor
        self.controller.multisig_wallet_descriptor = wallet.descriptor
        self.controller.resume_main_flow = None
        self.controller.unverified_address = None
        self.controller.address_explorer_data = None
        if choice == self.ADDRESS_EXPLORER:
            from seedsigner.views.tools_views import ToolsAddressExplorerAddressTypeView
            return Destination(ToolsAddressExplorerAddressTypeView)
        from seedsigner.views.scan_views import ScanAddressView
        return Destination(ScanAddressView)



class SeedMaxWalletKeysView(View):
    def __init__(self, wallet_num: int):
        super().__init__()
        self.wallet_num = wallet_num

    def run(self):
        from seedsigner.gui.screens.seedmax_multisig import SeedMaxMultisigReviewScreen
        wallet = _wallet(self.controller, self.wallet_num)
        if wallet is None:
            return Destination(SeedMaxSeedsMenuView, clear_history=True)
        network = self.settings.get_value(SettingsConstants.SETTING__NETWORK)
        m, n = wallet.policy
        own = set(own_keys(self.controller, wallet, network))
        self.run_screen(
            SeedMaxMultisigReviewScreen,
            title=_("Multisig {m} of {n}").format(m=m, n=n),
            policy=_("{m} of {n}").format(m=m, n=n) + " · " + wallet.kind,
            own_keys=[fp for fp in wallet.fingerprints if fp in own],
            scanned_keys=[fp for fp in wallet.fingerprints if fp not in own],
            other_keys_label=_("Other keys"),
            button_data=[ButtonOption("OK")],
        )
        return Destination(BackStackView)



class SeedMaxWalletExportView(View):
    def __init__(self, wallet_num: int):
        super().__init__()
        self.wallet_num = wallet_num

    def run(self):
        from seedsigner.gui.screens.screen import QRDisplayScreen
        from seedsigner.models.encode_qr import GenericStaticQrEncoder
        wallet = _wallet(self.controller, self.wallet_num)
        if wallet is None:
            return Destination(SeedMaxSeedsMenuView, clear_history=True)
        self.run_screen(QRDisplayScreen, qr_encoder=GenericStaticQrEncoder(data=wallet.export_text()))
        return Destination(BackStackView)



class SeedMaxWalletReceiveView(View):
    """ the receive address #0: the same in Sparrow / Nunchuk means the same wallet """
    def __init__(self, wallet_num: int):
        super().__init__()
        self.wallet_num = wallet_num

    def run(self):
        from seedsigner.gui.screens.seedmax_multisig import SeedMaxMultisigCheckScreen
        from seedsigner.views.seedmax_multisig import receive_address
        wallet = _wallet(self.controller, self.wallet_num)
        if wallet is None:
            return Destination(SeedMaxSeedsMenuView, clear_history=True)
        network = self.settings.get_value(SettingsConstants.SETTING__NETWORK)
        self.run_screen(
            SeedMaxMultisigCheckScreen,
            title=_("Receive #0"),
            address=receive_address(wallet.descriptor, network, 0),
            text=_("Must be the same in Sparrow / Nunchuk"),
            button_data=[ButtonOption("Done")],
        )
        return Destination(BackStackView)



class SeedMaxWalletRemoveView(View):
    def __init__(self, wallet_num: int):
        super().__init__()
        self.wallet_num = wallet_num

    def run(self):
        wallet = _wallet(self.controller, self.wallet_num)
        if wallet is None:
            return Destination(SeedMaxSeedsMenuView, clear_history=True)
        selected = self.run_screen(
            WarningScreen,
            title=_("Remove wallet"),
            status_headline=wallet.label,
            text=_("Remove this wallet from memory? The seeds stay loaded."),
            button_data=[ButtonOption(_("Remove"))],
        )
        if selected != 0:
            return Destination(BackStackView)
        store = wallets(self.controller)
        if self.wallet_num < len(store) and store[self.wallet_num] is wallet:
            del store[self.wallet_num]
        if self.controller.multisig_wallet_descriptor is not None and \
                wallet_identity(self.controller.multisig_wallet_descriptor) == wallet.identity:
            self.controller.multisig_wallet_descriptor = None
        return Destination(SeedMaxSeedsMenuView, clear_history=True)
