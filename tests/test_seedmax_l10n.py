"""
Seed Max (0050): the Max's own translation table (gui/seedmax_l10n.py and
gui/seedmax_strings.py).

* the table answers before SeedSigner's catalogs, for its language only, and only for a
  text that is exactly one of its keys;
* the keys can't be mistaken for data: none is a BIP-39 word, a number, a fingerprint, an
  address or a key; the table never changes a seed word;
* a translation keeps the placeholders of its text, so `.format()` gives the same values;
* every text of the app marked for translation is in Italian, in the table or in
  SeedSigner's catalog, except the ones listed here with the reason;
* no View decides on a translated text: the hold on "Skip verification" is the same in
  Italian.
"""
import ast
import gettext
import os
import re
import string

import pytest
from embit import bip39

# Must import test base before the Views: it replaces the hardware modules
from base import BaseTest  # noqa: F401

from seedsigner.gui import seedmax_strings
from seedsigner.gui import seedmax_l10n

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(os.path.dirname(HERE), "src", "seedsigner")
CATALOG = os.path.join(SRC, "resources", "seedsigner-translations", "l10n", "it", "LC_MESSAGES", "messages.po")
ITALIAN = seedmax_strings.ITALIAN


@pytest.fixture
def italian():
    before = os.environ.get("LANGUAGE")
    seedmax_l10n.install()
    os.environ["LANGUAGE"] = "it"
    yield
    if before is None:
        os.environ.pop("LANGUAGE", None)
    else:
        os.environ["LANGUAGE"] = before


def fields(text):
    """ the placeholders of a format string, sorted: '' for {}, the name otherwise """
    return sorted(name for _literal, name, _spec, _conv in string.Formatter().parse(text) if name is not None)


def marked_texts():
    """ {text: [files]} of every literal passed to _(), _mft(), mark_for_translation() or ButtonOption() in src """
    found = {}
    for folder, _dirs, files in os.walk(SRC):
        if "seedsigner-translations" in folder:
            continue
        for name in files:
            if not name.endswith(".py"):
                continue
            path = os.path.join(folder, name)
            for node in ast.walk(ast.parse(open(path).read())):
                if isinstance(node, ast.Call) and node.args:
                    called = getattr(node.func, "id", getattr(node.func, "attr", None))
                    first = node.args[0]
                    if called in ("_", "_mft", "mark_for_translation", "ButtonOption") and isinstance(first, ast.Constant) \
                            and isinstance(first.value, str):
                        found.setdefault(first.value, []).append(os.path.relpath(path, SRC))
    return found


def catalog_italian():
    """ {msgid: msgstr} of SeedSigner's Italian catalog (only the translated ones), or None without the submodule """
    if not os.path.exists(CATALOG):
        return None
    entries, key, current = {}, None, {}

    def close():
        if current.get("msgid") and current.get("msgstr"):
            entries[current["msgid"]] = current["msgstr"]

    for line in open(CATALOG, encoding="utf-8"):
        line = line.strip()
        match = re.match(r'^(msgid|msgid_plural|msgstr(?:\[\d\])?) "(.*)"$', line)
        if match:
            if match.group(1) == "msgid":
                close()
                current = {}
            key = "msgstr" if match.group(1).startswith("msgstr") and "msgstr" not in current else match.group(1)
            if key in ("msgid", "msgstr"):
                current[key] = ast.literal_eval('"' + match.group(2) + '"')
            else:
                key = None
        elif line.startswith('"') and key in ("msgid", "msgstr"):
            current[key] += ast.literal_eval(line)
        else:
            key = None
    close()
    return entries


class TestLookup:
    def test_installed_with_the_settings(self):
        from seedsigner.models.settings import Settings
        Settings.get_instance()
        assert seedmax_l10n.installed() and gettext.dgettext is seedmax_l10n._dgettext
        seedmax_l10n.install()      # again: nothing changes, and the catalogs are still the standard ones
        assert seedmax_l10n.installed() and seedmax_l10n._catalogs is not seedmax_l10n._dgettext

    def test_italian_answers_first(self, italian):
        assert gettext.gettext("Seed builder") == "Costruisci un seed"
        assert gettext.gettext("Cancel") == "Annulla" and gettext.gettext("Will Send") == "Invierai"
        assert gettext.gettext("Word {n} of {total}").format(n=3, total=12) == "Parola 3 di 12"
        # exactly a key, or nothing: no partial match, no other case, no stripping
        for near in ("seed builder", "Seed builder ", " Seed builder", "Seed builder.", "Seed", "SEED BUILDER"):
            assert seedmax_l10n.lookup(near) is None
        for odd in (None, 0, 1, b"Cancel", ("Cancel",), ["Cancel"]):
            assert seedmax_l10n.lookup(odd) is None

    def test_other_languages_and_english_are_the_catalogs_alone(self, italian):
        assert set(seedmax_strings.TABLES) == {"it"}
        for lang in ("en", "fr", "de", "es", "", "it_IT", "IT", "it:en"):
            os.environ["LANGUAGE"] = lang
            assert seedmax_l10n.lookup("Seed builder") is None
            assert gettext.gettext("Seed builder") == seedmax_l10n._catalogs("messages", "Seed builder")
        os.environ["LANGUAGE"] = "en"
        assert gettext.gettext("Seed builder") == "Seed builder" and gettext.gettext("Cancel") == "Cancel"

    def test_a_text_that_is_not_a_key_goes_to_the_catalogs(self, italian):
        asked = []
        original = seedmax_l10n._catalogs
        seedmax_l10n._catalogs = lambda domain, message: asked.append((domain, message)) or "from the catalog"
        try:
            assert gettext.gettext("Not in the table at all") == "from the catalog"
            assert gettext.gettext("Seed builder") == "Costruisci un seed"
        finally:
            seedmax_l10n._catalogs = original
        assert asked == [("messages", "Not in the table at all")]

    def test_the_language_chips_are_the_translated_languages(self):
        from seedsigner.gui import seedmax
        assert seedmax.LANGUAGE_CHIPS == ("en", "it")
        assert set(seedmax.LANGUAGE_CHIPS) == {"en"} | set(seedmax_strings.TABLES)


class TestSettingsQR:
    def test_a_settingsqr_does_not_change_the_language(self):
        """ review of 0050: the language is the splash's; a SettingsQR neither sets another one nor resets it """
        from seedsigner.models.settings import Settings
        from seedsigner.models.settings_definition import SettingsConstants
        settings = Settings.get_instance()
        before = settings.get_value(SettingsConstants.SETTING__LOCALE)
        try:
            for chosen in ("it", "en"):
                settings.set_value(SettingsConstants.SETTING__LOCALE, chosen)
                for asked in ({"locale": "de"}, {"locale": "fr", "denomination": "btc"}, {"denomination": "sats"}, {"locale": "en"},
                              {"locale": "it"}, {}):
                    settings.update(dict(asked))
                    assert settings.get_value(SettingsConstants.SETTING__LOCALE) == chosen, (chosen, asked)
                    assert os.environ["LANGUAGE"] == chosen
        finally:
            settings.set_value(SettingsConstants.SETTING__LOCALE, before)

    def test_importing_the_module_again_keeps_the_standard_lookup(self):
        import importlib
        before = os.environ.get("LANGUAGE")
        seedmax_l10n.install()
        standard = seedmax_l10n._catalogs
        module = importlib.reload(seedmax_l10n)
        try:
            assert module._catalogs is standard and module._catalogs is not module._dgettext
            module.install()
            os.environ["LANGUAGE"] = "it"
            assert gettext.gettext("Seed builder") == "Costruisci un seed"
            assert gettext.gettext("A text that is in no table") == "A text that is in no table"
        finally:
            if before is None:
                os.environ.pop("LANGUAGE", None)
            else:
                os.environ["LANGUAGE"] = before


class TestKeysAndTranslations:
    def test_keys_are_texts_never_data(self):
        words = set(bip39.WORDLIST)
        assert len(ITALIAN) > 200
        for key, value in ITALIAN.items():
            assert isinstance(key, str) and isinstance(value, str) and key and value.strip()
            assert key not in words, f"{key!r} is a BIP-39 word"
            assert key.lower() not in words or key[0].isupper(), f"{key!r} could be shown for a seed word"
            assert re.search(r"[A-Za-z]{2}", key), key
            assert not re.fullmatch(r"[0-9a-fA-F]{8}", key), f"{key!r} could be a fingerprint"
            assert not re.fullmatch(r"[0-9 .,]+", key)
            assert not re.match(r"^(bc1|tb1|bcrt1|[13mn2])[0-9A-Za-z]{20,}$", key), f"{key!r} could be an address"
            assert not re.search(r"[xtyzuvYZUV]pub[1-9A-HJ-NP-Za-km-z]{20,}", key), f"{key!r} holds a key"
            assert key == key.strip() and value == value.strip(), key

    def test_the_table_never_changes_a_seed_word(self, italian):
        for word in bip39.WORDLIST:
            assert seedmax_l10n.lookup(word) is None

    def test_placeholders_are_kept(self):
        for key, value in ITALIAN.items():
            assert fields(key) == fields(value), (key, value)
            assert key.count("\n") == value.count("\n"), (key, value)
            assert key.count("%") == value.count("%"), (key, value)
            # the numbers of a text are the numbers of its translation (a roll count, a bit count, an index)
            assert sorted(re.findall(r"\d+", key)) == sorted(re.findall(r"\d+", value.replace("12ª", "12th").replace("24ª", "24th"))), (key, value)
        # and they format with the same arguments
        assert ITALIAN["{count} words · {page} of {pages}"].format(count=24, page=1, pages=2) == "24 parole · 1 di 2"
        assert ITALIAN["Load child #{} into session?"].format(7) == "Caricare il figlio #7 nella sessione?"
        assert ITALIAN["{a} comes from {b} (BIP-85): the backup of {b} alone can spend this wallet."].format(a="02e8bff2", b="73c5da0a") \
            == "02e8bff2 deriva da 73c5da0a (BIP-85): basta il backup di 73c5da0a per spendere i fondi di questo wallet."
        assert ITALIAN["{fp} from {parent} #{index}"].format(fp="02e8bff2", parent="73c5da0a", index=0) == "02e8bff2 da 73c5da0a #0"
        assert ITALIAN["{n} words · {fp}\nfrom {parent}\nIn memory until power-off."].format(n=12, fp="02e8bff2", parent="73c5da0a") \
            == "12 parole · 02e8bff2\nda 73c5da0a\nIn memoria fino allo spegnimento."

    def test_battery_lines_keep_their_column(self):
        lines = [k for k in ITALIAN if re.match(r"^(voltage|current|cable|estimate|shown) ", k)]
        assert len(lines) == 7
        for key in lines:
            value = ITALIAN[key]
            assert len(key[:10].rstrip()) < 10 and key[9] == " " and value[9] == " " and value[10] != " " and key[10] != " ", (key, value)

    def test_what_is_signed_or_checked_is_named_as_it_is(self):
        """ the texts of the transaction review, read one by one """
        expected = {
            "Review Transaction": "Rivedi la transazione",
            "Will Send": "Invierai",
            "Full Spend!": "Nessun resto!",
            "Sign Transaction": "Firma la transazione",
            "Approve transaction": "Approva la transazione",
            "Discard transaction": "Scarta la transazione",
            "Skip verification": "Salta la verifica",
            "Verify multisig change": "Verifica resto multisig",
            "Suspicious Transaction": "Transazione sospetta",
            "Hold the button to approve this transaction": "Tieni premuto il pulsante per approvare questa transazione",
            "This transaction spends its entire input value. No change is coming back to your wallet.":
                "Questa transazione spende tutto il valore degli input. Nessun resto torna al tuo wallet.",
            "Cancel": "Annulla",
            # choices shown side by side: each says what its English says, not just something different
            "Use anyway": "Usa comunque",
            "Choose another key": "Scegli un'altra chiave",
            "Keep wallet": "Tieni il wallet",
            "Don't keep wallet": "Non tenere il wallet",
            "Stay": "Resta",
            "Leave": "Esci",
            "Load": "Carica",
            "Keep seed": "Tieni il seed",
            "Discard": "Elimina",
            "Create wallet": "Crea wallet",
            "Remove": "Rimuovi",
            "One backup, two keys": "Un backup, due chiavi",
            "Every key is needed to spend. If one key is lost, the funds are lost.":
                "Per spendere servono tutte le chiavi. Se una chiave va persa, i fondi sono persi.",
            "{a} is in this wallet twice: the backup of {a} alone can spend it.":
                "{a} è due volte in questo wallet: basta il backup di {a} per spenderne i fondi.",
            "This is a PRIVATE key: not accepted.": "Questa è una chiave PRIVATA: non accettata.",
            # the rules of the instructions: which outcome is which bit
            "First die higher": "Primo dado più alto",
            "Second die higher": "Secondo dado più alto",
            "First sum higher": "Prima somma più alta",
            "Second sum higher": "Seconda somma più alta",
            "Heads, then tails": "Testa, poi croce",
            "Tails, then heads": "Croce, poi testa",
            "Odd: 1, 3, 5": "Dispari: 1, 3, 5",
            "Even: 2, 4, 6": "Pari: 2, 4, 6",
            "Equal": "Uguali",
        }
        for key, value in expected.items():
            assert ITALIAN[key] == value
        # approving and discarding can't be confused, in any pair of buttons shown together
        assert len({ITALIAN["Approve transaction"], ITALIAN["Discard transaction"], ITALIAN["Select different seed"]}) == 3
        assert len({ITALIAN["Use anyway"], ITALIAN["Choose another key"]}) == 2
        assert len({ITALIAN["Keep wallet"], ITALIAN["Don't keep wallet"]}) == 2
        assert len({ITALIAN["Stay"], ITALIAN["Leave"]}) == 2 and len({ITALIAN["Cancel"], ITALIAN["Load"]}) == 2
        assert len({ITALIAN["Keep seed"], ITALIAN["Discard"]}) == 2
        # one word for one thing: the menu entry, the question and the button of "Discard seed"
        assert ITALIAN["Discard seed"] == "Elimina seed" and ITALIAN["Discard Seed?"] == "Eliminare il seed?" and ITALIAN["Discard"] == "Elimina"


# Marked for translation and left in English on purpose
NOT_SHOWN_ON_THE_MAX = {
    # settings fixed on the Max (0036): their names and values are in no menu
    "Specter legacy", "5 seconds", "Until SD removed", "Xpub QR format",
    "MicroSD notification duration", "Display type", "Camera resolution", "Camera zoom", "Display speed", "Invert colors",
    # SeedSigner's Hardware settings page and Electrum seeds: not reachable on the Max (0037, 0049)
    "Hardware", "Electrum Warning",
}
# Technical terms, symbols and units: the same in Italian (SeedSigner's catalog repeats them too)
SAME_IN_ITALIAN = {
    "#", "...", "[ ... ]", "{} (?)", "{}%", "0°", "90°", "180°", "270°", "BTC", "btc", "sats", "tBtc", "tSats", "fee", "1 input",
    "input 1", "input 2", "input {}", "OP_RETURN", "Checksum", "Fingerprint", "fingerprint", "Xpub", "Home", "Standard",
    "Standard: 25x25", "Standard: 29x29", "Single Sig", "Multisig", "Native Segwit", "Nested Segwit", "Legacy", "Taproot", "Mainnet",
    "Testnet", "Regtest", "Prompt", "I/O Test", "BIP-85 child seeds", "Electrum seeds",
    "OP_RETURN (#{})", "{} sats", "{}/{}",    # v6 (SeedSigner 0.8.8)
}


class TestEverythingIsInItalian:
    def test_every_marked_text_has_an_italian(self):
        catalog = catalog_italian()
        if catalog is None:
            pytest.skip("the seedsigner-translations submodule is not checked out")
        # a catalog entry that repeats the English is not a translation
        missing = sorted(text for text in marked_texts()
                         if text not in ITALIAN and catalog.get(text, text) == text and text not in NOT_SHOWN_ON_THE_MAX | SAME_IN_ITALIAN)
        assert missing == []

    def test_the_screens_of_the_max_do_not_depend_on_the_catalogs(self):
        """ what the Max's own menus and screens show is in the table, catalog or no catalog """
        own = sorted(text for text, files in marked_texts().items()
                     if any(os.path.basename(f).startswith("seedmax") for f in files) and text not in ITALIAN)
        assert own == []
        from seedsigner.views.view import MainMenuView
        for option in (MainMenuView.SCAN, MainMenuView.SEEDS, MainMenuView.TOOLS, MainMenuView.SETTINGS):
            assert option.button_label in ITALIAN

    def test_the_exceptions_are_still_exceptions(self):
        marked = marked_texts()
        assert not (NOT_SHOWN_ON_THE_MAX | SAME_IN_ITALIAN) & set(ITALIAN)
        assert (NOT_SHOWN_ON_THE_MAX | SAME_IN_ITALIAN) <= set(marked)

    def test_the_instructions_are_in_italian(self, italian):
        from seedsigner.views.seedmax_builder import GUIDE_PAGES
        for page in GUIDE_PAGES:
            texts = [page["title"]] + list(page.get("points", ())) + [label for label, _v in page.get("rules", ())]
            texts += [value for _l, value in page.get("rules", ()) if value not in ("0", "1")]
            texts += [page[k] for k in ("lead", "foot") if page.get(k)] + ([page["badge"][0]] if page.get("badge") else [])
            for text in texts:
                assert text in ITALIAN and gettext.gettext(text) == ITALIAN[text] != text, text
        assert gettext.gettext("Instructions") == "Istruzioni"

    def test_the_seed_builder_menus_in_italian(self, italian):
        from seedsigner.views import seedmax_builder, seedmax_menus, seedmax_tools
        tools = seedmax_tools.SeedMaxToolsMenuView
        assert [gettext.gettext(b.button_label) for b in (tools.ADDRESS_EXPLORER, tools.VERIFY_ADDRESS, tools.BUILDER, tools.BIP85,
                                                          tools.MULTISIG)] == \
            ["Esplora indirizzi", "Verifica indirizzo", "Costruisci un seed", "Seed figlio BIP-85", "Coordinatore multisig"]
        menu = seedmax_builder.SeedMaxBuilderMenuView
        assert [gettext.gettext(b.button_label) for b in (menu.GUIDE, menu.TWELVE, menu.TWENTY_FOUR, menu.WORDLIST)] == \
            ["Istruzioni", "Seed 12 parole", "Seed 24 parole", "Lista parole BIP-39"]
        assert gettext.gettext(seedmax_menus.CALC_FINAL_WORD.button_label) == "Calcola 12ª/24ª parola"


class TestNothingRoutesOnATranslation:
    def test_no_comparison_with_a_translated_text(self):
        """ a View or Screen never compares what the user chose with the result of _() """
        offenders = []
        for folder, _dirs, files in os.walk(SRC):
            if "seedsigner-translations" in folder:
                continue
            for name in files:
                if name.endswith(".py"):
                    for line in open(os.path.join(folder, name)):
                        code = line.split("#")[0]
                        if re.search(r"(==|!=|\bin\b|\bis\b|startswith\(|endswith\()\s*\(?\s*_\(", code):
                            offenders.append((name, line.strip()))
        # SeedSigner 0.8.8 has two, each comparing a text with the same _() call that made it:
        # the unit in the amounts of "Transaction Math", and the label "Verify addr" after a
        # descriptor. The table leaves the units alone, and both sides of the second go
        # through the same look-up.
        assert offenders == [
            ("psbt_screens.py", "if denomination == _('btc'):"),
            ("seed_views.py", "elif button_data[selected_menu_num].button_label.startswith(_(self.VERIFY_ADDR.button_label)):"),
        ]
        assert not {"btc", "sats", "tBtc", "tSats", "fee", "change", "input", "inputs", "recipient", "recipients", "{} change", "1 input",
                    "input {}", "recipient {}", "{} (?)", "self-transfer"} & set(ITALIAN)

    def test_skip_verification_needs_a_hold_in_italian_too(self, italian):
        from seedsigner.gui.screens.psbt_screens import PSBTChangeDetailsScreen
        from seedsigner.gui.screens.screen import ButtonOption
        assert gettext.gettext("Skip verification") == "Salta la verifica"
        screen = object.__new__(PSBTChangeDetailsScreen)
        screen.requires_hold_to_confirm = False
        screen.button_data = [ButtonOption("Verify multisig change"), ButtonOption("Skip verification")]
        assert [screen.button_requires_hold(i) for i in range(2)] == [False, True]
        assert PSBTChangeDetailsScreen.HOLD_TO_CONFIRM_LABELS == ("Skip verification",)
