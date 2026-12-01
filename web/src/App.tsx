import { useEffect, useState } from 'react';
import { ApiError, KurtClient, Tenant, createKurtClient } from './api-client/client';
import AuthForm from './AuthForm';
import Chat from './Chat';
import Devices from './Devices';
import Security from './Security';
import Sidebar, { View } from './Sidebar';

const defaultClient = createKurtClient({
  baseUrl: import.meta.env.VITE_KURT_API_URL ?? 'http://localhost:8099',
});

const PAGE_TITLES: Record<Exclude<View, 'chat'>, string> = {
  devices: 'Devices',
  security: 'Security',
};

/**
 * `client` is injectable so this exact component can be reused by the
 * browser extension (and, later, mobile) with a bearer-token client instead
 * of the web app's default cookie-based one — see web/src/api-client/client.ts
 * and extension/src/popup/main.tsx.
 */
export default function App({ client = defaultClient }: { client?: KurtClient }) {
  const [tenant, setTenant] = useState<Tenant | null>(null);
  const [checkedSession, setCheckedSession] = useState(false);
  const [view, setView] = useState<View>('chat');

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

  if (!tenant) {
    return (
      <div className="kurt-auth-screen">
        <AuthForm client={client} onAuthenticated={setTenant} />
      </div>
    );
  }

  async function handleLogout() {
    try {
      await client.logout();
    } catch (error) {
      if (!(error instanceof ApiError)) throw error;
    }
    setTenant(null);
    setView('chat');
  }

  return (
    <div className="kurt-shell">
      <Sidebar view={view} onNavigate={setView} tenant={tenant} onLogout={handleLogout} />
      <main className="kurt-main">
        <div className="kurt-main-inner">
          {view === 'chat' ? (
            <Chat client={client} tenant={tenant} />
          ) : (
            <>
              <div className="kurt-page-header">
                <h1>{PAGE_TITLES[view]}</h1>
              </div>
              {view === 'devices' && <Devices client={client} />}
              {view === 'security' && <Security client={client} />}
            </>
          )}
        </div>
      </main>
    </div>
  );
}
