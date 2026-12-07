# App Locale – V16 – prove nel browser: notifiche riattivate dopo l'accesso, ricarico al ritorno in primo piano,
# categoria proposta dal testo, ricerca dentro i post, pulsanti che cambiano subito (senza ricaricare tutto),
# consenso privacy e posizione, avvisi nuovi/già visti con la distanza di adesso, pannello ridotto e
# scheda "posizione non disponibile". Usa lo stesso finto Supabase di test_v13. Uso: python3 tests/browser/test_v16.py
import asyncio, os, sys
SRC = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'test_v13.py'), encoding='utf-8').read().split('async def main')[0]
SRC = SRC.replace('PORT = 8780', 'PORT = 8787')
exec(SRC)

ME = '11111111-1111-1111-1111-111111111111'
SHOTS = '--shots' in sys.argv
OUT = os.environ.get('SHOTS_DIR', '/tmp/v16shots')

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--no-sandbox', '--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'])
        ctx = await b.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=2,
                                  geolocation={'latitude': 51.4615, 'longitude': -0.3060}, permissions=['geolocation'])
        await ctx.route('**/*', route)
        page = await ctx.new_page(); errs = []
        page.on('pageerror', lambda e: errs.append(str(e)))
        await login(page)
        if SHOTS: os.makedirs(OUT, exist_ok=True)

        # ---------- consenso: dopo l'iscrizione l'informativa risulta accettata, la posizione accesa solo col gesto
        prof = await page.evaluate("__T.profiles.find(p=>p.id==='%s')" % ME)
        check('consenso salvato all\'iscrizione (informativa + posizione accesa a mano)', bool(prof.get('privacy_accepted_at')) and prof.get('share_location') is True and bool(prof.get('location_consent_at')), prof)
        await ev(page, "openConsent()"); await page.wait_for_timeout(300)
        await page.mouse.click(195, 40); await page.wait_for_timeout(300)
        check('la finestra del consenso non si chiude toccando fuori', await ev(page, "modalKind==='consent'"))
        sw_on = await page.evaluate("document.querySelector('#cShare').classList.contains('on')")
        check('nel consenso la posizione parte spenta', not sw_on)
        if SHOTS: await page.screenshot(path=f'{OUT}/01_consenso.png')
        await page.evaluate("document.getElementById('cShare').click()"); await page.click('#cOk')  # V21: interruttore nascosto nel consenso, la funzione resta; await page.wait_for_timeout(1200)
        call = await page.evaluate("__calls.filter(c=>c.rpc==='accept_privacy').pop()")
        check('accetto e continuo: consenso salvato con la scelta sulla posizione', call and call['args']['p_share_location'] is True and call['args']['p_version'] == '2026-12-01', call)

        # ---------- pannello ridotto all'avvio con il riassunto
        st = await ev(page, "sheetState()")
        pulse = await page.text_content('#pulse') or ''
        check('all\'avvio il pannello è ridotto (la mappa resta visibile)', st == 'min', st)
        check('nel pannello ridotto: "Cosa succede intorno a me" e il riassunto', 'Cosa succede intorno a me' in (await page.text_content('#sheet')) and ('qui intorno' in pulse or 'tranquillo' in pulse), pulse)
        if SHOTS: await page.screenshot(path=f'{OUT}/02_home.png')
        await page.click('#sheet .here'); await page.wait_for_timeout(500)
        check('toccando il pannello si apre', await ev(page, "sheetState()") in ('mid', 'max'))  # V19: dalla Mappa si apre Home, a tutta altezza
        await page.click('#mapF [data-id="map"]'); await page.wait_for_timeout(500)  # V21: Home è una pagina, si torna con la voce Mappa
        pad = await ev(page, "ml.getPadding().bottom")
        check('la mappa lascia spazio al pannello (il tuo puntatore resta sopra)', pad > 150, pad)
        check('la mappa segue la posizione (⊕ evidenziato)', await ev(page, "followMe") and await page.evaluate("document.querySelector('[data-act=\"locate\"]').classList.contains('follow')"))
        await ev(page, "map.setView([51.47,-0.29],15)"); await page.wait_for_timeout(300)
        check('spostando la mappa altrove smette di seguire', not await ev(page, "followMe"))
        await page.click('[data-act="locate"]'); await page.wait_for_timeout(300)
        check('⊕ fa ripartire il segui-posizione', await ev(page, "followMe"))

        # ---------- posizione non disponibile
        await ev(page, "geoState='denied';renderGeoCard()"); await page.wait_for_timeout(200)
        g = await page.text_content('#geoCard') or ''
        check('permesso negato: istruzioni e alternative nel pannello', 'permesso' in g and 'Riprova' in g and 'Scegli sulla mappa' in g, g[:120])
        if SHOTS: await page.screenshot(path=f'{OUT}/03_posizione-negata.png')
        await ev(page, "geoState='timeout';renderGeoCard()"); await page.wait_for_timeout(200)
        g2 = await page.text_content('#geoCard') or ''
        check('GPS che non risponde: messaggio diverso dal permesso negato', 'GPS non trova' in g2 and 'permesso' not in g2, g2[:120])
        await ev(page, "geoState='ok';renderGeoCard()")

        # ---------- categoria: nessuna scelta di partenza, proposta dal testo
        await ev(page, "openAsk(null)"); await page.wait_for_timeout(300)
        none_on = await page.evaluate("!document.querySelector('#catChips .chip.on')")
        check('nuova domanda: nessuna categoria già scelta', none_on)
        await page.fill('#askText', "C'è la festa di Sant'Andrea stasera in piazza?"); await page.wait_for_timeout(200)
        on = await page.evaluate("(document.querySelector('#catChips .chip.on')||{}).dataset?.v")
        check('"festa" propone la categoria Eventi', on == 'eventi', on)
        if SHOTS: await page.screenshot(path=f'{OUT}/04_categoria.png')
        await page.fill('#askText', "Qualcuno sa dirmi una cosa?"); await page.wait_for_timeout(200)
        n0 = await page.evaluate("__calls.filter(c=>c.rpc==='create_post').length")
        await page.click('#askForm .pri'); await page.wait_for_timeout(500)
        n1 = await page.evaluate("__calls.filter(c=>c.rpc==='create_post').length")
        toast = await page.text_content('#toast') or ''
        last = await page.evaluate("(__calls.filter(c=>c.rpc==='create_post').pop()||{}).args||null")
        check('V21: senza categoria pubblica lo stesso (categorie facoltative)', n1 == n0 + 1 and last and last['p_categories'] == [] and last['p_kind'] == 'q', [toast, last])
        await ev(page, "closeModal()"); await page.wait_for_timeout(250)

        # ---------- ricerca dentro i post
        await ev(page, """__T.posts.push({id:'p-festa',kind:'q',category:'eventi',place_id:null,place_label:'Via Postorre, Gorlago',lat:51.4625,lng:-0.3050,radius_m:1000,
          body:"Com'è la festa di Sant'Andrea stasera?",author_id:'22222222-2222-2222-2222-222222222222',demo_author:null,is_demo:false,demo_offset_min:0,base_votes:0,base_confirms:0,best_answer_id:null,
          created_at:new Date(Date.now()-600000).toISOString(),expires_at:new Date(Date.now()+3*3600e3).toISOString(),photo_url:null});reloadSoon()""")
        await page.wait_for_timeout(1400)
        await ev(page, "openSearch()"); await page.wait_for_timeout(300)
        await page.fill('#q', 'sant andrea'); await page.wait_for_timeout(250)
        r1 = await page.text_content('#qposts') or ''
        check('cercando "sant andrea" trova il post (senza apostrofo né accenti)', 'Sant\'Andrea' in r1, r1[:120])
        await page.fill('#q', 'evento gorlago'); await page.wait_for_timeout(250)
        r2 = await page.text_content('#qposts') or ''
        check('"evento gorlago" lo trova per categoria e posto', 'Sant\'Andrea' in r2, r2[:120])
        if SHOTS: await page.screenshot(path=f'{OUT}/05_ricerca.png')
        await ev(page, "closeModal()"); await page.wait_for_timeout(250)

        # ---------- pulsanti che cambiano subito, senza ricaricare tutta la pagina
        await ev(page, "openThread('p-festa')"); await page.wait_for_timeout(400)
        before = (await page.text_content('.mbox [data-act="voteP"]')).strip()
        await page.evaluate("window.__T.__slow=true")
        await ev(page, "__calls.length=0")
        await page.click('.mbox [data-act="voteP"]'); await page.wait_for_timeout(120)
        after = (await page.text_content('.mbox [data-act="voteP"]')).strip()
        check('Utile cambia subito sullo schermo', before != after and 'Utile 1' in after, (before, after))
        await page.wait_for_timeout(400)
        reloads = await page.evaluate("__calls.filter(c=>c.table==='posts'&&c.op==='select').length")
        check('Utile non ricarica tutta la pagina', reloads == 0, reloads)
        await page.click('.mbox [data-act="react"][data-v="confirm"]'); await page.wait_for_timeout(150)
        check('Confermo cambia subito', 'Confermo 1' in (await page.text_content('.mbox [data-act="react"][data-v="confirm"]')))
        await ev(page, "for(let i=0;i<8;i++)__T.answers.push({id:'a-f'+i,post_id:'p-festa',body:'Risposta di prova numero '+i+' con un po\\' di testo per allungare la finestra',distance_m:80,author_id:'22222222-2222-2222-2222-222222222222',demo_author:null,is_demo:false,demo_offset_min:0,base_votes:0,created_at:new Date().toISOString(),photo_url:null});reloadSoon()")
        await page.wait_for_timeout(1400)
        sc0 = await page.evaluate("(()=>{const b=document.querySelector('#mbox');b.scrollTop=200;return b.scrollTop})()")
        await ev(page, "refreshModal()"); await page.wait_for_timeout(150)
        sc1 = await page.evaluate("document.querySelector('#mbox').scrollTop")
        check('un aggiornamento in arrivo non riporta la finestra in cima', sc0 > 0 and sc1 == sc0, (sc0, sc1))
        # se il database rifiuta, il pulsante torna com'era
        await ev(page, "window.__failNext={code:'P0001',message:'Non puoi interagire con questo utente'}")
        await page.click('.mbox [data-act="react"][data-v="resolved"]'); await page.wait_for_timeout(500)
        lab = (await page.text_content('.mbox [data-act="react"][data-v="resolved"]')).strip()
        check('se il database rifiuta, il pulsante torna com\'era con un messaggio', lab == 'Risolto' and 'Non salvato' in (await page.text_content('#toast')), lab)
        await ev(page, "closeModal()"); await page.wait_for_timeout(250)

        # ---------- ritorno in primo piano: ricarica le novità perse
        await ev(page, "lastLoad=0;__calls.length=0")
        await page.evaluate("document.dispatchEvent(new Event('visibilitychange'))"); await page.wait_for_timeout(1300)
        rl = await page.evaluate("__calls.filter(c=>c.table==='posts'&&c.op==='select').length")
        check('tornando nell\'app si ricaricano le novità (pin mancante #44)', rl >= 1, rl)
        await ev(page, "__T.posts.push({id:'p-nuovo',kind:'n',category:'traffico',place_id:null,place_label:'Richmond',lat:51.4600,lng:-0.3070,radius_m:1000,body:'Coda in centro',author_id:'22222222-2222-2222-2222-222222222222',demo_author:null,is_demo:false,demo_offset_min:0,base_votes:0,base_confirms:0,best_answer_id:null,created_at:new Date().toISOString(),expires_at:new Date(Date.now()+3600e3).toISOString(),photo_url:null});lastLoad=0")
        await page.evaluate("document.dispatchEvent(new Event('visibilitychange'))"); await page.wait_for_timeout(1400)
        pinNew = await page.evaluate("document.querySelectorAll('.q-pin.new').length")
        check('il pin nuovo compare da solo sulla mappa, con animazione', pinNew >= 1, pinNew)

        # ---------- notifiche: riattivate da sole dopo un nuovo accesso se il permesso c'è già
        await ev(page, """(async()=>{try{Object.defineProperty(Notification,'permission',{get:()=>'granted',configurable:true})}catch(e){}
          swReg={pushManager:{getSubscription:async()=>null,subscribe:async()=>({toJSON:()=>({endpoint:'https://push.example/x',keys:{p256dh:'p',auth:'a'}})})}};
          setPushOffByUser(false);await refreshPush();const a=pushState;
          setPushOffByUser(true);pushState='off';await refreshPush();const b=pushState;setPushOffByUser(false);window.__pushRes=[a,b]})()""")
        await page.wait_for_timeout(400); res = await page.evaluate("window.__pushRes")
        check('dopo un nuovo accesso le notifiche si riattivano da sole (permesso già dato)', res and res[0] == 'on', res)
        check('...ma non se la persona le ha spente lei dal Profilo', res and res[1] == 'off', res)

        # ---------- avvisi nuovi e già visti, con la distanza di adesso
        await ev(page, """__T.notifications.unshift({id:991,kind:'nearby',post_id:'p-festa',group_id:null,body:'Domanda a circa 100 m da dove eri, Giovanni su Via Postorre: “festa”',read_at:null,created_at:new Date().toISOString()},
          {id:992,kind:'answer',post_id:null,group_id:null,body:'Avviso già letto',read_at:new Date().toISOString(),created_at:new Date(Date.now()-3600e3).toISOString()});reloadSoon()""")
        await page.wait_for_timeout(1300)
        await ev(page, "setTab('act')"); await page.wait_for_timeout(400)
        un = await page.evaluate("document.querySelectorAll('#v-act .nrow.unread').length")
        rd = await page.evaluate("[...document.querySelectorAll('#v-act .box2.seen .nrow')].filter(r=>getComputedStyle(r.querySelector('.ndot')).backgroundColor!=='rgba(0, 0, 0, 0)').length")
        txt = await page.text_content('#v-act') or ''
        check('avvisi nuovi evidenziati con il pallino', un >= 1, un)
        check('avvisi già visti senza pallino', rd == 0, rd)
        check('accanto all\'avviso la distanza di adesso (come sulla mappa)', 'ora sei a' in txt, txt[:200])
        if SHOTS: await page.screenshot(path=f'{OUT}/06_attivita.png')
        await page.click('#v-act [data-act="readAll"]'); await page.wait_for_timeout(300)
        check('"Segna tutti come letti" svuota subito i nuovi', await page.evaluate("document.querySelectorAll('#v-act .nrow.unread').length") == 0)
        await ev(page, "setTab('map')"); await page.wait_for_timeout(300)

        # ---------- profilo: informativa e accensione della posizione con spiegazione
        await ev(page, "setTab('me');actions.meView('settings')"); await page.wait_for_timeout(400)  # V18: privacy e posizione sono in Impostazioni
        check('nel Profilo c\'è il link all\'informativa privacy', await page.locator('#v-me a[href="privacy.html"]').count() >= 1)
        await ev(page, "setTab('map')"); await page.wait_for_timeout(300)

        # ---------- foto profilo in un cerchio
        await ev(page, "openProfile('22222222-2222-2222-2222-222222222222')"); await page.wait_for_timeout(400)
        await page.click('.mbox [data-act="avZoom"]'); await page.wait_for_timeout(350)
        rad = await page.evaluate("getComputedStyle(document.querySelector('#lightbox img')).borderRadius")
        w = await page.evaluate("document.querySelector('#lightbox img').getBoundingClientRect().width")
        check('foto profilo aperta in un cerchio, non a tutto schermo', rad == '50%' and w <= 290, (rad, w))
        if SHOTS: await page.screenshot(path=f'{OUT}/07_foto-profilo.png')
        await page.click('#lightbox'); await page.wait_for_timeout(300)
        await ev(page, "closeModal()")

        print('ERRORI JS:', errs)
        check('nessun errore JavaScript', not errs)
        await b.close()
    srv.terminate()
    print(f'\nRISULTATO: {len(OK)} ok, {len(KO)} no')

asyncio.run(main())
