# Security policy

## Reporting a vulnerability

**Please do not report security problems in a public issue.**

Report them privately through this repository's [Security › Report a vulnerability](https://github.com/perseo-lab/seed-max/security/advisories/new). Include the Seed Max version (*Settings › Version* on the device), what goes wrong and, if you can, a PSBT or the steps that reproduce it.

Seed Max is an independent project built on SeedSigner. It is not supported by the SeedSigner team: please don't send them reports about Seed Max. If the problem is in SeedSigner's own code (Seed Max keeps SeedSigner's signing path byte-identical), it probably affects SeedSigner too; report it to SeedSigner following [their security policy](https://github.com/SeedSigner/seedsigner/blob/dev/SECURITY.md), and tell us as well.

## Supported versions

Only the latest release is supported.

| Version | Based on | Status |
|---|---|---|
| v6.0 | SeedSigner 0.8.8 | supported |
| v5.15 and earlier | SeedSigner 0.8.7 | **deprecated, do not use**: affected by the vulnerabilities fixed in SeedSigner 0.8.8 (see the README) |
