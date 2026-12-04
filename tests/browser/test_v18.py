# App Locale – V18 – prove nel browser dei punti emersi dal test esterno del 02/12:
# pin fermi con lo zoom, tocco sull'amico, "Chiedi" senza GPS, impostazioni "In arrivo", contenuti di esempio nascosti,
# niente istruzioni da sviluppatore, menu ⋯, Profilo + Impostazioni, scheda del posto, ricerca unica, storico.
# Usa lo stesso finto Supabase di test_v13. Uso: python3 tests/browser/test_v18.py [--shots]
import asyncio, os, sys, json
SRC = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'test_v13.py'), encoding='utf-8').read().split('async def main')[0]
SRC = SRC.replace('PORT = 8780', 'PORT = 8790')
exec(SRC)

GIO = '22222222-2222-2222-2222-222222222222'
ME = '11111111-1111-1111-1111-111111111111'
SHOTS = '--shots' in sys.argv
OUT = os.environ.get('SHOTS_DIR', '/tmp/v18shots')
CERCA = []

async def route18(r):
    u = r.request.url
    if '/functions/v1/servizi' in u and 'a=cerca' in u:
        CERCA.append(u)
        await r.fulfill(body=json.dumps({"attiva": True, "risultati": [
            {"name": "Stazione di Bergamo", "addr": "Stazione, Piazza Marconi, Bergamo, Italia", "lat": 45.6906, "lng": 9.6752, "cat": "Stazione", "type": "poi", "bbox": []}]}),
            content_type='application/json')
    else:
        await route(r)

def old_post(pid, body, hours_ago, answers=()):
    js = ("__T.posts.push({id:'%s',kind:'q',category:'info',place_id:null,place_label:'Piazza Vecchia',lat:51.4620,lng:-0.3050,radius_m:5000,body:%r,author_id:'%s',"
          "demo_author:null,is_demo:false,demo_offset_min:0,base_votes:0,base_confirms:0,best_answer_id:null,created_at:new Date(Date.now()-%d*3600e3).toISOString(),"
          "expires_at:new Date(Date.now()-%d*3600e3).toISOString(),photo_url:null});") % (pid, body, GIO, hours_ago, hours_ago - 2)
    for aid, txt, d in answers:
        js += ("__T.answers.push({id:'%s',post_id:'%s',body:%r,distance_m:%d,author_id:'%s',demo_author:null,is_demo:false,demo_offset_min:0,base_votes:0,"
               "created_at:new Date(Date.now()-%d*3600e3).toISOString(),photo_url:null});") % (aid, pid, txt, d, ME, hours_ago - 1)
    return js

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--no-sandbox', '--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'])
        ctx = await b.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=2,
                                  geolocation={'latitude': 51.4615, 'longitude': -0.3060}, permissions=['geolocation'])
        await ctx.route('**/*', route18)
        page = await ctx.new_page(); errs = []
        page.on('pageerror', lambda e: errs.append(str(e) + ' @ ' + (e.stack or '')[:600]))
        await login(page)
        if SHOTS: os.makedirs(OUT, exist_ok=True)

        # ---------- 1. i pin restano sul posto quando si cambia zoom
        pos = await page.evaluate("()=>[...document.querySelectorAll('.maplibregl-marker.mk')].slice(0,3).map(e=>getComputedStyle(e).position)")
        check('1 i pin usano il posizionamento di MapLibre (absolute)', pos and all(x == 'absolute' for x in pos), pos)
        drift = []
        for z in (12, 16, 14):
            await ev(page, f"ml.jumpTo({{center:[-0.3063,51.4613],zoom:{z}}});0"); await page.wait_for_timeout(350)
            d = await page.evaluate("""()=>{const m=[...document.querySelectorAll('.maplibregl-marker.mk')];let best=1e9;
              const w=window.__app("ml.project([-0.3063,51.4613])");const c=document.querySelector('#map').getBoundingClientRect();
              m.forEach(e=>{const r=e.getBoundingClientRect();const x=r.left+r.width/2-c.left,y=r.bottom-c.top;best=Math.min(best,Math.hypot(x-w.x,y-w.y))});return best}""")
            drift.append(round(d, 1))
        check('1 a ogni zoom il pin del Green è sulla sua posizione (entro 20 px)', all(x < 20 for x in drift), drift)

        # ---------- 2. tocco sull'amico: la mappa va da lui
        await ev(page, "ml.jumpTo({center:[9.19,45.46],zoom:6});0"); await page.wait_for_timeout(300)
        await ev(page, "actions.showFriend('%s')" % GIO); await page.wait_for_timeout(1300)
        c = await ev(page, "(()=>{const c=ml.getCenter();return{lat:c.lat,lng:c.lng,z:ml.getZoom(),tab}})()")
        check('2 tocco sull\'amico: mappa centrata su Giovanni', c and abs(c['lat'] - 51.4655) < 0.01 and abs(c['lng'] + 0.2990) < 0.01 and c['tab'] == 'map', c)

        # ---------- 5. contenuti di esempio nascosti, poi visibili con la modalità dimostrativa
        check('5 di base niente domande di esempio', not await ev(page, "db.posts.some(p=>p.demo)"))
        check('5 di base niente segnalazioni di esempio', not await ev(page, "db.places.some(p=>p.reports&&p.reports.some(r=>r.demo))") )
        await ev(page, "setTab('me');actions.meView('settings')"); await page.wait_for_timeout(400)
        await page.click('[data-act="demoToggle"]'); await page.wait_for_timeout(1200)
        check('5 modalità dimostrativa: compaiono gli esempi', await ev(page, "db.posts.some(p=>p.demo)"))
        await page.click('[data-act="demoToggle"]'); await page.wait_for_timeout(1200)
        check('5 spenta di nuovo: esempi spariti', not await ev(page, "db.posts.some(p=>p.demo)"))

        # ---------- 4 e 8. Profilo breve + Impostazioni; interruttori della fase 2 "In arrivo"
        await ev(page, "actions.meView('profile')"); await page.wait_for_timeout(300)
        prof = await page.text_content('#v-me') or ''
        check('8 il Profilo ha il collegamento a Impostazioni', await page.locator('#v-me [data-act="meView"][data-id="settings"]').count() == 1)
        check('8 il Profilo non contiene le impostazioni (notifiche, account)', 'Non disturbare' not in prof and 'Elimina account' not in prof, prof[:200])
        if SHOTS: await page.screenshot(path=f'{OUT}/01_profilo.png')
        await page.click('#v-me [data-act="meView"][data-id="settings"]'); await page.wait_for_timeout(300)
        st = await page.text_content('#v-me') or ''
        check('8 Impostazioni: tasto per tornare al Profilo', await page.locator('#v-me .backlink').count() == 1)
        soon = await page.locator('#v-me .row.soon').count()
        dis = await page.locator('#v-me .sw:disabled').count()
        check('4 Non disturbare, Modalità anonima, Accedi con Apple disattivati', soon >= 3 and dis >= 2, (soon, dis))
        check('4 scritta "In arrivo"', st.count('In arrivo') >= 3, st.count('In arrivo'))
        if SHOTS: await page.screenshot(path=f'{OUT}/02_impostazioni.png', full_page=True)

        # ---------- 6. niente istruzioni da sviluppatore
        bad = []
        for code in ("setTab('me');actions.meView('settings')", "setTab('feed')", "setTab('map');actions.layers&&actions.layers()"):
            await ev(page, code); await page.wait_for_timeout(400)
            t = await page.evaluate("()=>document.body.innerText")
            bad += [w for w in ('README', 'chiave', 'API key', 'Supabase', 'segreto') if w in t]
        await ev(page, "closeModal()")
        check('6 nessuna istruzione tecnica nelle schermate', not bad, bad)
        src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'index.html'), encoding='utf-8').read()
        check('6 i messaggi di servizio non nominano chiavi o README', 'Serve la chiave' not in src and 'vedi README' not in src)

        # ---------- 7. menu ⋯ nella discussione
        await ev(page, "setTab('feed');openThread('p-gio')"); await page.wait_for_timeout(400)
        vis = lambda sel: page.locator(sel).first.is_visible()
        check('7 Confermo, Risolto, Utile, Segui visibili', all([await vis('.mbox [data-act="react"][data-v="confirm"]'), await vis('.mbox [data-act="react"][data-v="resolved"]'),
                                                                   await vis('.mbox [data-act="voteP"]'), await vis('.mbox [data-act="follow"]')]))
        check('7 Condividi, Perché?, Volantino, Segnala nascosti nel menu', not await vis('.mbox [data-act="share"]') and not await vis('.mbox [data-act="flag"][data-id="post"]'))
        await page.click('.mbox [data-act="moreT"]'); await page.wait_for_timeout(200)
        mm = await page.text_content('#moreMenu') or ''
        check('7 il menu ⋯ apre Condividi, Perché, Volantino, Segnala', all(w in mm for w in ('Condividi', 'Perché', 'Volantino', 'Segnala')), mm)
        check('7 aria-expanded aggiornato', await page.get_attribute('.mbox [data-act="moreT"]', 'aria-expanded') == 'true')
        if SHOTS: await page.screenshot(path=f'{OUT}/03_menu.png')
        await ev(page, "closeModal()"); await page.wait_for_timeout(250)

        # ---------- 9. scheda del posto con Chiedi e Segui la zona in evidenza
        await ev(page, "openPlace('green')"); await page.wait_for_timeout(400)
        sa = await page.text_content('.mbox .spot-acts') or ''
        check('9 scheda del posto: Chiedi e Segui questa zona in alto', 'Chiedi a chi è lì' in sa and 'Segui questa zona' in sa, sa)
        await page.click('.mbox .spot-acts [data-act="zonePlace"]'); await page.wait_for_timeout(400)
        check('9 Segui questa zona apre la scelta della zona', 'Richmond Green' in (await page.text_content('.mbox') or ''))
        if SHOTS: await page.screenshot(path=f'{OUT}/04_posto.png')
        await ev(page, "closeModal()"); await page.wait_for_timeout(250)

        # ---------- ricerca unica: posti nell'app + mondo (TomTom mentre scrivi) + domande attive
        await ev(page, "openSearch()"); await page.wait_for_timeout(300)
        await page.fill('#q', 'richmond'); await page.wait_for_timeout(250)
        ql = await page.text_content('#qloc') or ''
        qp = await page.text_content('#qposts') or ''
        check('ricerca: Richmond Green tra i posti dell\'app subito', 'Richmond Green' in ql, ql[:150])
        check('ricerca: domande attive nello stesso elenco', 'Giovanni' in qp or 'Notizia vera' in qp, qp[:150])
        n0 = len(CERCA)
        await page.fill('#q', 'stazione bergamo'); await page.wait_for_timeout(150)
        check('ricerca: TomTom non chiamato a ogni lettera', len(CERCA) == n0, len(CERCA) - n0)
        await page.wait_for_timeout(900)
        ql = await page.text_content('#qloc') or ''
        check('ricerca: dopo una pausa compaiono i posti nel mondo (TomTom)', 'Stazione di Bergamo' in ql and len(CERCA) == n0 + 1, (ql[:150], len(CERCA) - n0))
        if SHOTS: await page.screenshot(path=f'{OUT}/05_ricerca.png')
        await page.click('#qloc .sres[data-act="geo"]'); await page.wait_for_timeout(1000)
        # V20: un tocco sul posto punta la mappa lì e mostra una scheda breve nel pannello; "Scheda" apre quella completa
        sc = await page.text_content('#pinSel') or ''
        check('ricerca: un tocco sul posto mostra la scheda con Chiedi e Segui', 'Stazione di Bergamo' in sc and 'Chiedi a chi è lì' in sc and 'Segui' in sc, sc[:120])
        await page.click('#pinSel [data-act="spotInfo"]'); await page.wait_for_timeout(500)
        sp = await page.text_content('.mbox') or ''
        check('ricerca: da "Scheda" la scheda completa con Chiedi e Segui', 'Stazione di Bergamo' in sp and await page.locator('.mbox .spot-acts').count() == 1, sp[:120])
        await ev(page, "closeModal()"); await page.wait_for_timeout(250)

        # ---------- 3. "Chiedi" senza GPS: prima si sceglie il posto
        await ev(page, "me=null;openAsk(null)"); await page.wait_for_timeout(400)
        t = await page.text_content('.mbox') or ''
        check('3 senza posizione si apre "Dove vuoi chiedere?"', 'Dove vuoi chiedere?' in t and await page.locator('#askForm').count() == 0, t[:100])
        await page.fill('#q', 'green'); await page.wait_for_timeout(250)
        await page.click('#qloc .sres[data-act="splace"]'); await page.wait_for_timeout(500)
        t = await page.text_content('.mbox') or ''
        check('3 scelto il posto si apre subito la domanda su quel posto', await page.locator('#askForm').count() == 1 and 'Richmond Green' in t, t[:120])
        if SHOTS: await page.screenshot(path=f'{OUT}/06_chiedi_posto.png')
        await ev(page, "closeModal()"); await page.wait_for_timeout(250)
        await ev(page, "me=null;openAsk(null)"); await page.wait_for_timeout(300)
        await page.click('[data-act="pickMap"]'); await page.wait_for_timeout(500)
        check('3 "Tocca un punto sulla mappa": barra di istruzioni visibile', await page.is_visible('#pickbar'))
        if SHOTS: await page.screenshot(path=f'{OUT}/07_tocca_mappa.png')
        box = await page.locator('#map').bounding_box()
        await page.mouse.click(box['x'] + box['width'] / 2, box['y'] + 220); await page.wait_for_timeout(600)
        t = await page.text_content('.mbox') or ''
        check('3 toccando la mappa si apre la domanda su quel punto', await page.locator('#askForm').count() == 1 and 'Punto scelto sulla mappa' in t, t[:120])
        check('3 la barra sparisce dopo la scelta', not await page.is_visible('#pickbar'))
        await ev(page, "closeModal();setMe(51.4615,-0.3060,10)"); await page.wait_for_timeout(300)

        # ---------- storico: domande scadute con data, risposte e "Era lì", senza poter rispondere
        await ev(page, old_post('h-1', 'Com\'era la fiera in Piazza Vecchia?', 30, [('ha-1', 'Piena di gente, bellissima', 120), ('ha-2', 'Ho sentito che era bella', 4000)]) +
                 old_post('h-old', 'Domanda di due mesi fa', 24 * 60) + "0")
        await ev(page, "setTab('feed');actions.feedF('hist')"); await page.wait_for_timeout(900)
        f = await page.text_content('#v-feed') or ''
        check('storico: chip "Storico" nel feed', await page.locator('#v-feed [data-act="feedF"][data-id="hist"]').count() == 1)
        check('storico: la domanda scaduta compare con la data', 'fiera in Piazza Vecchia' in f and 'scaduta il' in f, f[:250])
        hq = await calls(page, "c=>c.table==='posts'&&c.filters.some(f=>f[0]==='expires_at'&&f[2]==='lt')")
        check('storico: chiede al database solo le scadute non di esempio', hq and any(f[0] == 'is_demo' and f[1] is False for f in hq[-1]['filters']), hq[-1] if hq else None)
        if SHOTS: await page.screenshot(path=f'{OUT}/08_storico.png')
        await page.click('#v-feed .sres[data-act="hist"]'); await page.wait_for_timeout(700)
        h = await page.text_content('.mbox') or ''
        check('storico: si apre in sola lettura con le risposte', 'Piena di gente' in h and await page.locator('#ansText').count() == 0, h[:200])
        check('storico: "Era lì" solo per chi era entro 500 m', h.count('Era lì') == 1, h.count('Era lì'))
        check('storico: data della domanda visibile', 'Domanda del' in h)
        if SHOTS: await page.screenshot(path=f'{OUT}/09_storico_aperto.png')
        await page.click('.mbox [data-act="histAgain"]'); await page.wait_for_timeout(500)
        check('storico: "Chiedi di nuovo qui" riapre la domanda con lo stesso testo', await page.input_value('#askText') == "Com'era la fiera in Piazza Vecchia?")
        await ev(page, "closeModal()"); await page.wait_for_timeout(250)
        await ev(page, "openSearch()"); await page.wait_for_timeout(300)
        await page.fill('#q', 'fiera'); await page.wait_for_timeout(1100)
        qh = await page.text_content('#qhist') or ''
        check('storico: la ricerca mostra anche le chiuse o scadute', 'fiera' in qh and 'Chiuse o scadute' in qh, qh[:150])
        await ev(page, "closeModal()")

        print('ERRORI JS:', errs)
        check('nessun errore JavaScript', not errs, errs)
        await b.close()
    print(f'\nRISULTATO: {len(OK)} ok, {len(KO)} no')
    sys.exit(1 if KO else 0)

asyncio.run(main())
