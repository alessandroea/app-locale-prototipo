// App Locale – V13 – funzione "account": elimina il proprio account (richiesta da Apple e dal GDPR).
// Chiamata dall'app con il proprio accesso (verify_jwt attivo): POST { "conferma": "ELIMINA" }
// Cancella le foto dell'utente (profilo e post) e poi l'utente: tutto il resto (profilo, post, risposte,
// amicizie, posizione, zone, avvisi) si cancella a cascata nel database.
// V15: nei gruppi creati dall'utente il ruolo di amministratore passa a chi è nel gruppo da più tempo;
// i gruppi rimasti senza membri vengono eliminati (trigger group_members_owner_left nel database).
import "jsr:@supabase/functions-js/edge-runtime.d.ts";

const URL_ = Deno.env.get("SUPABASE_URL")!;
const SERVICE = Deno.env.get("SUPABASE_SERVICE_ROLE_KEY")!;
const CORS = {
  "Access-Control-Allow-Origin": "*",
  "Access-Control-Allow-Headers": "authorization, apikey, content-type, x-client-info",
  "Access-Control-Allow-Methods": "POST, OPTIONS",
};
const json = (b: unknown, s = 200) => new Response(JSON.stringify(b), { status: s, headers: { ...CORS, "Content-Type": "application/json" } });
const admin = { Authorization: `Bearer ${SERVICE}`, apikey: SERVICE };

async function removeFolder(bucket: string, folder: string) {
  let removed = 0;
  for (let i = 0; i < 20; i++) {
    const l = await fetch(`${URL_}/storage/v1/object/list/${bucket}`, {
      method: "POST", headers: { ...admin, "Content-Type": "application/json" },
      body: JSON.stringify({ prefix: folder + "/", limit: 100, offset: 0 }),
    });
    if (!l.ok) throw new Error(`elenco ${bucket}: ${l.status}`);
    const items = ((await l.json()) as { name: string }[]).filter((x) => x.name);
    if (!items.length) break;
    const d = await fetch(`${URL_}/storage/v1/object/${bucket}`, {
      method: "DELETE", headers: { ...admin, "Content-Type": "application/json" },
      body: JSON.stringify({ prefixes: items.map((x) => `${folder}/${x.name}`) }),
    });
    if (!d.ok) throw new Error(`cancellazione ${bucket}: ${d.status}`);
    removed += items.length;
    if (items.length < 100) break;
  }
  return removed;
}

Deno.serve(async (req) => {
  if (req.method === "OPTIONS") return new Response("ok", { headers: CORS });
  if (req.method !== "POST") return json({ error: "metodo non permesso" }, 405);
  try {
    // l'identità arriva dal token già verificato dalla piattaforma: chiedo comunque a Auth chi è
    const auth = req.headers.get("Authorization") || "";
    const me = await fetch(`${URL_}/auth/v1/user`, { headers: { Authorization: auth, apikey: SERVICE } });
    if (!me.ok) return json({ error: "accesso non valido" }, 401);
    const user = await me.json();
    const body = await req.json().catch(() => ({}));
    if (body.conferma !== "ELIMINA") return json({ error: "conferma mancante" }, 400);
    const foto = (await removeFolder("avatars", user.id)) + (await removeFolder("post-photos", user.id));
    const del = await fetch(`${URL_}/auth/v1/admin/users/${user.id}`, { method: "DELETE", headers: admin });
    if (!del.ok) return json({ error: `account non eliminato (${del.status})` }, 500);
    return json({ eliminato: true, foto });
  } catch (e) {
    console.error(e);
    return json({ error: (e as Error).message }, 500);
  }
});
