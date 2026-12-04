# App Locale – V17 – prove nel browser: menzioni @ (suggerimenti, inserimento, nomi evidenziati, "Rispondi a @"),
# nuovi raggi della domanda, bollino "Era lì" entro 500 m, invito "Sei qui: puoi rispondere tu".
# Usa lo stesso finto Supabase di test_v13. Uso: python3 tests/browser/test_v17.py [--shots]
import asyncio, os, sys
SRC = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'test_v13.py'), encoding='utf-8').read().split('async def main')[0]
SRC = SRC.replace('PORT = 8780', 'PORT = 8789')
exec(SRC)

GIO = '22222222-2222-2222-2222-222222222222'
SHOTS = '--shots' in sys.argv
OUT = os.environ.get('SHOTS_DIR', '/tmp/v17shots')

def post(pid, body, lat, lng, radius=5000, author=GIO, mins=5):
    return ("__T.posts.push({id:'%s',kind:'q',category:'info',place_id:null,place_label:'Piazza',lat:%s,lng:%s,radius_m:%d,body:%r,author_id:'%s',"
            "demo_author:null,is_demo:false,demo_offset_min:0,base_votes:0,base_confirms:0,best_answer_id:null,created_at:new Date(Date.now()-%d*60e3).toISOString(),"
            "expires_at:new Date(Date.now()+3*3600e3).toISOString(),photo_url:null})") % (pid, lat, lng, radius, body, author, mins)

def answer(aid, pid, body, dist, author=GIO):
    return ("__T.answers.push({id:'%s',post_id:'%s',body:%r,distance_m:%d,author_id:'%s',demo_author:null,is_demo:false,demo_offset_min:0,base_votes:0,"
            "created_at:new Date().toISOString(),photo_url:null})") % (aid, pid, body, dist, author)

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

        # ---------- invito: domanda vicina (300 m) senza risposte da chi è sul posto
        await ev(page, post('p-vic', 'Il mercato in piazza è aperto oggi?', 51.4640, -0.3060) + ";" +
                       answer('a-lontano', 'p-vic', 'Credo di sì, ma sono a casa', 3000) + ";reloadSoon()")
        await page.wait_for_timeout(1400)
        await ev(page, "invAt=0;setMe(51.4615,-0.3060,10)"); await page.wait_for_timeout(500)
        inv = await page.text_content('#invite') or ''
        check('arrivando vicino a una domanda senza risposta dal posto compare l\'invito', 'Sei qui' in inv and 'mercato' in inv, inv[:120])
        if SHOTS: await page.screenshot(path=f'{OUT}/01_invito.png')
        await page.click('#invite [data-act="invClose"]'); await page.wait_for_timeout(200)
        await ev(page, "invAt=0;checkInvite()"); await page.wait_for_timeout(200)
        check('lo stesso invito non torna una seconda volta', (await page.text_content('#invite') or '').strip() == '')

        # ---------- Era lì (aggiornato in V20: entro la zona della domanda, al massimo 2 km; prima sempre 500 m)
        await ev(page, post('p-era', 'Coda alla posta?', 51.4700, -0.3060, radius=5000) + ";" +
                       answer('a-800', 'p-era', 'Da qui vedo poca gente', 800) + ";" + answer('a-200', 'p-era', 'Sono davanti: 3 persone', 200) + ";" +
                       answer('a-2600', 'p-era', 'Sento che è lunga', 2600) + ";reloadSoon()")
        await page.wait_for_timeout(1400)
        await ev(page, "openThread('p-era')"); await page.wait_for_timeout(400)
        badges = await page.evaluate("[...document.querySelectorAll('.mbox .ans')].map(a=>[a.querySelector('p').textContent,!!a.querySelector('.near')&&a.querySelector('.near').textContent.includes('Era lì')])")
        b800 = [x[1] for x in badges if 'poca gente' in x[0]]; b200 = [x[1] for x in badges if '3 persone' in x[0]]; b2600 = [x[1] for x in badges if 'lunga' in x[0]]
        check('"Era lì" a chi ha risposto da 200 m', b200 == [True], badges)
        check('V20: "Era lì" da 800 m in una zona di 5 km (limite 2 km)', b800 == [True], badges)
        check('V20: niente "Era lì" da 2,6 km anche se dentro il raggio di 5 km', b2600 == [False], badges)
        ok = await page.text_content('.mbox .composer') or ''
        check('V20: chi è entro 2 km vede che avrà il bollino', 'entro 2 km' in ok, ok[:120])

        # ---------- menzioni: suggerimenti, inserimento, Rispondi a @
        await page.click('#ansText'); await page.keyboard.type('Ciao @gi'); await page.wait_for_timeout(300)
        pop = await page.text_content('.mbox .mpop') or ''
        vis = await page.is_visible('.mbox .mpop')
        check('scrivendo @gi compare il suggerimento (chi è nella discussione)', vis and 'giovanni' in pop and 'nella discussione' in pop, pop[:120])
        if SHOTS: await page.screenshot(path=f'{OUT}/02_suggerimenti.png')
        await page.dispatch_event('.mbox .mpop [data-mu="giovanni"]', 'pointerdown'); await page.wait_for_timeout(200)
        val = await page.input_value('#ansText')
        check('toccando il suggerimento si inserisce @giovanni', val == 'Ciao @giovanni ', val)
        await page.fill('#ansText', '')
        btn = page.locator('.mbox [data-act="replyTo"]').first
        check('sotto le risposte degli altri c\'è "Rispondi a @nome"', await btn.count() == 1 and 'Rispondi a @giovanni' in (await btn.text_content()))
        await btn.click(); await page.wait_for_timeout(250)
        check('"Rispondi a @giovanni" prepara la risposta con il tag', (await page.input_value('#ansText')).startswith('@giovanni '))
        await ev(page, "closeModal()"); await page.wait_for_timeout(250)

        # nomi taggati evidenziati e cliccabili
        await ev(page, answer('a-tag', 'p-era', 'Chiedete a @giovanni, lui è lì. Grazie @nessuno', 150) + ";reloadSoon()")
        await page.wait_for_timeout(1400)
        await ev(page, "openThread('p-era')"); await page.wait_for_timeout(400)
        m = await page.evaluate("[...document.querySelectorAll('.mbox .mention')].map(x=>x.textContent)")
        check('i @nomi esistenti sono evidenziati, quelli inesistenti no', m == ['@giovanni'], m)
        if SHOTS: await page.screenshot(path=f'{OUT}/03_menzione.png')
        await page.click('.mbox .mention'); await page.wait_for_timeout(400)
        check('toccando @giovanni si apre il suo profilo', 'Giovanni' in (await page.text_content('.mbox') or '') and await ev(page, "modalKind!=='thread'"))
        await ev(page, "closeModal()"); await page.wait_for_timeout(250)

        # suggerimenti nella nuova domanda: amici; chiunque solo con nome esatto
        await ev(page, "PROF['99999999-9999-9999-9999-999999999999']={n:'Sconosciuto',c:'#888',u:'sconosciuto.x'};openAsk(null)"); await page.wait_for_timeout(300)
        await page.click('#askText'); await page.keyboard.type('Qualcuno al bar? @'); await page.wait_for_timeout(300)
        pop = await page.text_content('#askForm .mpop') or ''
        check('nella nuova domanda si suggeriscono gli amici', 'giovanni' in pop and 'amico' in pop and 'sconosciuto' not in pop, pop[:120])
        await page.keyboard.type('sconosciuto.x'); await page.wait_for_timeout(300)
        pop2 = await page.text_content('#askForm .mpop') or ''
        check('chi non è amico compare solo scrivendo il nome utente esatto', 'sconosciuto.x' in pop2 and 'nome utente' in pop2, pop2[:120])

        # ---------- raggi nuovi
        segs = await page.evaluate("[...document.querySelectorAll('#askForm [data-name=\"radius\"] button')].map(b=>[b.textContent,b.classList.contains('on')])")
        check('raggi 500 m, 2 km, 5 km, 20 km con 5 km già scelto', [x[0] for x in segs] == ['500 m', '2 km', '5 km', '20 km'] and [x[0] for x in segs if x[1]] == ['5 km'], segs)
        if SHOTS: await page.screenshot(path=f'{OUT}/04_raggi.png')
        await ev(page, "closeModal()"); await page.wait_for_timeout(250)

        # ---------- gruppi: suggerimenti tra i membri e "Rispondi a @"
        await ev(page, "__T.group_members.push({group_id:'g-rich',user_id:'11111111-1111-1111-1111-111111111111',role:'member',joined_at:new Date().toISOString()});reloadSoon()")
        await page.wait_for_timeout(1400)
        await ev(page, "openGPost('gp1')"); await page.wait_for_timeout(900)
        rb = page.locator('.mbox [data-act="replyTo"]')
        check('nei gruppi c\'è "Rispondi a @nome" sotto le risposte', await rb.count() >= 1)
        await page.click('#gText'); await page.keyboard.type('@gio'); await page.wait_for_timeout(300)
        check('nei gruppi i suggerimenti funzionano', 'giovanni' in (await page.text_content('.mbox .mpop') or ''))
        await ev(page, "closeModal()")

        print('ERRORI JS:', errs)
        check('nessun errore JavaScript', not errs)
        await b.close()
    srv.terminate()
    print(f'\nRISULTATO: {len(OK)} ok, {len(KO)} no')

asyncio.run(main())
