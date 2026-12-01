-- App Locale – V17 (2026-12-01): menzioni con @nomeutente in domande, notizie, risposte e messaggi dei gruppi.
-- Applicata sul progetto Supabase "app-locale" (migrazione v17_menzioni). Compatibile con la V16 online.
--
-- Regole (scelte da Alessandro il 01/12): si può taggare chiunque scrivendo il suo @nomeutente; l'app suggerisce
-- chi partecipa alla discussione e gli amici. Il database:
--  - riconosce al massimo 5 menzioni per messaggio (contro lo spam);
--  - non avvisa chi è bloccato (in un senso o nell'altro), né chi scrive se tagga se stesso;
--  - nei gruppi avvisa solo i membri del gruppo (gli altri non potrebbero leggere il messaggio);
--  - avvisa anche chi ha silenziato la discussione: è stato chiamato per nome;
--  - se la stessa persona riceve già un avviso per lo stesso messaggio (es. "ha risposto alla tua domanda"),
--    quell'avviso diventa "ti ha menzionato" invece di arrivarne due.

alter table public.notifications drop constraint if exists notifications_kind_check;
alter table public.notifications add constraint notifications_kind_check check (kind = any (array[
  'answer','answer_also','answer_follow','best','friend_request','friend_accept','post_new','confirm','resolved',
  'nearby','zone','group_post','group_reply','report','mention']));

-- @nomi in un testo: minuscoli, senza punto finale, al massimo 5, nel formato dei nomi utente (3-20 caratteri a-z 0-9 . _)
create or replace function public.mentions_in(t text)
returns text[] language sql immutable set search_path = '' as $$
  select coalesce(array_agg(u), '{}') from (
    select distinct rtrim(m[1], '.') as u
    from regexp_matches(lower(coalesce(t, '')), '(?:^|[^a-z0-9._@])@([a-z0-9._]{3,21})', 'g') as m
    limit 5) x
  where u ~ '^[a-z0-9._]{3,20}$';
$$;

create or replace function public.trg_mentions()
returns trigger language plpgsql security definer set search_path = '' as $$
declare v_users text[]; v_name text; v_text text; v_post uuid; v_group uuid; v_gname text; r record; v_body text;
begin
  if new.author_id is null then return new; end if;
  v_users := public.mentions_in(new.body);
  if cardinality(v_users) = 0 then return new; end if;
  select display_name into v_name from public.profiles where id = new.author_id;
  v_text := '“' || left(new.body, 70) || case when char_length(new.body) > 70 then '…' else '' end || '”';
  if tg_table_name = 'group_posts' then
    v_group := new.group_id; select name into v_gname from public.groups where id = new.group_id;
  elsif tg_table_name = 'answers' then v_post := new.post_id;
  else v_post := new.id; end if;
  v_body := coalesce(v_name, 'Qualcuno') || ' ti ha menzionato' || case when v_gname is not null then ' in ' || v_gname else '' end || ': ' || v_text;
  for r in select p.id from public.profiles p
           where lower(p.username::text) = any (v_users) and p.id <> new.author_id
             and public.is_member_id(p.id)
             and not public.is_blocked_between(p.id, new.author_id)
             and (v_group is null or exists (select 1 from public.group_members gm where gm.group_id = v_group and gm.user_id = p.id)) loop
    -- un solo avviso per persona e messaggio: se ne ha già uno appena creato (stessa transazione), diventa la menzione
    update public.notifications set kind = 'mention', body = v_body
     where user_id = r.id and actor_id = new.author_id and created_at = now()
       and post_id is not distinct from v_post and group_id is not distinct from v_group;
    if not found then
      insert into public.notifications (user_id, actor_id, kind, post_id, group_id, body)
      values (r.id, new.author_id, 'mention', v_post, v_group, v_body);
    end if;
  end loop;
  return new;
end $$;
revoke execute on function public.trg_mentions() from public, anon, authenticated;

-- "zz_" nel nome: i trigger AFTER partono in ordine alfabetico, così la menzione arriva dopo gli altri avvisi e li unisce
drop trigger if exists zz_posts_mentions on public.posts;
create trigger zz_posts_mentions after insert on public.posts for each row execute function public.trg_mentions();
drop trigger if exists zz_answers_mentions on public.answers;
create trigger zz_answers_mentions after insert on public.answers for each row execute function public.trg_mentions();
drop trigger if exists zz_group_posts_mentions on public.group_posts;
create trigger zz_group_posts_mentions after insert on public.group_posts for each row execute function public.trg_mentions();
