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
