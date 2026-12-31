"use server";
import { call } from "../../../lib/api";

export type State = { text: string; version: number; message: string };

export async function save(state: State, form: FormData): Promise<State> {
  const id = encodeURIComponent(String(form.get("id")));
  const text = String(form.get("text"));
  const res = await call(`/environments/${id}/model?version=${state.version}`, "PUT", text, "application/yaml");
  const data = await res.json();
  if (res.ok) return { text, version: data.version, message: `Saved as version ${data.version}` };
  const message = Array.isArray(data.detail)
    ? data.detail.map((e: { path: string; message: string }) => `${e.path}: ${e.message}`).join("\n")
    : String(data.detail);
  return { ...state, text, message };
}
