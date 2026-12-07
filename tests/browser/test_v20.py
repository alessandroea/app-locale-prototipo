# App Locale – V20 – prove nel browser dei 6 punti del 04/12:
# 1 SOS segnato Risolto da un altro utente (conferma di chi l'ha creato, "Non ancora", chiusura da sola dopo 2 ore);
# 2 ricerca di un posto o di una zona = mappa puntata lì con il raggio, i pin e una scheda breve;
# 3 avvisi a 500 m di partenza, solo per gli avvisi; 4 risposta con un luogo cliccabile;
# 5 ricerca con # e parole chiave dei pin (niente TomTom); 6 "Era lì" legato alla zona della domanda (al massimo 2 km).
# Usa lo stesso finto Supabase di test_v13. Uso: python3 tests/browser/test_v20.py [--shots]
import asyncio, os, sys, json
SRC = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'test_v13.py'), encoding='utf-8').read().split('async def main')[0]
SRC = SRC.replace('PORT = 8780', 'PORT = 8792')
exec(SRC)

GIO = '22222222-2222-2222-2222-222222222222'
ME = '11111111-1111-1111-1111-111111111111'
SHOTS = '--shots' in sys.argv
OUT = os.environ.get('SHOTS_DIR', '/tmp/v20shots')
CERCA = []

async def route20(r):
    u = r.request.url
    if '/functions/v1/servizi' in u and 'a=cerca' in u:
        CERCA.append(u)
        await r.fulfill(body=json.dumps({"attiva": True, "risultati": [
            {"name": "Gorlago", "addr": "Gorlago, Bergamo, Lombardia, Italia", "lat": 45.6730, "lng": 9.8280, "cat": "Comune", "type": "village", "bbox": []},
            {"name": "Pizzeria da Mario", "addr": "Pizzeria da Mario, Via Roma 3, Gorlago, Italia", "lat": 45.6741, "lng": 9.8262, "cat": "Ristorante", "type": "poi", "bbox": []}]}),
            content_type='application/json')
    elif 'nominatim.openstreetmap.org/reverse' in u:
        await r.fulfill(body=json.dumps({"name": "", "address": {"road": "Paradise Road", "suburb": "Richmond", "city": "Londra"}}), content_type='application/json')
    else:
        await route(r)

def post(pid, body, mins_ago, author=GIO, cat='info', lat=51.4625, lng=-0.3040, kind='q', radius=2000):
    return ("__T.posts.push({id:'%s',kind:'%s',category:'%s',place_id:null,place_label:'Prova',lat:%f,lng:%f,radius_m:%d,body:%r,author_id:'%s',"
            "demo_author:null,is_demo:false,demo_offset_min:null,base_votes:0,base_confirms:0,best_answer_id:null,"
            "created_at:new Date(Date.now()-%d*60e3).toISOString(),expires_at:new Date(Date.now()+30*3600e3).toISOString(),photo_url:null});") % (
        pid, kind, cat, lat, lng, radius, body, author, mins_ago)

def react(pid, user, kind, mins_ago):
    return "__T.post_reactions.push({post_id:'%s',user_id:'%s',kind:'%s',created_at:new Date(Date.now()-%d*60e3).toISOString()});" % (pid, user, kind, mins_ago)

def answer(aid, pid, body, d, author=GIO):
    return ("__T.answers.push({id:'%s',post_id:'%s',body:%r,distance_m:%d,author_id:'%s',demo_author:null,is_demo:false,demo_offset_min:null,base_votes:0,"
            "created_at:new Date().toISOString(),photo_url:null});") % (aid, pid, body, d, author)

async def close_modal(page):
    if await page.is_visible('#modal'):
        await ev(page, "closeModal()"); await page.wait_for_timeout(250)

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--no-sandbox', '--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'])
        ctx = await b.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=2,
                                  geolocation={'latitude': 51.4615, 'longitude': -0.3060}, permissions=['geolocation'])
        await ctx.route('**/*', route20)
        page = await ctx.new_page(); errs = []
        page.on('pageerror', lambda e: errs.append(str(e) + ' @ ' + (e.stack or '')[:600]))
        await login(page)
        if SHOTS: os.makedirs(OUT, exist_ok=True)
        js = (post('sos-me', 'Cane smarrito: meticcio marrone', 60, author=ME, cat='smarrito') + react('sos-me', GIO, 'resolved', 30) +
              post('sos-old', 'Ho perso il portafoglio', 300, author=ME, cat='smarrito', lat=51.4600) + react('sos-old', GIO, 'resolved', 150) +
              post('sos-gio', 'Gatto grigio scappato', 20, cat='smarrito', lat=51.4630) + react('sos-gio', '33333333-3333-3333-3333-333333333333', 'resolved', 10) +
              post('q-two', 'Farmacia aperta?', 30, lat=51.4618) + react('q-two', GIO, 'resolved', 5) + react('q-two', '33333333-3333-3333-3333-333333333333', 'resolved', 4) +
              post('ev-poker', 'Stasera poker e #burraco al bar Rossi, chi viene?', 15, cat='eventi', lat=51.4612, lng=-0.3055) +
              post('q-500', 'Coda alla posta?', 10, lat=51.4700, lng=-0.3060, radius=500) + answer('a-800', 'q-500', 'Vedo poca gente', 800) +
              post('q-20k', 'Com\'è il traffico verso Londra?', 10, lat=51.4700, lng=-0.3060, radius=20000) + answer('a-1900', 'q-20k', 'Scorre bene', 1900) +
              answer('a-2500', 'q-20k', 'Da qui non si vede', 2500))
        await ev(page, js + "0"); await ev(page, "load().then(()=>render())"); await page.wait_for_timeout(1500)
        await close_modal(page)

        # ---------- 1. SOS segnato risolto da un altro utente
        await ev(page, "openThread('sos-me')"); await page.wait_for_timeout(400)
        t = await page.text_content('.mbox') or ''
        check('1 chi ha creato l\'SOS vede "Giovanni dice che è risolto. Confermi?"', 'Giovanni dice che è risolto' in t and 'Confermi?' in t, t[:200])
        check('1 con "Sì, è risolto" e "Non ancora"', await page.locator('.mbox .sospend [data-act="react"][data-v="resolved"]').count() == 1 and await page.locator('.mbox .sospend [data-act="sosHold"]').count() == 1)
        check('1 dice quando si chiude da solo (tra circa 1 h 30 min)', 'si chiude da solo tra 1 h' in t, t[:300])
        check('1 intanto l\'SOS resta attivo e urgente', await ev(page, "alive().some(p=>p.id==='sos-me'&&isUrg(p))"))
        if SHOTS: await page.screenshot(path=f'{OUT}/01_sos_conferma.png')
        await page.click('.mbox .sospend [data-act="sosHold"]'); await page.wait_for_timeout(800)
        holds = await calls(page, "c=>c.table==='post_reactions'&&c.op==='insert'&&c.row&&c.row.kind==='hold'")
        check('1 "Non ancora" salva la risposta nel database (hold)', len(holds) == 1, holds)
        check('1 dopo "Non ancora" il riquadro sparisce e l\'SOS resta aperto', await page.locator('.mbox .sospend').count() == 0 and await ev(page, "alive().some(p=>p.id==='sos-me'&&isUrg(p))"))
        await ev(page, "load().then(()=>render())"); await page.wait_for_timeout(1200)
        check('1 "Non ancora" resta dopo il ricarico (orologio fermo)', await ev(page, "db.posts.find(p=>p.id==='sos-me').sosPend") is False)
        check('1 SOS senza risposta da 2 ore e mezza: chiuso da solo', not await ev(page, "alive().some(p=>p.id==='sos-old')") and await ev(page, "db.posts.find(p=>p.id==='sos-old').autoClosed"))
        check('1 e compare nello storico', await ev(page, "closedNow('').some(p=>p.id==='sos-old')"))
        check('1 SOS di Giovanni segnato risolto da un altro: non si chiude, resta urgente', await ev(page, "alive().some(p=>p.id==='sos-gio'&&isUrg(p)&&p.sosPend)"))
        await ev(page, "openThread('sos-gio')"); await page.wait_for_timeout(400)
        t = await page.text_content('.mbox') or ''
        check('1 chi guarda vede "aspettiamo la conferma di Giovanni"', 'aspettiamo la conferma di Giovanni' in t, t[:250])
        check('1 tag "Risolto? In attesa" sulla domanda', await page.locator('.mbox .tag.pend').count() == 1)
        await page.click('.mbox .acts [data-act="react"][data-v="resolved"]'); await page.wait_for_timeout(700)
        t = await page.text_content('.mbox') or ''
        check('1 lo segno anch\'io: "Segnalato risolto da te e Furbo"', 'Segnalato risolto da te e' in t, t[:250])
        check('1 anche con due segnalazioni l\'SOS non si chiude senza chi l\'ha creato', await ev(page, "alive().some(p=>p.id==='sos-gio'&&!p.resolved)"))
        check('1 una domanda normale con due "Risolto" è ancora risolta come prima', await ev(page, "db.posts.find(p=>p.id==='q-two').resolved"))
        await close_modal(page)

        # ---------- 2. ricerca di una zona: la mappa va lì con il raggio e i pin
        n0 = len(CERCA)
        await ev(page, "openSearch()"); await page.wait_for_timeout(300)
        await page.fill('#q', 'gorlago'); await page.wait_for_timeout(1000)
        await page.click('#qloc .sres[data-act="geo"]'); await page.wait_for_timeout(1400)
        check('2 toccando la zona la finestra si chiude', not await page.is_visible('#modal'))
        check('2 siamo in Mappa', await ev(page, "tab") == 'map' and await ev(page, "mapF") == 'map')
        sc = await page.text_content('#pinSel') or ''
        check('2 scheda breve nel pannello con nome, Chiedi, Segui e Scheda', 'Gorlago' in sc and 'Chiedi a chi è lì' in sc and 'Segui' in sc and 'Scheda' in sc, sc[:200])
        check('2 dice quante conversazioni ci sono entro il raggio', 'entro 5 km' in sc, sc[:200])
        check('2 cerchio del raggio sulla mappa (5 km per un paese)', await ev(page, "[...CIRC.values()].some(c=>c.r===5000&&Math.abs(c.lat-45.673)<1e-3)"))
        c = await ev(page, "(()=>{const c=ml.getCenter();return{lat:c.lat,lng:c.lng}})()")
        check('2 la mappa è puntata sulla zona', c and abs(c['lat'] - 45.673) < 0.08 and abs(c['lng'] - 9.828) < 0.08, c)
        if SHOTS: await page.screenshot(path=f'{OUT}/02_ricerca_zona.png')
        await page.click('#pinSel [data-act="spotInfo"]'); await page.wait_for_timeout(500)
        check('2 "Scheda" apre la scheda completa del posto', await page.locator('.mbox .spot-acts').count() == 1)
        await close_modal(page)
        await page.click('#pinSel [data-act="spotClose"]'); await page.wait_for_timeout(500)
        check('2 × toglie scheda e cerchio', await page.locator('#pinSel .spotcard').count() == 0 and not await ev(page, "[...CIRC.values()].some(c=>c.r===5000)"))

        # ---------- 3. avvisi: 500 m di partenza, solo per gli avvisi
        await ev(page, "setTab('me');actions.meView('settings')"); await page.wait_for_timeout(400)
        on = await page.evaluate("()=>{const b=[...document.querySelectorAll('[data-act=\"alertRad\"]')].find(x=>x.classList.contains('on'));return b?b.textContent:null}")
        check('3 raggio degli avvisi di partenza: 500 m', on == '500 m', on)
        st = await page.text_content('#v-me') or ''
        check('3 spiega che vale solo per gli avvisi', 'Vale solo per gli avvisi' in st)
        check('3 versione V20 (o successiva)', 'Prototipo V2' in st)
        await ev(page, "setTab('map')"); await page.wait_for_timeout(300)

        # ---------- 4. risposta con un luogo cliccabile
        await ev(page, "openThread('q-20k')"); await page.wait_for_timeout(400)
        await page.fill('#ansText', 'Andiamo da Mario, ha i tavoli fuori')
        await page.click('.mbox [data-act="ansPlace"]'); await page.wait_for_timeout(400)
        t = await page.text_content('.mbox h3') or ''
        check('4 "Aggiungi un posto" apre la ricerca dei posti', 'Quale posto' in t, t)
        await page.fill('#q', 'pizzeria'); await page.wait_for_timeout(1000)
        rows = await page.locator('#qloc .sres[data-act="geo"]').count()
        check('4 la ricerca mostra i posti (niente domande e storico)', rows >= 1 and (await page.text_content('#qposts') or '') == '', rows)
        await page.click('#qloc .sres[data-act="geo"]:has-text("Pizzeria da Mario")'); await page.wait_for_timeout(500)
        check('4 torna alla risposta con il testo già scritto', (await page.input_value('#ansText')) == 'Andiamo da Mario, ha i tavoli fuori')
        sel = await page.text_content('.mbox .ansplace-sel') or ''
        check('4 il posto scelto è nella risposta', 'Pizzeria da Mario' in sel, sel)
        if SHOTS: await page.screenshot(path=f'{OUT}/03_risposta_con_posto.png')
        await page.click('.mbox [data-act="sendAns"]'); await page.wait_for_timeout(1200)
        a = await calls(page, "c=>c.rpc==='add_answer'")
        args = a[-1]['args'] if a else {}
        check('4 al database arrivano nome e coordinate del posto', args.get('p_place_name') == 'Pizzeria da Mario' and abs((args.get('p_place_lat') or 0) - 45.6741) < 1e-4, args)
        await ev(page, "load().then(()=>{render();openThread('q-20k')})"); await page.wait_for_timeout(1300)
        chip = page.locator('.mbox .aplace')
        check('4 nella risposta il posto si vede e si tocca', await chip.count() == 1 and 'Pizzeria da Mario' in (await chip.text_content() or ''))
        await chip.click(); await page.wait_for_timeout(1300)
        sc = await page.text_content('#pinSel') or ''
        check('4 toccandolo si apre il posto sulla mappa con i pin intorno', not await page.is_visible('#modal') and 'Pizzeria da Mario' in sc and 'Chiedi a chi è lì' in sc, sc[:150])
        if SHOTS: await page.screenshot(path=f'{OUT}/04_posto_dalla_risposta.png')
        await page.click('#pinSel [data-act="spotClose"]'); await page.wait_for_timeout(300)

        # ---------- 5. ricerca con # e parole chiave
        n0 = len(CERCA)
        await ev(page, "openSearch()"); await page.wait_for_timeout(300)
        await page.fill('#q', '#pok'); await page.wait_for_timeout(1100)
        qp = await page.text_content('#qposts') or ''
        check('5 "#pok" trova il pin della partita a poker dopo poche lettere', 'poker' in qp, qp[:150])
        check('5 con # niente TomTom (nessun costo)', len(CERCA) == n0, len(CERCA) - n0)
        ql = await page.text_content('#qloc') or ''
        check('5 con # spiega che cerca solo in domande, notizie ed eventi', 'Con # cerco solo' in ql, ql[:120])
        if SHOTS: await page.screenshot(path=f'{OUT}/05_ricerca_hashtag.png')
        await page.fill('#q', 'pok'); await page.wait_for_timeout(200)
        qp = await page.text_content('#qposts') or ''
        check('5 anche senza # il pin esce dopo poche lettere', 'poker' in qp, qp[:150])
        await close_modal(page)
        await ev(page, "openThread('ev-poker')"); await page.wait_for_timeout(400)
        kws = await page.evaluate("()=>[...document.querySelectorAll('.mbox .kws .kw')].map(k=>k.textContent)")
        check('5 parole chiave proposte dal testo e dalla categoria', '#poker' in kws and '#burraco' in kws, kws)
        check('5 la #parola nel testo si tocca', await page.locator('.mbox h3 .htag[data-act="tagSearch"]').count() == 1)
        await page.click('.mbox h3 .htag'); await page.wait_for_timeout(700)
        check('5 toccandola parte la ricerca "#burraco"', (await page.input_value('#q')) == '#burraco' and 'burraco' in (await page.text_content('#qposts') or '').lower())
        await close_modal(page)
        await ev(page, "openAsk(null)"); await page.wait_for_timeout(300)
        await page.fill('#askText', 'Chi gioca a burraco domenica?'); await page.wait_for_timeout(200)
        hint = await page.text_content('#kwHint') or ''
        check('5 mentre scrivi: "Si troverà anche cercando #burraco"', '#burraco' in hint, hint)
        await close_modal(page)

        # ---------- 6. Era lì legato alla zona della domanda (max 2 km)
        await ev(page, "openThread('q-500')"); await page.wait_for_timeout(400)
        n = await page.locator('.mbox .ans .near:has-text("Era lì")').count()
        check('6 zona 500 m: niente "Era lì" da 800 m', n == 0, n)
        await close_modal(page)
        await ev(page, "openThread('q-20k')"); await page.wait_for_timeout(400)
        badges = await page.evaluate("[...document.querySelectorAll('.mbox .ans')].map(a=>[a.querySelector('p').textContent,!!a.querySelector('.near')&&a.querySelector('.near').textContent.includes('Era lì')])")
        b19 = [x[1] for x in badges if 'Scorre' in x[0]]; b25 = [x[1] for x in badges if 'non si vede' in x[0]]
        check('6 zona 20 km: "Era lì" da 1,9 km', b19 == [True], badges)
        check('6 zona 20 km: niente "Era lì" da 2,5 km (limite 2 km)', b25 == [False], badges)
        await close_modal(page)
        await ev(page, "openAsk(null)"); await page.wait_for_timeout(300)
        check('6 "Era lì" spiegato come zona scelta, al massimo 2 km', 'al massimo 2 km' in (await page.text_content('.mbox') or ''))
        await close_modal(page)

        check('nessun errore JavaScript', not errs, errs[:3])
        await b.close()
    srv.terminate()
    print(f'\nRISULTATO: {len(OK)} ok, {len(KO)} no')

asyncio.run(main())
