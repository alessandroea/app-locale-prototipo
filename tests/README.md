# Prove automatiche – App Locale

Da V13. Non partono da sole su GitHub (servirebbero le GitHub Actions): si lanciano a mano.

## Database – `tests/sql/v13_sicurezza_test.sql`
In Supabase → SQL Editor incolla ed esegui il file. Fa le prove dentro una transazione che alla fine
viene annullata (non resta niente nel database) e termina con un messaggio `RISULTATI …` che elenca
ogni controllo con OK o NO. Prova: colore e foto profilo, revoca della posizione, blocchi (posizione,
contenuti, richieste di amicizia, avvisi), "Segui", segnalazioni e moderazione, vincolo dei gruppi,
coda di pulizia delle foto, limite di richieste, controllo dei membri.

## Browser – `tests/browser/test_v13.py`
Apre l'app con un finto Supabase (`fake-supabase.js`) e servizi esterni finti, senza toccare i dati veri.
Serve Python con Playwright e Chrome:
```
pip install playwright
TOOLS=/cartella/con/node_modules/maplibre python3 tests/browser/test_v13.py
```
`TOOLS` è una cartella con `ml5/node_modules/maplibre-gl` e un'immagine `gio.jpg` (la mappa vera non si scarica durante la prova).
Sul computer (localhost) l'app espone `window.__app` solo per queste prove; online non esiste.
Ultimo risultato (29/11/2026): 29 ok, 0 no.

## Browser V14 – `tests/browser/test_v14.py`
Prove della rifinitura: foto e segni della mappa non ricreati ai piccoli spostamenti, doppio tocco, chiusura dei pannelli,
permesso di posizione dopo l'accesso, foto profilo apribile. Con `--shots` salva le schermate (chiaro, scuro, computer) in /tmp/shots14.
Ultimo risultato (29/11/2026): 13 ok, 0 no; test_v13 sulla V14: 29 ok, 0 no.

## V15 – `tests/sql/v15_review_test.sql` e `tests/browser/test_v15.py`
Correzioni dopo la review di V14: blocco su risposte, voti, conferme, Segui e risposte nei gruppi; silenzia una discussione;
discussioni e risposte dei gruppi a pagine; passaggio del ruolo di amministratore quando chi ha creato il gruppo se ne va.
Nel browser: duplicati (nome utente preso, richiesta di amicizia esistente, doppio tocco), Silenziata, "Mostra precedenti", testi di eliminazione account.
Il test SQL V13 è stato aggiornato: "Segui" va messo prima del blocco, perché dopo il blocco ora è rifiutato.
Ultimo risultato (30/11/2026): SQL V15 16 OK, SQL V13 20 OK; browser V15 21 ok, V13 29 ok, V14 12 ok.

## V16 – `tests/sql/v16_test.sql` e `tests/browser/test_v16.py`
Consenso alla posizione e informativa, filtro delle parole, distanza negli avvisi; nel browser: notifiche riattivate dopo l'accesso,
ricarico al ritorno in primo piano con il pin nuovo, categoria proposta dal testo, ricerca nei post, pulsanti che cambiano subito,
avvisi nuovi/già visti, pannello ridotto e mappa che segue la posizione, scheda "posizione non disponibile", foto profilo in un cerchio.
Aggiornati: test_v13 (colonnine tolte, accesso con informativa), test_v14 (foto profilo nel cerchio). Finto Supabase: accept_privacy e consenso.
Ultimo risultato (01/12/2026): SQL V16 10 OK, SQL V15 14 OK; browser V16 34 ok, V15 21 ok, V14 12 ok, V13 29 ok.

## V17 – `tests/sql/v17_menzioni_test.sql` e `tests/browser/test_v17.py`
Menzioni @ (riconoscimento, avviso unico, blocchi, gruppi solo membri), suggerimenti mentre scrivi, "Rispondi a @nome",
raggi 500 m / 2 / 5 / 20 km, "Era lì" entro 500 m, invito "Sei qui: puoi rispondere tu".
Ultimo risultato (01/12/2026): SQL V17 7 OK; browser V17 17 ok, V16 34 ok, V15 21 ok, V14 12 ok, V13 29 ok.

## V18 – `tests/browser/test_v18.py`
Pin fermi con lo zoom, tocco sull'amico, "Chiedi" senza GPS (scelta del posto e tocco sulla mappa), Impostazioni "In arrivo", contenuti di esempio nascosti e modalità dimostrativa, nessuna istruzione tecnica, menu ⋯, Profilo + Impostazioni, scheda del posto, ricerca unica (TomTom solo dopo una pausa), storico in sola lettura.
`test_v13.py` e `test_v16.py` aprono ora Impostazioni prima di blocchi, moderazione, account e privacy; `test_v13.py` apre il menu ⋯ prima di Segnala. Il finto Supabase accetta `gte` e `ilike`.
Ultimo risultato (02/12/2026): browser V18 39 ok, V17 17 ok, V16 34 ok, V15 21 ok, V14 13 ok, V13 29 ok.

## V19 – `tests/browser/test_v19.py`
Voci Mappa, Home, Amici; in Mappa la scheda del pin toccato nel pannello (uno alla volta) senza aprire la finestra; posti con stato live nascosti; paese in grande e via in piccolo;
Home (vicine, zone seguite e mie) e Amici (ovunque) dalla più recente; SOS nel pallino rosso Urgenti; tocco su una domanda = mappa sul pin + domanda aperta;
SOS chiuso da chi l'ha creato fuori da mappa ed elenchi e nello storico; dalla Mappa l'intestazione apre Home. Con `--shots` salva le schermate in /tmp/v19shots.
`test_v16.py`: "toccando il pannello si apre" accetta anche il pannello a tutta altezza (dalla Mappa si apre Home).
Ultimo risultato (03/12/2026): browser V19 38 ok, V18 39 ok, V17 17 ok, V16 34 ok, V15 21 ok, V14 12 ok, V13 29 ok.

## V20 – `tests/sql/v20_test.sql` e `tests/browser/test_v20.py`
SOS segnato risolto da un altro utente (riquadro "Confermi?", "Non ancora" salvato, chiusura da sola dopo 2 ore, nello storico; due segnalazioni non bastano; domande normali come prima);
ricerca di una zona = mappa puntata con cerchio e scheda breve; avvisi a 500 m; risposta con un luogo (testo conservato, dati al database, posto toccabile);
ricerca con # senza TomTom e parole chiave; "Era lì" legato alla zona (max 2 km). Con `--shots` salva le schermate in /tmp/v20shots.
Aggiornati: test_v17 ("Era lì" da 800 m in una zona di 5 km ora c'è; da 2,6 km no), test_v18 (la ricerca mostra prima la scheda breve, "Scheda" apre quella completa), test_v19 (versione).
Finto Supabase: reazioni con data e risposte con luogo. Il test SQL va lanciato dopo `supabase/16_v20_sos_luogo_avvisi.sql`.
Ultimo risultato (04/12/2026): browser V20 46 ok, V19 38 ok, V18 40 ok, V17 18 ok, V16 34 ok, V15 21 ok, V14 12 ok, V13 29 ok. SQL V20 da eseguire dopo la migrazione.

## V21 – `tests/sql/v21_test.sql` e `tests/browser/test_v21.py`
Tipo del pin obbligatorio e a scelta singola (Domanda, Notizia, SOS), categorie facoltative e multiple con ordine per tipo, «Smarriti»;
bug del 04/12 (SOS con Traffico riaperto come Notizia con «SOS e smarriti»); pallino Urgenti dal tipo SOS; vecchi SOS letti come SOS;
novità della tendina della Mappa aperte lì sotto; interruttore Traffico live sulla Mappa; Home e Amici come pagine-elenco senza mappa con ricerca
(Home: pin di chi non conosci, prima vicini e recenti poi con più voti; Amici: amici e i loro pin); posizione agli amici non più chiesta al primo accesso.
Aggiornati: test_v13 e test_v16 (l'interruttore della posizione è nascosto al primo accesso e nel consenso: le prove lo accendono da codice),
test_v16 (categorie facoltative: senza categoria si pubblica; da Home si torna con la voce Mappa), test_v19 (Home senza pin di amici e miei; voce Traffico),
test_v20 (versione). Corretto tests/sql/v20_test.sql: il punto 3 leggeva l'avviso agli amici del nuovo post invece di quello "non ancora risolto".
Finto Supabase: create_post salva tipo e categorie come il database. Con `--shots` salva le schermate in /tmp/v21shots.
Ultimo risultato (07/12/2026): SQL V20 7 OK e SQL V21 9 OK (prova a secco annullata sul database vero); browser V21 45 ok, V20 46 ok, V19 38 ok,
V18 40 ok, V17 18 ok, V16 34 ok, V15 21 ok, V14 12 ok, V13 29 ok.

## V22/V23 – `tests/browser/test_v23.py`
Barra Mappa/Feed/Amici/Gruppi/Profilo, campanella con contatore, Feed senza i miei pin, Amici, Urgenti come scorciatoia, pin solo amici
(SOS sempre pubblici), I miei pin nel Profilo, filtro dei fix GPS; V23: riassunto della Mappa sotto il titolo e Urgenti non coperto da «Chiedi».
I test V13–V21 cercano la vecchia interfaccia (voci Home/Amici in alto, avatar in alto) e non valgono più per questa versione.
Con `--shots` salva le schermate in /tmp/v23shots.
Ultimo risultato (09/12/2026): browser V23 36 ok, 0 no.

## V24 – `tests/browser/test_v24.py` e `tests/sql/v24_test.sql`
Richieste di Giovanni del 10/12: segnalini piccoli e colorati per tipo, cerchio solo al tocco, la mia posizione sopra i pin, i miei pin fuori dalla Mappa
(tranne gli SOS), nome del posto sulla mappa, tendina senza «Sei qui» e novità, freccia che alza/riduce; pallini per tipo entro 15 km con filtro e «Tutte»,
«+ Chiedi», puntatore che apre Chiedi; Feed e Amici con gli stessi pallini e «Filtra»; nessuna categoria di partenza né dal testo; SOS chiuso da chi l'ha creato
o da 3 «risolto», rinnovo (anche dopo la scadenza, entro 12 ore); tasto Chatroom. Il finto Supabase accetta `renew_sos`.
SQL: categoria 'generico', soglia dei 3 «risolto» e «Non ancora», avviso di chiusura, rinnovo (solo chi l'ha creato, dall'ultima ora a 12 ore dopo, non se chiuso),
avviso di rinnovo una volta sola, lavoro programmato. Provato su una copia locale dello schema (PostgreSQL 16 con le tabelle e funzioni minime), non sul database vero.
`test_v23.py` controlla ancora il pallino «Urgenti» e il tasto grande «Chiedi», tolti in V24: le sue prove su quei punti non valgono più.
Ultimo risultato (10/12/2026): browser V24 52 ok; SQL V24 13 OK (copia locale).

