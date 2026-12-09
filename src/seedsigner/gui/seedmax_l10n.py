"""
Seed Max (0050): the Max's own translations.

SeedSigner's texts are translated by gettext catalogs that live in the pinned
seedsigner-translations submodule: the Max can't add its own texts there, and the Italian
catalog of 0.8.7 leaves many of SeedSigner's texts in English. So the Max keeps a table
of its own (gui/seedmax_strings.py): plain text in the reviewed tree, one dict per
language, English text -> translation.

`install()` puts the table in front of the catalogs: every `_()` of the app (the standard
`gettext.gettext`) asks the table first and the catalog otherwise. It does so by replacing
`gettext.dgettext`, which `gettext.gettext` calls: the modules that did
`from gettext import gettext as _` keep working, the Max's and SeedSigner's alike, and
none of them is changed for this.

What this can and cannot do:
* a text is looked up whole and exactly (case included). A text that is not a key comes
  back from the catalogs as before: no partial match, no pattern;
* only the text shown changes: nothing here touches seeds, keys, PSBTs or what is signed.
  The Max's Views never decide on a translated text (a choice is an index or a
  ButtonOption, compared by its English label). SeedSigner 0.8.7 does in two places, each
  time comparing a text with the same `_()` call that made it: the unit "btc" in
  "Transaction Math" (psbt_screens.py) and the label "Verify addr" (seed_views.py). So the units are never keys of the table, and the tests say so;
* the keys are checked by the tests: none is a BIP-39 word as the wordlist has it (lower
  case; a few keys such as "Next" or "Load" are those words capitalized, and the look-up
  is exact), none is a number, a fingerprint or an address, and every placeholder of a
  key is in its translation.
With no table for the language (English, or any other), the catalogs answer alone.
"""
import gettext as _gettext
import os

# The standard look-up, kept for the texts that are not in the table. It is remembered on
# the gettext module too, so that importing this module again can't take its own function
# for the standard one
_catalogs = getattr(_gettext, "_seedmax_catalogs", _gettext.dgettext)


def language() -> str:
    return os.environ.get("LANGUAGE", "")


def lookup(message):
    """ the table's translation of `message` for the current language, or None """
    from seedsigner.gui.seedmax_strings import TABLES
    table = TABLES.get(language())
    if table is not None and isinstance(message, str):
        return table.get(message)
    return None


def _dgettext(domain, message):
    translated = lookup(message)
    if translated is not None:
        return translated
    return _catalogs(domain, message)


def install() -> None:
    """ from now on `gettext.gettext` asks the Max's table first (safe to call again) """
    _gettext._seedmax_catalogs = _catalogs
    _gettext.dgettext = _dgettext


def installed() -> bool:
    return _gettext.dgettext is _dgettext
