import { useEffect, useState } from 'react';
import { KurtClient, MediaKind, Skill } from './api-client/client';

const MODES: { id: 'chat' | MediaKind; label: string; description: string }[] = [
  { id: 'chat', label: 'Chat', description: 'Ordinary na usapan.' },
  { id: 'image', label: 'Image', description: 'Gumawa ng larawan mula sa teksto.' },
  { id: 'video', label: 'Video · 3 sec', description: 'Gumawa ng maikling video mula sa teksto.' },
];

/**
 * Mode + skill picker, moved here from inline chat-input dropdowns so both
 * live in one place with room to actually explain what each option does.
 * State is lifted to App.tsx so it survives switching away from this page
 * and applies to whatever thread the user sends a message in next.
 */
export default function Customize({
  client,
  mode,
  onModeChange,
  skillId,
  onSkillChange,
}: {
  client: KurtClient;
  mode: 'chat' | MediaKind;
  onModeChange: (mode: 'chat' | MediaKind) => void;
  skillId: string;
  onSkillChange: (skillId: string) => void;
}) {
  const [skills, setSkills] = useState<Skill[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [search, setSearch] = useState('');

  useEffect(() => {
    client.listSkills()
      .then(({ skills: list }) => setSkills(list))
      .catch(() => setError('Hindi ma-load ang listahan ng skills.'));
  }, [client]);

  const needle = search.trim().toLowerCase();
  const filteredSkills = needle
    ? skills.filter((skill) => skill.name.toLowerCase().includes(needle) || skill.description.toLowerCase().includes(needle))
    : skills;
  const activeSkill = skills.find((skill) => skill.id === skillId);

  return (
    <div className="kurt-customize">
      <section>
        <h2>Mode</h2>
        <div className="kurt-option-grid">
          {MODES.map((option) => (
            <button
              key={option.id}
              type="button"
              className="kurt-option-card"
              aria-current={mode === option.id ? 'true' : undefined}
              onClick={() => onModeChange(option.id)}
            >
              <strong>{option.label}</strong>
              <span className="kurt-subtle">{option.description}</span>
            </button>
          ))}
        </div>
      </section>

      <section>
        <h2>Skill</h2>
        <p className="kurt-subtle">
          Pumili ng expertise na ipapapatupad kay Kurt sa susunod mong mensahe sa Chat mode ({skills.length}{' '}
          available). Isang beses lang bago mo ito palitan o alisin — hindi ito nananatili pagkatapos.
          {activeSkill && <> Kasalukuyang pinili: <strong>{activeSkill.name}</strong>.</>}
        </p>
        {error && <div className="kurt-error">{error}</div>}
        <input
          className="kurt-field"
          placeholder="Maghanap ng skill (hal. chess, seo, legal, cooking)…"
          value={search}
          onChange={(event) => setSearch(event.target.value)}
        />
        <div className="kurt-option-grid">
          {!needle && (
            <button
              type="button"
              className="kurt-option-card"
              aria-current={skillId === '' ? 'true' : undefined}
              onClick={() => onSkillChange('')}
            >
              <strong>Wala</strong>
              <span className="kurt-subtle">Ordinaryong sagot, walang forced na expertise.</span>
            </button>
          )}
          {filteredSkills.slice(0, 60).map((skill) => (
            <button
              key={skill.id}
              type="button"
              className="kurt-option-card"
              aria-current={skillId === skill.id ? 'true' : undefined}
              onClick={() => onSkillChange(skill.id)}
            >
              <strong>{skill.name}</strong>
              <span className="kurt-subtle">{skill.description}</span>
            </button>
          ))}
        </div>
        {filteredSkills.length > 60 && (
          <p className="kurt-subtle">...at {filteredSkills.length - 60} pang skill. Paghusayin ang paghahanap para makita.</p>
        )}
      </section>
    </div>
  );
}
