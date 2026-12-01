import { useState } from 'react';
import { Tenant, Thread } from './api-client/client';

export type View = 'chat' | 'customize' | 'memory' | 'connectors' | 'devices' | 'security';

export default function Sidebar({
  view,
  onNavigate,
  tenant,
  onLogout,
  threads,
  activeThreadId,
  onSelectThread,
  onNewThread,
  onRenameThread,
  onDeleteThread,
}: {
  view: View;
  onNavigate: (view: View) => void;
  tenant: Tenant;
  onLogout: () => void;
  threads: Thread[];
  activeThreadId: string | null;
  onSelectThread: (id: string) => void;
  onNewThread: () => void;
  onRenameThread: (id: string, title: string) => void;
  onDeleteThread: (id: string) => void;
}) {
  const [editingId, setEditingId] = useState<string | null>(null);
  const [editingTitle, setEditingTitle] = useState('');

  function startRename(thread: Thread) {
    setEditingId(thread.id);
    setEditingTitle(thread.title);
  }

  function commitRename(id: string) {
    const title = editingTitle.trim();
    setEditingId(null);
    if (title) onRenameThread(id, title);
  }

  return (
    <nav className="kurt-sidebar">
      <div className="kurt-sidebar-brand">
        <span className="kurt-logo" aria-hidden="true">K</span>
        <span>Kurt</span>
      </div>

      <button type="button" className="kurt-new-chat" onClick={onNewThread}>+ New chat</button>

      <div className="kurt-thread-list" role="list">
        {threads.map((thread) => (
          <div key={thread.id} className="kurt-thread-row" role="listitem">
            {editingId === thread.id ? (
              <input
                className="kurt-thread-rename-field"
                value={editingTitle}
                autoFocus
                onChange={(event) => setEditingTitle(event.target.value)}
                onBlur={() => commitRename(thread.id)}
                onKeyDown={(event) => {
                  if (event.key === 'Enter') commitRename(thread.id);
                  if (event.key === 'Escape') setEditingId(null);
                }}
              />
            ) : (
              <button
                type="button"
                className="kurt-thread-button"
                aria-current={view === 'chat' && activeThreadId === thread.id ? 'page' : undefined}
                onClick={() => onSelectThread(thread.id)}
                onDoubleClick={() => startRename(thread)}
                title={thread.title}
              >
                {thread.title}
              </button>
            )}
            <div className="kurt-thread-actions">
              <button type="button" className="kurt-icon-button" title="Rename" onClick={() => startRename(thread)}>✎</button>
              <button type="button" className="kurt-icon-button" title="Delete" onClick={() => onDeleteThread(thread.id)}>🗑</button>
            </div>
          </div>
        ))}
      </div>

      <div className="kurt-sidebar-nav kurt-sidebar-nav-bottom">
        <button type="button" aria-current={view === 'customize' ? 'page' : undefined} onClick={() => onNavigate('customize')}>
          Customize
        </button>
        <button type="button" aria-current={view === 'memory' ? 'page' : undefined} onClick={() => onNavigate('memory')}>
          Memory
        </button>
        <button type="button" aria-current={view === 'connectors' ? 'page' : undefined} onClick={() => onNavigate('connectors')}>
          Connectors
        </button>
        <button type="button" aria-current={view === 'devices' ? 'page' : undefined} onClick={() => onNavigate('devices')}>
          Devices
        </button>
        <button type="button" aria-current={view === 'security' ? 'page' : undefined} onClick={() => onNavigate('security')}>
          Security
        </button>
      </div>

      <div className="kurt-sidebar-footer">
        <span className="kurt-sidebar-plan">{tenant.plan} plan</span>
        <button type="button" className="kurt-link-button" onClick={onLogout}>Log out</button>
      </div>
    </nav>
  );
}
