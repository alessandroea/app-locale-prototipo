# App Locale – V13 – prove mirate nel browser (sicurezza e privacy).
# Avvia la pagina con un finto Supabase (fake-supabase.js) e servizi finti, poi controlla i 12 punti della review.
# Uso: python3 tests/browser/test_v13.py   (serve Playwright e Chrome; TOOLS = cartella con node_modules di maplibre)
import asyncio, json, os, subprocess, sys, time
from playwright.async_api import async_playwright

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
TOOLS = os.environ.get('TOOLS', '/home/claude/tools/web')
PORT = 8780
BASE = f'http://localhost:{PORT}/index.html'
srv = subprocess.Popen(['python3', '-m', 'http.server', str(PORT), '--directory', REPO], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
time.sleep(0.8)

STYLE = json.dumps({"version": 8, "sources": {}, "layers": [{"id": "bg", "type": "background", "paint": {"background-color": "#e9e5dc"}}]})
MODE = {'perche': 'errori', 'webcams': 'errore'}
SVC = []          # chiamate a servizi
ACCOUNT = []      # chiamate alla funzione account

def why_body():
    if MODE['perche'] == '429':
        return 429, json.dumps({"error": "troppe richieste, riprova tra un minuto"})
    return 200, json.dumps({"traffico": {"attiva": True, "errore": "TomTom 503", "incidenti": []},
                            "webcam": {"attiva": True, "webcams": []}, "meteo": None, "scioperi": None,
                            "tfl": None, "errori": ["traffico", "meteo", "tfl"], "ora": "x"})

async def route(r):
    u = r.request.url
    if 'supabase-js' in u: await r.fulfill(path=os.path.join(HERE, 'fake-supabase.js'), content_type='application/javascript')
    elif 'maplibre-gl.js' in u: await r.fulfill(path=f'{TOOLS}/ml5/node_modules/maplibre-gl/dist/maplibre-gl.js', content_type='application/javascript')
    elif 'maplibre-gl.css' in u: await r.fulfill(path=f'{TOOLS}/ml5/node_modules/maplibre-gl/dist/maplibre-gl.css', content_type='text/css')
    elif 'tiles.openfreemap.org/styles' in u: await r.fulfill(body=STYLE, content_type='application/json')
    elif '/storage/v1/object/public/' in u: await r.fulfill(path=f'{TOOLS}/gio.jpg', content_type='image/jpeg')
    elif '/functions/v1/account' in u:
        ACCOUNT.append((r.request.method, r.request.post_data, r.request.headers.get('authorization', '')))
        await r.fulfill(body=json.dumps({"eliminato": True, "foto": 2}), content_type='application/json')
    elif '/functions/v1/servizi' in u:
        SVC.append(u)
        if 'a=perche' in u:
            st, body = why_body(); await r.fulfill(status=st, body=body, content_type='application/json')
        elif 'a=webcams' in u: await r.fulfill(body=json.dumps({"attiva": True, "errore": "Windy 500", "webcams": []}), content_type='application/json')
        elif 'a=colonnine' in u: await r.fulfill(body=json.dumps({"attiva": True, "ora": "2026-11-29T10:05:00Z", "colonnine": [{"id": "e1", "nome": "Believ", "lat": 51.463, "lng": -0.305, "ind": "Paradise Road", "d": 256, "kw": 50, "tot": 4, "lib": 2, "occ": 2, "noto": True}]}), content_type='application/json')
        else: await r.fulfill(status=204, body='')
    elif u.startswith(f'http://localhost:{PORT}'): await r.continue_()
    else: await r.fulfill(status=404, body='')

OK, KO = [], []
def check(name, cond, extra=''):
    (OK if cond else KO).append(name)
    print(('OK  ' if cond else 'NO  ') + name + (f'  [{extra}]' if extra and not cond else ''))

async def ev(page, code):
    # le variabili dell'app sono dentro un blocco: le raggiungo con window.__app (attivo solo su localhost)
    return await page.evaluate('''c=>{const s=document.createElement('script');
      s.textContent='try{window.__r=window.__app('+JSON.stringify(c)+');window.__e=null}catch(e){window.__e=String(e)}';
      document.head.appendChild(s);s.remove();if(window.__e)throw new Error(window.__e);
      const r=window.__r;if(r==null||typeof r==='function'||typeof r.then==='function')return null;const j=JSON.stringify(r);return j===undefined?null:JSON.parse(j)}''', code)

async def calls(page, f):
    return await ev(page, f'__calls.filter({f})')

async def login(page):
    await page.goto(BASE); await page.wait_for_timeout(900)
    await page.fill('#aEmail', 'alessandro@example.com'); await page.fill('#aPass', 'segreta1'); await page.click('#aSubmit'); await page.wait_for_timeout(1500)
    if await page.is_visible('#sName'):
        await page.fill('#sName', 'Ale'); await page.wait_for_timeout(600)
        if await page.is_visible('#sPrivacy'):  # V16: informativa da accettare e posizione da accendere a mano
            await page.check('#sPrivacy')
            await page.evaluate("document.getElementById('sShare').click()")  # V21: l'interruttore non si vede più al primo accesso; le prove della posizione lo accendono comunque
        await page.click('#sSave'); await page.wait_for_timeout(2200)
    for _ in range(2):
        if await page.is_visible('#modal'):
            await page.click('.mbox [data-close], .mbox button:has-text("Va bene")'); await page.wait_for_timeout(300)

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--no-sandbox', '--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'])
        ctx = await b.new_context(viewport={'width': 390, 'height': 844}, geolocation={'latitude': 51.4615, 'longitude': -0.3060}, permissions=['geolocation'])
        await ctx.route('**/*', route)
        page = await ctx.new_page(); errs = []
        page.on('pageerror', lambda e: errs.append(str(e)))
        await login(page)
        await ev(page, "db.blocked.push('22222222-2222-2222-2222-222222222222');db.follow.push('aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa','vecchio-id');migrated=false;migrateLocal()")
        await page.wait_for_timeout(1500)

        # 1. colore e foto profilo non possono iniettare codice
        await ev(page, "setTab('me')"); await page.wait_for_timeout(600)
        html = await ev(page, "av('33333333-3333-3333-3333-333333333333')")
        check('1 colore profilo malevolo neutralizzato', 'onerror' not in html and '#6b7785' in html and 'javascript:' not in html, html)
        check('1 nessuno script eseguito', not await ev(page, 'window.__xss||0'))
        check('1 foto di Giovanni (archivio) ancora mostrata', '<img' in await ev(page, "av('22222222-2222-2222-2222-222222222222')"))

        # migrazione dal telefono al database
        T = await ev(page, '({b:__T.user_blocks, f:__T.post_follows, lb:db.blocked, lf:db.follow})')
        check('3 blocchi locali spostati nel database', any(x['blocked'].startswith('2222') for x in T['b']) and not T['lb'], T)
        check('8 "Segui" locali spostati nel database', any(x['post_id'] == 'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa' for x in T['f']) and not T['lf'], T)
        await ev(page, "__T.user_blocks=[]"); await ev(page, "reloadSoon()"); await page.wait_for_timeout(1300)

        # 2. spegnere la posizione: un solo passaggio
        before = len(await calls(page, "c=>c.rpc==='stop_sharing_location'"))
        await ev(page, "actions.shareToggle()"); await page.wait_for_timeout(1200)
        upd = await calls(page, "c=>c.table==='profiles'&&c.op==='update'&&c.row&&c.row.share_location===false")
        stop = len(await calls(page, "c=>c.rpc==='stop_sharing_location'")) - before
        mine = await ev(page, "__T.locations.filter(l=>l.user_id===myId).length")
        check('2 posizione spenta con un solo aggiornamento, senza seconda chiamata', len(upd) == 1 and stop == 0 and mine == 0, (len(upd), stop, mine))
        await ev(page, "actions.shareToggle()"); await page.wait_for_timeout(1200)

        # 5. modalità prova isolata
        n0 = len(await calls(page, "c=>c.rpc==='share_location'||c.rpc==='set_alert_position'"))
        await ev(page, "actions.sim()"); await page.wait_for_timeout(300)
        await ev(page, "setMe(51.50,-0.12,15,true);lastShare=null;lastAlert=null;maybeShare(true)"); await page.wait_for_timeout(400)
        n1 = len(await calls(page, "c=>c.rpc==='share_location'||c.rpc==='set_alert_position'"))
        check('5 in modalità prova la posizione finta non va né agli amici né agli avvisi', n1 == n0, (n0, n1))
        await ev(page, "openThread('p-gio')"); await page.wait_for_timeout(500)
        await page.fill('#ansText', 'Risposta in prova'); await page.click('[data-act="sendAns"]'); await page.wait_for_timeout(900)
        ans = (await calls(page, "c=>c.rpc==='add_answer'"))[-1]['args']
        check('5 la risposta usa la posizione GPS vera, non quella finta', abs(ans['p_lat'] - 51.4615) < 0.001, ans)
        await ev(page, "closeModal();actions.sim()"); await page.wait_for_timeout(500)
        last = (await calls(page, "c=>c.rpc==='share_location'"))[-1]['args']
        check('5 tornando al GPS la posizione vera viene rimandata', abs(last['p_lat'] - 51.4615) < 0.001, last)

        # 4. segnalazione vera
        await ev(page, "openThread('aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa')"); await page.wait_for_timeout(500)
        await page.click('.mbox [data-act="moreT"]'); await page.wait_for_timeout(150)  # V18: Segnala è nel menu ⋯
        await page.click('.mbox [data-act="flag"][data-id="post"]'); await page.wait_for_timeout(300)
        await page.click('[data-act="flagSend"]'); await page.wait_for_timeout(200)
        check('4 senza motivo non parte', not await calls(page, "c=>c.rpc==='report_content'"))
        await page.click('.flagwhy[data-id="falso"]'); await page.fill('#flagNote', 'Non è vero'); await page.click('[data-act="flagSend"]'); await page.wait_for_timeout(500)
        rc = await calls(page, "c=>c.rpc==='report_content'")
        check('4 segnalazione salvata nel database con motivo e nota', rc and rc[-1]['args'] == {'p_type': 'post', 'p_id': 'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa', 'p_reason': 'falso', 'p_note': 'Non è vero'}, rc)

        # 3. blocco nel database
        await ev(page, "openProfile('22222222-2222-2222-2222-222222222222')"); await page.wait_for_timeout(500)
        await page.click('.mbox [data-act="block"]'); await page.wait_for_timeout(1300)
        ins = await ev(page, "__T.user_blocks")
        hidden = await ev(page, "!db.posts.some(p=>p.id==='p-gio')")
        check('3 blocco salvato nel database e contenuti nascosti', len(ins) == 1 and ins[0]['blocked'].startswith('2222') and hidden, (ins, hidden))
        await ev(page, "closeModal();setTab('me');actions.meView('settings')"); await page.wait_for_timeout(400)  # V18: in Impostazioni
        await page.click('[data-act="blockedList"]'); await page.wait_for_timeout(300)
        check('3 elenco utenti bloccati con Sblocca', await page.locator('.mbox [data-act="unblock"]').count() == 1)
        await page.click('.mbox [data-act="unblock"]'); await page.wait_for_timeout(1300)
        check('3 sblocco rimuove dal database', await ev(page, "__T.user_blocks.length") == 0 and await ev(page, "db.posts.some(p=>p.id==='p-gio')"))
        await ev(page, "closeModal()")

        # 8. Segui nel database
        # V15: chi ha già risposto segue già la discussione; per provare "Segui" tolgo le mie risposte di prova
        await ev(page, "__T.post_follows=[];__T.answers=__T.answers.filter(a=>a.author_id!=='11111111-1111-1111-1111-111111111111'||a.post_id!=='p-gio');reloadSoon()"); await page.wait_for_timeout(1300)
        await ev(page, "openThread('p-gio')"); await page.wait_for_timeout(400)
        await page.click('.mbox [data-act="follow"]'); await page.wait_for_timeout(1300)
        check('8 "Segui" salvato nel database e letto dopo il ricaricamento', await ev(page, "__T.post_follows.some(f=>f.post_id==='p-gio')&&db.posts.find(p=>p.id==='p-gio').follow"))
        await ev(page, "closeModal()")

        # 4. moderazione per gli amministratori
        await ev(page, "setTab('me');actions.meView('settings')"); await page.wait_for_timeout(500)
        check('4 sezione Moderazione con la segnalazione aperta', await page.locator('[data-act="modRemove"]').count() >= 1)
        await page.click('[data-act="modRemove"]'); await page.wait_for_timeout(1300)
        mr = await calls(page, "c=>c.rpc==='moderate_report'")
        check('4 Rimuovi chiama moderate_report', mr and mr[-1]['args'] == {'p_id': 'r1', 'p_action': 'rimuovi'}, mr)

        # 11. servizi esterni: errore diverso da "niente"
        await ev(page, "openWhy(51.4613,-0.3063,'Richmond Green')"); await page.wait_for_timeout(1500)
        txt = await page.text_content('.mbox')
        check('11 Perché?: traffico in errore = "Non disponibile", non "nessun incidente"', 'servizio del traffico non risponde' in txt and 'Nessun incidente' not in txt, txt[:300])
        check('11 Perché?: meteo in errore segnalato', 'Meteo adesso' in txt and 'Non disponibile adesso.' in txt)
        check('11 Perché?: niente "nessun motivo" quando le fonti non rispondono', 'Alcune fonti non rispondono adesso: traffico, meteo, TfL' in txt, ' '.join(txt.split())[:300])
        MODE['perche'] = '429'
        await ev(page, "closeModal();openWhy(51.47,-0.31,'Kew')"); await page.wait_for_timeout(1500)
        txt = await page.text_content('.mbox')
        check('12 troppe richieste: messaggio chiaro', 'Troppe richieste' in txt, ' '.join(txt.split())[:400])
        await ev(page, "closeModal()")
        await ev(page, "PREF.cams=true;loadCams(true)"); await page.wait_for_timeout(800)
        check('11 webcam in errore: avviso, non "nessuna webcam"', 'non disponibili' in (await page.text_content('#toast')), await page.text_content('#toast'))
        # V16: colonnine elettriche tolte (decisione del 29/11): lo strato non c'è più
        await ev(page, "PREF.cams=false;openLayers()"); await page.wait_for_timeout(300)
        check('11 colonnine tolte dai livelli della mappa', 'Colonnine' not in (await page.text_content('.mbox')))
        await ev(page, "closeModal()")

        # 9. uscendo il telefono smette di ricevere le notifiche
        await ev(page, """PushManager.prototype.getSubscription=async()=>({endpoint:'https://push.example/abc',unsubscribe:async()=>{window.__unsub=1;return true}})""")
        await ev(page, "actions.logout()"); await page.wait_for_timeout(300)
        # la pagina si ricarica: le chiamate fatte prima sono nel registro della pagina vecchia, quindi controllo dal finto database ricaricato
        await page.wait_for_timeout(1200)
        check('9 dopo "Esci" si torna alla schermata di accesso', await page.is_visible('#aEmail'))
        print('ERRORI JS:', errs[:5])
        check('nessun errore JavaScript', not errs, errs[:3])

        # 9 (verifica precisa) e 6: nuova pagina, intercetto prima che si ricarichi
        page2 = await ctx.new_page(); errs2 = []; page2.on('pageerror', lambda e: errs2.append(str(e)))
        await login(page2)
        await ev(page2, """PushManager.prototype.getSubscription=async()=>({endpoint:'https://push.example/abc',unsubscribe:async()=>{sessionStorage.setItem('unsub','1');return true}});
          sb.auth.signOut=async()=>{sessionStorage.setItem('out',String(__calls.filter(c=>c.table==='push_subscriptions'&&c.op==='delete').length));return{}}""")
        await ev(page2, "logoutAll()"); await page2.wait_for_timeout(1500)
        st = await page2.evaluate("[sessionStorage.getItem('out'),sessionStorage.getItem('unsub')]")
        check('9 "Esci" toglie il telefono dalle notifiche prima di uscire', st == ['1', '1'], st)
        await login(page2)

        # 6. elimina account
        await ev(page2, "setTab('me');actions.meView('settings')"); await page2.wait_for_timeout(400)
        await page2.click('[data-act="delAccount"]'); await page2.wait_for_timeout(300)
        await page2.fill('#delConf', 'no'); await page2.click('[data-act="delAccountOk"]'); await page2.wait_for_timeout(300)
        check('6 senza scrivere ELIMINA non elimina', not ACCOUNT)
        await page2.fill('#delConf', 'elimina'); await page2.click('[data-act="delAccountOk"]'); await page2.wait_for_timeout(1200)
        check('6 elimina account chiama la funzione con conferma e accesso', ACCOUNT and ACCOUNT[0][0] == 'POST' and '"ELIMINA"' in (ACCOUNT[0][1] or '') and ACCOUNT[0][2].startswith('Bearer '), ACCOUNT)
        check('nessun errore JavaScript (2)', not errs2, errs2[:3])
        await b.close()

try:
    asyncio.run(main())
finally:
    srv.terminate()
print(f'\nRISULTATO: {len(OK)} ok, {len(KO)} no')
sys.exit(1 if KO else 0)
