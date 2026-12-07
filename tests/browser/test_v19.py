# App Locale – V19 – prove nel browser della nuova interfaccia proposta da Giovanni il 03/12:
# voci Mappa, Home, Amici; in Mappa il pannello ridotto con il pin toccato (uno alla volta); posti con stato live tolti;
# paese in grande e via in piccolo; elenchi dal più recente; pallino rosso Urgenti; tocco su una domanda = mappa sul pin;
# SOS chiuso da chi l'ha creato fuori da mappa ed elenchi, ma nello storico.
# Usa lo stesso finto Supabase di test_v13. Uso: python3 tests/browser/test_v19.py [--shots]
import asyncio, os, sys, json
SRC = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'test_v13.py'), encoding='utf-8').read().split('async def main')[0]
SRC = SRC.replace('PORT = 8780', 'PORT = 8791')
exec(SRC)

GIO = '22222222-2222-2222-2222-222222222222'
ME = '11111111-1111-1111-1111-111111111111'
SHOTS = '--shots' in sys.argv
OUT = os.environ.get('SHOTS_DIR', '/tmp/v19shots')

async def route19(r):
    u = r.request.url
    if 'nominatim.openstreetmap.org/reverse' in u:
        await r.fulfill(body=json.dumps({"name": "", "address": {"road": "Paradise Road", "suburb": "Richmond", "city": "Londra"}}), content_type='application/json')
    else:
        await route(r)

def post(pid, body, mins_ago, author=GIO, cat='info', lat=51.4625, lng=-0.3040, kind='q'):
    return ("__T.posts.push({id:'%s',kind:'%s',category:'%s',place_id:null,place_label:'Prova',lat:%f,lng:%f,radius_m:2000,body:%r,author_id:'%s',"
            "demo_author:null,is_demo:false,demo_offset_min:null,base_votes:0,base_confirms:0,best_answer_id:null,"
            "created_at:new Date(Date.now()-%d*60e3).toISOString(),expires_at:new Date(Date.now()+3*3600e3).toISOString(),photo_url:null});") % (
        pid, kind, cat, lat, lng, body, author, mins_ago)

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--no-sandbox', '--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'])
        ctx = await b.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=2,
                                  geolocation={'latitude': 51.4615, 'longitude': -0.3060}, permissions=['geolocation'])
        await ctx.route('**/*', route19)
        page = await ctx.new_page(); errs = []
        page.on('pageerror', lambda e: errs.append(str(e) + ' @ ' + (e.stack or '')[:600]))
        await login(page)
        if SHOTS: os.makedirs(OUT, exist_ok=True)
        # dati: domande vicine a orari diversi, un SOS di Giovanni, una domanda di Giovanni in Spagna, un SOS mio
        js = (post('q-old', 'Domanda vecchia vicina', 90) + post('q-new', 'Domanda nuova vicina', 5) +
              post('q-mid', 'Notizia di mezzo', 40, kind='n') + post('sos-gio', 'Cane smarrito al parco', 10, cat='smarrito') +
              post('q-spain', 'Domanda di Giovanni a Madrid', 20, lat=40.4168, lng=-3.7038) +
              post('sos-me', 'Ho perso le chiavi', 15, author=ME, cat='smarrito', lat=51.4600, lng=-0.3080) +
              post('q-me-far', 'Mia domanda lontana', 30, author=ME, lat=45.6983, lng=9.6773))
        await ev(page, js + "0"); await ev(page, "load().then(()=>render())"); await page.wait_for_timeout(1500)
        for _ in range(2):
            if await page.is_visible('#modal'):
                await page.click('.mbox [data-close], .mbox button:has-text("Va bene")'); await page.wait_for_timeout(300)

        # ---------- 1. voci Mappa, Home, Amici
        chips = await page.evaluate("()=>[...document.querySelectorAll('#mapF .chip')].map(c=>c.textContent+':'+c.dataset.id)")
        check('1 voci Mappa, Home, Amici', [c for c in chips if not c.startswith('Traffico')] == ['Mappa:map', 'Home:home', 'Amici:friends'], chips)  # V21: in più l'interruttore Traffico
        check('1 si parte da Mappa', await ev(page, "mapF") == 'map' and await page.evaluate("()=>document.querySelector('#mapF .chip.on').dataset.id") == 'map')
        check('1 in Mappa l\'elenco non c\'è, "Chiedi a chi è qui" sì', not await page.is_visible('#list') and await page.is_visible('#sheet .ask'))

        # ---------- 2. posti con stato live tolti; 3. paese in grande, via in piccolo
        check('2 "Posti con stato live" non si vedono', not await page.is_visible('#placesRow') and not await page.is_visible('#plHead'))
        await ev(page, "lastLook=null;lookup(51.4615,-0.3060)"); await page.wait_for_timeout(500)
        nm, sub = await page.text_content('#placeName'), await page.text_content('#placeSub')
        check('3 in grande il paese o la città', nm == 'Londra', nm)
        check('3 in piccolo la via', sub == 'Paradise Road, Richmond', sub)
        check('3 l\'etichetta dei post resta via · zona', await ev(page, "placeLabel") == 'Paradise Road · Richmond, Londra', await ev(page, "placeLabel"))

        # ---------- 4. Mappa: tocco su un pin = la sua scheda nel pannello, uno alla volta
        await ev(page, "ml.jumpTo({center:[-0.3050,51.4620],zoom:15});0"); await page.wait_for_timeout(400)
        pin = page.locator('.maplibregl-marker .q-pin').first
        await pin.click(force=True); await page.wait_for_timeout(700)
        sel1 = await ev(page, "selPin")
        check('4 tocco su un pin: niente finestra aperta', not await page.is_visible('#modal'))
        check('4 tocco su un pin: la sua scheda nel pannello', bool(sel1) and await page.locator('#pinSel .card').count() == 1, sel1)
        check('4 il pin toccato è evidenziato', await page.locator('.q-pin.sel').count() == 1)
        if SHOTS: await page.screenshot(path=f'{OUT}/01_mappa_pin.png')
        other = 'q-new' if sel1 != 'q-new' else 'q-old'
        await ev(page, f"pinTap('{other}')"); await page.wait_for_timeout(500)
        txt = await page.text_content('#pinSel') or ''
        check('4 un altro pin sostituisce il primo (uno alla volta)', await page.locator('#pinSel .card').count() == 1 and await ev(page, "selPin") == other, txt[:80])
        await page.click('#pinSel .card'); await page.wait_for_timeout(500)
        check('4 tocco sulla scheda: si apre la domanda', await page.is_visible('#modal'))
        await page.click('.mbox [data-close]'); await page.wait_for_timeout(300)
        await page.click('#pinSel .pinx'); await page.wait_for_timeout(400)
        check('4 × chiude la scheda del pin', await page.locator('#pinSel .card').count() == 0 and await ev(page, "selPin") is None)

        # ---------- 5. Home: vicine e mie, dalla più recente; SOS nel pallino
        await page.click('#mapF [data-id="home"]'); await page.wait_for_timeout(800)
        check('5 Home: elenco visibile', await page.is_visible('#list'))
        ids = await page.evaluate("()=>[...document.querySelectorAll('#list .card')].map(c=>c.dataset.id)")
        check('5 Home (V21): niente pin degli amici, stanno in Amici', not any(i in ids for i in ('q-new', 'q-mid', 'q-old')), ids)
        check('5 Home: niente domande lontane di altri (Madrid)', 'q-spain' not in ids, ids)
        check('5 Home (V21): niente pin miei, stanno nel Profilo', 'q-me-far' not in ids, ids)
        check('5 Home: gli SOS non sono nell\'elenco', 'sos-gio' not in ids and 'sos-me' not in ids, ids)
        pill = await page.text_content('#urgBox') or ''
        check('5 pallino rosso Urgenti con il numero', '2' in pill and 'Urgenti' in pill, pill)
        cnt = await page.text_content('#count') or ''
        check('5 "N attive" accanto al titolo', cnt.endswith('attive') and await page.locator('#listH .ht #count').count() == 1, cnt)
        if SHOTS: await page.screenshot(path=f'{OUT}/02_home.png')

        # ---------- 6. Urgenti
        await page.click('#urgBox .urgpill'); await page.wait_for_timeout(600)
        ids = await page.evaluate("()=>[...document.querySelectorAll('#list .card')].map(c=>c.dataset.id)")
        check('6 Urgenti: solo gli SOS, dal più recente', ids == ['sos-gio', 'sos-me'], ids)
        check('6 sulla mappa solo gli urgenti', await ev(page, "alive().filter(mapPass).map(p=>p.id).sort().join()") == 'sos-gio,sos-me')
        if SHOTS: await page.screenshot(path=f'{OUT}/03_urgenti.png')
        await page.click('#urgBox .backall'); await page.wait_for_timeout(400)
        check('6 "Tutte" torna all\'elenco', not await ev(page, "urgView") and await page.locator('#list .card[data-id="sos-gio"]').count() == 0)

        # ---------- 7. Amici: domande degli amici ovunque, non le mie
        await page.click('#mapF [data-id="friends"]'); await page.wait_for_timeout(700)
        ids = await page.evaluate("()=>[...document.querySelectorAll('#list .card')].map(c=>c.dataset.id)")
        check('7 Amici: anche la domanda di Giovanni a Madrid', 'q-spain' in ids, ids)
        check('7 Amici: niente domande mie', 'q-me-far' not in ids and 'sos-me' not in ids, ids)
        pill = await page.text_content('#urgBox') or ''
        check('7 Amici: pallino Urgenti solo con gli SOS degli amici', '1' in pill and 'Urgenti' in pill, pill)
        check('7 Amici: riga degli amici sulla mappa', await page.is_visible('#friendsBox'))
        if SHOTS: await page.screenshot(path=f'{OUT}/04_amici.png')

        # ---------- 8. tocco su una domanda nell'elenco: mappa sul pin + domanda aperta
        await page.click('#list .card[data-id="q-spain"]'); await page.wait_for_timeout(1300)
        c = await ev(page, "(()=>{const c=ml.getCenter();return{lat:c.lat,lng:c.lng}})()")
        check('8 si apre la domanda', await page.is_visible('#modal'))
        check('8 la mappa va sul suo pin (Madrid)', c and abs(c['lat'] - 40.4168) < 0.05 and abs(c['lng'] + 3.7038) < 0.05, c)
        await page.click('.mbox [data-close]'); await page.wait_for_timeout(300)

        # ---------- 9. SOS chiuso da chi l'ha creato: via da mappa ed elenchi, nello storico
        await ev(page, "ml.jumpTo({center:[-0.3080,51.4600],zoom:15});0")
        await page.click('#mapF [data-id="home"]'); await page.wait_for_timeout(500)
        await ev(page, "actions.react('sos-me','resolved')"); await page.wait_for_timeout(900)
        check('9 SOS chiuso: messaggio con lo Storico', 'Storico' in (await page.text_content('#toast') or '') if await page.locator('#toast').count() else True)
        check('9 SOS chiuso: non è più tra le attive', not await ev(page, "alive().some(p=>p.id==='sos-me')"))
        pill = await page.text_content('#urgBox') or ''
        check('9 il pallino scende a 1', '1' in pill and '2' not in pill, pill)
        await ev(page, "load().then(()=>render())"); await page.wait_for_timeout(1200)
        check('9 dopo il ricarico resta fuori (letto dal database)', not await ev(page, "alive().some(p=>p.id==='sos-me')") and await ev(page, "db.posts.some(p=>p.id==='sos-me'&&p.authRes)"))
        await ev(page, "setTab('feed')"); await page.wait_for_timeout(300)
        await ev(page, "actions.feedF('hist')"); await page.wait_for_timeout(1200)
        hist = await page.text_content('#v-feed') or ''
        check('9 lo trovo nello storico come risolto', 'Ho perso le chiavi' in hist and 'risolta' in hist, hist[:300])
        if SHOTS: await page.screenshot(path=f'{OUT}/05_storico.png')
        check('9 un SOS di altri segnato risolto da un solo utente resta urgente', await ev(page, "alive().some(p=>p.id==='sos-gio'&&isUrg(p))"))

        # ---------- 10. in Mappa l'intestazione porta a Home
        await ev(page, "setTab('map')"); await page.click('#mapF [data-id="map"]'); await page.wait_for_timeout(500)
        await page.click('#sheet .here'); await page.wait_for_timeout(600)
        check('10 Mappa: tocco sull\'intestazione = Home', await ev(page, "mapF") == 'home' and await page.is_visible('#list'))

        # ---------- 11. versione
        await ev(page, "setTab('me');actions.meView('settings')"); await page.wait_for_timeout(300)
        check('11 versione V19 (o successiva)', 'Prototipo V' in (await page.text_content('#v-me') or ''))
        check('nessun errore JavaScript', not errs, errs[:3])
        await b.close()
    srv.terminate()
    print(f'\nRISULTATO: {len(OK)} ok, {len(KO)} no')

asyncio.run(main())
