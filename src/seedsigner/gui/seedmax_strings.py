"""
Seed Max (0050): the Max's own translation table, used by gui/seedmax_l10n.py.

One dict per language: the English text exactly as the code has it -> its translation.
Italian only: the texts the Max adds or shows on its own screens, the texts of SeedSigner
0.8.8 that its Italian catalog leaves in English, and a few of its translations that say
something else ("Cancel", "Will Send", "Done"...). Placeholders ({}, {name}) are kept as
they are. A text that is not here is translated by SeedSigner's catalogs, as before.
"""

ITALIAN = {
    # Home, Seeds, Load a seed
    "Seeds": "Seed",
    "In-Memory Seeds": "Seed in memoria",
    "Load a seed": "Carica un seed",
    "Load a Seed": "Carica un seed",
    "Load seed": "Carica seed",
    "Calc 12th/24th word": "Calcola 12ª/24ª parola",
    "The {mnemonic_length}th word is built from {num_bits} more entropy bits plus auto-calculated checksum.":
        "La {mnemonic_length}ª parola si ottiene da altri {num_bits} bit di entropia più il checksum, calcolato in automatico.",
    "Load the seed to sign with": "Carica il seed con cui firmare",
    "Load the seed to verify": "Carica il seed per verificare",
    "Load your multisig wallet descriptor to verify your receive/self-transfer or change address.":
        "Carica il descriptor del wallet multisig per verificare l'indirizzo di ricezione, di auto-trasferimento o di resto.",
    "Descriptor Loaded": "Descriptor caricato",
    "Message signing": "Firma dei messaggi",
    "Network Mismatch": "Rete non corrispondente",
    "BIP-85 Index Error": "Errore indice BIP-85",
    "Invalid Child Index": "Indice del figlio non valido",
    "BIP-85 Child Index must be between 0 and 2^31-1.": "L'indice del figlio BIP-85 deve essere tra 0 e 2^31-1.",
    "Wallet descriptor": "Descriptor del wallet",
    "derivation path": "percorso di derivazione",
    "index {}": "indice {}",
    "raw hex data": "dati esadecimali grezzi",
    "Scan multisig descriptor": "Scansiona descriptor multisig",
    "Reset / Power": "Riavvia / Spegni",
    "Power off": "Spegni",
    "Powering Off": "Spegnimento",
    "All in-memory data will be wiped.": "Tutti i dati in memoria saranno cancellati.",
    "SeedSigner is restarting.\n\nAll in-memory data will be wiped.":
        "SeedSigner si sta riavviando.\n\nTutti i dati in memoria saranno cancellati.",
    "Back to Main Menu": "Torna al menu principale",
    "Back to main menu": "Torna al menu principale",
    "Back": "Indietro",
    "Next": "Avanti",
    "OK": "OK",
    "Caution": "Attenzione",
    "Error": "Errore",
    "Scan": "Scansiona",
    "Tools": "Strumenti",
    "Settings": "Impostazioni",
    "Cancel": "Annulla",
    "Done": "Fine",
    "I understand": "Ho capito",
    "Hold to confirm": "Tieni premuto per confermare",
    "Try again": "Riprova",
    "Zoom": "Zoom",

    # A seed: options, passphrase, backup
    "Scan transaction": "Scansiona transazione",
    "Export xpub": "Esporta xpub",
    "Address explorer": "Esplora indirizzi",
    "Address Explorer": "Esplora indirizzi",
    "Backup seed": "Backup del seed",
    "Backup Seed": "Backup del seed",
    "BIP-85 child seed": "Seed figlio BIP-85",
    "Discard seed": "Elimina seed",
    "Discard Seed?": "Eliminare il seed?",
    "Wipe seed {} from the device?": "Eliminare il seed {} da questo dispositivo?",
    "Discard": "Elimina",
    "Keep seed": "Tieni il seed",
    "View seed words": "Mostra le parole del seed",
    "Review seed words": "Rivedi le parole del seed",
    "Sign message": "Firma messaggio",
    "Xpub QR Format": "Formato QR dell'xpub",
    "Animated (default)": "Animato (predefinito)",
    "Static": "Statico",
    "BIP-39 wordlist indices": "Indici della lista BIP-39",
    "Raw entropy bits": "Bit di entropia grezzi",
    "Compact": "Compatto",
    "Review & edit": "Rivedi e modifica",
    "Skip passphrase": "Salta la passphrase",
    "Skip passphrase?": "Saltare la passphrase?",
    "Your current passphrase entry will be erased.": "La passphrase che stai inserendo sarà cancellata.",
    "You have not entered a passphrase yet.": "Non hai ancora inserito una passphrase.",
    "Return to transaction": "Torna alla transazione",
    "Verify addr": "Verifica indirizzo",
    "Verify address": "Verifica indirizzo",
    "{threshold} of {n}": "{threshold} di {n}",
    "{threshold} / {n} multisig": "multisig {threshold} / {n}",
    "Derivation Path": "Percorso di derivazione",
    "BIP-39 Passphrase": "Passphrase BIP-39",
    "BIP-85 Num Words": "BIP-85: numero di parole",
    "Your transcribed SeedQR could not be read!": "Il SeedQR trascritto non è leggibile!",
    "Calculating...": "Calcolo in corso...",
    "Receive addresses": "Indirizzi di ricezione",
    "Change addresses": "Indirizzi di resto",

    # Transaction review
    "Scan Transaction": "Scansiona transazione",
    "Expected a transaction": "Era attesa una transazione",
    "Review Transaction": "Rivedi la transazione",
    "Review details": "Rivedi i dettagli",
    "Review recipients": "Rivedi i destinatari",
    "Transaction Math": "Conti della transazione",
    "Will Send": "Invierai",
    "Full Spend!": "Nessun resto!",
    "Next recipient": "Destinatario successivo",
    "Sign Transaction": "Firma la transazione",
    "Hold the button to approve this transaction": "Tieni premuto il pulsante per approvare questa transazione",
    "Approve transaction": "Approva la transazione",
    "Discard transaction": "Scarta la transazione",
    "Select different seed": "Scegli un altro seed",
    "Skip verification": "Salta la verifica",
    "Verify multisig change": "Verifica resto multisig",
    "Verify multisig addr": "Verifica indirizzo multisig",
    "Suspicious Transaction": "Transazione sospetta",
    "Transaction Error": "Errore nella transazione",
    "Transaction has unsupported input script type, please verify your change addresses.":
        "La transazione ha un tipo di script di input non supportato: verifica i tuoi indirizzi di resto.",
    "This transaction spends its entire input value. No change is coming back to your wallet.":
        "Questa transazione spende tutto il valore degli input. Nessun resto torna al tuo wallet.",
    "Transaction's {} address could not be verified from wallet descriptor.":
        "Non è stato possibile verificare l'indirizzo di {} della transazione con il descriptor del wallet.",
    "Transaction's {} address could not be generated from your seed.":
        "Non è stato possibile generare dal tuo seed l'indirizzo di {} della transazione.",

    # Tools
    "Seed builder": "Costruisci un seed",
    "Multisig coordinator": "Coordinatore multisig",
    "Select the parent seed": "Scegli il seed genitore",
    "Load the parent seed": "Carica il seed genitore",

    # Seed builder
    "Instructions": "Istruzioni",
    "12-word seed": "Seed 12 parole",
    "24-word seed": "Seed 24 parole",
    "BIP-39 word list": "Lista parole BIP-39",
    "Word {n} of {total}": "Parola {n} di {total}",
    "{mine} bits from you + {checksum} checksum bits": "{mine} bit tuoi + {checksum} bit di checksum",
    "{typed} / {total} bits": "{typed} / {total} bit",
    "Delete": "Cancella",
    "Review": "Rivedi",
    "Words 1-{last} of {total}": "Parole 1-{last} di {total}",
    "Weak entropy: all bits equal": "Entropia debole: tutti i bit uguali",
    "Checksum error": "Errore di checksum",
    "Checksum OK · fingerprint {fingerprint}": "Checksum OK · fingerprint {fingerprint}",
    "Checksum OK": "Checksum OK",
    "Next: words {first}-{last}": "Avanti: parole {first}-{last}",
    "Load into session": "Carica in sessione",
    "Load this seed into the session?": "Caricare questo seed nella sessione?",
    "{count} words": "{count} parole",
    "In memory until power-off.": "In memoria fino allo spegnimento.",
    "Next: Finalize Seed (passphrase optional).": "Poi: Finalizza Seed (passphrase facoltativa).",
    "Load": "Carica",
    "Leave? The words will not be loaded.": "Uscire? Le parole non saranno caricate.",
    "Not written down yet? They will be gone.": "Non le hai ancora scritte? Andranno perse.",
    "Leave? The bits will be lost.": "Uscire? I bit andranno persi.",
    "1 bit typed so far": "1 bit inserito finora",
    "{typed} bits typed so far": "{typed} bit inseriti finora",
    "Stay": "Resta",
    "Leave": "Esci",
    "Your {count} words": "Le tue {count} parole",
    "{count} words · {page} of {pages}": "{count} parole · {page} di {pages}",
    "{first}-{last} of {total}": "{first}-{last} di {total}",
    "max 2047": "max 2047",
    "Del": "Canc",
    "Previous": "Indietro",

    # Seed builder: instructions
    "Your seed, made by you": "Il tuo seed, fatto da te",
    "Dice or a coin choose every bit and you type it: 0 or 1. Never make bits up: your mind is predictable.":
        "Dadi o moneta scelgono ogni bit e tu lo digiti: 0 o 1. Mai inventare i bit: la mente non è casuale.",
    "11 bits make one word. Fill the 11 boxes, check them, then tap Next for the following word: 12 or 24 in all.":
        "11 bit fanno una parola. Riempi le 11 caselle, controllale, poi tocca Avanti per la parola dopo: 12 o 24 in tutto.",
    "The last word asks for fewer bits: the device completes it with the checksum.":
        "L'ultima parola chiede meno bit: la completa il device con il checksum.",
    "Alone, and on paper": "Da solo, e su carta",
    "Do it alone, in a secluded place, away from prying eyes and cameras. No phone, no photos.":
        "Fallo da solo, in un luogo appartato, lontano da occhi indiscreti e telecamere. Niente telefono, niente foto.",
    "Write each word on paper as soon as its 11 bits are complete: numbered and in order.":
        "Scrivi su carta ogni parola appena completi i suoi 11 bit: numerata e in ordine.",
    "The device saves nothing: at power-off it forgets everything. Never digital: no photo, file, email or cloud.":
        "Il device non salva nulla: allo spegnimento dimentica tutto. Mai in digitale: niente foto, file, email o cloud.",
    "First test the seed (last page), then make the backup on metal.":
        "Prima prova il seed (ultima pagina), poi fai il backup su metallo.",
    "Two D20 dice": "Due dadi D20",
    "Best": "Migliore",
    "Two twin D20, same make, two colours. Decide which colour comes first and never change it. Roll both together.":
        "Due D20 gemelli, stessa marca, due colori. Decidi quale colore viene prima e non cambiarlo mai. Lanciali insieme.",
    "First die higher": "Primo dado più alto",
    "Second die higher": "Secondo dado più alto",
    "Equal": "Uguali",
    "no bit, roll again": "nessun bit, rilancia",
    "Von Neumann's method (1951): comparing cancels the dice's flaws, if both behave alike.":
        "Metodo di von Neumann (1951): il confronto cancella i difetti dei dadi, se i due si comportano allo stesso modo.",
    "About 135 rolls for 12 words, twice as many for 24.": "Circa 135 lanci per 12 parole, il doppio per 24.",
    "Two or three D6 dice": "Due o tre dadi D6",
    "No D20?": "Senza D20?",
    "Von Neumann again, with ordinary dice. Add them up: first sum. Roll again: second sum.":
        "Ancora von Neumann, con dadi comuni. Sommali: prima somma. Rilancia: seconda somma.",
    "First sum higher": "Prima somma più alta",
    "Second sum higher": "Seconda somma più alta",
    "Equal sums": "Somme uguali",
    "no bit: two new sums": "nessun bit: due somme nuove",
    "Two new sums for every bit. Two dice are enough; three give fewer equal sums. Always the same dice.":
        "Due somme nuove per ogni bit. Bastano due dadi; con tre, meno somme uguali. Sempre gli stessi dadi.",
    "12 words: about 141 pairs of sums with three dice, 144 with two.":
        "12 parole: circa 141 coppie di somme con tre dadi, 144 con due.",
    "A coin": "Una moneta",
    "Slow but sound": "Lento ma sicuro",
    "Von Neumann's method in its original form. Flip the coin twice.":
        "Il metodo di von Neumann nella forma originale. Lancia la moneta due volte.",
    "Heads, then tails": "Testa, poi croce",
    "Tails, then heads": "Croce, poi testa",
    "Two equal faces": "Due facce uguali",
    "no bit: two new flips": "nessun bit: due lanci nuovi",
    "It works even with a bent coin. Always the same coin, and two new flips for every bit.":
        "Funziona anche con una moneta sbilanciata. Sempre la stessa, due lanci nuovi per ogni bit.",
    "About 512 flips for 12 words, twice as many for 24.": "Circa 512 lanci per 12 parole, il doppio per 24.",
    "A single D6": "Un solo dado D6",
    "Not advised": "Sconsigliato",
    "The quickest way, and the worst: one roll, one bit.": "Il modo più rapido, e il peggiore: un lancio, un bit.",
    "Odd: 1, 3, 5": "Dispari: 1, 3, 5",
    "Even: 2, 4, 6": "Pari: 2, 4, 6",
    "Why not: no die is perfect, and here every flaw goes straight into your seed without you noticing.":
        "Perché no: nessun dado è perfetto, e qui ogni suo difetto finisce dritto nel tuo seed senza che tu te ne accorga.",
    "The sums of D6 and the coin cancel any flaw; the two D20 do if they are alike.":
        "Le somme dei D6 e la moneta cancellano ogni difetto; i due D20 se si comportano allo stesso modo.",
    "The fingerprint: test your seed": "Il fingerprint: prova il tuo seed",
    "The fingerprint shown at the end: 8 characters computed from the seed. It identifies it practically without doubt and reveals nothing of the words.":
        "Il fingerprint mostrato alla fine: 8 caratteri calcolati dal seed. Lo identifica in modo praticamente inequivocabile e non rivela le parole.",
    "The test: note it, power off and on, enter the words from your sheet. Same fingerprint: the words are right.":
        "La prova: annotalo, spegni, riaccendi e inserisci le parole dal foglio. Stesso fingerprint: parole giuste.",
    "A passphrase changes the fingerprint: test with it too.":
        "Una passphrase cambia il fingerprint: fai la prova anche con quella.",
    "Do it before the metal backup and before you receive any funds.":
        "Fallo prima del backup su metallo e prima di ricevere fondi.",

    # BIP-85
    "BIP-85": "BIP-85",
    "Child #{}": "Figlio #{}",
    "Checking BIP-85 keys...": "Controllo delle chiavi BIP-85...",
    "Load child #{} into session?": "Caricare il figlio #{} nella sessione?",
    "{n} words · {fp}\nfrom {parent}\nIn memory until power-off.":
        "{n} parole · {fp}\nda {parent}\nIn memoria fino allo spegnimento.",

    # Multisig coordinator
    "Multisig policy": "Politica multisig",
    "Policy": "Politica",
    "{m} of {n}": "{m} di {n}",
    "Key {i} of {n}": "Chiave {i} di {n}",
    "Scan xpub": "Scansiona xpub",
    "Every key is needed to spend. If one key is lost, the funds are lost.":
        "Per spendere servono tutte le chiavi. Se una chiave va persa, i fondi sono persi.",
    "Keys of seeds on this Max": "Chiavi dei seed su questa Max",
    "Scanned keys": "Chiavi scansionate",
    "Key already used": "Chiave già usata",
    "The key {} is already in this wallet.": "La chiave {} è già in questo wallet.",
    "Key not accepted": "Chiave non accettata",
    "Create wallet": "Crea wallet",
    "Multisig wallet": "Wallet multisig",
    "Use anyway": "Usa comunque",
    "Choose another key": "Scegli un'altra chiave",
    "One backup, two keys": "Un backup, due chiavi",
    "{fp} from {parent} #{index}": "{fp} da {parent} #{index}",
    "{a} is in this wallet twice: the backup of {a} alone can spend it.":
        "{a} è due volte in questo wallet: basta il backup di {a} per spenderne i fondi.",
    "{a} comes from {b} (BIP-85): the backup of {b} alone can spend this wallet.":
        "{a} deriva da {b} (BIP-85): basta il backup di {b} per spendere i fondi di questo wallet.",
    "{a} and {b} both come from {c} (BIP-85): the backup of {c} alone can spend this wallet.":
        "{a} e {b} derivano entrambi da {c} (BIP-85): basta il backup di {c} per spendere i fondi di questo wallet.",
    "The key's path must be m/48'/{}'/account'/2'.": "Il percorso della chiave deve essere m/48'/{}'/account'/2'.",
    "Not a multisig key: its path is {}'.": "Non è una chiave multisig: il suo percorso è {}'.",
    "The key is for another network.": "La chiave è per un'altra rete.",
    "The key is not for P2WSH (native segwit) multisig.": "La chiave non è per multisig P2WSH (native segwit).",
    "Expected a key with its origin: [fingerprint/48h/...]xpub.":
        "Era attesa una chiave con la sua origine: [fingerprint/48h/...]xpub.",
    "The key's path is not valid.": "Il percorso della chiave non è valido.",
    "The xpub is not valid.": "L'xpub non è valido.",
    "This is a PRIVATE key: not accepted.": "Questa è una chiave PRIVATA: non accettata.",
    "The key does not match the path it declares.": "La chiave non corrisponde al percorso che dichiara.",
    "Not a bitcoin key.": "Non è una chiave bitcoin.",
    "The QR code could not be read as a key.": "Il QR code non è leggibile come chiave.",
    "No P2WSH multisig key in this QR code.": "Nessuna chiave multisig P2WSH in questo QR code.",
    "More than one multisig key in this QR code.": "Più di una chiave multisig in questo QR code.",
    "Expected an xpub QR code.": "Era atteso il QR code di un xpub.",
    "The key gives the fingerprint {} of a seed on this Max, but it is not that seed's key.":
        "La chiave dichiara il fingerprint {} di un seed su questa Max, ma non è la chiave di quel seed.",
    "This is a key of the seed {} on this Max, but it gives another fingerprint.":
        "Questa è una chiave del seed {} su questa Max, ma dichiara un altro fingerprint.",

    # Multisig wallets in memory
    "Not a wallet": "Non è un wallet",
    "The descriptor is not a multisig wallet with the origin of every key.":
        "Il descriptor non è un wallet multisig con l'origine di ogni chiave.",
    "Key repeated": "Chiave ripetuta",
    "The same key is in this descriptor more than once: its holder would count twice.":
        "La stessa chiave è in questo descriptor più di una volta: chi la possiede conterebbe due volte.",
    "Only wallets whose keys end with /<0;1>/* can be kept in memory.":
        "Solo i wallet le cui chiavi finiscono con /<0;1>/* possono restare in memoria.",
    "Wallet not added": "Wallet non aggiunto",
    "The wallet {} in memory has the same keys or the same fingerprints, but it is not this wallet. Remove it first.":
        "Il wallet {} in memoria ha le stesse chiavi o gli stessi fingerprint, ma non è questo wallet. Prima rimuovilo.",
    "Memory full": "Memoria piena",
    "{} multisig wallets are already in memory. Remove one from Seeds.":
        "{} wallet multisig sono già in memoria. Rimuovine uno dal menu Seed.",
    "Don't keep wallet": "Non tenere il wallet",
    "Keep wallet": "Tieni il wallet",
    "Add wallet": "Aggiungi wallet",
    "Other keys": "Altre chiavi",
    "Keys": "Chiavi",
    "Export descriptor": "Esporta descriptor",
    "Receive #0": "Ricezione #0",
    "Remove wallet": "Rimuovi wallet",
    "Multisig {m} of {n}": "Multisig {m} di {n}",
    "Must be the same in Sparrow / Nunchuk": "Deve essere uguale in Sparrow / Nunchuk",
    "Remove this wallet from memory? The seeds stay loaded.":
        "Rimuovere questo wallet dalla memoria? I seed restano caricati.",
    "Remove": "Rimuovi",

    # Settings, battery, errors
    "Brightness": "Luminosità",
    "Battery": "Batteria",
    "INA219: not found (yet)": "INA219: non trovato (ancora)",
    "INA219 at 0x{address}": "INA219 a 0x{address}",
    "no reading yet": "nessuna lettura",
    "voltage   {value} V": "tensione  {value} V",
    "current   {value} mA": "corrente  {value} mA",
    "cable     no": "cavo      no",
    "cable     yes (charging)": "cavo      sì (in carica)",
    "cable     yes (charged)": "cavo      sì (carica piena)",
    "estimate  {value}%": "stima     {value}%",
    "shown     {value}": "mostrato  {value}",
    "Battery almost empty ({}%)": "Batteria quasi scarica ({}%)",
    "Battery low ({}%)": "Batteria bassa ({}%)",
    "Battery low": "Batteria bassa",
    "Touch calibration": "Calibrazione touch",
    "Press the center of the cross": "Premi il centro della croce",
    "Keep": "Tieni",
    "Max error: {} px": "Errore massimo: {} px",
    "Selection Required": "Selezione obbligatoria",
    "At least one option must be selected for \"{}\".": "Va selezionata almeno un'opzione per \"{}\".",
    "Return to setting": "Torna all'impostazione",
    "Update setting": "Modifica l'impostazione",
    "Action Required": "Azione richiesta",
    "You must remove the\nMicroSD card to continue.": "Rimuovi la scheda\nMicroSD per continuare.",
    "Current network setting ({network}) doesn't match {derivation_path}.":
        "La rete impostata ({network}) non corrisponde a {derivation_path}.",
    "Hardware Error": "Errore hardware",
    "Cannot access camera": "Fotocamera non raggiungibile",
    "Disconnect power and check for a loose camera connection.":
        "Togli l'alimentazione e controlla il collegamento della fotocamera.",

    # v6: the texts new in SeedSigner 0.8.8 (transaction checks, change, OP_RETURN, fee, descriptor, version)
    "Transaction Problem": "Problema nella transazione",
    "Likely an Attack!": "Probabile attacco!",
    "High Fee!": "Commissione alta!",
    "This transaction has a fee higher than {}%% of the total output value (excluding change).":
        "La commissione di questa transazione supera il {}%% del totale inviato (resto escluso).",
    "Proceed anyway": "Prosegui comunque",
    "Unverified Change": "Resto non verificato",
    "Unverified Self-Transfer": "Auto-trasferimento non verificato",
    "This address can't be verified as yours unless you scan your descriptor.":
        "Senza scansionare il tuo descriptor non si può verificare che questo indirizzo sia tuo.",
    "Distant Address": "Indirizzo lontano",
    "Distant index {}": "Indice lontano {}",
    "Funds return to an address far beyond the ones being spent. Your wallet may not find them.":
        "I fondi tornano a un indirizzo con indice molto più alto di quelli da cui spendi. Il tuo wallet potrebbe non trovarli.",
    "Wrong Descriptor": "Descriptor sbagliato",
    "Descriptor Mismatch": "Descriptor non corrispondente",
    "This descriptor is not for the wallet this transaction spends from.": "Questo descriptor non è del wallet da cui spende la transazione.",
    "The descriptor matches the transaction's inputs, but not its {} address.":
        "Il descriptor corrisponde agli input della transazione, ma non al suo indirizzo di {}.",
    "The transaction's change/self-transfer output is not going back to your wallet.":
        "L'output di resto o di auto-trasferimento non torna al tuo wallet.",
    "Unsupported Descriptor": "Descriptor non supportato",
    "This device can't verify addresses with this descriptor.": "Con questo descriptor il dispositivo non può verificare gli indirizzi.",
    "Seed Can't Sign": "Il seed non può firmare",
    "None of the inputs in this transaction are controlled by this seed.": "Nessun input di questa transazione è controllato da questo seed.",
    "Select a different seed": "Scegli un altro seed",
    "Unsafe Derivation Path": "Percorso di derivazione non sicuro",
    "{}\nfailed our safety checks.": "{}\nnon ha superato i controlli di sicurezza.",
    "Inputs from multiple wallets: cannot complete verification for this script type.":
        "Input di più wallet: con questo tipo di script la verifica non si può completare.",
    "This transaction claims taproot and non-taproot keys for the same script.":
        "La transazione dichiara chiavi taproot e non taproot per lo stesso script.",
    "This transaction claims too many keys for one of its outputs.": "La transazione dichiara troppe chiavi per uno dei suoi output.",
    "This transaction has an output whose keys are not properly sorted. BIP-67 compliance is required.":
        "Un output della transazione ha le chiavi in ordine non corretto. È richiesto l'ordine BIP-67.",
    "This transaction incorrectly claims that one of its inputs belongs to this seed.":
        "La transazione dichiara a torto che uno dei suoi input appartiene a questo seed.",
    "This transaction is missing required data for one of its inputs.": "Alla transazione mancano dati necessari per uno dei suoi input.",
    "This transaction left out a script that one of its inputs needs.": "La transazione non contiene uno script necessario a uno dei suoi input.",
    "This transaction misrepresents where one of its outputs pays.": "La transazione dichiara il falso sulla destinazione di uno dei suoi output.",
    "This transaction misrepresents which keys own an input.": "La transazione dichiara il falso sulle chiavi che possiedono un input.",
    "This transaction needs a taproot script path signature.": "La transazione richiede una firma taproot di tipo script path.",
    "This transaction supplied an extra script for one of its inputs.": "La transazione contiene uno script in più per uno dei suoi input.",
    "This transaction supplied the wrong script for one of its inputs.": "La transazione contiene lo script sbagliato per uno dei suoi input.",
    "This transaction uses a key of yours that this device will not sign with.":
        "La transazione usa una tua chiave con cui questo dispositivo non firma.",
    "This transaction's OP_RETURN data is malformed.": "I dati OP_RETURN della transazione sono malformati.",
    "This transaction's input amounts cannot be verified, so its fee cannot be trusted.":
        "Gli importi degli input non si possono verificare: la commissione mostrata non è affidabile.",
    "This transaction's outputs send more than its inputs provide.": "Gli output della transazione inviano più di quanto forniscono gli input.",
    "This transaction burns these sats in OP_RETURN outputs. They can never be spent.":
        "Questa transazione brucia questi sats in output OP_RETURN. Non potranno mai più essere spesi.",
    "burned": "bruciati",
    "burns {} sats": "brucia {} sats",
    "{} bytes not shown": "{} byte non mostrati",
    "(no data)": "(nessun dato)",
    "Collecting entropy frames": "Raccolta dei fotogrammi di entropia",
    "Entropy collection failed. Expected {expected} preview frames, got {actual}":
        "Raccolta dell'entropia non riuscita. Attesi {expected} fotogrammi, ricevuti {actual}",
    "Version": "Versione",
}

TABLES = {"it": ITALIAN}
