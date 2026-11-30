-- App Locale – V15 (2026-11-30): correzioni dopo la review esterna (ChatGPT) di V14, commit 20d267f
-- Applicata sul progetto Supabase "app-locale" (migrazione v15_correzioni_review).
-- Compatibile con l'app V14 ancora online: aggiunge controlli, colonne con valore di default e funzioni nuove.

-- ===== 1. Blocco utenti anche nelle scritture =====
-- Prima il blocco nascondeva i contenuti, ma conoscendo l'ID si poteva ancora rispondere, votare,
-- confermare, seguire o rispondere in un gruppo a un utente bloccato (o che ti ha bloccato).
-- I controlli sono trigger sulle tabelle, così valgono per tutte le strade (app, funzioni, API).
create or replace function public.assert_not_blocked(a uuid, b uuid)
returns void language plpgsql stable security definer set search_path = '' as $$
begin
  if a is not null and b is not null and a <> b and public.is_blocked_between(a, b) then
    raise exception 'Non puoi interagire con questo utente' using errcode = 'P0001', hint = 'bloccato';
  end if;
end $$;
revoke execute on function public.assert_not_blocked(uuid, uuid) from public, anon, authenticated;

create or replace function public.trg_block_answers()
returns trigger language plpgsql security definer set search_path = '' as $$
begin
  perform public.assert_not_blocked(new.author_id, (select author_id from public.posts where id = new.post_id));
  return new;
end $$;
drop trigger if exists answers_block_check on public.answers;
create trigger answers_block_check before insert on public.answers for each row execute function public.trg_block_answers();

create or replace function public.trg_block_votes()
returns trigger language plpgsql security definer set search_path = '' as $$
declare v_post uuid := new.post_id;
begin
  if new.answer_id is not null then
    select a.post_id into v_post from public.answers a where a.id = new.answer_id;
    perform public.assert_not_blocked(new.user_id, (select author_id from public.answers where id = new.answer_id));
  end if;
  perform public.assert_not_blocked(new.user_id, (select author_id from public.posts where id = v_post));
  return new;
end $$;
drop trigger if exists votes_block_check on public.votes;
create trigger votes_block_check before insert on public.votes for each row execute function public.trg_block_votes();

create or replace function public.trg_block_post_user()   -- conferme, "risolto" e "Segui"
returns trigger language plpgsql security definer set search_path = '' as $$
begin
  perform public.assert_not_blocked(new.user_id, (select author_id from public.posts where id = new.post_id));
  return new;
end $$;
drop trigger if exists post_reactions_block_check on public.post_reactions;
create trigger post_reactions_block_check before insert on public.post_reactions for each row execute function public.trg_block_post_user();
drop trigger if exists post_follows_block_check on public.post_follows;
create trigger post_follows_block_check before insert on public.post_follows for each row execute function public.trg_block_post_user();

create or replace function public.trg_block_group_reply()
returns trigger language plpgsql security definer set search_path = '' as $$
begin
  if new.parent_id is not null then
    perform public.assert_not_blocked(new.author_id, (select author_id from public.group_posts where id = new.parent_id));
  end if;
  return new;
end $$;
drop trigger if exists group_posts_block_check on public.group_posts;
create trigger group_posts_block_check before insert on public.group_posts for each row execute function public.trg_block_group_reply();

revoke execute on function public.trg_block_answers() from public, anon, authenticated;
revoke execute on function public.trg_block_votes() from public, anon, authenticated;
revoke execute on function public.trg_block_post_user() from public, anon, authenticated;
revoke execute on function public.trg_block_group_reply() from public, anon, authenticated;

-- Risposta migliore: non si può scegliere quella di un utente bloccato
create or replace function public.set_best_answer(p_post_id uuid, p_answer_id uuid)
returns void language plpgsql security definer set search_path = '' as $$
begin
  if not public.is_member() then raise exception 'Accesso non autorizzato'; end if;
  perform public.assert_not_blocked(auth.uid(), (select author_id from public.answers where id = p_answer_id));
  update public.posts set best_answer_id = p_answer_id
   where id = p_post_id and author_id = auth.uid()
     and exists (select 1 from public.answers a where a.id = p_answer_id and a.post_id = p_post_id);
  if not found then raise exception 'Solo chi ha fatto la domanda può scegliere la risposta migliore'; end if;
end $$;

-- ===== 5. "Non seguire più": silenzia una discussione anche se ci hai risposto (o l'hai scritta) =====
alter table public.post_follows add column if not exists muted boolean not null default false;

-- p_state: 'follow' (avvisi per ogni risposta), 'mute' (nessun avviso), 'none' (torna al comportamento normale)
create or replace function public.set_post_follow(p_post_id uuid, p_state text)
returns text language plpgsql security definer set search_path = '' as $$
begin
  if not public.is_member() then raise exception 'Accesso non autorizzato'; end if;
  if p_state not in ('follow', 'mute', 'none') then raise exception 'Stato non valido'; end if;
  if not exists (select 1 from public.posts where id = p_post_id) then raise exception 'Domanda non trovata'; end if;
  if p_state = 'none' then
    delete from public.post_follows where user_id = auth.uid() and post_id = p_post_id;
  else
    insert into public.post_follows (user_id, post_id, muted) values (auth.uid(), p_post_id, p_state = 'mute')
    on conflict (user_id, post_id) do update set muted = excluded.muted, created_at = now();
  end if;
  return p_state;
end $$;
revoke execute on function public.set_post_follow(uuid, text) from public, anon;
grant execute on function public.set_post_follow(uuid, text) to authenticated;

-- Avvisi delle risposte: chi ha silenziato non riceve niente (autore della domanda compreso)
create or replace function public.trg_answer_notify()
returns trigger language plpgsql security definer set search_path = '' as $$
declare v_post public.posts%rowtype; v_name text; v_q text; r record;
begin
  if new.is_demo or new.author_id is null then return new; end if;
  select * into v_post from public.posts where id = new.post_id;
  select display_name into v_name from public.profiles where id = new.author_id;
  v_q := left(v_post.body, 60) || case when char_length(v_post.body) > 60 then '…' else '' end;
  if not exists (select 1 from public.post_follows f where f.post_id = new.post_id and f.user_id = v_post.author_id and f.muted) then
    perform public.notify(v_post.author_id, new.author_id, 'answer', v_post.id,
      coalesce(v_name, 'Qualcuno') || ' ha risposto alla tua domanda: “' || v_q || '”');
  end if;
  for r in select distinct a.author_id from public.answers a
           where a.post_id = new.post_id and a.author_id is not null and a.id <> new.id
             and a.author_id <> new.author_id and a.author_id is distinct from v_post.author_id
             and not exists (select 1 from public.post_follows f where f.post_id = new.post_id and f.user_id = a.author_id and f.muted) loop
    perform public.notify(r.author_id, new.author_id, 'answer_also', v_post.id,
      coalesce(v_name, 'Qualcuno') || ' ha risposto anche a: “' || v_q || '”');
  end loop;
  for r in select f.user_id from public.post_follows f
           where f.post_id = new.post_id and not f.muted and f.user_id <> new.author_id and f.user_id is distinct from v_post.author_id
             and not exists (select 1 from public.answers a where a.post_id = new.post_id and a.author_id = f.user_id and a.id <> new.id) loop
    perform public.notify(r.user_id, new.author_id, 'answer_follow', v_post.id,
      coalesce(v_name, 'Qualcuno') || ' ha risposto a una conversazione che segui: “' || v_q || '”');
  end loop;
  return new;
end $$;

-- Conferme e "risolto": anche queste tacciono se l'autore ha silenziato la discussione
create or replace function public.trg_reaction_notify()
returns trigger language plpgsql security definer set search_path = '' as $$
declare v_post public.posts%rowtype; v_name text; v_q text;
begin
  select * into v_post from public.posts where id = new.post_id;
  if v_post.author_id is null then return new; end if;
  if exists (select 1 from public.post_follows f where f.post_id = new.post_id and f.user_id = v_post.author_id and f.muted) then return new; end if;
  select display_name into v_name from public.profiles where id = new.user_id;
  v_q := left(v_post.body, 60) || case when char_length(v_post.body) > 60 then '…' else '' end;
  perform public.notify(v_post.author_id, new.user_id, new.kind, v_post.id,
    coalesce(v_name, 'Qualcuno') || case new.kind when 'confirm' then ' conferma: “' else ' dice che è risolto: “' end || v_q || '”');
  return new;
end $$;

-- ===== 4. Gruppi: caricamento per gruppo e per discussione, con le pagine precedenti =====
-- Prima l'app leggeva gli ultimi 300 messaggi di TUTTI i gruppi: oltre quella soglia le discussioni
-- e le risposte più vecchie sparivano. Ora: riepilogo leggero per l'elenco, discussioni a pagine per
-- gruppo, risposte a pagine per discussione. Le funzioni usano i permessi di chi chiama (blocchi compresi).
create index if not exists group_posts_topics_idx on public.group_posts (group_id, created_at desc) where parent_id is null;
create index if not exists group_posts_parent_idx on public.group_posts (parent_id, created_at desc);

create or replace function public.group_overview()
returns table (group_id uuid, topics int, last_at timestamptz)
language sql stable security invoker set search_path = '' as $$
  select g.group_id, count(*) filter (where g.parent_id is null)::int, max(g.created_at)
  from public.group_posts g group by g.group_id;
$$;
revoke execute on function public.group_overview() from public, anon;
grant execute on function public.group_overview() to authenticated;

-- Discussioni di un gruppo ordinate per ultima attività; p_before = ultima attività dell'ultima già caricata
create or replace function public.group_topics(p_group uuid, p_before timestamptz default null, p_limit int default 20)
returns table (id uuid, group_id uuid, author_id uuid, body text, photo_url text, created_at timestamptz, replies int, last_at timestamptz)
language sql stable security invoker set search_path = '' as $$
  select * from (
    select t.id, t.group_id, t.author_id, t.body, t.photo_url, t.created_at,
           (select count(*)::int from public.group_posts r where r.parent_id = t.id),
           greatest(t.created_at, coalesce((select max(r.created_at) from public.group_posts r where r.parent_id = t.id), t.created_at)) as last_at
    from public.group_posts t
    where t.group_id = p_group and t.parent_id is null
  ) x
  where p_before is null or x.last_at < p_before
  order by x.last_at desc, x.id
  limit least(greatest(coalesce(p_limit, 20), 1), 100);
$$;
revoke execute on function public.group_topics(uuid, timestamptz, int) from public, anon;
grant execute on function public.group_topics(uuid, timestamptz, int) to authenticated;

-- ===== 6. Eliminazione account (e uscita dell'amministratore) senza gruppi abbandonati =====
-- Prima: cancellando l'account il gruppo restava senza amministratore (nessuno poteva moderarlo),
-- mentre il messaggio dell'app diceva che i gruppi creati venivano cancellati.
-- Ora: se resta almeno un membro, diventa amministratore chi è nel gruppo da più tempo;
-- se non resta nessuno, il gruppo viene eliminato. Vale per qualunque strada (account eliminato, uscita).
create or replace function public.trg_group_owner_left()
returns trigger language plpgsql security definer set search_path = '' as $$
declare v_next uuid;
begin
  if old.role <> 'owner' then return old; end if;
  if not exists (select 1 from public.groups where id = old.group_id) then return old; end if; -- gruppo già eliminato
  if exists (select 1 from public.group_members where group_id = old.group_id and role = 'owner') then return old; end if;
  select user_id into v_next from public.group_members
   where group_id = old.group_id order by joined_at, user_id limit 1;
  if v_next is not null then
    update public.group_members set role = 'owner' where group_id = old.group_id and user_id = v_next;
  else
    delete from public.groups where id = old.group_id;
  end if;
  return old;
end $$;
revoke execute on function public.trg_group_owner_left() from public, anon, authenticated;
drop trigger if exists group_members_owner_left on public.group_members;
create trigger group_members_owner_left after delete on public.group_members for each row execute function public.trg_group_owner_left();
