import { Tenant } from './api-client/client';

export type View = 'chat' | 'devices' | 'security';

const NAV_ITEMS: { id: View; label: string }[] = [
  { id: 'chat', label: 'Chat' },
  { id: 'devices', label: 'Devices' },
  { id: 'security', label: 'Security' },
];

export default function Sidebar({
  view,
  onNavigate,
  tenant,
  onLogout,
}: {
  view: View;
  onNavigate: (view: View) => void;
  tenant: Tenant;
  onLogout: () => void;
}) {
  return (
    <nav className="kurt-sidebar">
      <div className="kurt-sidebar-brand">
        <span className="kurt-logo" aria-hidden="true">K</span>
        <span>Kurt</span>
      </div>
      <div className="kurt-sidebar-nav">
        {NAV_ITEMS.map((item) => (
          <button
            key={item.id}
            type="button"
            aria-current={view === item.id ? 'page' : undefined}
            onClick={() => onNavigate(item.id)}
          >
            {item.label}
          </button>
        ))}
      </div>
      <div className="kurt-sidebar-footer">
        <span className="kurt-sidebar-plan">{tenant.plan} plan</span>
        <button type="button" className="kurt-link-button" onClick={onLogout}>Log out</button>
      </div>
    </nav>
  );
}
