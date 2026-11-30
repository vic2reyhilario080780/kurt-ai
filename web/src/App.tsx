import { useEffect, useState } from 'react';
import { ApiError, KurtClient, Tenant, createKurtClient } from './api-client/client';
import AuthForm from './AuthForm';
import Chat from './Chat';

const defaultClient = createKurtClient({
  baseUrl: import.meta.env.VITE_KURT_API_URL ?? 'http://localhost:8099',
});

const banner = [
  '██╗  ██╗██╗   ██╗██████╗ ████████╗',
  '██║ ██╔╝██║   ██║██╔══██╗╚══██╔══╝',
  '█████╔╝ ██║   ██║██████╔╝   ██║',
  '██╔═██╗ ██║   ██║██╔══██╗   ██║',
  '██║  ██╗╚██████╔╝██║  ██║   ██║',
  '╚═╝  ╚═╝ ╚═════╝ ╚═╝  ╚═╝   ╚═╝',
].join('\n');

/**
 * `client` is injectable so this exact component can be reused by the
 * browser extension (and, later, mobile) with a bearer-token client instead
 * of the web app's default cookie-based one — see web/src/api-client/client.ts
 * and extension/src/popup/main.tsx.
 */
export default function App({ client = defaultClient }: { client?: KurtClient }) {
  const [tenant, setTenant] = useState<Tenant | null>(null);
  const [checkedSession, setCheckedSession] = useState(false);

  useEffect(() => {
    client
      .me()
      .then((response) => setTenant(response.tenant))
      .catch(() => setTenant(null))
      .finally(() => setCheckedSession(true));
  }, [client]);

  if (!checkedSession) {
    return <p>Loading…</p>;
  }

  return (
    <>
      <header className="kurt-banner">
        <pre aria-hidden="true">{banner}</pre>
        <h1>Kurt</h1>
        <p>Kinetic Unified Response Terminal</p>
      </header>
      {tenant ? (
        <Chat
          client={client}
          tenant={tenant}
          onLogout={async () => {
            try {
              await client.logout();
            } catch (error) {
              if (!(error instanceof ApiError)) throw error;
            }
            setTenant(null);
          }}
        />
      ) : (
        <AuthForm client={client} onAuthenticated={setTenant} />
      )}
    </>
  );
}
