import { useState } from 'react';
import { Artifact } from './artifacts';

const EXTENSIONS: Record<string, string> = {
  python: 'py', javascript: 'js', typescript: 'ts', tsx: 'tsx', jsx: 'jsx',
  json: 'json', html: 'html', css: 'css', bash: 'sh', sh: 'sh', shell: 'sh',
  sql: 'sql', yaml: 'yaml', yml: 'yaml', markdown: 'md', text: 'txt',
};

function fileNameFor(artifact: Artifact): string {
  const ext = EXTENSIONS[artifact.language] ?? artifact.language ?? 'txt';
  const base = artifact.title.replace(/[^a-z0-9-_ ]/gi, '').trim().replace(/\s+/g, '-').toLowerCase() || 'artifact';
  return base.endsWith(`.${ext}`) ? base : `${base}.${ext}`;
}

export default function ArtifactPanel({
  artifacts,
  activeId,
  onSelect,
  onClose,
}: {
  artifacts: Artifact[];
  activeId: string;
  onSelect: (id: string) => void;
  onClose: () => void;
}) {
  const [copied, setCopied] = useState(false);
  const active = artifacts.find((artifact) => artifact.id === activeId) ?? artifacts[0];
  if (!active) return null;

  async function copyCode() {
    try {
      await navigator.clipboard.writeText(active.code);
      setCopied(true);
      setTimeout(() => setCopied(false), 1500);
    } catch {
      // Clipboard API unavailable (e.g. insecure context) -- nothing to fall back to safely.
    }
  }

  function downloadCode() {
    const blob = new Blob([active.code], { type: 'text/plain;charset=utf-8' });
    const url = URL.createObjectURL(blob);
    const link = document.createElement('a');
    link.href = url;
    link.download = fileNameFor(active);
    link.click();
    URL.revokeObjectURL(url);
  }

  return (
    <aside className="kurt-artifact-panel">
      <div className="kurt-artifact-header">
        <div className="kurt-artifact-title">
          <span className="kurt-artifact-lang">{active.language}</span>
          <span>{active.title}</span>
        </div>
        <button type="button" className="kurt-icon-button" title="Isara" onClick={onClose}>✕</button>
      </div>
      {artifacts.length > 1 && (
        <div className="kurt-artifact-list" role="list">
          {artifacts.map((artifact) => (
            <button
              key={artifact.id}
              type="button"
              className="kurt-artifact-list-item"
              aria-current={artifact.id === active.id ? 'true' : undefined}
              onClick={() => onSelect(artifact.id)}
            >
              {artifact.title}
            </button>
          ))}
        </div>
      )}
      <pre className="kurt-artifact-code"><code>{active.code}</code></pre>
      <div className="kurt-artifact-actions">
        <button type="button" className="kurt-link-button" onClick={copyCode}>{copied ? 'Nakopya!' : 'Kopyahin'}</button>
        <button type="button" className="kurt-link-button" onClick={downloadCode}>I-download</button>
      </div>
    </aside>
  );
}
