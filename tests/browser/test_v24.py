# App Locale – V24 – prove nel browser delle richieste di Giovanni del 10/12 (dopo la prova di V23):
# 1 Mappa: segnalini più piccoli e colorati per tipo, cerchio solo sul pin toccato, la mia posizione sempre sopra i pin, i miei pin fuori
#   dalla Mappa (tranne gli SOS), nome del posto sulla mappa, tendina senza «Sei qui» e novità, freccia che alza/riduce senza andare al Feed;
# 2 pallini per tipo (domande, notizie, SOS) entro 15 km con filtro e «Tutte», «+ Chiedi» piccolo, il puntatore apre Chiedi;
# 3 Feed e Amici con gli stessi pallini e le categorie sotto «Filtra», niente più «Urgenti»;
# 4 nessuna categoria di partenza né proposta dal testo; 5 SOS: chiude chi l'ha creato o 3 «risolto», niente 2 ore, rinnovo; 6 tasto Chatroom.
# Usa lo stesso finto Supabase di test_v13. Uso: python3 tests/browser/test_v24.py [--shots]
import asyncio, os, sys, json
SRC = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'test_v13.py'), encoding='utf-8').read().split('async def main')[0]
SRC = SRC.replace('PORT = 8780', 'PORT = 8796')
exec(SRC)

GIO = '22222222-2222-2222-2222-222222222222'
ME = '11111111-1111-1111-1111-111111111111'
EVIL = '33333333-3333-3333-3333-333333333333'
SHOTS = '--shots' in sys.argv
OUT = os.environ.get('SHOTS_DIR', '/tmp/v24shots')

async def route24(r):
    u = r.request.url
    if 'nominatim.openstreetmap.org/reverse' in u:
        await r.fulfill(body=json.dumps({"name": "", "address": {"road": "Paradise Road", "suburb": "Richmond", "city": "Londra"}}), content_type='application/json')
    elif '/functions/v1/servizi' in u and 'a=tile' in u:
        await r.fulfill(status=204, body='')
    else:
        await route(r)

def post(pid, body, mins_ago, author=GIO, cat='info', cats=None, lat=51.4625, lng=-0.3040, kind='q', hours_left=30, radius=2000):
    c = 'null' if cats is None else json.dumps(cats)
    return ("__T.posts.push({id:'%s',kind:'%s',category:'%s',categories:%s,place_id:null,place_label:'Prova',lat:%f,lng:%f,radius_m:%d,body:%r,author_id:'%s',"
            "demo_author:null,is_demo:false,demo_offset_min:null,base_votes:0,base_confirms:0,best_answer_id:null,visibility:'public',"
            "created_at:new Date(Date.now()-%d*60e3).toISOString(),expires_at:new Date(Date.now()+%f*3600e3).toISOString(),photo_url:null});") % (
        pid, kind, cat, c, lat, lng, radius, body, author, mins_ago, hours_left)

def react(pid, user, kind, mins_ago):
    return "__T.post_reactions.push({post_id:'%s',user_id:'%s',kind:'%s',created_at:new Date(Date.now()-%d*60e3).toISOString()});" % (pid, user, kind, mins_ago)

async def close_modal(page):
    if await page.is_visible('#modal'):
        await ev(page, "closeModal()"); await page.wait_for_timeout(250)

async def reload(page):
    await ev(page, "load().then(()=>render())"); await page.wait_for_timeout(900)

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--no-sandbox', '--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'])
        ctx = await b.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=2,
                                  geolocation={'latitude': 51.4615, 'longitude': -0.3060}, permissions=['geolocation'])
        await ctx.route('**/*', route24)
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
        # pin vicini (Richmond) e uno a ~20 km (Croydon), fuori dai 15 km
        js = (post('q-a', 'Coda alla posta?', 8, author=EVIL, cats=['info']) +
              post('q-b', 'Perché tanta gente al parco?', 20, author=GIO, cats=[], cat='info', lat=51.4600, lng=-0.3080) +
              post('n-a', 'Mercatino in piazza fino alle 18', 15, author=GIO, kind='n', cats=['eventi'], lat=51.4630, lng=-0.3010) +
              post('s-x', 'Cane smarrito vicino al fiume', 40, author=EVIL, kind='s', cat='smarrito', cats=[], lat=51.4610, lng=-0.3050) +
              post('q-far', 'Domanda a Croydon', 5, author=GIO, lat=51.3762, lng=-0.0982) +
              post('q-mine', 'Mia domanda vicina', 30, author=ME, lat=51.4612, lng=-0.3058) +
              post('s-mine', 'Mio SOS: gatto scappato', 50, author=ME, kind='s', cat='smarrito', cats=[], lat=51.4618, lng=-0.3065, hours_left=0.5) +
              post('s-gone', 'Mio SOS scaduto: chiavi perse', 300, author=ME, kind='s', cat='smarrito', cats=[], lat=51.4618, lng=-0.3065, hours_left=-2) +
              post('s-3', 'SOS risolto da tre persone', 60, author=GIO, kind='s', cat='smarrito', cats=[], lat=51.4620, lng=-0.3030))
        # s-x: un solo «risolto» di Giovanni un'ora fa (prima della V24 si chiudeva da solo dopo 2 ore: ora resta aperto)
        js += react('s-x', GIO, 'resolved', 150)
        # s-3: tre persone diverse da chi l'ha creato → chiuso
        js += react('s-3', ME, 'resolved', 30) + react('s-3', EVIL, 'resolved', 20) + "__T.profiles.push({id:'44444444-4444-4444-4444-444444444444',display_name:'Terzo',color:'#12a594',avatar_url:null,username:'terzo'});" + react('s-3', '44444444-4444-4444-4444-444444444444', 'resolved', 10)
        await ev(page, js + "0"); await reload(page)
        await close_modal(page)
        await ev(page, "goMap()"); await page.wait_for_timeout(700)

        # ---------- Passo 1: Mappa ----------
        pins = await page.evaluate("()=>[...document.querySelectorAll('.q-pin')].map(e=>({c:e.className,w:e.getBoundingClientRect().width,t:e.textContent}))")
        check('segnalini più piccoli (28 px, prima 36)', pins and all(abs(x['w'] - 28) < 1.5 for x in pins), pins[:2])
        check('colore per tipo: classi t-q, t-n, t-s', any('t-q' in x['c'] for x in pins) and any('t-n' in x['c'] for x in pins) and any('t-s' in x['c'] for x in pins), [x['c'] for x in pins])
        check('forma per tipo: ? ! SOS', {'?', '!', 'SOS'} <= {x['t'] for x in pins}, [x['t'] for x in pins])
        circ = await ev(page, "[...CIRC.values()].filter(c=>c.r===2000).length")
        check('nessun cerchio di zona senza tocco', circ == 0, circ)
        await ev(page, "pinTap('q-a')"); await page.wait_for_timeout(400)
        circ = await ev(page, "[...CIRC.values()].filter(c=>c.r===2000).length")
        check('cerchio di zona solo sul pin toccato', circ == 1, circ)
        await ev(page, "actions.pinClose()"); await page.wait_for_timeout(400)
        z = await page.evaluate("()=>{const m=document.querySelector('.me-pin')?.closest('.mk'),ps=[...document.querySelectorAll('.q-pin')].map(e=>+e.closest('.mk').style.zIndex);return{me:m?+m.style.zIndex:null,max:Math.max(...ps)}}")
        check('la mia posizione sta sopra i pin (z-index sul segno)', z['me'] is not None and z['me'] > z['max'], z)
        mk = await ev(page, "[...MK.keys()]")
        check('le mie domande non sono sulla mia Mappa', 'p:q-mine' not in mk, mk)
        check('i miei SOS restano sulla Mappa', 'p:s-mine' in mk, mk)
        check('SOS con un solo «risolto» di 2 ore fa resta aperto', 'p:s-x' in mk)
        check('SOS con tre «risolto» è chiuso e non è sulla Mappa', 'p:s-3' not in mk)
        tag = await page.evaluate("()=>({vis:getComputedStyle(document.querySelector('#placeTag')).display!=='none',txt:document.querySelector('#placeTag')?.textContent,inSheet:!!document.querySelector('#sheet #placeName')})")
        check('nome del posto sulla mappa, fuori dalla tendina', tag['vis'] and 'Londra' in (tag['txt'] or '') and not tag['inSheet'], tag)
        check('tendina: niente «Sei qui: puoi rispondere tu»', not (await page.inner_text('#sheet')).count('Sei qui'))
        check('tendina: niente «Novità qui intorno»', await page.locator('#newPins button').count() == 0)
        check('tendina: tolto il tasto grande «Chiedi a chi è qui»', await page.locator('#sheet .ask').count() == 0)
        check('tendina: «+ Chiedi» piccolo accanto al titolo', await page.is_visible('.hererow .askmini'))
        # pallini non tagliati dalla barra in basso
        cut = await page.evaluate("()=>{const t=document.querySelector('.tabs').getBoundingClientRect().top;return[...document.querySelectorAll('#pulse button')].map(b=>b.getBoundingClientRect().bottom<=t+0.5)}")
        check('pallini interi sopra la barra in basso', cut and all(cut), cut)
        # freccia: alza e riduce, resta in Mappa
        await page.click('.hererow .here'); await page.wait_for_timeout(500)
        st = await ev(page, "[tab,sheetState()]")
        check('freccia in su: alza la tendina e resta in Mappa', st == ['map', 'mid'], st)
        check('tendina alzata: elenco entro 15 km', await page.is_visible('#list .card'))
        await page.click('.hererow .here'); await page.wait_for_timeout(500)
        check('freccia in giù: riduce la tendina', await ev(page, "sheetState()") == 'min')
        if SHOTS: await page.screenshot(path=f'{OUT}/01_mappa.png')

        # ---------- Passo 2: pallini per tipo ----------
        pl = await page.evaluate("()=>[...document.querySelectorAll('#pulse button.tp')].map(b=>b.dataset.id+':'+b.textContent.trim())")
        # domande: q-a, q-b (q-mine è mio, q-far a 20 km, i due pin del finto Supabase su Richmond Green contano) → si controlla l'esclusione
        qn = await ev(page, "nearPins().filter(p=>p.type==='q').map(p=>p.id)")
        check('pallini per tipo nell\'ordine domande, notizie, SOS', [x.split(':')[0] for x in pl] == ['q', 'n', 's'], pl)
        check('conteggio entro 15 km (Croydon esclusa)', 'q-far' not in qn and 'q-a' in qn, qn)
        check('i miei pin non sono contati, il mio SOS sì', 'q-mine' not in qn and 's-mine' in await ev(page, "nearPins().map(p=>p.id)"))
        check('nome del tipo senza «qui intorno»', all('qui intorno' not in x for x in pl) and any(x.endswith('SOS') for x in pl), pl)
        check('niente più «urgenti» nella tendina', 'rgent' not in await page.inner_text('#pulse'))
        await page.click('#pulse button.tp[data-id="s"]'); await page.wait_for_timeout(500)
        mk = await ev(page, "[...MK.keys()].filter(k=>k.startsWith('p:'))")
        check('tocco su «SOS»: sulla mappa solo gli SOS', mk and all(k in ('p:s-x', 'p:s-mine') for k in mk), mk)
        check('vista filtrata: c\'è «Tutte» e si resta in Mappa', await page.is_visible('#pulse .backall') and await ev(page, "tab") == 'map')
        if SHOTS: await page.screenshot(path=f'{OUT}/02_filtro_sos.png')
        await page.click('#pulse button.tp[data-id="q"]'); await page.wait_for_timeout(400)
        mk = await ev(page, "[...MK.keys()].filter(k=>k.startsWith('p:'))")
        check('tocco su «domande»: solo domande', mk and all(k.startswith('p:q') for k in mk), mk)
        await page.click('#pulse .backall'); await page.wait_for_timeout(400)
        check('«Tutte» torna alla vista iniziale', await ev(page, "typeView") is None and await page.locator('#pulse .backall').count() == 0)
        await page.click('.hererow .askmini'); await page.wait_for_timeout(500)
        check('«+ Chiedi» apre Chiedi a chi è qui', await ev(page, "modalKind") == 'ask')
        await close_modal(page)
        await ev(page, "actions.locate()"); await page.wait_for_timeout(1200)
        check('puntatore: centra su di me e apre Chiedi', await ev(page, "modalKind") == 'ask' and await ev(page, "followMe") is True)
        await close_modal(page)

        # ---------- Passo 4: categorie ----------
        await ev(page, "openThread('q-b')"); await page.wait_for_timeout(400)
        th = await page.inner_text('#mbox')
        check('pin senza categoria: niente «Servizi e info» né «Viabilità e servizi»', 'Servizi e info' not in th and 'Viabilità' not in th, th[:200])
        await close_modal(page)
        await ev(page, "openAsk(null)"); await page.wait_for_timeout(400)
        await page.fill('#askText', 'Traffico e coda in strada per un incidente'); await page.dispatch_event('#askText', 'input'); await page.wait_for_timeout(300)
        check('nuovo pin: nessuna categoria scelta in partenza né proposta dal testo', await page.locator('#catChips .chip.on').count() == 0)
        await close_modal(page)

        # ---------- Passo 5: SOS ----------
        await ev(page, "openThread('s-x')"); await page.wait_for_timeout(400)
        th = await page.inner_text('#mbox')
        check('SOS in attesa: si chiude con 3 persone, niente «2 ore»', '3 persone' in th and '2 ore' not in th, th[:300])
        await close_modal(page)
        await ev(page, "openThread('s-mine')"); await page.wait_for_timeout(400)
        check('mio SOS che scade tra 30 min: riquadro Rinnova', await page.is_visible('#mbox .renew [data-act="renewSos"]'))
        await close_modal(page)
        await ev(page, "setTab('me')"); await page.wait_for_timeout(500)
        check('Profilo: SOS scaduto da 2 ore da far ricomparire', await page.is_visible('#v-me .gonewrap [data-act="renewSos"][data-id="s-gone"]'))
        if SHOTS: await page.screenshot(path=f'{OUT}/05_profilo_rinnovo.png', full_page=True)
        await page.click('#v-me [data-act="renewSos"][data-id="s-gone"]'); await page.wait_for_timeout(1300)
        check('Rinnova: chiamata renew_sos', len(await calls(page, "c=>c.rpc==='renew_sos'&&c.args.p_post==='s-gone'")) == 1)
        check('dopo il rinnovo l\'SOS ricompare tra i pin attivi', await ev(page, "alive().some(p=>p.id==='s-gone')"))
        await ev(page, "goMap()"); await page.wait_for_timeout(500)
        check('SOS rinnovato di nuovo sulla Mappa', 'p:s-gone' in await ev(page, "[...MK.keys()]"))

        # ---------- Passo 3: Feed e Amici ----------
        await ev(page, "setTab('feed')"); await page.wait_for_timeout(500)
        feed = await page.inner_text('#v-feed')
        check('Feed: niente più «Urgenti»', 'Urgent' not in feed)
        tr = await page.evaluate("()=>[...document.querySelectorAll('#v-feed .typerow button')].map(b=>b.textContent.trim())")
        check('Feed: Tutte, domande, notizie, SOS in alto', len(tr) == 4 and tr[0] == 'Tutte' and tr[3].endswith('SOS'), tr)
        check('Feed: categorie nascoste sotto «Filtra»', await page.locator('#v-feed .filtbox').count() == 0 and await page.is_visible('#v-feed [data-act="feedFilt"]'))
        await page.click('#v-feed .typerow button.tn'); await page.wait_for_timeout(400)
        ty = await page.evaluate("()=>[...document.querySelectorAll('#v-feed .card')].map(c=>c.dataset.id)")
        check('Feed: tocco su notizie = solo notizie', 'n-a' in ty and all(i in ('n-a', 'p-gio') for i in ty), ty)
        await page.click('#v-feed .typerow button.all'); await page.wait_for_timeout(400)
        await page.click('#v-feed [data-act="feedFilt"]'); await page.wait_for_timeout(400)
        check('Feed: «Filtra» apre le categorie', await page.is_visible('#v-feed .filtbox [data-act="feedCat"][data-id="eventi"]'))
        await page.click('#v-feed .filtbox [data-act="feedCat"][data-id="eventi"]'); await page.wait_for_timeout(400)
        ty = await page.evaluate("()=>[...document.querySelectorAll('#v-feed .card')].map(c=>c.dataset.id)")
        check('Feed: filtro categoria Eventi', ty == ['n-a'], ty)
        if SHOTS: await page.screenshot(path=f'{OUT}/03_feed.png')
        await ev(page, "feedCat='';feedFilt=false;setTab('friends')"); await page.wait_for_timeout(500)
        fr = await page.inner_text('#v-friends')
        check('Amici: niente più «Urgenti»', 'Urgent' not in fr)
        check('Amici: stessi pallini e «Filtra» del Feed', await page.locator('#v-friends .typerow button').count() == 4 and await page.is_visible('#v-friends [data-act="friendsFilt"]'))
        await page.click('#v-friends .typerow button.tq'); await page.wait_for_timeout(400)
        ty = await page.evaluate("()=>[...document.querySelectorAll('#fPins .card')].map(c=>c.dataset.id)")
        check('Amici: tocco su domande = solo domande di amici', ty and all(i.startswith('q') or len(i) > 20 for i in ty) and 'n-a' not in ty, ty)
        if SHOTS: await page.screenshot(path=f'{OUT}/04_amici.png')

        # ---------- Passo 6: Chatroom ----------
        await ev(page, "goMap()"); await page.wait_for_timeout(500)
        check('tasto Discussioni visibile in Mappa', await page.is_visible('#chatBtn'))
        await page.click('#chatBtn'); await page.wait_for_timeout(400)
        txt = await page.inner_text('#mbox')
        check('Discussioni: schermata «In arrivo»', await ev(page, "modalKind") == 'chat' and 'In arrivo' in txt and 'Discussioni' in txt, txt[:80])
        if SHOTS: await page.screenshot(path=f'{OUT}/06_chatroom.png')
        await close_modal(page)
        await ev(page, "setTab('feed')"); await page.wait_for_timeout(300)
        check('Discussioni e nome del posto solo in Mappa', not await page.is_visible('#chatBtn') and not await page.is_visible('#placeTag'))
        await ev(page, "goMap()"); await page.wait_for_timeout(300)

        # tema scuro e computer, solo per le schermate
        if SHOTS:
            await page.emulate_media(color_scheme='dark'); await page.wait_for_timeout(800); await page.screenshot(path=f'{OUT}/07_scuro.png')
            await page.emulate_media(color_scheme='light')

        check('versione V24', 'V24' in await page.evaluate("()=>document.body.innerHTML.match(/Prototipo V\\d+/g).join(' ')"))
        check('nessun errore JavaScript', not errs, errs[:3])
        await b.close()
    srv.terminate()
    print(f'\nRISULTATO: {len(OK)} ok, {len(KO)} no')

asyncio.run(main())
