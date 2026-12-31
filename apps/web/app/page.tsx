export const dynamic = "force-dynamic";

async function health(): Promise<Record<string, string> | null> {
  try {
    const res = await fetch(`${process.env.API_URL}/health/ready`, { cache: "no-store", signal: AbortSignal.timeout(8000) });
    return (await res.json()).checks;
  } catch {
    return null;
  }
}

export default async function Page() {
  const checks = await health();
  return (
    <main>
      <h1>Tenant Mirror</h1>
      <p><a href="/projects">Open projects</a></p>
      <h2>System status</h2>
      {checks ? (
        <table><tbody>
          {Object.entries(checks).map(([name, state]) => (<tr key={name}><th>{name}</th><td>{state}</td></tr>))}
        </tbody></table>
      ) : (<p>The API cannot be reached. Run docker compose logs api to see why.</p>)}
    </main>
  );
}
