import Link from "next/link";
import { load, send } from "../../../lib/api";

async function addEnvironment(form: FormData) {
  "use server";
  const id = encodeURIComponent(String(form.get("id")));
  await send(`/projects/${id}`, `/projects/${id}/environments`, "POST", {
    name: form.get("name"), kind: form.get("kind"), base_url: form.get("base_url"),
    allowed_hosts: String(form.get("hosts")).split(",").map((h) => h.trim()).filter(Boolean),
    authorization_confirmed: form.get("authorized") === "on",
  });
}

export default async function Project({ params, searchParams }: { params: Promise<{ id: string }>; searchParams: Promise<{ error?: string }> }) {
  const id = encodeURIComponent((await params).id);
  const { error } = await searchParams;
  const environments: { id: string; name: string; kind: string; base_url: string }[] = await load(`/projects/${id}/environments`);
  return (
    <main>
      <p><Link href="/projects">All projects</Link></p>
      <h1>Environments</h1>
      {error && <p role="alert">{error}</p>}
      <ul>{environments.map((e) => (<li key={e.id}><Link href={`/environments/${e.id}`}>{e.name}</Link>: {e.kind}, {e.base_url}</li>))}</ul>
      <form action={addEnvironment}>
        <input type="hidden" name="id" value={id} />
        <label>Name<input name="name" required /></label>
        <label>Type<select name="kind"><option>local</option><option>development</option><option>testing</option><option>staging</option></select></label>
        <label>Base URL<input name="base_url" type="url" required /></label>
        <label>Allowed hosts, comma separated<input name="hosts" required /></label>
        <label><input name="authorized" type="checkbox" required /> I own this target or am authorized to test it</label>
        <button>Add environment</button>
      </form>
    </main>
  );
}
