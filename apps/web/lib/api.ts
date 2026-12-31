import { cookies } from "next/headers";
import { redirect } from "next/navigation";

export async function call(path: string, method = "GET", body?: string, type = "application/json") {
  const token = (await cookies()).get("tm_session")?.value;
  return fetch(`${process.env.API_URL}/api/v1${path}`, {
    method, body, cache: "no-store",
    headers: { "Content-Type": type, ...(token ? { Authorization: `Bearer ${token}` } : {}) },
  });
}

export async function load(path: string) {
  const res = await call(path);
  if (res.status === 401) redirect("/login");
  if (!res.ok) redirect("/projects?error=Not+found");
  return res.json();
}

export async function send(back: string, path: string, method: string, data?: object) {
  const res = await call(path, method, data ? JSON.stringify(data) : undefined);
  if (res.status === 401) redirect("/login");
  if (!res.ok) {
    const { detail } = await res.json();
    const message = typeof detail === "string" ? detail : "Check the values you entered";
    redirect(`${back}?error=${encodeURIComponent(message)}`);
  }
  redirect(back);
}
