# Seed Max v6 — simulator

**https://perseo-lab.github.io/seed-max/**

A browser simulator of Seed Max v6. **Test networks only. It is not a wallet: never type a
real seed into a web page.** This page runs on an online computer: it is a test bench, not
a signer.

The real Seed Max v6 code runs in the page: tree `794a202de4e10d59d40d7c3b728361b4ee547b83`,
the signed tag `v6.0` of this repository (SeedSigner 0.8.8 + the Seed Max v6 commits), in
Python with Pyodide 0.27.7 in a Web Worker. Only the hardware is simulated: the 480x320
screen, the touch panel, the camera and the battery.

- **It signs exactly like the device.** The bench vector of the v6.0 device tests (seed
  "abandon ×11 about", 1 BTC input, 0.4 BTC sent) gives, in the simulator, the same signed
  PSBT byte for byte, with the signature `3044022067b8a52f…b0157201` that the device produced.
- **Test networks only.** The signature does not depend on the network setting, so hiding
  Mainnet is not enough: the simulator signs only keys on the test coin type
  (`m/purpose'/1'/...`) and refuses any PSBT with another key path or a mainnet xpub, and
  message signing on any other path. Settings > Bitcoin network offers Testnet and Regtest.
- **Camera:** sample QR codes (a testnet PSBT, the SeedQRs of the public test seeds A
  `73c5da0a`, B `3f635a63`, C `b8688df1`), an image or animated GIF of a QR, or the webcam.
- **Signed PSBT:** the animated QR on the screen, and the same PSBT in base64 under it.

## Check it yourself

`verify_simulator.py` compares every file of the Seed Max tree shipped in the simulator
with the same file at the `v6.0` tag (standard library only, no network):

```
git clone https://github.com/perseo-lab/seed-max.git
cd <this folder>
python3 verify_simulator.py ../seed-max v6.0
```

Expected: `106 identical to the tag, 0 different` and `RESULT: the simulator runs the code of v6.0`.

What is not from the tree: the simulator layer (`sim_shims.py`, `sim_coop.py`, `sim_hw.py`,
`sim_boot.py` inside `py-lib.json`), the libraries (embit 0.8.0, qrcode 8.0, urtypes,
Pillow 10.2.0 for Pyodide), Pyodide 0.27.7, jsQR 1.4.0 and coi-serviceworker 0.1.7. The
simulator layer replaces the hardware, runs SeedSigner's threads cooperatively (the browser
has none) and draws QR codes with python-qrcode instead of the `qrencode` command (same
content; the module pattern may differ from the device's).

## Browsers

- Chrome, Edge, Firefox, Android, and iPhone/iPad.
- On the first visit the page reloads once: `coi-serviceworker.js` makes it cross-origin
  isolated, so the firmware can wait on memory shared with the page (`Atomics.wait`). This
  is what makes it work on iPhone. Without it the page falls back to WebAssembly JSPI
  (Chrome, Edge, Firefox 153+).
- The grey "diag" line under the screen says which mode is in use.
- First load: about 28 MB.

## Files

`index.html` the page · `worker.js` Pyodide and the firmware · `py-stdlib.json`, `py-lib.json`
Python sources as text (path → content) · `bin/` Pillow's compiled modules (WebAssembly) ·
`res/` fonts and images of the firmware · `files.json` where each goes · `pyodide/` Pyodide
0.27.7 · `samples.json` the sample QR codes · `SHA256SUMS`.
