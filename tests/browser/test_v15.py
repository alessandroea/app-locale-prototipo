# App Locale – V15 – prove delle correzioni dopo la review di V14 (commit 20d267f):
# duplicati gestiti in modo chiaro, "Segui"/silenzia salvato nel database, gruppi a pagine,
# messaggio di eliminazione account allineato, uscita dell'amministratore da un gruppo.
# Usa lo stesso finto Supabase di test_v13. Uso: python3 tests/browser/test_v15.py
import asyncio, os, sys
SRC = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'test_v13.py'), encoding='utf-8').read().split('async def main')[0]
SRC = SRC.replace('PORT = 8780', 'PORT = 8785')
exec(SRC)

ME = '11111111-1111-1111-1111-111111111111'
DUP = lambda c: "{code:'23505',message:'duplicate key value violates unique constraint \"%s\"'}" % c

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--no-sandbox', '--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'])
        ctx = await b.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=2,
                                  geolocation={'latitude': 51.4615, 'longitude': -0.3060}, permissions=['geolocation'])
        await ctx.route('**/*', route)
        page = await ctx.new_page(); errs = []
        page.on('pageerror', lambda e: errs.append(str(e)))
        await login(page)

        # ---------- 3. duplicati: innocui solo quando è un doppio tocco
        await ev(page, "actions.editName()"); await page.wait_for_timeout(300)
        await page.fill('#nameIn', 'Ale'); await page.fill('#userIn', 'ale.nuovo'); await page.wait_for_timeout(700)
        await ev(page, "window.__failNext=" + DUP('profiles_username_uq'))
        await page.click('#nameForm .pri'); await page.wait_for_timeout(900)
        still_open = await ev(page, "modalKind==='name'&&!document.querySelector('#modal').classList.contains('hide')")
        msg = await page.text_content('#userMsg') or ''
        toast = await page.text_content('#toast') or ''
        check('3 nome utente già preso: il modulo resta aperto', still_open)
        check('3 nome utente già preso: messaggio comprensibile', 'preso' in msg and 'duplicate' not in toast and 'Profilo salvato' not in toast, (msg, toast))
        await ev(page, "closeModal()"); await page.wait_for_timeout(250)

        await ev(page, "window.__failNext=" + DUP('friendships_pair_uq') + ";actions.rfAdd('33333333-3333-3333-3333-333333333333')"); await page.wait_for_timeout(900)
        toast = await page.text_content('#toast') or ''
        check('3 richiesta di amicizia già esistente: messaggio chiaro', 'richiesta di amicizia' in toast and 'Richiesta inviata' not in toast, toast)

        await ev(page, "openThread('aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa')"); await page.wait_for_timeout(400)
        await ev(page, "window.__failNext=" + DUP('votes_post_uq'))
        await page.click('.mbox [data-act="voteP"]'); await page.wait_for_timeout(900)
        toast = await page.text_content('#toast') or ''
        check('3 doppio tocco su Utile: nessun errore mostrato', 'Non salvato' not in toast and 'duplicate' not in toast, toast)
        await ev(page, "closeModal()"); await page.wait_for_timeout(250)

        # ---------- 5. silenzia una discussione a cui ho già risposto
        await ev(page, "__T.answers.push({id:'a-mia',post_id:'p-gio',body:'Mia risposta',distance_m:50,author_id:'%s',demo_author:null,is_demo:false,demo_offset_min:0,base_votes:0,created_at:new Date().toISOString(),photo_url:null});__T.post_follows=[];reloadSoon()" % ME)
        await page.wait_for_timeout(1300)
        await ev(page, "openThread('p-gio')"); await page.wait_for_timeout(400)
        lab0 = (await page.text_content('.mbox [data-act="follow"]') or '').strip()
        check('5 dopo aver risposto la discussione risulta seguita', lab0 == 'Segui ✓', lab0)
        await page.click('.mbox [data-act="follow"]'); await page.wait_for_timeout(1300)
        call = await page.evaluate("__calls.filter(c=>c.rpc==='set_post_follow').pop()")
        lab1 = (await page.text_content('.mbox [data-act="follow"]') or '').strip()
        muted = await page.evaluate("__T.post_follows.some(f=>f.post_id==='p-gio'&&f.muted)")
        check('5 "Non seguire più" salva la scelta silenzia nel database', call and call['args']['p_state'] == 'mute' and muted, call)
        check('5 la discussione appare come Silenziata', lab1 == 'Silenziata', lab1)
        await page.click('.mbox [data-act="follow"]'); await page.wait_for_timeout(1300)
        lab2 = (await page.text_content('.mbox [data-act="follow"]') or '').strip()
        check('5 toccando di nuovo si torna a seguire', lab2 == 'Segui ✓' and await page.evaluate("__T.post_follows.some(f=>f.post_id==='p-gio'&&!f.muted)"), lab2)
        await ev(page, "closeModal()"); await page.wait_for_timeout(250)

        # ---------- 4. gruppi a pagine
        await ev(page, """(()=>{const t0=Date.now()-5*86400e3;
          for(let i=0;i<25;i++)__T.group_posts.push({id:'gt'+i,group_id:'g-rich',parent_id:null,author_id:'22222222-2222-2222-2222-222222222222',body:'Discussione '+i,photo_url:null,created_at:new Date(t0+i*60e3).toISOString()});
          for(let i=0;i<60;i++)__T.group_posts.push({id:'gr'+i,group_id:'g-rich',parent_id:'gp1',author_id:'22222222-2222-2222-2222-222222222222',body:'Risposta '+i,photo_url:null,created_at:new Date(Date.now()-3000e3+i*1000).toISOString()});
          __calls.length=0;reloadSoon()})()""")
        await page.wait_for_timeout(1400)
        bulk = await page.evaluate("__calls.some(c=>c.table==='group_posts'&&c.op==='select')")
        ov = await page.evaluate("__calls.some(c=>c.rpc==='group_overview')")
        check('4 all\'avvio niente più "ultimi 300 messaggi di tutti i gruppi", solo il riepilogo', ov and not bulk, (ov, bulk))
        await ev(page, "setTab('groups')"); await page.wait_for_timeout(300)
        card = await page.text_content('#v-groups') or ''
        check('4 elenco gruppi con il numero giusto di discussioni', '26 discussioni' in card, card[:200])
        await ev(page, "openGroup('g-rich')"); await page.wait_for_timeout(800)
        n1 = await page.evaluate("document.querySelectorAll('.mbox .gpost').length")
        more = await page.is_visible('.mbox [data-act="gMoreTopics"]')
        check('4 prima pagina: 20 discussioni e "Mostra discussioni precedenti"', n1 == 20 and more, (n1, more))
        await page.click('.mbox [data-act="gMoreTopics"]'); await page.wait_for_timeout(800)
        n2 = await page.evaluate("document.querySelectorAll('.mbox .gpost').length")
        more2 = await page.is_visible('.mbox [data-act="gMoreTopics"]')
        check('4 con le precedenti si vedono tutte le 26 discussioni', n2 == 26 and not more2, (n2, more2))
        first = await page.evaluate("document.querySelector('.mbox .gpost p').textContent")
        check('4 in cima la discussione con l\'ultima risposta', 'Mercatino' in first, first)
        await ev(page, "openGPost('gp1')"); await page.wait_for_timeout(800)
        r1 = await page.evaluate("document.querySelectorAll('.mbox .ans[style*=\"margin-left\"]').length")
        check('4 discussione lunga: ultime 50 risposte e "Mostra risposte precedenti"', r1 == 50 and await page.is_visible('.mbox [data-act="gMoreReplies"]'), r1)
        await page.click('.mbox [data-act="gMoreReplies"]'); await page.wait_for_timeout(800)
        r2 = await page.evaluate("document.querySelectorAll('.mbox .ans[style*=\"margin-left\"]').length")
        check('4 con le precedenti si vedono tutte le 61 risposte, in ordine', r2 == 61 and not await page.is_visible('.mbox [data-act="gMoreReplies"]'), r2)
        ps = await page.evaluate("[...document.querySelectorAll('.mbox .ans[style*=\"margin-left\"] p')].map(p=>p.textContent)")
        check('4 risposte in ordine: la più vecchia in cima, la più recente in fondo', ps[0] == 'Risposta 0' and ps[-1] == 'Dalle 10 alle 16 mi pare', (ps[:1], ps[-1:]))
        # una risposta nuova da un altro telefono compare dopo l'aggiornamento
        await ev(page, "__T.group_posts.push({id:'gr-new',group_id:'g-rich',parent_id:'gp1',author_id:'22222222-2222-2222-2222-222222222222',body:'Nuovissima',photo_url:null,created_at:new Date().toISOString()});reloadSoon()")
        await page.wait_for_timeout(1700)
        check('4 aggiornamento in tempo reale della discussione aperta', 'Nuovissima' in (await page.text_content('.mbox') or ''))
        await ev(page, "closeModal()"); await page.wait_for_timeout(250)

        # ---------- 6. account e gruppi
        await ev(page, "actions.delAccount()"); await page.wait_for_timeout(300)
        t = await page.text_content('.mbox') or ''
        check('6 il messaggio di eliminazione spiega cosa succede ai gruppi', 'amministratore' in t and 'più tempo' in t, t[:160])
        await ev(page, "closeModal()"); await page.wait_for_timeout(250)
        await ev(page, "__T.group_members.push({group_id:'g-ita',user_id:'%s',role:'owner',joined_at:new Date().toISOString()},{group_id:'g-ita',user_id:'22222222-2222-2222-2222-222222222222',role:'member',joined_at:new Date().toISOString()});reloadSoon()" % ME)
        await page.wait_for_timeout(1300)
        await ev(page, "openGroup('g-ita')"); await page.wait_for_timeout(500)
        check('6 l\'amministratore può uscire dal gruppo', await page.is_visible('.mbox [data-act="gLeave"]'))
        await page.click('.mbox [data-act="gLeave"]'); await page.wait_for_timeout(300)
        t = await page.text_content('.mbox') or ''
        check('6 prima di uscire spiega a chi passa il ruolo', 'ruolo passa' in t, t[:160])
        await ev(page, "closeModal()"); await page.wait_for_timeout(250)

        print('ERRORI JS:', errs)
        check('nessun errore JavaScript', not errs)
        await b.close()
    srv.terminate()
    print(f'\nRISULTATO: {len(OK)} ok, {len(KO)} no')

asyncio.run(main())
