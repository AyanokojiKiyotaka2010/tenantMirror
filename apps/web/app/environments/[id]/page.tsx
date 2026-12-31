import Link from "next/link";
import { load } from "../../../lib/api";
import Editor from "./editor";

export default async function Environment({ params }: { params: Promise<{ id: string }> }) {
  const id = encodeURIComponent((await params).id);
  const { version, model } = await load(`/environments/${id}/model`);
  return (
    <main>
      <p><Link href="/projects">All projects</Link></p>
      <h1>Tenancy model</h1>
      <Editor id={id} initial={{ version, message: "", text: model ? JSON.stringify(model, null, 2) : "" }} />
    </main>
  );
}
