# App Locale – V21 – prove nel browser dei punti del 04-05/12 (osservazioni di Giovanni su V19):
# 1 bug: SOS con categoria Traffico riaperto come Notizia con «SOS e smarriti»; 2 tipo obbligatorio (Domanda, Notizia, SOS),
# categorie facoltative e multiple, ordine per tipo, «Smarriti»; 3 pallino Urgenti dal tipo SOS; 4 novità della tendina della Mappa
# aperte lì sotto; 5 Traffico live sulla Mappa; 6 Home e Amici come pagine-elenco senza mappa, con ricerca; 7 posizione agli amici
# non più chiesta al primo accesso. Usa lo stesso finto Supabase di test_v13. Uso: python3 tests/browser/test_v21.py [--shots]
import asyncio, os, sys, json
SRC = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'test_v13.py'), encoding='utf-8').read().split('async def main')[0]
SRC = SRC.replace('PORT = 8780', 'PORT = 8793')
exec(SRC)

GIO = '22222222-2222-2222-2222-222222222222'
ME = '11111111-1111-1111-1111-111111111111'
EVIL = '33333333-3333-3333-3333-333333333333'
SHOTS = '--shots' in sys.argv
OUT = os.environ.get('SHOTS_DIR', '/tmp/v21shots')

async def route21(r):
    u = r.request.url
    if 'nominatim.openstreetmap.org/reverse' in u:
        await r.fulfill(body=json.dumps({"name": "", "address": {"road": "Paradise Road", "suburb": "Richmond", "city": "Londra"}}), content_type='application/json')
    elif '/functions/v1/servizi' in u and 'a=tile' in u:
        await r.fulfill(status=204, body='')
    else:
        await route(r)

def post(pid, body, mins_ago, author=GIO, cat='info', cats=None, lat=51.4625, lng=-0.3040, kind='q', votes=0):
    c = 'null' if cats is None else json.dumps(cats)
    return ("__T.posts.push({id:'%s',kind:'%s',category:'%s',categories:%s,place_id:null,place_label:'Prova',lat:%f,lng:%f,radius_m:2000,body:%r,author_id:'%s',"
            "demo_author:null,is_demo:false,demo_offset_min:null,base_votes:%d,base_confirms:0,best_answer_id:null,"
            "created_at:new Date(Date.now()-%d*60e3).toISOString(),expires_at:new Date(Date.now()+30*3600e3).toISOString(),photo_url:null});") % (
        pid, kind, cat, c, lat, lng, body, author, votes, mins_ago)

async def close_modal(page):
    if await page.is_visible('#modal'):
        await ev(page, "closeModal()"); await page.wait_for_timeout(250)

async def ids_in_list(page):
    return await page.evaluate("()=>[...document.querySelectorAll('#list .card')].map(c=>c.dataset.id)")

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--no-sandbox', '--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'])
        ctx = await b.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=2,
                                  geolocation={'latitude': 51.4615, 'longitude': -0.3060}, permissions=['geolocation'])
        await ctx.route('**/*', route21)
        page = await ctx.new_page(); errs = []
        page.on('pageerror', lambda e: errs.append(str(e) + ' @ ' + (e.stack or '')[:600]))
        # ---------- 7. primo accesso: niente interruttore della posizione per gli amici
        await page.goto(BASE); await page.wait_for_timeout(900)
        await page.fill('#aEmail', 'alessandro@example.com'); await page.fill('#aPass', 'segreta1'); await page.click('#aSubmit'); await page.wait_for_timeout(1500)
        if await page.is_visible('#sName'):
            check('7 primo accesso: la posizione per gli amici non si chiede più', not await page.is_visible('#sShare'))
            await page.fill('#sName', 'Ale'); await page.wait_for_timeout(600)
            if await page.is_visible('#sPrivacy'): await page.check('#sPrivacy')
            await page.click('#sSave'); await page.wait_for_timeout(2200)
        for _ in range(2):
            if await page.is_visible('#modal'):
                await page.click('.mbox [data-close], .mbox button:has-text("Va bene")'); await page.wait_for_timeout(300)
        if SHOTS: os.makedirs(OUT, exist_ok=True)

        js = (post('sos-old', 'Cane smarrito al parco (vecchio SOS)', 50, cat='smarrito', kind='n') +
              post('n-emer', 'Incidente sulla strada', 25, cat='emergenza', kind='n') +
              post('q-fresh', 'Coda alla posta?', 8, author=EVIL, cats=['info']) +
              post('q-pop', 'Dove si mangia bene?', 600, author=EVIL, cats=['cibo'], votes=7) +
              post('q-calm', 'Il mercato è aperto oggi?', 500, author=EVIL, cats=['info'], votes=1) +
              post('q-far', 'Domanda di uno sconosciuto a Madrid', 20, author=EVIL, lat=40.4168, lng=-3.7038) +
              post('q-gio', 'Domanda di Giovanni qui vicino', 12) +
              post('q-mine', 'Mia domanda vicina', 30, author=ME))
        await ev(page, js + "0"); await ev(page, "load().then(()=>render())"); await page.wait_for_timeout(1500)
        await close_modal(page)

        # ---------- 2. modulo del nuovo pin
        await ev(page, "openAsk(null,'')"); await page.wait_for_timeout(400)
        types = await page.evaluate("()=>[...document.querySelectorAll('#askForm [data-name=\"type\"] button')].map(b=>b.dataset.v+':'+b.textContent+':'+(b.classList.contains('on')?'True':'False'))")
        check('2 tipo a scelta singola: Domanda, Notizia, SOS (Domanda già scelta)', types == ['q:Domanda:True', 'n:Notizia:False', 's:SOS:False'], types)
        labels = await page.evaluate("()=>[...document.querySelectorAll('#catChips .chip')].map(b=>b.dataset.v)")
        check('2 ordine delle categorie per Domanda (Traffico per prima)', labels[:3] == ['traffico', 'trasporti', 'info'], labels)
        names = await page.text_content('#catChips') or ''
        check('2 «Smarriti» al posto di «SOS e smarriti»', 'Smarriti' in names and 'SOS e smarriti' not in names, names)
        await page.click('#askForm [data-name="type"] [data-v="s"]'); await page.wait_for_timeout(200)
        labels = await page.evaluate("()=>[...document.querySelectorAll('#catChips .chip')].map(b=>b.dataset.v)")
        check('2 ordine per SOS (Emergenza, Smarriti, Traffico…)', labels[:3] == ['emergenza', 'smarriti', 'traffico'], labels)
        on = await page.evaluate("()=>[...document.querySelectorAll('#catChips .chip.on')].map(b=>b.dataset.v)")
        check('2 scegliere SOS non sceglie categorie da solo', on == [], on)
        await page.fill('#askText', 'Coda ferma in A4 da mezz\'ora, serve aiuto?'); await page.wait_for_timeout(200)
        on = await page.evaluate("()=>[...document.querySelectorAll('#catChips .chip.on')].map(b=>b.dataset.v)")
        check('2 categoria proposta dal testo (Traffico), toccabile', on == ['traffico'], on)
        await page.click('#catChips [data-v="trasporti"]'); await page.wait_for_timeout(150)
        on = await page.evaluate("()=>[...document.querySelectorAll('#catChips .chip.on')].map(b=>b.dataset.v)")
        check('2 categorie multiple', sorted(on) == ['traffico', 'trasporti'], on)
        await page.click('#catChips [data-v="trasporti"]'); await page.wait_for_timeout(150)
        on = await page.evaluate("()=>[...document.querySelectorAll('#catChips .chip.on')].map(b=>b.dataset.v)")
        check('2 un secondo tocco toglie la categoria', on == ['traffico'], on)
        await page.click('#askForm [data-name="type"] [data-v="n"]'); await page.wait_for_timeout(150)
        await page.click('#askForm [data-name="type"] [data-v="s"]'); await page.wait_for_timeout(150)
        on = await page.evaluate("()=>[...document.querySelectorAll('#catChips .chip.on')].map(b=>b.dataset.v)")
        check('2 cambiare tipo non cancella le categorie scelte', on == ['traffico'], on)
        if SHOTS: await page.screenshot(path=f'{OUT}/01_nuovo_pin.png')
        await page.click('#askForm .pri'); await page.wait_for_timeout(900)
        last = await page.evaluate("(__calls.filter(c=>c.rpc==='create_post').pop()||{}).args||null")
        check('1 SOS con Traffico inviato come tipo SOS con la categoria Traffico', last and last['p_kind'] == 's' and last['p_categories'] == ['traffico'], last)
        await close_modal(page)
        await ev(page, "load().then(()=>render())"); await page.wait_for_timeout(1000)
        nid = await ev(page, "db.posts.find(p=>p.text.startsWith('Coda ferma in A4')).id")
        await ev(page, f"openThread('{nid}')"); await page.wait_for_timeout(400)
        tags = await page.evaluate("()=>[...document.querySelectorAll('.mbox .facts .tag')].map(t=>t.textContent.trim())")
        check('1 riaperto: SOS con Traffico (non Notizia con «SOS e smarriti»)', tags[:2] == ['SOS', 'Traffico'] and 'Notizia' not in tags, tags)
        check('1 l\'SOS nuovo ha il volantino con QR', await page.locator('.mbox .sosbtn').count() == 1)
        await close_modal(page)
        await ev(page, "openThread('sos-old')"); await page.wait_for_timeout(300)
        tags = await page.evaluate("()=>[...document.querySelectorAll('.mbox .facts .tag')].map(t=>t.textContent.trim())")
        check('1 i vecchi SOS (notizia con «smarrito») si vedono come SOS', tags[:1] == ['SOS'], tags)
        await close_modal(page)
        # notizia con due categorie
        await ev(page, "openAsk(null,'')"); await page.wait_for_timeout(300)
        await page.click('#askForm [data-name="type"] [data-v="n"]'); await page.wait_for_timeout(150)
        labels = await page.evaluate("()=>[...document.querySelectorAll('#catChips .chip')].map(b=>b.dataset.v)")
        check('2 ordine per Notizia (Eventi per prima)', labels[:2] == ['eventi', 'info'], labels)
        await page.fill('#askText', 'Mercatino in piazza fino alle 18'); await page.wait_for_timeout(200)
        await page.click('#catChips [data-v="cibo"]'); await page.wait_for_timeout(100)
        on = await page.evaluate("()=>[...document.querySelectorAll('#catChips .chip.on')].map(b=>b.dataset.v)")
        await page.click('#askForm .pri'); await page.wait_for_timeout(800)
        last = await page.evaluate("(__calls.filter(c=>c.rpc==='create_post').pop()||{}).args||null")
        check('2 notizia con più categorie (proposta dal testo + scelta a mano)', last and last['p_kind'] == 'n' and 'cibo' in last['p_categories'] and len(last['p_categories']) == len(on), [last, on])
        await close_modal(page)
        await ev(page, "load().then(()=>render())"); await page.wait_for_timeout(1000)

        # ---------- 3. pallino Urgenti dal tipo SOS
        check('3 notizia con categoria Emergenza: non è urgente', not await ev(page, "isUrg(db.posts.find(p=>p.id==='n-emer'))"))
        check('3 SOS (anche vecchio) è urgente', await ev(page, "isUrg(db.posts.find(p=>p.id==='sos-old'))") and await ev(page, f"isUrg(db.posts.find(p=>p.id==='{nid}'))"))
        check('3 la notizia con Emergenza resta rossa sulla mappa', await ev(page, "urgOf(db.posts.find(p=>p.id==='n-emer'))") == 'alert')

        # ---------- 4. Mappa: novità nella tendina, aperte lì sotto
        await ev(page, "actions.mapF('map')"); await page.wait_for_timeout(600)
        rows = await page.locator('#newPins button').count()
        check('4 in Mappa le novità vicine stanno nella tendina', rows >= 1, rows)
        if SHOTS: await page.screenshot(path=f'{OUT}/02_mappa_novita.png')
        first = await page.get_attribute('#newPins button', 'data-id')
        await page.click('#newPins button'); await page.wait_for_timeout(700)
        check('4 il tocco apre la scheda lì sotto, restando sulla Mappa', await ev(page, "mapF") == 'map' and await ev(page, "selPin") == first and await page.locator('#pinSel .card').count() == 1)
        check('4 niente finestra a tutto schermo e niente Home', not await page.is_visible('#modal') and not await ev(page, "document.body.classList.contains('pg')"))
        if SHOTS: await page.screenshot(path=f'{OUT}/03_mappa_scheda.png')
        await page.click('#pinSel .pinx'); await page.wait_for_timeout(400)

        # ---------- 5. Traffico live sulla Mappa
        check('5 interruttore Traffico visibile in Mappa', await page.is_visible('#trfChip'))
        t0 = await ev(page, "!!PREF.traffic")
        await page.click('#trfChip'); await page.wait_for_timeout(400)
        check('5 un tocco accende il traffico live', await ev(page, "!!PREF.traffic") != t0 and (await page.get_attribute('#trfChip', 'aria-checked')) == ('true' if not t0 else 'false'))
        if SHOTS: await page.screenshot(path=f'{OUT}/04_traffico.png')
        await page.click('#trfChip'); await page.wait_for_timeout(300)
        check('5 un altro tocco lo spegne', await ev(page, "!!PREF.traffic") == t0)

        # ---------- 6. Home e Amici: pagine-elenco senza mappa, con ricerca
        await page.click('#mapF [data-id="home"]'); await page.wait_for_timeout(700)
        check('6 Home: pagina senza mappa (niente barra di ricerca dei posti né la mia posizione)', await ev(page, "document.body.classList.contains('pg')") and not await page.is_visible('.top .searchbar') and not await page.is_visible('#sheet .here'))
        check('6 Home: niente interruttore Traffico', not await page.is_visible('#trfChip'))
        check('6 Home: ricerca in alto', await page.is_visible('#pgQ'))
        ids = await ids_in_list(page)
        check('6 Home: pin di persone che non conosco, vicine', 'q-fresh' in ids and 'q-pop' in ids, ids)
        check('6 Home: niente pin degli amici né miei', 'q-gio' not in ids and 'q-mine' not in ids, ids)
        check('6 Home: niente pin lontani (Madrid)', 'q-far' not in ids, ids)
        check('6 Home: prima vicini e recenti, poi con più voti', ids.index('q-fresh') < ids.index('q-pop') < ids.index('q-calm'), ids)
        if SHOTS: await page.screenshot(path=f'{OUT}/05_home.png')
        await page.fill('#pgQ', 'mangia'); await page.wait_for_timeout(400)
        ids = await ids_in_list(page)
        check('6 Home: la ricerca filtra i pin', ids == ['q-pop'], ids)
        await page.fill('#pgQ', ''); await page.wait_for_timeout(300)
        pill = await page.text_content('#urgBox') or ''
        check('6 Home: il pallino Urgenti conta gli SOS della zona', 'Urgenti' in pill, pill)

        await page.click('#mapF [data-id="friends"]'); await page.wait_for_timeout(700)
        check('6 Amici: pagina senza mappa', await ev(page, "document.body.classList.contains('pg')") and not await page.is_visible('#sheet .here'))
        ph = await page.get_attribute('#pgQ', 'placeholder')
        check('6 Amici: ricerca per amici e per i loro pin', ph == 'Cerca amici o i loro pin', ph)
        fr = await page.text_content('#friendsBox') or ''
        check('6 Amici: elenco degli amici in alto', await page.is_visible('#friendsBox') and 'Giovanni' in fr, fr[:120])
        ids = await ids_in_list(page)
        ts = await ev(page, "[...document.querySelectorAll('#list .card')].map(c=>db.posts.find(p=>p.id===c.dataset.id).t)")
        check('6 Amici: pin degli amici, dal più recente', 'q-gio' in ids and 'q-fresh' not in ids and 'q-mine' not in ids and ts == sorted(ts, reverse=True), ids)
        if SHOTS: await page.screenshot(path=f'{OUT}/06_amici.png')
        await page.fill('#pgQ', 'giov'); await page.wait_for_timeout(400)
        fr = await page.text_content('#friendsBox') or ''
        ids = await ids_in_list(page)
        check('6 Amici: cercando un nome trovo l\'amico e i suoi pin', 'Giovanni' in fr and 'q-gio' in ids, [fr[:80], ids])
        await page.fill('#pgQ', 'zzz'); await page.wait_for_timeout(300)
        check('6 Amici: nessun risultato spiegato', not await page.is_visible('#friendsBox') and 'Nessun pin trovato' in (await page.text_content('#list') or ''))
        await page.fill('#pgQ', ''); await page.wait_for_timeout(200)
        await page.click('#friendsBox [data-act="profile"]'); await page.wait_for_timeout(500)
        check('6 Amici: toccando un amico si apre il suo profilo', await page.is_visible('#modal') or await ev(page, "tab") == 'me')
        await close_modal(page)
        await page.click('#mapF [data-id="map"]'); await page.wait_for_timeout(500)
        check('6 la voce Mappa riporta la mappa', not await ev(page, "document.body.classList.contains('pg')") and await page.is_visible('#sheet .here'))

        # ---------- 8. versione
        await ev(page, "setTab('me');actions.meView('settings')"); await page.wait_for_timeout(400)
        st = await page.text_content('#v-me') or ''
        check('8 versione V21', 'Prototipo V21' in st)
        check('7 Impostazioni: posizione per gli amici facoltativa e spenta di base', 'facoltativa, spenta di base' in st)
        check('nessun errore JavaScript', not errs, errs)
        print(f'\nRISULTATO: {len(OK)} ok, {len(KO)} no')
        await b.close()
    srv.terminate()

asyncio.run(main())
