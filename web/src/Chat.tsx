import { FormEvent, useEffect, useMemo, useRef, useState } from 'react';
import { ApiError, ChatMessage, KurtClient, MediaKind, Skill, Tenant } from './api-client/client';
import ArtifactPanel from './ArtifactPanel';
import { Artifact, MessageSegment, parseMessageSegments } from './artifacts';

export default function Chat({
  client,
  tenant,
  threadId,
  onActivity,
}: {
  client: KurtClient;
  tenant: Tenant;
  threadId: string;
  onActivity: () => void;
}) {
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [draft, setDraft] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [sending, setSending] = useState(false);
  const [loading, setLoading] = useState(true);
  const [model, setModel] = useState('');
  const [mode, setMode] = useState<'chat' | MediaKind>('chat');
  const [openArtifactId, setOpenArtifactId] = useState<string | null>(null);
  const [skills, setSkills] = useState<Skill[]>([]);
  const [skillId, setSkillId] = useState('');
  const chatLog = useRef<HTMLDivElement>(null);

  useEffect(() => {
    let current = true;
    client.listSkills().then(({ skills: list }) => { if (current) setSkills(list); }).catch(() => {});
    return () => { current = false; };
  }, [client]);

  const messageSegments = useMemo<MessageSegment[][]>(
    () => messages.map((message, index) =>
      message.role === 'assistant' ? parseMessageSegments(`${threadId}-${index}`, message.content) : [{ type: 'text', value: message.content }]),
    [messages, threadId],
  );
  const artifacts = useMemo<Artifact[]>(
    () => messageSegments.flat().filter((segment): segment is { type: 'artifact'; artifact: Artifact } => segment.type === 'artifact')
      .map((segment) => segment.artifact),
    [messageSegments],
  );

  useEffect(() => {
    let current = true;
    setLoading(true);
    setError(null);
    setOpenArtifactId(null);
    client.threadMessages(threadId)
      .then(({ messages: history }) => { if (current) setMessages(history); })
      .catch(() => { if (current) setError('Hindi ma-load ang conversation na ito.'); })
      .finally(() => { if (current) setLoading(false); });
    return () => { current = false; };
  }, [client, threadId]);

  useEffect(() => {
    if (chatLog.current) chatLog.current.scrollTop = chatLog.current.scrollHeight;
  }, [messages]);

  async function refresh() {
    if (sending || loading) return;
    setLoading(true);
    setError(null);
    try {
      setMessages((await client.threadMessages(threadId)).messages);
    } catch {
      setError('Hindi ma-refresh ang conversation na ito.');
    } finally {
      setLoading(false);
    }
  }

  async function handleSubmit(event: FormEvent) {
    event.preventDefault();
    const text = draft.trim();
    if (!text || sending || loading) return;
    const next = [...messages, { role: 'user', content: text } as ChatMessage];
    setMessages(next);
    setDraft('');
    setError(null);
    setSending(true);
    try {
      const response = await client.sendThreadMessage(
        threadId, text, mode === 'chat' ? undefined : mode, mode === 'chat' && skillId ? skillId : undefined,
      );
      setMessages(response.messages);
      setModel(response.result.model);
      onActivity();
    } catch (chatError) {
      setError(
        chatError instanceof ApiError
          ? chatError.code === 'capability_unavailable'
            ? 'Walang configured provider para sa request na ito.'
            : chatError.code === 'execution_unavailable' &&
                (mode !== 'chat' || /^\/(image|video)\s/.test(text))
              ? 'Hindi na-verify ang media result. I-check muna ang provider bago ulitin.'
            : `Error: ${chatError.code}`
          : 'May hindi inaasahang error.',
      );
      setMessages(messages); // roll back the optimistic user message's follow-up state
      setDraft(text);
    } finally {
      setSending(false);
    }
  }

  return (
    <div className={`kurt-chat-layout${openArtifactId ? ' kurt-chat-layout-split' : ''}`}>
      <div className="kurt-terminal">
        <div className="kurt-page-header">
          <h1>Chat</h1>
          <span className="kurt-subtle">
            {tenant.plan}{model ? ` · ${model}` : ''}{' '}
            <button type="button" className="kurt-link-button" disabled={sending || loading} onClick={refresh}>
              Refresh
            </button>
          </span>
        </div>
        <div className="kurt-messages" role="log" ref={chatLog}>
          {loading && <p role="status">Loading conversation…</p>}
          {messages.map((message, index) => (
            <div key={index} className={`kurt-terminal-message ${message.role}`}>
              <strong>{message.role === 'user' ? 'You ›' : 'Kurt ›'}</strong>
              <div>
                {messageSegments[index].map((segment, segmentIndex) =>
                  segment.type === 'text' ? (
                    <span key={segmentIndex}>{segment.value}</span>
                  ) : (
                    <button
                      key={segmentIndex}
                      type="button"
                      className="kurt-artifact-chip"
                      onClick={() => setOpenArtifactId(segment.artifact.id)}
                    >
                      <span className="kurt-artifact-chip-icon" aria-hidden="true">{'{ }'}</span>
                      <span>
                        <strong>{segment.artifact.title}</strong>
                        <span className="kurt-subtle"> · {segment.artifact.language} · i-click para buksan</span>
                      </span>
                    </button>
                  ),
                )}
                {message.media?.kind === 'image' && (
                  <img className="kurt-media" src={message.media.url} alt="Image generated by Kurt" referrerPolicy="no-referrer" />
                )}
                {message.media?.kind === 'video' && (
                  <video className="kurt-media" src={message.media.url} aria-label="Video generated by Kurt"
                    controls playsInline preload="metadata" />
                )}
              </div>
            </div>
          ))}
        </div>
        {error && <div className="kurt-error">{error}</div>}
        <form className="kurt-terminal-input" onSubmit={handleSubmit}>
          <label htmlFor="kurt-prompt">You ›</label>
          <input
            id="kurt-prompt"
            className="kurt-field"
            placeholder="Magtanong kay Kurt…"
            value={draft}
            onChange={(event) => setDraft(event.target.value)}
            disabled={sending || loading}
          />
          <button className="kurt-button" type="submit" disabled={sending || loading || !draft.trim()}>
            {sending ? 'Naghihintay…' : mode === 'chat' ? 'Send' : 'Generate'}
          </button>
          <label className="kurt-mode">
            Mode
            <select value={mode} onChange={(event) => setMode(event.target.value as typeof mode)} disabled={sending || loading}>
              <option value="chat">Chat</option>
              <option value="image">Image</option>
              <option value="video">Video · 3 sec</option>
            </select>
          </label>
          {mode === 'chat' && skills.length > 0 && (
            <label className="kurt-mode" title="Piliin ang expertise na gagamitin ni Kurt sa susunod mong mensahe">
              Skill
              <select value={skillId} onChange={(event) => setSkillId(event.target.value)} disabled={sending || loading}>
                <option value="">Wala</option>
                {skills.map((skill) => (
                  <option key={skill.id} value={skill.id} title={skill.description}>{skill.name}</option>
                ))}
              </select>
            </label>
          )}
        </form>
      </div>
      {openArtifactId && (
        <ArtifactPanel
          artifacts={artifacts}
          activeId={openArtifactId}
          onSelect={setOpenArtifactId}
          onClose={() => setOpenArtifactId(null)}
        />
      )}
    </div>
  );
}
