-- App Locale – V13 – pulizia automatica delle foto (già applicato al progetto app-locale)
-- Ogni 30 minuti il database chiama la funzione "pulizia", che toglie dallo spazio pubblico:
--   le foto di domande, risposte e messaggi cancellati (coda public.storage_cleanup, vedi 11_v13_sicurezza_privacy.sql)
--   le foto caricate da più di 24 ore e mai usate.
-- Usa il segreto push_secret del Vault come intestazione x-push-secret, così nessun altro può lanciarla.

create extension if not exists pg_cron;

create or replace function public.run_cleanup()
returns bigint language plpgsql security definer set search_path = '' as $$
declare v_secret text; v_id bigint;
begin
  select decrypted_secret into v_secret from vault.decrypted_secrets where name = 'push_secret';
  select net.http_post(
    url := 'https://tigxpqmedwlwthomvunb.supabase.co/functions/v1/pulizia',
    body := '{}'::jsonb,
    headers := jsonb_build_object('Content-Type', 'application/json', 'x-push-secret', v_secret),
    timeout_milliseconds := 30000) into v_id;
  return v_id;
end $$;
revoke execute on function public.run_cleanup() from public, anon, authenticated;

select cron.schedule('app-locale-pulizia-foto', '*/30 * * * *', 'select public.run_cleanup()');

-- Extra eseguiti a mano (non in un file di migrazione):
--   gli amministratori che ricevono le segnalazioni:
--     insert into public.app_admins (user_id) values ('<id di Alessandro>'), ('<id di Giovanni>');
--   "Segui" in tempo reale:
--     alter publication supabase_realtime add table public.post_follows;
