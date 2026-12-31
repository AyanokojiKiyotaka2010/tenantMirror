import Link from "next/link";
import { cookies } from "next/headers";
import { redirect } from "next/navigation";
import { call, load, send } from "../../lib/api";

async function create(form: FormData) {
  "use server";
  await send("/projects", "/projects", "POST", { name: form.get("name") });
}

async function change(form: FormData) {
  "use server";
  const path = `/projects/${encodeURIComponent(String(form.get("id")))}`;
  const intent = form.get("intent");
  if (intent === "delete") await send("/projects", path, "DELETE");
  if (intent === "rename") await send("/projects", path, "PATCH", { name: form.get("name") });
  await send("/projects", path, "PATCH", { archived: intent === "archive" });
}

async function signOut() {
  "use server";
  await call("/logout", "POST");
  (await cookies()).delete("tm_session");
  redirect("/login");
}

export default async function Projects({ searchParams }: { searchParams: Promise<{ error?: string }> }) {
  const { error } = await searchParams;
  const projects: { id: string; name: string; archived: boolean }[] = await load("/projects?limit=100");
  return (
    <main>
      <h1>Projects</h1>
      {error && <p role="alert">{error}</p>}
      <form action={create}><label>New project<input name="name" required maxLength={100} /></label><button>Create project</button></form>
      {projects.length === 0 && <p>No projects yet. Create one to register a target.</p>}
      {projects.map((p) => (
        <section key={p.id}>
          <h2><Link href={`/projects/${p.id}`}>{p.name}</Link>{p.archived && " (archived)"}</h2>
          <form action={change}>
            <input type="hidden" name="id" value={p.id} />
            <label>Name<input name="name" defaultValue={p.name} maxLength={100} /></label>
            <button name="intent" value="rename">Rename</button>
            <button name="intent" value={p.archived ? "restore" : "archive"}>{p.archived ? "Restore" : "Archive"}</button>
            {p.archived && <button name="intent" value="delete">Delete permanently</button>}
          </form>
        </section>
      ))}
      <form action={signOut}><button>Sign out</button></form>
    </main>
  );
}
