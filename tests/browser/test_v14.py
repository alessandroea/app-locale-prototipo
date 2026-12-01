# App Locale – V14 – prove della rifinitura grafica: niente sfarfallio, segni della mappa riusati,
# doppio tocco, chiusura dei pannelli, permesso di posizione dopo l'accesso, foto profilo apribile.
# Usa lo stesso finto Supabase di test_v13. Uso: python3 tests/browser/test_v14.py (opzione --shots per le schermate)
import asyncio, os, sys
SRC = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'test_v13.py'), encoding='utf-8').read().split('async def main')[0]
SRC = SRC.replace('PORT = 8780', 'PORT = 8782')
exec(SRC)
SHOTS = '--shots' in sys.argv
OUT = os.environ.get('SHOTS_DIR', '/tmp/shots14')

async def main():
    os.makedirs(OUT, exist_ok=True)
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--no-sandbox', '--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'])
        for scheme in (['light', 'dark'] if SHOTS else ['light']):
            ctx = await b.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=2, color_scheme=scheme,
                                      geolocation={'latitude': 51.4615, 'longitude': -0.3060}, permissions=['geolocation'])
            await ctx.route('**/*', route)
            # conta le richieste di posizione fatte dalla pagina
            await ctx.add_init_script("""window.__geo=0;const _w=navigator.geolocation.watchPosition.bind(navigator.geolocation);
              navigator.geolocation.watchPosition=(...a)=>{window.__geo++;return _w(...a)}""")
            page = await ctx.new_page(); errs = []
            page.on('pageerror', lambda e: errs.append(str(e)))
            await page.goto(BASE); await page.wait_for_timeout(1200)
            if scheme == 'light':
                check('posizione non chiesta sulla schermata di accesso', await page.evaluate('window.__geo') == 0)
            await login(page)
            if scheme == 'light':
                check('posizione chiesta una volta dopo l\'accesso', await page.evaluate('window.__geo') == 1, await page.evaluate('window.__geo'))
                # sfarfallio: la foto in alto e i segni della mappa restano gli stessi elementi quando il GPS si aggiorna
                await ev(page, "window.__img=document.querySelector('#topAv img,#topAv span');window.__mk=[...document.querySelectorAll('.maplibregl-marker')]")
                n0 = await page.evaluate("document.querySelectorAll('.maplibregl-marker').length")
                for i in range(5):
                    await ev(page, f"setMe(51.4615+{i}*0.00002,-0.3060,20)"); await page.wait_for_timeout(150)
                await ev(page, "render()"); await page.wait_for_timeout(200)
                same_av = await page.evaluate("document.querySelector('#topAv img,#topAv span')===window.__img")
                same_mk = await page.evaluate("window.__mk.every(m=>m.isConnected)")
                n1 = await page.evaluate("document.querySelectorAll('.maplibregl-marker').length")
                check('foto in alto non ridisegnata ai piccoli spostamenti', same_av)
                check('segni della mappa riusati (nessuno ricreato)', same_mk and n0 == n1, (n0, n1))
                # spostamento grande: la lista si aggiorna
                await ev(page, "setMe(51.4700,-0.2950,20)"); await page.wait_for_timeout(300)
                check('dopo 1 km la mappa si aggiorna', await page.evaluate("document.querySelectorAll('.maplibregl-marker').length") >= 1)
                # doppio tocco su Utile: una sola scrittura, nessun messaggio tecnico
                await ev(page, "openThread('aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa')"); await page.wait_for_timeout(500)
                await page.evaluate("()=>{const b=document.querySelector('.mbox [data-act=\"voteP\"]');b.click();b.click();b.click()}")
                await page.wait_for_timeout(900)
                votes = await page.evaluate("__calls.filter(c=>c.table==='votes'&&c.op==='insert').length")
                check('tre tocchi veloci su Utile = un solo voto', votes == 1, votes)
                check('nessun messaggio tecnico', 'duplicate' not in (await page.text_content('#toast') or ''))
                # chiusura morbida
                await ev(page, "closeModal()"); await page.wait_for_timeout(40)
                closing = await page.evaluate("document.querySelector('#modal').classList.contains('closing')")
                await page.wait_for_timeout(260)
                hidden = await page.evaluate("document.querySelector('#modal').classList.contains('hide')")
                check('il pannello si chiude con animazione e poi sparisce', closing and hidden, (closing, hidden))
                # riaprire subito dopo la chiusura non lascia il pannello nascosto
                await ev(page, "openThread('aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa');closeModal();openThread('aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa')"); await page.wait_for_timeout(300)
                check('riaprire durante la chiusura funziona', await page.is_visible('#mbox'))
                await ev(page, "closeModal()"); await page.wait_for_timeout(250)
                # foto profilo apribile
                await ev(page, "openProfile('22222222-2222-2222-2222-222222222222')"); await page.wait_for_timeout(400)
                await page.click('.mbox [data-act="avZoom"]'); await page.wait_for_timeout(300)
                check('la foto profilo si apre (V16: in un cerchio sopra la scheda)', await page.locator('#lightbox:not(.hide) img').count() == 1)
                await page.click('#lightbox'); await page.wait_for_timeout(300)
                await ev(page, "closeModal()"); await page.wait_for_timeout(250)
                # lo scheletro di caricamento non si allarga
                anim = await page.evaluate("(()=>{const d=document.createElement('div');d.className='skel';document.body.appendChild(d);const a=getComputedStyle(d).animationName;d.remove();return a})()")
                check('scheletro di caricamento: pulsa senza ingrandirsi', anim == 'pulse', anim)
            if SHOTS:
                for t in ['map', 'feed', 'groups', 'act', 'me']:
                    await ev(page, f"closeModal();setTab('{t}')"); await page.wait_for_timeout(700)
                    await page.screenshot(path=f'{OUT}/{scheme}_{t}.png')
                await ev(page, "setTab('map');openThread('aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa')"); await page.wait_for_timeout(700)
                await page.screenshot(path=f'{OUT}/{scheme}_thread.png')
                await ev(page, "closeModal();openAsk(null)"); await page.wait_for_timeout(700)
                await page.screenshot(path=f'{OUT}/{scheme}_ask.png')
                await ev(page, "closeModal();openGroup('g-rich')"); await page.wait_for_timeout(700)
                await page.screenshot(path=f'{OUT}/{scheme}_group.png')
            check(f'nessun errore JavaScript ({scheme})', not errs, errs[:3])
            await ctx.close()
        if SHOTS:
            ctx = await b.new_context(viewport={'width': 1280, 'height': 820}, geolocation={'latitude': 51.4615, 'longitude': -0.3060}, permissions=['geolocation'])
            await ctx.route('**/*', route); page = await ctx.new_page(); await login(page)
            await page.wait_for_timeout(800); await page.screenshot(path=f'{OUT}/desktop_map.png')
            await ev(page, "openThread('aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa')"); await page.wait_for_timeout(600)
            await page.screenshot(path=f'{OUT}/desktop_thread.png'); await ctx.close()
        await b.close()

try:
    asyncio.run(main())
finally:
    srv.terminate()
print(f'\nRISULTATO: {len(OK)} ok, {len(KO)} no')
sys.exit(1 if KO else 0)
