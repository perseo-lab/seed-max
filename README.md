# Seed Max

**Firmware for a touchscreen, battery-powered air-gapped Bitcoin signer, based on [SeedSigner](https://github.com/SeedSigner/seedsigner) (MIT license). Part of [Perseo Lab](https://github.com/perseo-lab).**

> Seed Max is an independent project built on SeedSigner's code, which it keeps under its original MIT license and copyright. It is not affiliated with, endorsed by, or supported by the SeedSigner project. Please don't ask the SeedSigner team for help with it.

| Image | Branch | Latest | What it does |
|---|---|---|---|
| **Seed Max** | [`seed-max`](../../tree/seed-max) | v6.0 | SeedSigner 0.8.8 with a 3.5" resistive touch UI and a battery. Signs exactly like SeedSigner 0.8.8. |
| **Anti-Skippy Check** | **[perseo-lab/anti-skippy-check](https://github.com/perseo-lab/anti-skippy-check)** | [latest release](https://github.com/perseo-lab/anti-skippy-check/releases/latest) | A separate image that **never signs**. It verifies transactions signed by *another* device (Coldcard Q, SeedSigner, Trezor) against your seed. Formerly Anti-Klepto Check, now in its own repository, for Raspy Max and standard SeedSigner; the [`anti-klepto-check`](../../tree/anti-klepto-check) branch here stays at v7.8 for history. |

---

## Security: do not use v5.15 or earlier

**Seed Max v5.15 and every earlier release are deprecated. Upgrade to v6.0.**

Up to v5.15, Seed Max kept SeedSigner 0.8.7's PSBT parser and change verification byte for byte. It therefore has every weakness that SeedSigner fixed in [0.8.8](https://github.com/SeedSigner/seedsigner/releases/tag/0.8.8), a security release. In each case a malicious or compromised coordinator (the wallet software that builds the PSBT) could make the device show a transaction as safe when it was not, and the user then had to approve it on the device.

| | Severity (SeedSigner's rating) | What v5.15 and earlier did | SeedSigner advisory |
|---|---|---|---|
| H1 | High (single sig), Medium (multisig) | Change sent to the user's own key at a derivation path the wallet never scans was shown as verified change. The coins are not stolen, but the wallet never shows them: they are lost unless whoever chose the path tells you which path it was. | [change_derivation_path](https://github.com/SeedSigner/seedsigner/blob/dev/docs/security_advisories/0.8.8/change_derivation_path.md) |
| M1 | Medium | Multisig: an output that claims the user's keys but pays someone else's script was shown as change. The "change" goes to the attacker. | [multisig_change_foreign_script](https://github.com/SeedSigner/seedsigner/blob/dev/docs/security_advisories/0.8.8/multisig_change_foreign_script.md) |
| M2 | Medium | Multisig: a forged descriptor (the user's xpub plus the attacker's xpubs under the real fingerprints) marked the attacker's output "Address verified!". | [forged_multisig_descriptor](https://github.com/SeedSigner/seedsigner/blob/dev/docs/security_advisories/0.8.8/forged_multisig_descriptor.md) |
| M3 | Medium | Multisig: change to the wallet's own keys in an order the wallet never uses (not `sortedmulti`) was shown as change. Same consequence as H1. | [multisig_change_key_order](https://github.com/SeedSigner/seedsigner/blob/dev/docs/security_advisories/0.8.8/multisig_change_key_order.md) |
| M4 | Medium | A legacy (non-segwit) input with a false amount hid the real fee, which went to miners. | [legacy_input_amount](https://github.com/SeedSigner/seedsigner/blob/dev/docs/security_advisories/0.8.8/legacy_input_amount.md) |
| M5 | Medium | Sats burned by an OP_RETURN output appeared on no screen. | [op_return_burn](https://github.com/SeedSigner/seedsigner/blob/dev/docs/security_advisories/0.8.8/op_return_burn.md) |

H1 and M1–M5 are this project's short labels. The descriptions, ratings and fixes are SeedSigner's: read [their advisories](https://github.com/SeedSigner/seedsigner/blob/dev/docs/security_advisories/0.8.8/README.md) for the details.

Every case needs a malicious or compromised coordinator **and** your approval on the device. If you used v5.15 only with PSBTs built by your own wallet software, checking every output on screen, there is no reason to think you were affected. Upgrade anyway: the device exists to catch exactly the case where the coordinator lies.

**Upgrading** is just flashing the v6.0 image to the microSD. Seed Max never writes anything to the card (no *Persistent Settings*), and multisig wallets in memory live in RAM only, so nothing has to be migrated.

---

## Simulator

**[Try Seed Max v6.0 in your browser](https://perseo-lab.github.io/seed-max/)**: the real code of the signed `v6.0` tag (tree `794a202d`) runs in the page, in Python with Pyodide. Only the hardware is simulated: the 480×320 touch screen, the camera and the battery. Tap the screen, load a public test seed from a sample SeedQR, scan the test PSBT and get the signed QR back.

**Test networks only. It is not a wallet: never type a real seed into a web page.** The simulator signs only keys on the test coin type (`m/purpose'/1'/...`) and refuses mainnet PSBTs. With the bench vector of the device tests it produces the same signed PSBT, byte for byte, as the Max.

It works in Chrome, Edge, Firefox, Android and on iPhone/iPad; the first load is about 28 MB and the page reloads once. The files are on the [`gh-pages`](../../tree/gh-pages) branch and, as `seed-max-v6.0-simulator.zip` with its signature, in the [v6.0 release](../../releases/tag/v6.0). To check that it runs the code of the tag, from the simulator folder:

```bash
python3 verify_simulator.py <your clone of this repository> v6.0
# expected: "106 identical to the tag, 0 different" and "RESULT: the simulator runs the code of v6.0"
```

---

## Screens

Every picture below is drawn by the code of the `v6.0` tag at the Max's 480×320 resolution, with the device's own screen classes and fonts: what you see is what the Max shows. The menus and the transaction review come from SeedSigner's screenshot generator; the Seed builder is drawn with the public 12-word test vector below (fingerprint `39d92ab1`), never use it for real funds.

### Start and menus

| | | |
|---|---|---|
| ![Splash](docs/screenshots/01-splash.png) | ![Home](docs/screenshots/02-home.png) | ![Tools](docs/screenshots/04-tools.png) |
| Splash | Home | Tools: the Max's own menu |
| ![Load a seed](docs/screenshots/03-load-seed.png) | ![Seeds in memory](docs/screenshots/06-seeds-in-memory.png) | ![Settings](docs/screenshots/05-settings.png) |
| Load a seed: no Electrum, no seed from the camera | Seeds in memory, multisig descriptor | Settings on one list |

### Loading a seed

| | | |
|---|---|---|
| ![Seed words](docs/screenshots/07-word-entry.png) | ![Passphrase](docs/screenshots/08-passphrase.png) | ![Finalize seed](docs/screenshots/09-finalize-seed.png) |
| Seed words: only the letters that lead to a BIP-39 word | BIP-39 passphrase | Fingerprint before the seed is used |

### Seed builder: your own entropy, with dice or a coin

Tools › Seed builder. You throw the dice or flip the coin, you type the bits, the device only does the arithmetic of BIP-39 and shows every step so that you can check it by hand.

| | | |
|---|---|---|
| ![Seed builder menu](docs/screenshots/builder-01-menu.png) | ![Instructions, page 1](docs/screenshots/builder-guide-1.png) | ![Instructions, two D20](docs/screenshots/builder-guide-3.png) |
| Seed builder | Instructions: how a word is made of 11 bits | Two twin D20 compared: the best method |
| ![Typing bits](docs/screenshots/builder-02-bits-typing.png) | ![A word complete](docs/screenshots/builder-03-word-complete.png) | ![Last word with checksum](docs/screenshots/builder-04-last-word-checksum.png) |
| Typing the bits of word 1 (7 of 11) | 11 bits: index 0339, `clerk` | Last word: 7 bits from you, 4 checksum bits added by the device (dashed) |
| ![Review of the 12 words](docs/screenshots/builder-05-review.png) | ![Load confirmation](docs/screenshots/builder-06-load-confirm.png) | ![Weak entropy refused](docs/screenshots/builder-07-weak-entropy.png) |
| Review: words, indices, checksum and fingerprint | Load into the session (RAM only) | All bits equal: refused |
| ![BIP-39 word list](docs/screenshots/builder-08-word-list.png) | ![Single D6, not advised](docs/screenshots/builder-guide-6.png) | ![Test your seed with the fingerprint](docs/screenshots/builder-guide-7.png) |
| BIP-39 word list by prefix or by index, with the 11 bits | A single D6: not advised, and why | Test the seed with its fingerprint before using it |

<details>
<summary>All seven pages of the instructions</summary>

| | | |
|---|---|---|
| ![Instructions 1/7](docs/screenshots/builder-guide-1.png) | ![Instructions 2/7](docs/screenshots/builder-guide-2.png) | ![Instructions 3/7](docs/screenshots/builder-guide-3.png) |
| 1/7 Your seed, made by you | 2/7 Alone, and on paper | 3/7 Two D20 dice |
| ![Instructions 4/7](docs/screenshots/builder-guide-4.png) | ![Instructions 5/7](docs/screenshots/builder-guide-5.png) | ![Instructions 6/7](docs/screenshots/builder-guide-6.png) |
| 4/7 Two or three D6 dice | 5/7 A coin | 6/7 A single D6 |
| ![Instructions 7/7](docs/screenshots/builder-guide-7.png) | | |
| 7/7 The fingerprint: test your seed | | |

</details>

### Reviewing and signing a transaction

| | | |
|---|---|---|
| ![Review transaction](docs/screenshots/psbt-01-overview.png) | ![Transaction math](docs/screenshots/psbt-02-math.png) | ![Will send](docs/screenshots/psbt-03-will-send.png) |
| Review transaction | Transaction math | Will send: the whole address, in groups of four |
| ![Change verified](docs/screenshots/psbt-04-change-verified.png) | ![Approve with a long press](docs/screenshots/psbt-05-approve.png) | ![BIP-85 child index](docs/screenshots/bip85-child-index.png) |
| Your change, verified | Approve: hold the button | BIP-85 child seed: the index |

### SeedSigner 0.8.8's warnings, on the Max

| | | |
|---|---|---|
| ![High fee](docs/screenshots/psbt-06-high-fee.png) | ![OP_RETURN burns sats](docs/screenshots/psbt-07-op-return-burn.png) | ![Change at a far-away index](docs/screenshots/psbt-08-distant-change.png) |
| Fee above 25% of the amount sent | Sats burned in an OP_RETURN (M5) | Change at a far-away index |
| ![Suspicious transaction](docs/screenshots/psbt-09-suspicious-path.png) | ![Multisig change not verified](docs/screenshots/multisig-03-change-unverified.png) | ![Skip verification](docs/screenshots/multisig-04-skip-warning.png) |
| Change at a path the wallet never uses: discarded (H1) | Multisig change: verify it with your descriptor | Skipping the check needs a confirmation |

### Multisig

| | | |
|---|---|---|
| ![Multisig policy](docs/screenshots/multisig-01-policy.png) | ![Descriptor loaded](docs/screenshots/multisig-02-descriptor-loaded.png) | ![Change not to the wallet: discarded](docs/screenshots/multisig-05-change-not-yours.png) |
| Multisig coordinator: the policy | Descriptor loaded | Change that is not the wallet's: discarded |

---

## Hardware (v5)

The device is **[Raspy Max v5](https://github.com/perseo-lab/raspy-max-hardware)**: bill of materials, the 3D-printable case and a step-by-step build guide are in its own repository. No custom PCB, no soldering.

| Part | Notes |
|---|---|
| Raspberry Pi Zero **v1.3** | no Wi-Fi / Bluetooth on the board; hammer header |
| Waveshare 3.5inch RPi LCD **(A)** | 480×320 ILI9486 + XPT2046 resistive touch, plugged onto pins 1–26. Use a stylus. |
| Waveshare **UPS HAT (C)** | fixed-function chips only (no updatable MCU), physical ON/OFF switch; LiPo cell |
| Pi camera | under the display's overhang, flex cable folded once |

The v4 code paths (ST7796 4.0" panel, custom carrier PCB) are still in the tree but v5 is the tested build. All pins and panel parameters live in one auditable file: [`src/seedsigner/hardware/hw_profile.py`](../../blob/seed-max/src/seedsigner/hardware/hw_profile.py).

---

## What changes compared to SeedSigner 0.8.8

**The signing path is untouched.** Every file that reads the PSBT, checks change, derives keys or signs is byte-identical to SeedSigner 0.8.8 (commit `5f7bffd4`): `src/main.py`, the whole of `helpers/`, every file of `models/` except the two settings files, `views/psbt_views.py`, `seed_views.py`, `scan_views.py`, `tools_views.py`, `views/__init__.py` and `requirements.txt`. The test `tests/test_seedmax_identity.py` pins all of them by git blob id except `src/main.py`, which the `git diff` below covers. Check it yourself (no output = identical):

```bash
S=src/seedsigner
git diff 5f7bffd4 v6.0 --stat -- src/main.py requirements.txt $S/helpers \
  $(git ls-tree -r --name-only 5f7bffd4 $S/models | grep -v -E 'settings(_definition)?\.py$') \
  $S/views/__init__.py $S/views/psbt_views.py $S/views/seed_views.py \
  $S/views/scan_views.py $S/views/tools_views.py
```

SeedSigner 0.8.8 is in this repository's history: the v6.0 code is ten commits on top of SeedSigner's `0.8.8` commit, ending at `2a36c30`, the commit the image was built from. The signed `v6.0` tag points to that commit. `git log 5f7bffd4..v6.0` shows them, and `git diff 5f7bffd4 v6.0` everything Seed Max adds. The `seed-max` branch adds one more signed commit on top, with this README, `SECURITY.md`, `docs/` and `tools/`, which are not part of the image.

The two settings files changed only to remove *Persistent Settings* and to fix some settings on the Max (see below): they store settings, they don't sign. In `psbt_screens.py` only the drawing changed: colours, the hold-to-confirm on *Approve* and *Skip verification* (on top of 0.8.8's own confirmation before skipping), the wording of the approve prompt ("Hold the button to approve this transaction"), and the *Will Send* and *Your Change* addresses, drawn whole in groups of four next to SeedSigner 0.8.8's status lines. The address drawn is the same one SeedSigner computes; only how it is drawn changed.

How this was checked for v6.0:

- **Differential tests:** 31,945 + 572 PSBT, seed and network cases signed with SeedSigner 0.8.8 and with Seed Max v6.0: no difference. A separate verification drove 3,265 complete flows per tree through the real Controller loop (Home → scan → signed QR), 1,181 of them signed, including attack PSBTs for H1 and M1–M5: no difference from 0.8.8 in English; in Italian only the texts change.
- **Signatures rechecked independently:** 413 signatures on 379 PSBTs, with the sighash recomputed by hand, ECDSA, RFC 6979 and low-S: no error.
- **On the device:** a bench test vector signed by v6.0 and read back in Sparrow gives the same signature as SeedSigner 0.8.8.
- **The image:** outside `/opt/src` it is identical to the official, signed SeedSigner 0.8.8 image (see *Verify the image* below).

Everything else is interface, touch, camera, battery and menus:

- **Touch as the only input.** XPT2046 driver, debounce, calibrated hit-testing, drag to scroll. The joystick GPIO pins are no longer read (bare header pins next to GND could otherwise "press" Approve).
- **Hold to confirm** (1 s, progress bar) for approving a transaction, skipping change verification and exporting an xpub. It was attacked adversarially in real time: lifts, stalls, clock steps and finger drift all cancel it.
- **Input guard.** A touch that confirmed the previous screen, a resting finger, a double tap or a tap on a warning toast can't act on the next screen.
- **Battery gauge.** The INA219 on the UPS HAT is read **read-only** over bit-banged I2C. No register is ever written, and the OS has no I2C driver loaded.
- **QR display** 320×320 with on-screen brightness +/−, a density button (low / medium / high) for animated QR codes and an explicit *Done* button: a stray touch can't close a signed-PSBT QR.
- **Scanner zoom 1×/2×/3×** (camera ISP crop) for small address QR codes.
- **Seed words** are typed on a keyboard that lights only the letters still leading to a BIP-39 word, with up to four candidate words. After the last word they are reviewed all together, numbered as on the backup sheet and hidden until *Show*, with the BIP-39 checksum: *Confirm* only when it is right, tap a word to rewrite it. SeedSigner's own view still receives the words: only the screen is new.
- **Passphrase on three lines** of 40 characters, with spaces shown as dots: a passphrase that differs by one space is a different wallet.
- **Whole addresses.** *Will Send*, *Your Change* and *Address verified* show the whole address in groups of four, in the largest type that fits, never a shortened one.
- **Load a seed:** Scan a SeedQR, Enter 12-word seed, Enter 24-word seed, Scan multisig descriptor, Calc 12th/24th word (SeedSigner's own tool, unchanged: after 11 or 23 words you pick the last word's free bits, or *Finalize with zeros*, which sets them to zero and adds no entropy). No Electrum seeds: SeedSigner's setting is fixed off and the entry is in no menu (SeedSigner's Electrum code is untouched).
- **Tools:** Address explorer, Verify address, Seed builder, BIP-85 child seed (SeedSigner's own BIP-85 code, the child's words on one screen; *Load into session* then loads the child like any other seed, after a confirmation that shows child number, fingerprint and parent: RAM only, gone at power-off), Multisig coordinator. No seed from the camera's image and no random number from the device: you make the entropy yourself, with dice or a coin, or you load a seed made elsewhere.
- **Multisig coordinator** (Tools). Builds an M-of-N P2WSH `sortedmulti` wallet (N from 2 to 5) from keys of seeds loaded on the Max and from scanned xpubs, exports the descriptor as a static QR with checksum (read by Sparrow and Nunchuk) and shows Receive #0 to compare with the other coordinator. Twin wallets and repeated keys are refused. A BIP-85 child can be one of the cosigners.
- **Multisig wallets in memory.** Up to five wallets, from the coordinator or from a scanned descriptor, are kept in RAM. Only `sortedmulti` descriptors are kept. A wallet in memory that owns every input of a PSBT is only a **candidate**: it is used to verify the change only after SeedSigner 0.8.8's `PSBTParser.verify_multisig_descriptor()` has accepted it, exactly like a scanned descriptor. If it derives the inputs but not a change output, the device shows *Suspicious transaction* and the transaction is discarded. A descriptor accepted while signing becomes a wallet in memory; one that is refused does not. If more than one wallet owns the PSBT, none is used. A descriptor scanned for one PSBT is never inherited by a later one.
  **Limit:** to sign an honest transfer to *another* multisig wallet that shares a key with a wallet in memory, first clear the wallet from memory (power off). Otherwise the transaction is discarded as suspicious.
- **"One backup, two keys" warning.** If two keys of the same multisig wallet come from one backup (a BIP-85 parent and its child, two siblings, a grandchild, or the same seed twice), Seed Max says that a single backup can spend the wallet, and goes on only with a long press. It checks both the coordinator and scanned descriptors. It does **not** recognise children above index 20, 18-word children, xpubs of children derived with a passphrase, or children whose parent was never loaded on the device: in those cases a missing warning doesn't prove the keys are independent.
- **Backing up a BIP-85 child used as a cosigner.** The child's backup is its parent: the parent's words, the parent's passphrase if it has one, the child index and the number of words. Write the index and the word count next to the parent's backup, or write down the child's own words: the parent alone can't rebuild the cosigner.
- **Seed builder** (Tools). *12-word seed* and *24-word seed*: the entropy is typed as bits with two keys, 0 and 1, 11 per word. After each word the device shows its BIP-39 index (0000–2047) and the word, so you can check the mapping by hand against a printed list. For the last word you give 7 bits (12 words) or 3 (24 words) and the device adds the checksum with SeedSigner's own `calculate_checksum`, shown in separate boxes. A summary with indices and fingerprint, then *Load into session* after a confirmation (RAM only). *Instructions*: seven pages on doing it alone, away from eyes and cameras, writing each word on paper as soon as it is complete, and testing the seed (with the fingerprint, passphrase included) before any metal backup or funds; the methods from best to worst: two twin D20 compared (von Neumann), two or three D6 summed and rolled twice, a coin flipped twice, a single D6 (not advised, and why). *BIP-39 word list*: the 2048 words by prefix or by index, with their 11 bits.
  **The device does not judge your entropy**: it only refuses bits that are all equal. Randomness is up to whoever throws the dice. With two D20 von Neumann's comparison removes the bias only if the two dice behave the same; with D6 summed or a coin it always does, as long as every bit uses fresh throws.
  Public test vectors, to check your build (never use them for real funds):
  - 12 words, fingerprint `39d92ab1`: bits `00101010011 01011101100 00011010111 01000100100 10000111101 01101011100 11011111111 10111001010 01111001110 01110111101 10100000110 0101110` → *clerk frown brain duty marble high that rich keep jeans patch frame*
  - 24 words, fingerprint `70060dd3`: *reopen birth pipe fragile lend never seven install puppy sad corn wrestle hollow focus carry diesel series breeze bulb rocket more extra inject win*
- **Languages.** English and Italian. The Italian covers the whole Max (coordinator, wallets in memory, BIP-85, Seed builder, battery, SeedSigner 0.8.8's new warnings) and the SeedSigner texts its catalogue leaves in English; technical terms (Native Segwit, Mainnet, fee, input…) and some SeedSigner error messages stay in English. Translations change only the text shown: the hold-to-confirm on *Approve* and *Skip verification* is the same in both languages.
- **Settings on one list:** Bitcoin network, Denomination, Brightness, Battery, Donate, Version. The security-relevant settings are fixed by the build and can't be changed by the menus or by a SettingsQR: no *Persistent Settings* (nothing is ever read from or written to the microSD), message signing off, privacy and dire warnings on, passphrase offered, script type and xpub format asked where they are used. Display preferences can still change: the language (English or Italian, on the splash, for the session; a SettingsQR can't change it), the display brightness (100 / 85 / 70 / 55 %, for the session; QR codes are always shown at full brightness), QR density, scanner zoom and the QR screen's background. The touch calibration is built into the image and is no longer in Settings. *Version* shows "Seed Max 6.0", "fork: SeedSigner 0.8.8" and the commit the image was built from.
- **Not included from SeedSigner 0.8.8** (as in earlier Seed Max releases): message signing, entropy from a camera image, languages other than English and Italian.
- **Own look:** a "SEED MAX" splash with language chips (EN IT, for the current session only), a night-blue palette, an animated neon-grid screensaver. No SeedSigner logo and no sponsor logos: they belong to the SeedSigner project.

Tests: `tests/test_seedsigner_max*.py`, `tests/seedsigner_max_*.py`, `tests/test_seedmax_*.py` and `tests/seedmax_*.py`, plus SeedSigner's own test suite. They include a real-time harness that drives the real screens with scripted touches.

---

## Anti-Skippy Check

Anti-Skippy Check (formerly Anti-Klepto Check), the air-gapped verifier that checks what your hardware wallet actually signed (RFC 6979 nonces against covert channels such as [Dark Skippy](https://darkskippy.com/), SIGHASH_ALL, change, txid), has moved to its own repository: **[perseo-lab/anti-skippy-check](https://github.com/perseo-lab/anti-skippy-check)**. It runs on the same hardware as Seed Max, [Raspy Max](https://github.com/perseo-lab/raspy-max-hardware), from its own microSD, and on standard SeedSigner hardware. Releases, documentation and issues are there.

---

## Status and honesty

- **Experimental software built by one person.** It is tested by the author on his own device: for v6.0, 63 device tests (62 passed, none failed, one skipped because the verification above covers it), the bench signing vector read back in Sparrow, and earlier a mainnet signing test with Seed Max and Sparrow. **No human third party has audited it.** Start with a test seed and small amounts.
- **Developed with AI assistance** (Anthropic's Claude). The reviews and verifications mentioned here and in commit messages were separate AI-agent reviews, differential and adversarial tests and mutation testing, not human audits. Every finding is reproduced as a regression test.
- Seed Max's signing path is SeedSigner 0.8.8's, unchanged (see the `git diff` above), and the image's operating system is SeedSigner 0.8.8's, unchanged (see *Verify the image* below).

Bug reports are welcome as issues. Report security problems **privately** through [Security › Report a vulnerability](../../security/advisories/new), not in a public issue (see [`SECURITY.md`](SECURITY.md)).

---

## Download and verify

Each [release](../../releases) has the `.img`, `SHA256SUMS` and `SHA256SUMS.asc`.

```bash
# 1. get my key (verify the fingerprint below from at least two places:
#    this README, my GitHub profile, keys.openpgp.org)
gpg --keyserver hkps://keys.openpgp.org --recv-keys 513B35830E4F869EFC6D9534F1A05CB16C898D92
#    or, if your gpg skips it ("no user ID"): curl -fsSL https://github.com/Ollen47.gpg | gpg --import

# 2. verify the signature, then the files
gpg --verify SHA256SUMS.asc SHA256SUMS
sha256sum -c SHA256SUMS --ignore-missing
```

Flash the image to a microSD card with `dd` or GNOME Disks.

### Verify the image

A signature proves who published an image, not what is inside it. [`tools/ssmax_image_audit.py`](tools/ssmax_image_audit.py) proves what is inside: it compares a Seed Max image with the **official SeedSigner 0.8.8 image**, file by file, and shows that

- the disk layout, the boot partition, the kernel and every file of the operating system are the official ones;
- the only directory that differs is the application, `/opt/src`;
- with `--app-tree`, every file of `/opt/src` is exactly the file of the signed git tag, and every compiled `.pyc` really is the compilation of its `.py`;
- `/opt/src/seedsigner/version.json`, the file SeedSigner 0.8.8's build writes with the commit it built, is accepted only if it has exactly the expected form and its commit has the same tree that is being compared.

It only reads the two image files: no root rights, nothing mounted, nothing installed, no network, Python 3 standard library only. SeedSigner OS 0.8.8 compresses the kernel and the root filesystem with LZ4; the tool decompresses LZ4 in pure Python (it uses `python3-lz4` if it is installed, with the same result).

```bash
# 1. the official SeedSigner 0.8.8 pi0 image: download it from
#    https://github.com/SeedSigner/seedsigner/releases/tag/0.8.8
#    and verify it with SeedSigner's own instructions first
# 2. this repository (the seed-max branch has the tool), with the tag's signature checked
git clone https://github.com/perseo-lab/seed-max.git
git -C seed-max tag -v v6.0
# 3. the audit
python3 seed-max/tools/ssmax_image_audit.py seedsigner_os.0.8.8.pi0.img seed-max-v6.0-pi0.img \
    --app-tree seed-max --app-rev v6.0
echo "exit status: $?"
```

Exit status `0` means: operating system identical to SeedSigner 0.8.8, application identical to the tag. Without `--app-tree` the tool never exits with `0`: it exits with `4` (incomplete), because the application was not compared with any source. If the tag given with `--app-rev` doesn't exist, it stops with an error (`2`) instead of comparing whatever is checked out. The bytecode check recompiles the changed `.py` files, so it needs CPython 3.12 (any 3.12.x). With another Python the tool exits with `4` and says which checks it could not run; run it in `docker run --rm -v "$PWD":/w -w /w python:3.12 python3 seed-max/tools/ssmax_image_audit.py ...` instead.

What the audit does **not** verify: three subset fonts (NotoSans JP/KR/SC) are reported as different, because they are cut at build time by whatever fonttools version is installed, and the `egg-info` metadata. The fonts draw text, digits included, only when the language is Japanese, Korean or Chinese: the Max offers only English and Italian, and a SettingsQR can't change the language.

**Building from source.** The images are built with [SeedSigner OS](https://github.com/SeedSigner/seedsigner-os) (the 0.8.8 checkout), with this repository as the app source:

```bash
SS_ARGS="--pi0 --app-repo=<this repository> --app-branch=v6.0" docker compose up --force-recreate --build
```

The build is deterministic in practice (fixed `SOURCE_DATE_EPOCH`, `mkfs.vfat --invariant`): two builds of the same code give the same operating system and the same application files, which the audit above checks. One file records your own checkout: `version.json` holds the branch or tag name, the commit and the remote owner the build used. The published v6.0 image was built from commit `2a36c30`, the one the `v6.0` tag points to, on a local branch named `seedsigner-max-v6`. The audit checks that the commit named in `version.json` has exactly the tree of the tag it is given.

---

## Signing key

Release tags are signed, and so is the README commit on top of each release.

```
Ollen_47
513B 3583 0E4F 869E FC6D 9534 F1A0 5CB1 6C89 8D92
```

---

## Support the project

Seed Max is free and open source. If it is useful to you, a donation is welcome, in two ways:

- **Lightning**, a **BOLT12 offer**: scan it with Phoenix, Zeus or another BOLT12 wallet.
- **On-chain**, a **Silent Payments address (BIP 352)**: every payment lands on a fresh Taproot output, so donations can't be linked or counted from outside. Send from a wallet that supports Silent Payments.

Both are in [`docs/DONATE.txt.asc`](docs/DONATE.txt.asc), **signed with the key above**, and the device shows the same two QR codes under *Settings › Donate*. Verify the signature before sending: a fork could replace this README, but it can't forge the signature. A BOLT12 offer has no checksum, so copy it from the signed file, never by hand.

```bash
gpg --verify docs/DONATE.txt.asc
```

---

## License and credits

MIT, like SeedSigner. Original code © 2021 SeedSigner contributors (see [`LICENSE.md`](LICENSE.md)). Seed Max and Anti-Klepto Check (now Anti-Skippy Check) changes © 2026 Ollen_47, same license.

- [SeedSigner](https://github.com/SeedSigner/seedsigner): everything this is built on, including the 0.8.8 security fixes listed above.
- XPT2046 read sequence after Paul Stoffregen's XPT2046_Touchscreen (MIT).
- ILI9486 init sequence after the Linux kernel's `drm/tiny/ili9486` driver.
