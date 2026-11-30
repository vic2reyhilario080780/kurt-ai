import { FormEvent, useEffect, useState } from 'react';
import { ApiError, Device, DeviceAction, KurtClient } from './api-client/client';

/**
 * Device pairing v1: Kurt Web can dispatch a small, restricted action (open
 * an app or URL) to the user's own paired Kurt CLI (`kurt cloud pair` /
 * `kurt cloud listen`). See docs/SAAS_FOUNDATION.md and the approved
 * device-pairing plan for the full design and why the action set is tiny.
 */
export default function Devices({ client }: { client: KurtClient }) {
  const [devices, setDevices] = useState<Device[]>([]);
  const [code, setCode] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [tasks, setTasks] = useState<Record<string, string>>({});
  const [results, setResults] = useState<Record<string, string>>({});
  const [busy, setBusy] = useState<string | null>(null);

  async function refresh() {
    try {
      setDevices((await client.listDevices()).devices);
    } catch {
      setError('Hindi ma-load ang listahan ng devices.');
    }
  }

  useEffect(() => { refresh(); }, [client]);

  async function getPairingCode() {
    setError(null);
    try {
      setCode((await client.requestPairingCode()).code);
    } catch {
      setError('Hindi makakuha ng pairing code.');
    }
  }

  async function unpair(deviceId: string) {
    setError(null);
    try {
      await client.unpairDevice(deviceId);
      await refresh();
    } catch {
      setError('Hindi ma-unpair ang device.');
    }
  }

  async function sendAction(deviceId: string, event: FormEvent) {
    event.preventDefault();
    const task = (tasks[deviceId] ?? '').trim();
    if (!task || busy) return;
    setError(null);
    setBusy(deviceId);
    setResults((prev) => ({ ...prev, [deviceId]: '' }));
    try {
      const { action_id: actionId } = await client.sendDeviceAction(deviceId, task);
      let action: DeviceAction | null = null;
      for (let attempt = 0; attempt < 15; attempt++) {
        await new Promise((resolve) => setTimeout(resolve, 2000));
        ({ action } = await client.pollDeviceAction(actionId));
        if (action.status === 'done' || action.status === 'error') break;
      }
      setResults((prev) => ({
        ...prev,
        [deviceId]: !action || (action.status !== 'done' && action.status !== 'error')
          ? 'Timeout: hindi pa natapos ang device sa paghihintay.'
          : action.status === 'done'
            ? action.result?.content ?? 'Tapos na, walang laman na resulta.'
            : `Error: ${action.result?.error ?? 'hindi nakumpleto'}`,
      }));
    } catch (sendError) {
      setResults((prev) => ({
        ...prev,
        [deviceId]: sendError instanceof ApiError && sendError.code === 'device_busy'
          ? 'Busy pa ang device sa isang action. Subukan ulit mamaya.'
          : 'May hindi inaasahang error.',
      }));
    } finally {
      setBusy(null);
      refresh();
    }
  }

  return (
    <div className="kurt-devices">
      <div className="kurt-topbar">
        <span>Mga naka-pair na device</span>
        <button type="button" className="kurt-link-button" onClick={getPairingCode}>Pair ng bagong device</button>
      </div>
      {code && (
        <p className="kurt-device-code">
          Patakbuhin sa CLI mo: <code>kurt cloud pair {code}</code> (2 minuto bago mag-expire)
        </p>
      )}
      {error && <div className="kurt-error">{error}</div>}
      {devices.length === 0 && <p>Wala pang naka-pair na device.</p>}
      {devices.map((device) => (
        <div key={device.id} className="kurt-device-row">
          <div className="kurt-topbar">
            <span>{device.label}</span>
            <button type="button" className="kurt-link-button" onClick={() => unpair(device.id)}>Unpair</button>
          </div>
          <form onSubmit={(event) => sendAction(device.id, event)}>
            <input
              className="kurt-field"
              placeholder="Hal. buksan ang TextEdit"
              value={tasks[device.id] ?? ''}
              onChange={(event) => setTasks((prev) => ({ ...prev, [device.id]: event.target.value }))}
              disabled={busy === device.id}
            />
            <button className="kurt-button" type="submit" disabled={busy === device.id || !(tasks[device.id] ?? '').trim()}>
              {busy === device.id ? 'Naghihintay…' : 'Ipadala sa device'}
            </button>
          </form>
          {results[device.id] ? <p className="kurt-device-result">{results[device.id]}</p> : null}
        </div>
      ))}
    </div>
  );
}
