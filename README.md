# App Locale – prototipo

Prototipo web dell'app basata sulla posizione di Alessandro e Giovanni.

**Ultima: V24 – richieste di Giovanni dopo la prova di V23 (10/12)**
Database: `supabase/19_v24_categorie_sos.sql` (compatibile con la V23; senza, la V24 funziona ma il rinnovo degli SOS resta nascosto). Verifica con `tests/sql/v24_test.sql`.
- **Mappa, pulizia**: segnalini più piccoli (28 px), colore per tipo (domande blu, notizie verdi, SOS rossi) e forma (? ! SOS); il cerchio della zona si vede solo sul pin toccato; la tua posizione sta sempre sopra i pin (bug: lo z-index finiva sul contenitore comune e un pin vicino la copriva); i tuoi pin non sono sulla tua Mappa ma in Profilo > I miei pin, tranne i tuoi SOS (per chiuderli e rinnovarli).
- **Nome del posto** sulla mappa, in alto al centro, fuori dalla tendina. Tolti dalla tendina l'invito «Sei qui: puoi rispondere tu» e le novità: di base ci sono solo il titolo, i pallini e «+ Chiedi».
- **Freccia della tendina**: verso l'alto la alza (pin scelto per intero, oppure l'elenco di quello che è contato), verso il basso la riduce. Non porta più al Feed, nemmeno tirando su la tendina.
- **Pallini per tipo**: «3 domande» (blu), «2 notizie» (verde), «1 SOS» (rosso), contati entro **15 km** (prima 3 km), senza i tuoi pin tranne i tuoi SOS. Il tocco filtra la Mappa su quel tipo e compare **Tutte**; si resta sempre in Mappa.
- **Chiedi**: tolto il tasto grande in fondo; c'è «+ Chiedi» accanto al titolo. Il **puntatore** centra la mappa su di te e apre «Chiedi a chi è qui».
- **Feed e Amici** uniformati: in alto Tutte · domande · notizie · SOS (stesso filtro), le categorie sotto **Filtra**. «Urgenti» diventa **SOS** ovunque.
- **Categorie**: nessuna categoria di partenza (un pin senza categoria non diventa più «Servizi e info» e non mostra nulla; nel database si salva «generico», mai mostrato) e tolta la categoria proposta dal testo.
- **SOS**: lo chiude chi l'ha creato; si chiude da solo solo quando **3 persone** dicono «risolto» (poi 10: `SOS_CLOSE_N` nell'app e `sos_close_n()` nel database). Niente più chiusura dopo 2 ore. «Non ancora» azzera il conteggio.
- **Rinnovo degli SOS**: un'ora prima della scadenza chi l'ha creato riceve un avviso (anche push, lavoro programmato ogni 5 minuti) e nella domanda e in Profilo trova «Rinnova per N ore» (stessa durata della pubblicazione, da adesso, anche più volte). Se non lo fa il pin scompare alla scadenza ma resta nel database: entro 12 ore lo può far ricomparire con risposte e conferme.
- **Discussioni (chatpin)**: tasto sotto la campanella in Mappa; per ora una schermata «In arrivo». La struttura decisa da Giovanni il 10/12 alle 16:48 (Passo 6, sotto-passi 6a–6d) è per la prossima versione.
- Prove: `tests/browser/test_v24.py` (52 OK), `tests/sql/v24_test.sql` (13 OK su una copia locale dello schema). V23 archiviata in /v23/.

V23 – V22 di Giovanni (Feed unico, campanella, pin solo amici, I miei pin) + ritocchi della Mappa (09/12)
Database: `supabase/18_v22_pin_solo_amici.sql` (eseguito sul database vero il 09/12, compatibile con la V21).
- **Barra in basso**: Mappa, Feed, Amici, Gruppi, Profilo (avatar tondo stile Instagram). Tolti l'avatar in alto a destra e le voci Mappa/Home/Amici in alto; in alto restano Traffico (solo in Mappa) e la **campanella**.
- **Campanella** al posto di Attività: il contatore conta gli avvisi arrivati dopo l'ultimo tocco e si azzera toccandola; nell'elenco un avviso diventa letto solo quando lo apri. «Segna tutti come letti» resta.
- **Feed** (ex Home): pin di sconosciuti, amici e SOS, dal più recente, SOS col bollino rosso; i tuoi pin non ci sono. **Amici**: elenco amici e tutti i loro pin. **Profilo**: sezione «I miei pin».
- **Urgenti**: pallino rosso in Mappa, Feed e Amici, scorciatoia che mostra solo gli SOS.
- **Pin solo amici**: nella pagina di pubblicazione icona amici in alto a destra (vuota = tutti, piena = solo amici). Gli SOS sono sempre pubblici. Le regole stanno nel database (lettura, avvisi di zona e vicinanza).
- **GPS**: un fix grossolano e lontano (IP/VPN) non sposta più il punto.
- **V23 (ritocchi della Mappa)**: il riassunto «cose qui intorno · urgenti · amici live» sta subito sotto il titolo, così il pallino Urgenti si vede anche col pannello ridotto (prima finiva sotto «Chiedi a chi è qui»); il pannello ridotto è un po' più alto quando ci sono novità, per non coprire «Rispondi».
- Prove: `tests/browser/test_v23.py` (36 OK). V21 archiviata in /v21/.

V21 – tipo e categorie del pin, Urgenti dal tipo SOS, Home e Amici come elenchi, Traffico sulla Mappa (07/12)
Database: `supabase/17_v21_tipo_categorie.sql` (compatibile con la V20), verifica con `tests/sql/v21_test.sql`.
- **Bug corretto**: un pin creato come SOS con categoria Traffico, riaperto, risultava Notizia con «SOS e smarriti» (l'app mandava ogni SOS come notizia con quella categoria e buttava via la scelta). Ora tipo e categorie restano quelli scelti.
- **Nuovo pin**: in alto il **tipo**, obbligatorio e uno solo (Domanda, Notizia, SOS); sotto le **categorie**, facoltative e anche più di una. «SOS e smarriti» diventa «Smarriti». L'ordine delle categorie cambia con il tipo (SOS: Emergenza, Smarriti, Traffico…; Notizia: Eventi, Servizi e info…; Domanda: Traffico, Trasporti…). La categoria proposta dal testo resta, toccabile. Scegliere SOS imposta 5 km e 48 ore ma non tocca le categorie.
- **Urgenti**: il pallino rosso conta solo il **tipo SOS** (una notizia con Emergenza resta rossa sulla mappa ma non va nel pallino). In Home il pallino raccoglie tutti gli SOS della zona, anche di amici e tuoi. I vecchi SOS sono passati al tipo SOS.
- **Mappa**: nella tendina compaiono le novità qui intorno (ultime 3 ore, al massimo 2): un tocco apre la scheda lì sotto e centra la mappa, senza passare da Home. Interruttore **Traffico** accanto a Mappa, Home, Amici (spento di base).
- **Home e Amici** sono pagine-elenco senza mappa e senza la tua posizione, con la ricerca in alto. **Amici**: i tuoi amici (tocco = profilo) e i loro pin dal più recente; la ricerca trova amici e pin. **Home**: pin di persone che non conosci (non amici, non tuoi) entro 20 km o nelle zone seguite; prima quelli vicini (5 km) e recenti (6 ore), poi quelli con più conferme, voti Utile e risposte.
- **Posizione agli amici**: non si chiede più al primo accesso né nel consenso; resta facoltativa e spenta di base in Impostazioni.
- Prove: `tests/browser/test_v21.py` (45 OK); V13-V20 ripassate (aggiornati test_v13, v16, v19, v20; vedi tests/README.md). V20 archiviata in /v20/.

V20 – SOS risolto da altri, ricerca sulla mappa, luoghi nelle risposte, # e "Era lì" (04/12)
- **SOS segnato Risolto da un altro utente**: chi l'ha creato riceve l'avviso "dice che il tuo SOS è risolto. Confermi?" (anche se ha silenziato la discussione) e nella domanda trova "✓ Sì, è risolto" e "Non ancora". Chi guarda vede "aspettiamo la conferma di …" e il tag "Risolto? In attesa". Se chi l'ha creato non risponde, dopo 2 ore l'SOS si chiude da solo e va nello Storico. "Non ancora" ferma l'orologio e avvisa chi l'aveva segnato risolto. Per gli SOS non bastano più due "Risolto" qualsiasi; per le altre domande resta come prima.
- **Ricerca di un posto o di una zona**: la mappa va lì con il cerchio del raggio (5 km per un paese o una città, 1,5 km per un posto) e i pin presenti, e nel pannello compare una scheda breve con quante conversazioni ci sono, "Chiedi a chi è lì", "Segui" e "Scheda" (la scheda completa di prima). × la toglie.
- **Avvisi**: raggio di partenza 500 m (prima 1 km; i profili ancora al vecchio valore passano a 500 m). In Impostazioni è scritto che vale solo per gli avvisi: mappa ed elenco mostrano tutto.
- **Risposta con un luogo**: sotto la risposta "📍 Aggiungi un posto (es. dove andare)" apre la stessa ricerca dei posti (TomTom dopo una pausa) e poi torna alla risposta con il testo già scritto. Nella risposta il posto si tocca e apre la mappa lì, con i pin intorno.
- **Parole chiave e #**: ogni domanda ha parole chiave ricavate da #parole scritte, giochi e attività (poker, burraco…) e parole della categoria, toccabili. Scrivendo "#pok" nella ricerca escono subito domande, notizie ed eventi con quella parola, senza chiamare TomTom; anche senza # il pin esce dopo poche lettere. Mentre scrivi una domanda: "Si troverà anche cercando #…".
- **"Era lì"**: legato alla zona della domanda, al massimo 2 km (500 m → 500 m, 2 km → 2 km, 5 e 20 km → 2 km). È solo un contrassegno.
- Prove: `tests/browser/test_v20.py` (46 OK); V13-V19 ripassate (test_v17 e test_v18 aggiornati per "Era lì" e per la ricerca sulla mappa). V19 archiviata in /v19/.

V19 – Mappa, Home, Amici (proposta di Giovanni del 03/12)
- In alto, sotto la ricerca, le voci (nomi provvisori) **Mappa, Home, Amici** al posto di Tutto, Urgenti, Amici.
- **Mappa**: il pannello resta ridotto con "Chiedi a chi è qui". Toccando un pin sulla mappa, la sua scheda compare nel pannello, un pin alla volta (× o un tocco sulla mappa vuota la chiude; un tocco sulla scheda apre la domanda). Toccando l'intestazione o tirando su il pannello si passa a Home.
- **Home**: domande e notizie entro 20 km, delle zone che segui e le tue, dalla più recente. **Amici**: domande e notizie degli amici, ovunque, dalla più recente, con gli amici sulla mappa.
- **Urgenti**: SOS ed emergenze non risolti non stanno più nell'elenco ma in un pallino rosso "Urgenti" con il numero, a destra del titolo, sia in Home sia in Amici; "N attive" è accanto al titolo. Toccando il pallino si vedono solo gli urgenti (anche sulla mappa); "Tutte" torna indietro.
- Toccando una domanda nell'elenco la mappa va sul suo pin e si apre la domanda (idea del 02/12).
- Un SOS (o un'emergenza) segnato Risolto da chi l'ha creato esce dalla mappa e dagli elenchi e compare nello Storico (prima restava con il bollino grigio). Se lo segna un altro utente non cambia nulla per ora.
- Intestazione del luogo: il paese o la città in grande, la via in piccolo. "Posti con stato live" tolti per ora (il codice resta).
- Prove: `tests/browser/test_v19.py` (38 OK); V13-V18 ripassate (test_v16 aggiornato: dalla Mappa l'intestazione apre Home). V18 archiviata in /v18/.

V18 – correzioni dal test esterno del 02/12
- Pin fermi sul posto quando si fa zoom (prima si spostavano: lo stile dei pin vinceva sul posizionamento della mappa).
- Toccando un amico la mappa va davvero da lui (prima il movimento si interrompeva).
- "Chiedi a chi è qui" senza GPS: si sceglie prima il posto (ricerca o "Tocca un punto sulla mappa"), poi si scrive la domanda.
- Ricerca unica: in un solo elenco posti nell'app, posti nel mondo (TomTom mentre scrivi, dopo una breve pausa; OpenStreetMap solo toccando Cerca), domande attive e storico. Un tocco sul posto apre la sua scheda.
- Scheda del posto: "Chiedi a chi è lì" e "Segui questa zona" in alto, ben visibili.
- Discussione: Utile, Segui, Confermo e Risolto restano in vista; Condividi, Perché?, Volantino QR e Segnala sono nel menu "⋯ Altro".
- Profilo più corto (foto, punti, amici, persone) e schermata Impostazioni separata (posizione, privacy, notifiche, mappa, zone, moderazione, account).
- Non disturbare, Modalità anonima e Accedi con Apple: visibili ma disattivati, con "In arrivo".
- Contenuti di esempio nascosti di base; si vedono accendendo "Modalità dimostrativa" in Impostazioni.
- Tolte dall'interfaccia le istruzioni da sviluppatore (chiavi TomTom/Windy, README): ora "non disponibile al momento".
- Storico: chip "Storico" nel feed e risultati nella ricerca con le domande chiuse o scadute degli ultimi 30 giorni, con data, risposte e "Era lì"; in sola lettura, con "Chiedi di nuovo qui".
- Prove: `tests/browser/test_v18.py` (39 OK); V13-V17 ripassate (aggiornate per Impostazioni e menu ⋯). V17 archiviata in /v17/.

V17 – menzioni, raggi nuovi, "Era lì" a 500 m, domande che aspettano te
- Menzioni con @nomeutente in domande, notizie, risposte e messaggi dei gruppi. Mentre scrivi "@" l'app suggerisce chi partecipa alla discussione e gli amici (i più vicini al posto per primi); chiunque altro solo scrivendo il nome utente esatto. Sotto le risposte c'è "Rispondi a @nome". I nomi taggati sono evidenziati e aprono il profilo.
- Il database avvisa chi è taggato ("ti ha menzionato"), anche se ha silenziato la discussione; al massimo 5 menzioni per messaggio; niente avvisi tra persone bloccate; nei gruppi solo ai membri; un solo avviso per persona e messaggio.
- Raggio della domanda: 500 m, 2 km, 5 km (consigliato, scelto in partenza), 20 km (proposta provvisoria di Giovanni del 01/12).
- Bollino "Era lì" solo entro 500 m dal posto, qualunque sia il raggio; chi risponde vede prima se avrà il bollino.
- "Sei qui: puoi rispondere tu": con l'app aperta, arrivando entro 500 m da una domanda a cui nessuno sul posto ha ancora risposto compare un invito nel pannello (una volta per domanda).
- Database: `supabase/15_v17_menzioni.sql`. Prove: `tests/sql/v17_menzioni_test.sql` (7 OK), `tests/browser/test_v17.py` (17 OK); V13-V16 ripassate. V16 archiviata in /v16/.

V16 – correzioni dopo le prove a Gorlago, pilota e grafica più fluida** (basta unire il ramo v16-correzioni-pilota; la parte nel database è già attiva)
- Notifiche: dopo "Esci" e un nuovo accesso si riattivano da sole se il telefono ha già dato il permesso (non se le hai spente tu dal Profilo).
- Pin che non comparivano (test #44): su iPhone, con l'app in secondo piano, il tempo reale si ferma. Ora l'app ricarica le novità quando torna in primo piano, quando torna la rete e quando la connessione in tempo reale riparte, più un controllo ogni 2 minuti. I pin nuovi compaiono con un piccolo rimbalzo.
- Categoria: nessuna scelta di partenza (prima "Servizi e info"); l'app ne propone una dal testo ("festa" → Eventi) e chiede di sceglierla.
- Distanze: l'avviso dice "a circa X m da dove eri" (posizione per gli avvisi, arrotondata); in Attività accanto c'è "ora sei a X m", lo stesso numero della mappa.
- Colonnine elettriche tolte (decisione del 29/11).
- Ricerca dentro domande e notizie (testo, posto, categoria; senza accenti né apostrofi: "sant andrea", "evento gorlago").
- Utile, Confermo, Risolto, Segui e "Segna tutti come letti" cambiano subito sullo schermo senza ricaricare la pagina; se il database rifiuta tornano com'erano. Le finestre non lampeggiano e non tornano in cima quando arrivano aggiornamenti; "Aggiorno…" compare solo se il caricamento è lento.
- Privacy: informativa (privacy.html, bozza da verificare, manca l'email di contatto); consenso all'iscrizione; chi era già iscritto conferma una volta. La posizione per gli amici parte spenta e si accende solo con un gesto (GDPR); il database salva la data del consenso e non salva posizioni senza consenso.
- Filtro delle parole nel database (post, risposte, gruppi, nomi): elenco modificabile nella tabella banned_words.
- Schermata iniziale: pannello ridotto con "Cosa succede intorno a me" e un riassunto (cose qui intorno, urgenti, ultima arrivata, amici live); si apre toccandolo o trascinandolo. La mappa segue la tua posizione sopra il pannello finché non la sposti; ⊕ la fa ripartire.
- Posizione non disponibile: scheda con istruzioni diverse per permesso negato e GPS che non risponde, più Riprova, Scegli sulla mappa e Cerca un posto; la mappa parte dall'ultima posizione nota.
- Attività: avvisi "Nuovi" (pallino blu, sfondo evidenziato) e "Già visti" (senza pallino).
- Foto profilo aperta in un cerchio sopra la scheda; nuove foto profilo a 640 px.
- Grafica: transizioni morbide tra le sezioni, spostamenti della mappa animati, animazioni ridotte se il telefono lo chiede.
- Database: `supabase/14_v16_privacy_filtro_distanze.sql`. Prove: `tests/sql/v16_test.sql` (10 OK), `tests/browser/test_v16.py` (34 OK); V13, V14, V15 ripassate. V15 archiviata in /v15/.

V15 – correzioni dopo la review di V14 (commit 20d267f)
V14 – rifinitura grafica (contiene anche V13)
- Niente più sfarfallio: le foto profilo, la lista e i segni sulla mappa si ridisegnano solo se cambiano (prima venivano ricreati a ogni aggiornamento del GPS, cosa notata da Giovanni nel test in auto).
- In movimento la mappa si aggiorna solo dopo 25 m o 20 secondi, così resta leggibile.
- Doppio tocco su Utile, Invia e simili: parte una sola richiesta e non compare più il messaggio tecnico del database.
- I pannelli si chiudono con un'animazione breve; i pulsanti rispondono al tocco; lo scheletro di caricamento pulsa invece di allargarsi.
- Il permesso di posizione viene chiesto dopo l'accesso, una volta sola (prima anche sulla schermata di accesso).
- La foto profilo di una persona si apre grande toccandola.
- Schede delle domande più compatte (nome e posto sulla stessa colonna).
- Prove: tests/browser/test_v14.py.

V13 – sicurezza e privacy (dopo la review del commit 86b91a7; grafica e funzioni invariate)
- Colore e foto profilo: il database accetta solo un colore `#RRGGBB` e foto del nostro archivio; l'app li ricontrolla prima di mostrarli (niente codice nascosto nel profilo).
- Posizione: spegnere l'interruttore cancella subito la posizione nello stesso passaggio (trigger nel database); il database rifiuta posizioni nuove se l'interruttore è spento e mostra la posizione solo a chi è amico e non bloccato.
- Blocchi veri nel database: chi è bloccato non vede dove sei, non può chiederti l'amicizia, non ti manda avvisi; tu non vedi i suoi contenuti. Elenco "Utenti bloccati" con Sblocca. I blocchi salvati sul telefono vengono spostati nel database.
- Segnalazioni vere: motivo + nota, arrivano agli amministratori (tabella `app_admins`) con un avviso; nel Profilo degli amministratori c'è "Moderazione" con Rimuovi / Ignora. Segnala anche nei gruppi e sul profilo di una persona.
- Modalità prova: la posizione finta resta sul telefono (non va agli amici né agli avvisi); le risposte usano la distanza dal GPS vero.
- Foto: quando si cancella un contenuto la sua foto viene tolta dallo spazio pubblico; ogni 30 minuti si puliscono anche le foto caricate e mai usate. "Elimina il mio account" nel Profilo cancella profilo, contenuti, foto e posizione.
- Gruppi: una risposta deve stare nello stesso gruppo del messaggio a cui risponde.
- "Segui" una conversazione è nel database: avvisi per ogni nuova risposta, su tutti i telefoni.
- "Esci" toglie anche questo telefono dalle notifiche push.
- Meno dati caricati (risposte e voti degli ultimi 3 giorni, 60 avvisi, 300 messaggi dei gruppi, sostituiti in V15 dalle pagine per gruppo; le posizioni degli amici si aggiornano da sole senza ricaricare tutto).
- Servizi esterni: "Perché?" distingue "nessun problema" da "fonte non disponibile"; webcam rinnovate ogni 8 minuti (i link Windy scadono); colonnine con l'ora dell'aggiornamento e rinnovo ogni 3 minuti.
- Funzione `servizi` solo per i membri, con limite per persona (600 tessere del traffico e 60 richieste al minuto): protegge le quote gratuite di TomTom e Windy.
- Prove: `tests/` (vedi `tests/README.md`).

V12:
- Quanto ci metti adesso: in "Perché?", nei posti, nelle ricerche e nelle colonnine, tempo in auto col traffico di adesso (con i minuti persi in coda) e a piedi (TomTom Routing).
- Ricerca migliorata con TomTom: categorie, telefono, sito e "aperto ora / chiude alle"; se TomTom non risponde si usa OpenStreetMap.
- Livello "Dove arrivo in 10/15/30 minuti": l'area raggiungibile in auto da dove sei, col traffico di adesso.
- Livello "Colonnine elettriche": prese libere adesso (verde) o tutte occupate (rossa).
- Corretto lo stile delle tessere del traffico (V11 usava uno stile che TomTom rifiuta con lo spessore delle strade).

V11:
- Mappa nuova (MapLibre + OpenFreeMap, gratis e senza chiave): vista 3D con edifici in rilievo, stile scuro di notte, pin che "respirano" e si spengono man mano che invecchiano. Pulsante Livelli (icona a strati) per 3D, traffico, webcam, riavvolgi e modalità prova.
- Perché?: da un posto, una ricerca o una conversazione, l'app raccoglie da sola i possibili motivi: incidenti e code (TomTom), scioperi dei trasporti in Italia (dati del Ministero ripubblicati da onData), metro di Londra (TfL), meteo adesso (Open-Meteo), la webcam più vicina (Windy) e cosa dice la community.
- Traffico dal vivo sulla mappa (TomTom) e webcam pubbliche (Windy) come livelli da accendere.
- Riavvolgi 24 ore: slider e riproduzione per rivedere cosa è successo in zona.
- SOS: nuovo tipo per animali smarriti, oggetti persi e richieste di aiuto (avvisa entro 5 km per 48 ore) con volantino A4 con QR da stampare o condividere.

**Per accendere traffico e webcam (una volta sola):** crea le chiavi gratuite su https://developer.tomtom.com e https://api.windy.com/keys, poi in Supabase → SQL Editor esegui:
```sql
select vault.create_secret('CHIAVE_TOMTOM', 'tomtom_key');
select vault.create_secret('CHIAVE_WINDY', 'windy_key');
```
Le chiavi restano nel database: le usa solo la funzione `servizi` e non finiscono nel codice pubblico.

V10:
- Avvisi a chi è in zona: quando arriva una domanda o notizia, la notifica va a chi è vicino (entro il raggio scelto da chi chiede e da chi riceve), a chi segue quella zona e agli amici; non più a tutti. Il database tiene solo la zona di ognuno (~100 m) in una tabella che nessuno può leggere; si spegne da Profilo → Notifiche.
- Foto nelle risposte: chi è sul posto risponde con la prova.
- Zone seguite (fino a 10): casa, lavoro, il tuo paese; dal Profilo o dalla ricerca ("Segui questa zona"). Cerchi tratteggiati sulla mappa e filtro "Le mie zone" nel feed.
- Gruppi veri nel database: crea, unisciti, discussioni e risposte con foto, avvisi ai membri, chi crea il gruppo può togliere i messaggi. Tre gruppi di partenza.

V09:
- Posizione per gli amici accesa di default (è il senso dell'app): si spegne in un tocco da Profilo → "Posizione per gli amici", e al benvenuto c'è già l'interruttore. Precisione esatta o zona ~1 km. Si aggiorna da sola mentre l'app è aperta.
- Foto nelle domande e notizie (ridotta a 1280 px prima del caricamento, bucket `post-photos`).
- Pulsante "Condividi" in ogni conversazione: link che apre direttamente quella domanda.
- Filtri rapidi sulla mappa: Tutto, Urgenti, Amici.

V08:
- Profilo di ogni persona apribile toccando foto o nome (statistiche, amicizia, domande attive).
- Posizione condivisa con gli amici: solo se la attivi tu, solo con gli amici, con precisione (esatta o zona ~1 km) e durata (1 ora, 8 ore, finché la spegni). Pin degli amici sulla mappa e fila "Amici sulla mappa"; live se aggiornata negli ultimi 5 minuti, altrimenti ultima posizione.
- Usabilità: pannello in basso che scorre tutto insieme e si allarga, risposta fissa in fondo alla conversazione, ricerca delle persone.
- Benvenuto: nome vuoto e nome utente suggerito dalla parte prima della @.

V07:
- Al primo accesso ognuno sceglie nome e nome utente unico (@nome), con controllo in tempo reale; foto facoltativa. Nome e nome utente si cambiano dal Profilo.
- Registrazione aperta ai tester (interruttore `open_signup` in `app_settings`).

V06:
- Nuova grafica: mappa a tutto schermo, barra di ricerca, pin "a segnale" colorati per urgenza che pulsano quando la notizia è fresca, tema scuro automatico, barra laterale su computer e iPad.
- Foto profilo (ritagliata e ridotta prima del caricamento) e nome modificabile.
- "Confermo" e "Risolto" su domande e notizie, con avviso a chi le ha pubblicate; un post è risolto se lo dice l'autore o almeno due persone.
- Urgenza dalla categoria: rosso emergenza, giallo viabilità e servizi, verde vita locale; filtro "Urgenti" nel feed.
- Scadenza fino a 48 ore; nuova icona dell'app.

V05: ricerca dei posti nel mondo, amicizie, avvisi e notifiche push (su iPhone: Condividi → "Aggiungi alla schermata Home", poi Profilo → Notifiche sul telefono → Attiva).

Prova: https://alessandroea.github.io/app-locale-prototipo/
Versioni precedenti: [/v13/](https://alessandroea.github.io/app-locale-prototipo/v13/) · [/v12/](https://alessandroea.github.io/app-locale-prototipo/v12/) · [/v11/](https://alessandroea.github.io/app-locale-prototipo/v11/) · [/v10/](https://alessandroea.github.io/app-locale-prototipo/v10/) · [/v09/](https://alessandroea.github.io/app-locale-prototipo/v09/) · [/v08/](https://alessandroea.github.io/app-locale-prototipo/v08/) · [/v07/](https://alessandroea.github.io/app-locale-prototipo/v07/) · [/v06/](https://alessandroea.github.io/app-locale-prototipo/v06/) · [/v05/](https://alessandroea.github.io/app-locale-prototipo/v05/) · [/v04/](https://alessandroea.github.io/app-locale-prototipo/v04/) · [/v03/](https://alessandroea.github.io/app-locale-prototipo/v03/)

## Database (Supabase)

- Progetto `app-locale` nell'organizzazione "Local Intelligence", regione Francoforte (UE), piano gratuito.
- `supabase/01_schema.sql`: tabelle, PostGIS, regole di accesso (RLS) e funzioni.
- `supabase/02_seed_demo.sql`: membri ammessi e dati di esempio di V03 (Richmond).
- `supabase/03_v05_amici_notifiche.sql`: amicizie, avvisi, telefoni per le push, trigger.
- `supabase/04_v06_foto_conferme.sql`: foto profilo (bucket avatars), Confermo/Risolto, avvisi relativi.
- `supabase/05_registrazione_aperta.sql`: registrazione aperta con interruttore.
- `supabase/06_v07_nome_utente.sql`: nome utente unico.
- `supabase/07_v08_posizione_amici.sql`: posizione condivisa solo con gli amici, statistiche del profilo.
- `supabase/08_v09_posizione_default.sql`: posizione per gli amici accesa di default, spegnibile dal profilo.
- `supabase/09_v09_foto_post.sql`: foto nelle domande e notizie (bucket `post-photos`).
- `supabase/10_v10_zone_gruppi.sql`: avvisi a chi è in zona, zone seguite, foto nelle risposte, gruppi.
- `supabase/11_v13_sicurezza_privacy.sql`: controlli su colore e foto profilo, revoca della posizione, blocchi, segnalazioni e moderazione, vincolo dei gruppi, "Segui", coda di pulizia delle foto, limite di richieste.
- `supabase/12_v13_pulizia_programmata.sql`: pulizia delle foto ogni 30 minuti (pg_cron).
- `supabase/functions/servizi/index.ts` (V11–V13): ponte verso TomTom (traffico, incidenti, ricerca, percorsi, area raggiungibile, colonnine), Windy, Open-Meteo, scioperi MIT/onData e TfL. Da V13 solo per i membri e con limite per persona.
- `supabase/functions/account`: "Elimina il mio account" (foto e utente; il resto si cancella a cascata).
- `supabase/functions/pulizia`: toglie le foto non più usate; la lancia solo il database.
- Amministratori (ricevono le segnalazioni): `insert into public.app_admins (user_id) values ('<id utente>');`
- `supabase/functions/send-push`: funzione che manda le notifiche push; le chiavi VAPID sono nel Vault di Supabase.
- Possono entrare solo le email nella tabella `members`. Per aggiungere una persona:
  `insert into public.members (email, name, color) values ('email@esempio.com', 'Nome', '#8e4ec6');`
- Privacy: le coordinate di un post libero sono arrotondate a ~100 m; di chi risponde si salva solo la distanza dal posto.
- La chiave nel codice è quella pubblica (publishable): i dati sono protetti dalle regole RLS.
