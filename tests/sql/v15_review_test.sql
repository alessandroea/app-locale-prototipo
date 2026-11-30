-- Test V15 correzioni dopo la review di V14. Si lancia nello SQL Editor di Supabase (o con execute_sql).
-- Tutto avviene dentro un blocco che alla fine annulla ogni modifica: il database resta com'era.
-- Il risultato è nel messaggio finale: ogni riga è OK o ERRORE.
-- Ultima esecuzione: 30/11/2026, 16 controlli su 16 OK.
do $t$
declare
  A uuid := (select id from public.profiles where display_name = 'Alessandro' limit 1);
  G uuid := (select id from public.profiles where display_name = 'Giovanni' limit 1);
  T uuid := (select id from public.profiles where display_name = 'Alessandro Agazzi' limit 1);
  X uuid := gen_random_uuid();
  out text := ''; n int; n2 int; pid uuid; tid uuid; aid uuid; gid uuid; gtop uuid; v_last timestamptz; r text;
begin
  ------------------------------------------------------------------ 1. blocco anche nelle scritture
  perform set_config('request.jwt.claims', json_build_object('sub',G,'role','authenticated','email',(select email from auth.users where id=G))::text, true);
  set local role authenticated;
  pid := public.create_post('q', 'info', null, 'Prova blocco', 51.46, -0.30, 1000, 3, 'Domanda di Giovanni per la prova', null);
  reset role;
  perform set_config('request.jwt.claims', json_build_object('sub',T,'role','authenticated','email',(select email from auth.users where id=T))::text, true);
  set local role authenticated;
  tid := public.create_post('q', 'info', null, 'Prova controllo', 51.46, -0.30, 1000, 3, 'Domanda di controllo', null);
  reset role;
  insert into public.user_blocks (blocker, blocked) values (G, A);           -- Giovanni blocca Alessandro

  perform set_config('request.jwt.claims', json_build_object('sub',A,'role','authenticated','email',(select email from auth.users where id=A))::text, true);
  set local role authenticated;
  begin perform public.add_answer(pid, 'Risposta da bloccato', null, null, null); out := out || 'ERRORE 1: risposta a chi ti ha bloccato accettata | ';
  exception when others then out := out || case when sqlerrm like 'Non puoi interagire%' then 'OK 1: add_answer rifiutata col blocco | ' else 'ERRORE 1: ' || sqlerrm || ' | ' end; end;
  begin insert into public.votes (user_id, post_id) values (A, pid); out := out || 'ERRORE 1b: voto accettato | ';
  exception when others then out := out || 'OK 1b: voto rifiutato | '; end;
  begin insert into public.post_reactions (post_id, user_id, kind) values (pid, A, 'confirm'); out := out || 'ERRORE 1c: conferma accettata | ';
  exception when others then out := out || 'OK 1c: conferma rifiutata | '; end;
  begin perform public.set_post_follow(pid, 'follow'); out := out || 'ERRORE 1d: Segui accettato | ';
  exception when others then out := out || 'OK 1d: Segui rifiutato | '; end;
  begin perform public.add_answer(tid, 'Risposta normale', null, null, null); out := out || 'OK 1e: risposta a un utente non bloccato funziona | ';
  exception when others then out := out || 'ERRORE 1e: ' || sqlerrm || ' | '; end;
  reset role;

  -- risposte nei gruppi: Giovanni apre una discussione, Alessandro (bloccato) non può rispondere
  perform set_config('request.jwt.claims', json_build_object('sub',A,'role','authenticated','email',(select email from auth.users where id=A))::text, true);
  set local role authenticated;
  gid := public.create_group('Gruppo di prova V15', 'prova', '#2f6fe4', null);
  reset role;
  insert into public.group_members (group_id, user_id, role, joined_at) values (gid, G, 'member', now() + interval '1 minute');
  insert into public.group_members (group_id, user_id, role, joined_at) values (gid, T, 'member', now() + interval '2 minutes');
  insert into public.group_posts (group_id, author_id, body) values (gid, G, 'Discussione di Giovanni') returning id into gtop;
  perform set_config('request.jwt.claims', json_build_object('sub',A,'role','authenticated','email',(select email from auth.users where id=A))::text, true);
  set local role authenticated;
  begin insert into public.group_posts (group_id, parent_id, author_id, body) values (gid, gtop, A, 'Risposta da bloccato'); out := out || 'ERRORE 1f: risposta nel gruppo accettata | ';
  exception when others then out := out || 'OK 1f: risposta nel gruppo rifiutata | '; end;
  reset role;
  delete from public.user_blocks where blocker = G and blocked = A;

  ------------------------------------------------------------------ 2. silenzia la discussione
  perform set_config('request.jwt.claims', json_build_object('sub',A,'role','authenticated','email',(select email from auth.users where id=A))::text, true);
  set local role authenticated;
  perform public.add_answer(pid, 'Prima risposta di Alessandro', null, null, null);
  perform public.set_post_follow(pid, 'mute');
  reset role;
  perform set_config('request.jwt.claims', json_build_object('sub',G,'role','authenticated','email',(select email from auth.users where id=G))::text, true);
  set local role authenticated;
  perform public.set_post_follow(pid, 'mute');                               -- anche l'autore silenzia
  reset role;
  select count(*) into n from public.notifications where post_id = pid and user_id = A;
  select count(*) into n2 from public.notifications where post_id = pid and user_id = G;
  perform set_config('request.jwt.claims', json_build_object('sub',T,'role','authenticated','email',(select email from auth.users where id=T))::text, true);
  set local role authenticated;
  perform public.add_answer(pid, 'Risposta di un terzo', null, null, null);
  insert into public.post_reactions (post_id, user_id, kind) values (pid, T, 'confirm');
  reset role;
  out := out || case when (select count(*) from public.notifications where post_id = pid and user_id = A) = n
                 then 'OK 2: chi ha risposto e ha silenziato non riceve avvisi | ' else 'ERRORE 2: avviso arrivato nonostante silenzia | ' end;
  out := out || case when (select count(*) from public.notifications where post_id = pid and user_id = G) = n2
                 then 'OK 2b: anche l''autore può silenziare (risposte e conferme) | ' else 'ERRORE 2b | ' end;
  perform set_config('request.jwt.claims', json_build_object('sub',A,'role','authenticated','email',(select email from auth.users where id=A))::text, true);
  set local role authenticated;
  r := public.set_post_follow(pid, 'follow');
  reset role;
  select count(*) into n from public.notifications where post_id = pid and user_id = A;
  perform set_config('request.jwt.claims', json_build_object('sub',T,'role','authenticated','email',(select email from auth.users where id=T))::text, true);
  set local role authenticated;
  perform public.add_answer(pid, 'Altra risposta', null, null, null);
  reset role;
  out := out || case when (select count(*) from public.notifications where post_id = pid and user_id = A) = n + 1
                 then 'OK 2c: riattivando Segui gli avvisi tornano | ' else 'ERRORE 2c | ' end;

  ------------------------------------------------------------------ 3. discussioni dei gruppi a pagine
  for n in 1..25 loop
    insert into public.group_posts (group_id, author_id, body, created_at) values (gid, T, 'Discussione ' || n, now() - make_interval(mins => 100 - n));
  end loop;
  perform set_config('request.jwt.claims', json_build_object('sub',A,'role','authenticated','email',(select email from auth.users where id=A))::text, true);
  set local role authenticated;
  select count(*), min(last_at) into n, v_last from public.group_topics(gid, null, 20);
  select count(*) into n2 from public.group_topics(gid, v_last, 20);
  out := out || case when n = 20 and n2 = 6 then 'OK 3: 20 discussioni + 6 nella pagina precedente | ' else 'ERRORE 3: ' || n || ' + ' || n2 || ' | ' end;
  select topics into n from public.group_overview() where group_id = gid;
  out := out || case when n = 26 then 'OK 3b: riepilogo con il numero di discussioni | ' else 'ERRORE 3b: ' || coalesce(n, -1) || ' | ' end;
  reset role;
  insert into public.user_blocks (blocker, blocked) values (A, T);
  perform set_config('request.jwt.claims', json_build_object('sub',A,'role','authenticated','email',(select email from auth.users where id=A))::text, true);
  set local role authenticated;
  select count(*) into n from public.group_topics(gid, null, 100);
  out := out || case when n = 1 then 'OK 3c: le pagine rispettano i blocchi | ' else 'ERRORE 3c: ' || n || ' | ' end;
  reset role;
  delete from public.user_blocks where blocker = A and blocked = T;

  ------------------------------------------------------------------ 4. l'amministratore se ne va
  delete from public.group_members where group_id = gid and user_id = A;      -- come quando A elimina l'account
  select user_id::text into r from public.group_members where group_id = gid and role = 'owner';
  out := out || case when r = G::text then 'OK 4: amministratore passato al membro più vecchio | ' else 'ERRORE 4: ' || coalesce(r, 'nessuno') || ' | ' end;
  delete from public.group_members where group_id = gid and user_id = T;
  delete from public.group_members where group_id = gid and user_id = G;
  select count(*) into n from public.groups where id = gid;
  out := out || case when n = 0 then 'OK 4b: gruppo rimasto vuoto eliminato | ' else 'ERRORE 4b: gruppo rimasto | ' end;

  -- account vero: utente di prova che crea un gruppo con un altro membro, poi l'account viene eliminato
  insert into auth.users (id, instance_id, aud, role, email, raw_user_meta_data, created_at, updated_at)
  values (X, '00000000-0000-0000-0000-000000000000', 'authenticated', 'authenticated', 'prova.v15@example.com', '{"name":"Prova V15"}', now(), now());
  insert into public.groups (name, description, created_by) values ('Gruppo account prova V15', '', X) returning id into gid;
  insert into public.group_members (group_id, user_id, role, joined_at) values (gid, X, 'owner', now()), (gid, G, 'member', now() + interval '1 minute');
  delete from auth.users where id = X;
  select user_id::text into r from public.group_members where group_id = gid and role = 'owner';
  out := out || case when r = G::text then 'OK 4c: eliminando l''account il gruppo resta con un amministratore | ' else 'ERRORE 4c: ' || coalesce(r, 'nessuno') || ' | ' end;
  -- l'amministratore elimina il gruppo: nessun errore dal passaggio di ruolo
  perform set_config('request.jwt.claims', json_build_object('sub',G,'role','authenticated','email',(select email from auth.users where id=G))::text, true);
  set local role authenticated;
  delete from public.groups where id = gid;
  reset role;
  select count(*) into n from public.groups where id = gid;
  out := out || case when n = 0 then 'OK 4d: l''amministratore elimina il gruppo senza errori | ' else 'ERRORE 4d | ' end;

  raise exception 'RISULTATI V15 (tutto annullato): %', out;
end $t$;
