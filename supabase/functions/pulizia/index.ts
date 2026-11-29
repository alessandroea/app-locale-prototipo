// App Locale – V13 – funzione "pulizia": toglie dallo spazio pubblico le foto che non servono più.
// 1) le foto dei contenuti cancellati (coda public.storage_cleanup, riempita dal database)
// 2) le foto caricate da più di 24 ore e mai usate (post, risposte, gruppi, foto profilo)
// La lancia il database ogni 30 minuti (pg_cron + pg_net) con l'intestazione segreta x-push-secret.
import "jsr:@supabase/functions-js/edge-runtime.d.ts";
import postgres from "npm:postgres@3.4.5";

const sql = postgres(Deno.env.get("SUPABASE_DB_URL")!, { prepare: false, max: 1 });
const URL_ = Deno.env.get("SUPABASE_URL")!;
const SERVICE = Deno.env.get("SUPABASE_SERVICE_ROLE_KEY")!;
const PREFIX = "https://tigxpqmedwlwthomvunb.supabase.co/storage/v1/object/public/";

async function removeFiles(bucket: string, paths: string[]) {
  if (!paths.length) return 0;
  const r = await fetch(`${URL_}/storage/v1/object/${bucket}`, {
    method: "DELETE",
    headers: { Authorization: `Bearer ${SERVICE}`, apikey: SERVICE, "Content-Type": "application/json" },
    body: JSON.stringify({ prefixes: paths }),
  });
  if (!r.ok) throw new Error(`cancellazione ${bucket}: ${r.status} ${await r.text()}`);
  return paths.length;
}

Deno.serve(async (req) => {
  const [{ decrypted_secret: secret }] = await sql`select decrypted_secret from vault.decrypted_secrets where name = 'push_secret'`;
  if (!secret || req.headers.get("x-push-secret") !== secret) return new Response("forbidden", { status: 403 });
  try {
    // 1) coda dei contenuti cancellati
    const queue = await sql<{ id: number; bucket: string; path: string }[]>`
      select id, bucket, path from public.storage_cleanup order by id limit 200`;
    let fromQueue = 0;
    for (const bucket of [...new Set(queue.map((q) => q.bucket))]) {
      const items = queue.filter((q) => q.bucket === bucket);
      fromQueue += await removeFiles(bucket, items.map((q) => q.path));
      await sql`delete from public.storage_cleanup where id in ${sql(items.map((q) => q.id))}`;
    }
    // 2) foto orfane: caricate da più di 24 ore e non collegate a niente
    const orphans = await sql<{ bucket_id: string; name: string }[]>`
      select o.bucket_id, o.name from storage.objects o
      where o.bucket_id in ('post-photos', 'avatars') and o.created_at < now() - interval '24 hours'
        and not exists (select 1 from public.posts p where p.photo_url = ${PREFIX} || o.bucket_id || '/' || o.name)
        and not exists (select 1 from public.answers a where a.photo_url = ${PREFIX} || o.bucket_id || '/' || o.name)
        and not exists (select 1 from public.group_posts g where g.photo_url = ${PREFIX} || o.bucket_id || '/' || o.name)
        and not exists (select 1 from public.profiles f where f.avatar_url like ${PREFIX} || o.bucket_id || '/' || o.name || '%')
      order by o.created_at limit 200`;
    let orphaned = 0;
    for (const bucket of ["post-photos", "avatars"]) {
      orphaned += await removeFiles(bucket, orphans.filter((o) => o.bucket_id === bucket).map((o) => o.name));
    }
    return new Response(JSON.stringify({ coda: fromQueue, orfane: orphaned }), { headers: { "Content-Type": "application/json" } });
  } catch (e) {
    console.error(e);
    return new Response(JSON.stringify({ error: (e as Error).message }), { status: 500 });
  }
});
