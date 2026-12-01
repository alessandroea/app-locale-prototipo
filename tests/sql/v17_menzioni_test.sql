-- Test V17: menzioni con @nomeutente. Si lancia nello SQL Editor di Supabase (o con execute_sql).
-- Tutto viene annullato alla fine (contiene una cancellazione di prova: se lo strumento chiede conferma, è normale).
-- Ultima esecuzione: 01/12/2026, 7 controlli su 7 OK.
do $t$
declare
  A uuid := (select id from public.profiles where username = 'ale23aga');
  G uuid := (select id from public.profiles where username = 'assolarigiovanni');
  B uuid := (select id from public.profiles where username = 'ele.berna96');
  out text := ''; pid uuid; aid uuid; gid uuid; n int; r text;
begin
  out := out || case when public.mentions_in('ciao @AssolariGiovanni e @ele.berna96. Ciao @@x @ab a@mail.com @ale23aga @ale23aga')
                          @> array['assolarigiovanni','ele.berna96','ale23aga'] and cardinality(public.mentions_in('mail a@mail.com')) = 0
                     then 'OK 1: riconosce i @nomi (maiuscole, punto finale) e ignora le email | ' else 'ERRORE 1 | ' end;
  perform set_config('request.jwt.claims', json_build_object('sub',A,'role','authenticated','email',(select email from auth.users where id=A))::text, true);
  set local role authenticated;
  pid := public.create_post('q','eventi',null,'Piazza',45.70,9.83,5000,3,'Domanda senza tag',null);
  out := out || 'OK 2: post senza menzioni pubblicato | ';
  pid := public.create_post('q','eventi',null,'Piazza',45.70,9.83,5000,3,'Chi è in piazza? @ele.berna96 tu ci sei?',null);
  reset role;
  select body into r from public.notifications where user_id = B and post_id = pid and kind = 'mention';
  out := out || case when r like '% ti ha menzionato: “Chi è in piazza?%' then 'OK 3: avviso di menzione nel post | ' else 'ERRORE 3: ' || coalesce(r,'nessuno') || ' | ' end;
  perform set_config('request.jwt.claims', json_build_object('sub',G,'role','authenticated','email',(select email from auth.users where id=G))::text, true);
  set local role authenticated;
  aid := public.add_answer(pid, '@ale23aga sì, c''è musica', null, null, null);
  reset role;
  select count(*), max(kind) into n, r from public.notifications where user_id = A and post_id = pid;
  out := out || case when n = 1 and r = 'mention' then 'OK 4: chi è già avvisato riceve un solo avviso (menzione) | ' else 'ERRORE 4: ' || n || ' ' || coalesce(r,'') || ' | ' end;
  insert into public.user_blocks (blocker, blocked) values (B, G);
  perform set_config('request.jwt.claims', json_build_object('sub',G,'role','authenticated','email',(select email from auth.users where id=G))::text, true);
  set local role authenticated;
  aid := public.add_answer(pid, 'Anche @ele.berna96 lo sa', null, null, null);
  reset role;
  select count(*) into n from public.notifications where user_id = B and post_id = pid and actor_id = G;
  out := out || case when n = 0 then 'OK 5: nessun avviso a chi ha bloccato | ' else 'ERRORE 5 | ' end;
  delete from public.user_blocks where blocker = B and blocked = G;
  perform set_config('request.jwt.claims', json_build_object('sub',A,'role','authenticated','email',(select email from auth.users where id=A))::text, true);
  set local role authenticated;
  gid := public.create_group('Gruppo prova V17', '', '#2f6fe4', null);
  insert into public.group_posts (group_id, author_id, body) values (gid, A, 'Ciao @assolarigiovanni e @ele.berna96');
  reset role;
  select count(*) into n from public.notifications where group_id = gid and kind = 'mention';
  out := out || case when n = 0 then 'OK 6: nei gruppi niente avviso a chi non è membro | ' else 'ERRORE 6: ' || n || ' | ' end;
  insert into public.group_members (group_id, user_id, role) values (gid, G, 'member');
  perform set_config('request.jwt.claims', json_build_object('sub',A,'role','authenticated','email',(select email from auth.users where id=A))::text, true);
  set local role authenticated;
  insert into public.group_posts (group_id, author_id, body) values (gid, A, 'Di nuovo @assolarigiovanni');
  reset role;
  select count(*) into n from public.notifications where group_id = gid and user_id = G and kind = 'mention';
  out := out || case when n = 1 then 'OK 6b: il membro taggato riceve un solo avviso | ' else 'ERRORE 6b: ' || n || ' | ' end;
  raise exception 'RISULTATI V17 (tutto annullato): %', out;
end $t$;
