import Link from "next/link";
import { load } from "../../../lib/api";
import Editor from "./editor";
import Operations from "./operations";

export default async function Environment({ params, searchParams }: { params: Promise<{ id: string }>; searchParams: Promise<{ error?: string; job?: string }> }) {
  const id = encodeURIComponent((await params).id);
  const { version, model } = await load(`/environments/${id}/model`);
  return (
    <main>
      <p><Link href="/projects">All projects</Link></p>
      <h1>Tenancy model</h1>
      <Operations id={id} {...await searchParams} />
      <h2>Model</h2>
      <Editor id={id} initial={{ version, message: "", text: model ? JSON.stringify(model, null, 2) : "" }} />
    </main>
  );
}
