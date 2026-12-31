import { cookies } from "next/headers";
import { redirect } from "next/navigation";
import { call } from "../../lib/api";

async function signIn(form: FormData) {
  "use server";
  const body = JSON.stringify({ email: form.get("email"), password: form.get("password") });
  if (form.get("intent") === "register") {
    const made = await call("/register", "POST", body);
    if (!made.ok) redirect("/login?error=Could+not+register.+The+email+may+already+be+in+use.");
  }
  const res = await call("/login", "POST", body);
  if (res.status === 429) redirect("/login?error=Too+many+attempts.+Wait+5+minutes.");
  if (!res.ok) redirect("/login?error=Wrong+email+or+password");
  (await cookies()).set("tm_session", (await res.json()).token, { httpOnly: true, sameSite: "strict", path: "/", maxAge: 43200 });
  redirect("/projects");
}

export default async function Login({ searchParams }: { searchParams: Promise<{ error?: string }> }) {
  const { error } = await searchParams;
  return (
    <main>
      <h1>Sign in</h1>
      {error && <p role="alert">{error}</p>}
      <form action={signIn}>
        <label>Email<input name="email" type="email" required /></label>
        <label>Password (12 characters or more)<input name="password" type="password" minLength={12} maxLength={128} required /></label>
        <button name="intent" value="login">Sign in</button>
        <button name="intent" value="register">Create account</button>
      </form>
    </main>
  );
}
