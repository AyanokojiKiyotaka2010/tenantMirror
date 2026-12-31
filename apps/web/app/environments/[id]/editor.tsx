"use client";
import { useActionState } from "react";
import { save, type State } from "./actions";

export default function Editor({ id, initial }: { id: string; initial: State }) {
  const [state, action, pending] = useActionState(save, initial);
  return (
    <form action={action}>
      <input type="hidden" name="id" value={id} />
      <label>Model (YAML or JSON)<textarea name="text" rows={24} spellCheck={false} defaultValue={state.text} key={state.text} required /></label>
      <pre role="status">{state.message}</pre>
      <button disabled={pending}>{pending ? "Saving" : "Save model"}</button>
    </form>
  );
}
