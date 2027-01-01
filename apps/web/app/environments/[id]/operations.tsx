import { redirect } from "next/navigation";
import { call, load } from "../../../lib/api";

type Op = { method: string; path: string; category: string; excluded: boolean; resource_ids: Record<string, string>; warnings: string[] };
const CATEGORIES = ["create", "read", "update", "partial_update", "delete", "list", "search", "export", "administrative", "membership", "file", "custom"];

const page = (form: FormData) => `/environments/${encodeURIComponent(String(form.get("id")))}`;

async function fail(back: string, res: Response): Promise<never> {
  const { detail } = await res.json();
  redirect(`${back}?error=${encodeURIComponent(typeof detail === "string" ? detail : "Check the values you entered")}`);
}

async function importSpec(form: FormData) {
  "use server";
  const file = form.get("file") as File;
  const res = await call(`${page(form)}/openapi`, "POST", await file.text(), "application/yaml");
  if (!res.ok) await fail(page(form), res);
  redirect(page(form));
}

async function saveOp(form: FormData) {
  "use server";
  const ops: Op[] = await load(`${page(form)}/operations`);
  const method = String(form.get("method")), path = String(form.get("path"));
  const existing = ops.find((o) => o.method === method && o.path === path);
  // "doc_id=document, pid=project"
  const resource_ids = Object.fromEntries(String(form.get("ids") ?? "").split(",").map((p) => p.split("=").map((x) => x.trim())).filter((p) => p.length === 2));
  const res = await call(`${page(form)}/operations`, "PUT", JSON.stringify({
    ...existing, method, path, category: form.get("category"), excluded: form.get("excluded") === "on", resource_ids,
  }));
  if (!res.ok) await fail(page(form), res);
  redirect(page(form));
}

async function check(form: FormData) {
  "use server";
  const res = await call(`${page(form)}/check`, "POST", JSON.stringify({ path: form.get("path") }));
  if (!res.ok) await fail(page(form), res);
  redirect(`${page(form)}?job=${(await res.json()).job_id}`);
}

function Fields({ id, op }: { id: string; op?: Op }) {
  return (
    <form action={saveOp}>
      <input type="hidden" name="id" value={id} />
      {op ? (<><input type="hidden" name="method" value={op.method} /><input type="hidden" name="path" value={op.path} /></>) : (
        <><label>Method<select name="method"><option>GET</option><option>POST</option><option>PUT</option><option>PATCH</option><option>DELETE</option></select></label>
          <label>Path<input name="path" required placeholder="/documents/{doc_id}" /></label></>)}
      <label>Category<select name="category" defaultValue={op?.category ?? "read"}>{CATEGORIES.map((c) => <option key={c}>{c}</option>)}</select></label>
      <label>Resource identifiers (name=type, comma separated)<input name="ids" defaultValue={Object.entries(op?.resource_ids ?? {}).map((e) => e.join("=")).join(", ")} /></label>
      <label><input type="checkbox" name="excluded" defaultChecked={op?.excluded} /> Exclude from testing</label>
      <button>{op ? "Save" : "Add operation"}</button>
    </form>
  );
}

export default async function Operations({ id, error, job }: { id: string; error?: string; job?: string }) {
  const ops: Op[] = await load(`/environments/${id}/operations`);
  const outcome = job ? await load(`/environments/${id}/check/${encodeURIComponent(job)}`) : null;
  return (
    <>
      {error && <p role="alert">{error}</p>}
      <h2>Connectivity check</h2>
      <form action={check}>
        <input type="hidden" name="id" value={id} />
        <label>A path that needs sign-in<input name="path" required defaultValue="/me" /></label>
        <button>Run check</button>
      </form>
      {outcome && (outcome.state === "done"
        ? <pre role="status">{JSON.stringify(outcome.result, null, 2)}</pre>
        : <p role="status">Still running. <a href={`?job=${job}`}>Refresh</a></p>)}
      <h2>Operations ({ops.length})</h2>
      <form action={importSpec}>
        <input type="hidden" name="id" value={id} />
        <label>OpenAPI 3 file, JSON or YAML, up to 500 KB<input type="file" name="file" required /></label>
        <button>Import</button>
      </form>
      {ops.map((op) => (
        <details key={`${op.method} ${op.path}`}>
          <summary>{op.method} {op.path}: {op.category}{op.excluded && " (excluded)"}{op.warnings.length > 0 && " (has warnings)"}</summary>
          {op.warnings.map((w, i) => <p key={i}>{w}</p>)}
          <Fields id={id} op={op} />
        </details>
      ))}
      <details><summary>Add an operation manually</summary><Fields id={id} /></details>
    </>
  );
}
