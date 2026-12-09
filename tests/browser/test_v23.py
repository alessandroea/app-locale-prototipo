# App Locale – V23 (= V22 + ritocchi della Mappa) – prove nel browser: barra Mappa/Feed/Amici/Gruppi/Profilo, campanella con contatore, Feed senza i miei pin, Amici,
# Urgenti come scorciatoia, pin solo per gli amici (SOS sempre pubblici), I miei pin nel Profilo, filtro dei fix GPS. Uso: python3 tests/browser/test_v22.py [--shots]
# 1 bug: SOS con categoria Traffico riaperto come Notizia con «SOS e smarriti»; 2 tipo obbligatorio (Domanda, Notizia, SOS),
# categorie facoltative e multiple, ordine per tipo, «Smarriti»; 3 pallino Urgenti dal tipo SOS; 4 novità della tendina della Mappa
# aperte lì sotto; 5 Traffico live sulla Mappa; 6 Home e Amici come pagine-elenco senza mappa, con ricerca; 7 posizione agli amici
# non più chiesta al primo accesso. Usa lo stesso finto Supabase di test_v13. Uso: python3 tests/browser/test_v21.py [--shots]
import asyncio, os, sys, json
SRC = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'test_v13.py'), encoding='utf-8').read().split('async def main')[0]
SRC = SRC.replace('PORT = 8780', 'PORT = 8795')
exec(SRC)

GIO = '22222222-2222-2222-2222-222222222222'
ME = '11111111-1111-1111-1111-111111111111'
EVIL = '33333333-3333-3333-3333-333333333333'
SHOTS = '--shots' in sys.argv
OUT = os.environ.get('SHOTS_DIR', '/tmp/v23shots')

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
        await page.goto(BASE); await page.wait_for_timeout(900)
        await page.fill('#aEmail', 'utente@example.com'); await page.fill('#aPass', 'segreta1'); await page.click('#aSubmit'); await page.wait_for_timeout(1500)
        if await page.is_visible('#sName'):
            await page.fill('#sName', 'Utente'); await page.wait_for_timeout(600)
            if await page.is_visible('#sPrivacy'): await page.check('#sPrivacy')
            await page.click('#sSave'); await page.wait_for_timeout(2200)
        for _ in range(2):
            if await page.is_visible('#modal'):
                await page.click('.mbox [data-close], .mbox button:has-text("Va bene")'); await page.wait_for_timeout(300)
        if SHOTS: os.makedirs(OUT, exist_ok=True)
        js = (post('sos-str', 'SOS di uno sconosciuto', 40, author=EVIL, kind='s', cat='smarrito') +
              post('q-fresh', 'Coda alla posta?', 8, author=EVIL, cats=['info']) +
              post('q-priv', 'Pin solo amici di sconosciuto', 6, author=EVIL, cats=['info']) +
              post('q-gio', 'Domanda di Giovanni qui vicino', 12) +
              post('q-giopriv', 'Pin privato di Giovanni', 3) +
              post('q-mine', 'Mia domanda vicina', 30, author=ME))
        js += "__T.posts.forEach(p=>{if(p.id==='q-priv'||p.id==='q-giopriv')p.visibility='friends';else p.visibility='public'});"
        await ev(page, js + "0"); await ev(page, "load().then(()=>render())"); await page.wait_for_timeout(1500)
        await close_modal(page)

        # barra in basso
        tabs = await page.evaluate("()=>[...document.querySelectorAll('.tabs button')].map(b=>b.dataset.tab+':'+b.textContent.trim())")
        check('barra: Mappa Feed Amici Gruppi Profilo', tabs == ['map:Mappa', 'feed:Feed', 'friends:Amici', 'groups:Gruppi', 'me:UProfilo'], tabs)
        check('in alto non ci sono più Mappa/Home/Amici', await page.locator('#mapF [data-id]').count() == 0)
        check('in alto solo Traffico, in Mappa', await page.is_visible('#trfChip'))
        check('avatar in alto a destra tolto', await page.locator('#topAv').count() == 0)
        check('avatar nella barra in basso', await page.locator('#navAv .av').count() == 1)
        check('campanella in alto a destra in Mappa', await page.is_visible('#bellTop'))
        await ev(page, "setTab('feed')"); await page.wait_for_timeout(500)
        check('campanella visibile anche nel Feed', await page.is_visible('#bellFix'))
        check('Traffico nascosto fuori dalla Mappa', not await page.is_visible('#trfChip'))

        # Feed
        ids = await page.evaluate("()=>[...document.querySelectorAll('#v-feed .card')].map(c=>c.dataset.id)")
        check('Feed: pin degli sconosciuti e degli amici', 'q-fresh' in ids and 'q-gio' in ids and 'sos-str' in ids, ids)
        check('Feed: non compaiono i miei pin', 'q-mine' not in ids, ids)
        check('Feed: pin solo amici di sconosciuti nascosti, quelli degli amici visibili', 'q-priv' not in ids and 'q-giopriv' in ids, ids)
        ts = await ev(page, "[...document.querySelectorAll('#v-feed .card')].map(c=>db.posts.find(p=>p.id===c.dataset.id).t)")
        check('Feed: dal più recente', ts == sorted(ts, reverse=True), ts)
        check('Feed: SOS col bollino rosso', await page.locator('#v-feed .card.sos[data-id="sos-str"] .sosdot').count() == 1)
        check('Feed: pin solo amici con etichetta', 'Solo amici' in (await page.text_content('#v-feed .card[data-id="q-giopriv"]') or ''))
        check('Feed: pallino Urgenti presente', await page.is_visible('#v-feed .urgpill'))
        await page.click('#v-feed .urgpill'); await page.wait_for_timeout(300)
        ids = await page.evaluate("()=>[...document.querySelectorAll('#v-feed .card')].map(c=>c.dataset.id)")
        check('Feed: Urgenti mostra solo SOS', ids == ['sos-str'], ids)
        await page.click('#v-feed .urgpill'); await page.wait_for_timeout(300)
        if SHOTS: await page.screenshot(path=f'{OUT}/01_feed.png')

        # Amici
        await page.click('.tabs [data-tab="friends"]'); await page.wait_for_timeout(600)
        ids = await page.evaluate("()=>[...document.querySelectorAll('#fPins .card')].map(c=>c.dataset.id)")
        check('Amici: pin degli amici incluso quello solo amici', 'q-gio' in ids and 'q-giopriv' in ids and 'q-fresh' not in ids and 'q-mine' not in ids, ids)
        check('Amici: elenco amici', 'Giovanni' in (await page.text_content('#fPeople') or ''))
        await page.fill('#fQ', 'zzz'); await page.wait_for_timeout(300)
        check('Amici: ricerca senza risultati', 'Nessun pin trovato' in (await page.text_content('#fPins') or ''))
        await page.fill('#fQ', ''); await page.wait_for_timeout(200)

        # Mappa dalla barra
        await ev(page, "actions.urgOpen()"); await page.wait_for_timeout(500)
        check('Mappa: Urgenti filtra gli SOS', await ev(page, "urgView") is True)
        await page.click('.tabs [data-tab="map"]'); await page.wait_for_timeout(700)
        check('tocco su Mappa: vista iniziale (mappa + tendina ridotta, niente filtro)', await ev(page, "tab") == 'map' and await ev(page, "urgView") is False and await ev(page, "sheetState()") == 'min')

        # V23: riassunto (con il pallino Urgenti) subito sotto il titolo e tutto visibile col pannello ridotto
        order = await page.evaluate("()=>[...document.querySelectorAll('#sheet > *')].map(e=>e.id||e.className).filter(x=>['pulse','newPins','invite'].includes(x))")
        check('V23 Mappa: riassunto prima delle novità', order[:1] == ['pulse'], order)
        vis = await page.evaluate("()=>{const u=document.querySelector('#pulse [data-act=urgOpen]'),a=document.querySelector('#sheet .ask');if(!u||!a)return null;return u.getBoundingClientRect().bottom<=a.getBoundingClientRect().top}")
        check('V23 Mappa: Urgenti non coperto da Chiedi a chi è qui', vis is True, vis)
        # Campanella
        await ev(page, "(()=>{const n=bellCount();window.__n0=n;return n})()")
        n0 = await ev(page, "window.__n0")
        await ev(page, "bellMark();render()"); await page.wait_for_timeout(200)
        check('campanella: un tocco azzera il contatore', await ev(page, "bellCount()") == 0 and await page.locator('#bellTop.bellbtn .bellbadge.hide').count() == 1)
        await page.click('#bellTop'); await page.wait_for_timeout(500)
        check('campanella: apre l\'elenco avvisi', await ev(page, "tab") == 'act')

        # Profilo: I miei pin
        await page.click('.tabs [data-tab="me"]'); await page.wait_for_timeout(600)
        me = await page.text_content('#v-me') or ''
        check('Profilo: sezione I miei pin con i miei pin', 'I miei pin' in me and await page.locator('#v-me .card[data-id="q-mine"]').count() == 1)
        check('Profilo: gli altri pin non ci sono', await page.locator('#v-me .card[data-id="q-fresh"]').count() == 0)

        # Nuovo pin: solo amici
        await ev(page, "setTab('map')"); await ev(page, "openAsk(null,'')"); await page.wait_for_timeout(400)
        check('nuovo pin: icona amici vuota di base', await page.get_attribute('#visBtn', 'aria-pressed') == 'false')
        await page.fill('#askText', 'Prova pin per amici'); await page.click('#visBtn'); await page.wait_for_timeout(200)
        check('nuovo pin: icona piena = solo amici', await page.get_attribute('#visBtn', 'aria-pressed') == 'true' and await page.is_visible('#visHint'))
        await page.click('#askForm [data-name="type"] [data-v="s"]'); await page.wait_for_timeout(250)
        check('nuovo pin: con SOS l\'icona sparisce (sempre pubblico)', not await page.is_visible('#visBtn') and 'sempre visibili a tutti' in (await page.text_content('#visHint') or ''))
        await page.click('#askForm [data-name="type"] [data-v="q"]'); await page.wait_for_timeout(250)
        await page.click('#askForm .pri'); await page.wait_for_timeout(900)
        last = await page.evaluate("(__calls.filter(c=>c.rpc==='create_post').pop()||{}).args||null")
        check('pubblicato con visibilità solo amici', last and last.get('p_visibility') == 'friends', last)
        await close_modal(page)
        await ev(page, "openAsk(null,'')"); await page.wait_for_timeout(300)
        await page.fill('#askText', 'Prova pin pubblico'); await page.click('#askForm [data-name="type"] [data-v="s"]'); await page.wait_for_timeout(150)
        await page.click('#askForm .pri'); await page.wait_for_timeout(900)
        last = await page.evaluate("(__calls.filter(c=>c.rpc==='create_post').pop()||{}).args||null")
        check('SOS pubblicato senza p_visibility', last and 'p_visibility' not in last, last)
        await close_modal(page)

        # senza SQL 18 (colonna assente) l'icona non compare
        await ev(page, "VIS_OK=false"); await ev(page, "openAsk(null,'')"); await page.wait_for_timeout(300)
        check('senza SQL 18 niente icona amici (tutto pubblico)', await page.locator('#visBtn').count() == 0)
        await close_modal(page)

        # filtro GPS
        r = await ev(page, "(()=>{lastFix=null;const a=goodFix({latitude:41.5,longitude:12.6,accuracy:20});const b=goodFix({latitude:48.8,longitude:2.3,accuracy:50000});const c=goodFix({latitude:41.5003,longitude:12.6003,accuracy:15});return [a,b,c]})()")
        check('GPS: fix buono sì, fix grossolano lontano no, nuovo fix buono sì', r == [True, False, True], r)

        # versione
        await ev(page, "setTab('me');actions.meView('settings')"); await page.wait_for_timeout(400)
        check('versione V23', 'Prototipo V23' in (await page.text_content('#v-me') or ''))
        check('nessun errore JavaScript', not errs, errs)
        print(f'\nRISULTATO: {len(OK)} ok, {len(KO)} no')
        await b.close()
    srv.terminate()

asyncio.run(main())
