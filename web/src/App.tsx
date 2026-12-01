import { useEffect, useState } from 'react';
import { ApiError, KurtClient, MediaKind, Tenant, Thread, createKurtClient } from './api-client/client';
import AuthForm from './AuthForm';
import Chat from './Chat';
import Connectors from './Connectors';
import Customize from './Customize';
import Devices from './Devices';
import Memory from './Memory';
import Security from './Security';
import Sidebar, { View } from './Sidebar';

const defaultClient = createKurtClient({
  baseUrl: import.meta.env.VITE_KURT_API_URL ?? 'http://localhost:8099',
});

const PAGE_TITLES: Record<Exclude<View, 'chat'>, string> = {
  customize: 'Customize',
  memory: 'Memory',
  connectors: 'Connectors',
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
  const [threads, setThreads] = useState<Thread[]>([]);
  const [activeThreadId, setActiveThreadId] = useState<string | null>(null);
  const [mode, setMode] = useState<'chat' | MediaKind>('chat');
  const [skillId, setSkillId] = useState('');

  useEffect(() => {
    client
      .me()
      .then((response) => setTenant(response.tenant))
      .catch(() => setTenant(null))
      .finally(() => setCheckedSession(true));
  }, [client]);

  async function loadThreads(preferId?: string) {
    const { threads: fetched } = await client.listThreads();
    setThreads(fetched);
    setActiveThreadId((current) => {
      const wanted = preferId ?? current;
      if (wanted && fetched.some((thread) => thread.id === wanted)) return wanted;
      return fetched[0]?.id ?? null;
    });
  }

  useEffect(() => {
    if (tenant) loadThreads();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [client, tenant?.id]);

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
    setThreads([]);
    setActiveThreadId(null);
  }

  async function handleNewThread() {
    const { id } = await client.createThread();
    await loadThreads(id);
    setView('chat');
  }

  async function handleRenameThread(id: string, title: string) {
    await client.renameThread(id, title);
    await loadThreads();
  }

  async function handleDeleteThread(id: string) {
    await client.deleteThread(id);
    await loadThreads();
  }

  function handleSelectThread(id: string) {
    setActiveThreadId(id);
    setView('chat');
  }

  return (
    <div className="kurt-shell">
      <Sidebar
        view={view}
        onNavigate={setView}
        tenant={tenant}
        onLogout={handleLogout}
        threads={threads}
        activeThreadId={activeThreadId}
        onSelectThread={handleSelectThread}
        onNewThread={handleNewThread}
        onRenameThread={handleRenameThread}
        onDeleteThread={handleDeleteThread}
      />
      <main className="kurt-main">
        <div className="kurt-main-inner">
          {view === 'chat' && activeThreadId ? (
            <Chat
              client={client}
              tenant={tenant}
              threadId={activeThreadId}
              onActivity={() => loadThreads()}
              mode={mode}
              skillId={skillId}
              onOpenCustomize={() => setView('customize')}
            />
          ) : view === 'chat' ? (
            <p role="status">Loading conversations…</p>
          ) : (
            <>
              <div className="kurt-page-header">
                <h1>{PAGE_TITLES[view]}</h1>
              </div>
              {view === 'customize' && (
                <Customize client={client} mode={mode} onModeChange={setMode} skillId={skillId} onSkillChange={setSkillId} />
              )}
              {view === 'memory' && <Memory client={client} />}
              {view === 'connectors' && <Connectors client={client} />}
              {view === 'devices' && <Devices client={client} />}
              {view === 'security' && <Security client={client} />}
            </>
          )}
        </div>
      </main>
    </div>
  );
}
