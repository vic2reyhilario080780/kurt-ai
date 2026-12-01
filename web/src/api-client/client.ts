/**
 * Thin, dependency-free client for kurt/saas's hosted API
 * (see docs/SAAS_FOUNDATION.md and kurt/saas/app.py for the exact contract).
 *
 * Deliberately framework-free (plain fetch) so this file can be reused as-is
 * by the browser extension and — via a React Native-compatible fetch — the
 * future mobile client, per the Phase 2-4 roadmap in the approved plan. Only
 * the UI layer differs per platform; this is the one place that knows the
 * wire format.
 *
 * Two auth transports, chosen by whether a TokenStore is supplied:
 *  - cookie (default, no tokenStore): the web app. Signup/login set an
 *    HttpOnly SameSite=Strict cookie server-side; the raw token is never in
 *    JS-reachable memory — see kurt/saas/app.py's _session_cookie.
 *  - bearer (tokenStore supplied): the extension and future mobile client.
 *    SameSite=Strict cookies are never sent cross-site, and a
 *    chrome-extension:// origin always is — so these callers get the raw
 *    token back in the JSON body instead and hold it themselves
 *    (chrome.storage.local, OS keychain, ...), sent as a normal
 *    Authorization: Bearer header, same as the existing CLI tokens.
 */

export interface Tenant {
  id: string;
  plan: string;
  active_until: number;
}

export interface Thread {
  id: string;
  title: string;
  created: number;
  updated: number;
}

export interface Connector {
  name: string;
  category: string;
  module: string;
}

export interface Skill {
  id: string;
  name: string;
  description: string;
}

export interface Device {
  id: string;
  label: string;
  created: number;
  last_seen: number | null;
}

export interface DeviceAction {
  id: string;
  device_id: string;
  task: string;
  status: 'pending' | 'running' | 'done' | 'error';
  result: { content?: string; error?: string } | null;
  created: number;
  updated: number;
}

export type MediaKind = 'image' | 'video';

export interface ChatMessage {
  role: 'user' | 'assistant';
  content: string;
  media?: { kind: MediaKind; url: string };
}

export class ApiError extends Error {
  constructor(public code: string, public status: number) {
    super(code);
    this.name = 'ApiError';
  }
}

export interface TokenStore {
  get(): Promise<string | null>;
  set(token: string | null): Promise<void>;
}

export interface KurtClientOptions {
  baseUrl: string;
  /** Omit for the web app's cookie flow; supply for bearer-token clients
   * (browser extension, mobile). */
  tokenStore?: TokenStore;
}

export function createKurtClient({ baseUrl, tokenStore }: KurtClientOptions) {
  async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
    const headers: Record<string, string> = {
      'Content-Type': 'application/json',
      ...(init.headers as Record<string, string> | undefined),
    };
    if (tokenStore) {
      const token = await tokenStore.get();
      if (token) headers.Authorization = `Bearer ${token}`;
    }
    let response: Response;
    try {
      response = await fetch(baseUrl + path, {
        ...init,
        // Cookie mode needs this to send/receive kurt_session; bearer mode
        // never sets a cookie in the first place, so 'omit' changes nothing
        // except avoiding a pointless cross-site cookie attempt.
        credentials: tokenStore ? 'omit' : 'include',
        headers,
      });
    } catch {
      throw new ApiError('network_error', 0);
    }
    const body = await response.json().catch(() => ({}));
    if (!response.ok) {
      throw new ApiError(typeof body.error === 'string' ? body.error : 'request_failed', response.status);
    }
    return body as T;
  }

  async function authenticate(path: '/v1/signup' | '/v1/login', email: string, password: string, mfaCode?: string) {
    const payload: { email: string; password: string; client?: 'bearer'; mfa_code?: string } = { email, password };
    if (tokenStore) payload.client = 'bearer';
    if (mfaCode) payload.mfa_code = mfaCode;
    const result = await request<{ tenant: Tenant; token?: string }>(path, {
      method: 'POST',
      body: JSON.stringify(payload),
    });
    if (tokenStore && result.token) await tokenStore.set(result.token);
    return { tenant: result.tenant };
  }

  return {
    signup: (email: string, password: string) => authenticate('/v1/signup', email, password),
    // Throws ApiError('mfa_required', 401) when the account has 2FA enabled
    // and no code was supplied yet -- callers should prompt and retry with one.
    login: (email: string, password: string, mfaCode?: string) => authenticate('/v1/login', email, password, mfaCode),
    logout: async () => {
      const result = await request<{ status: string }>('/v1/logout', { method: 'POST' });
      if (tokenStore) await tokenStore.set(null);
      return result;
    },
    me: () => request<{ tenant: Tenant }>('/v1/me', { method: 'GET' }),
    conversation: () => request<{ messages: ChatMessage[] }>('/v1/conversation'),
    sendMessage: (prompt: string, kind?: MediaKind) =>
      request<{ request_id: string; result: { model: string; content: string }; messages: ChatMessage[] }>(
        '/v1/conversation', { method: 'POST', body: JSON.stringify({ prompt, kind }) },
      ),
    listThreads: () => request<{ threads: Thread[] }>('/v1/threads'),
    createThread: (title?: string) =>
      request<{ id: string }>('/v1/threads', { method: 'POST', body: JSON.stringify({ title: title ?? '' }) }),
    renameThread: (threadId: string, title: string) =>
      request<{ status: string }>(`/v1/threads/${threadId}/rename`, {
        method: 'POST', body: JSON.stringify({ title }),
      }),
    deleteThread: (threadId: string) =>
      request<{ status: string }>(`/v1/threads/${threadId}`, { method: 'DELETE' }),
    threadMessages: (threadId: string) => request<{ messages: ChatMessage[] }>(`/v1/threads/${threadId}`),
    sendThreadMessage: (threadId: string, prompt: string, kind?: MediaKind, skillId?: string) =>
      request<{ request_id: string; result: { model: string; content: string }; messages: ChatMessage[] }>(
        `/v1/threads/${threadId}`, { method: 'POST', body: JSON.stringify({ prompt, kind, skill_id: skillId }) },
      ),
    listSkills: () => request<{ skills: Skill[] }>('/v1/skills'),
    getMemory: () => request<{ text: string }>('/v1/memory'),
    searchConnectors: (query: string, limit = 50, offset = 0) =>
      request<{ total: number; offset: number; items: Connector[] }>('/v1/connectors', {
        method: 'POST', body: JSON.stringify({ query, limit, offset }),
      }),
    composioStatus: () => request<{ connected: boolean }>('/v1/composio/status'),
    searchComposioToolkits: (query: string, limit = 50, offset = 0) =>
      request<{ total: number; offset: number; items: { slug: string; name: string }[] }>('/v1/composio/toolkits', {
        method: 'POST', body: JSON.stringify({ query, limit, offset }),
      }),
    connectComposioToolkit: (toolkit: string) =>
      request<{ redirect_url: string }>('/v1/composio/connect', {
        method: 'POST', body: JSON.stringify({ toolkit }),
      }),
    saveComposioKey: (key: string) =>
      request<{ status: string; tool_count: number }>('/v1/composio/key', {
        method: 'POST', body: JSON.stringify({ key }),
      }),
    disconnectComposio: () => request<{ status: string }>('/v1/composio/key', { method: 'DELETE' }),
    zapierStatus: () =>
      request<{ connected: boolean; tools: { name: string; description: string }[] }>('/v1/zapier/status'),
    connectZapier: () =>
      request<{ authorize_url: string }>('/v1/zapier/connect', { method: 'POST', body: '{}' }),
    disconnectZapier: () => request<{ status: string }>('/v1/zapier/key', { method: 'DELETE' }),
    n8nStatus: () => request<{ connected: boolean }>('/v1/n8n/status'),
    connectN8n: (url: string, token: string) =>
      request<{ status: string; tool_count: number }>('/v1/n8n/connect', {
        method: 'POST', body: JSON.stringify({ url, token }),
      }),
    disconnectN8n: () => request<{ status: string }>('/v1/n8n/key', { method: 'DELETE' }),
    setMemory: (text: string) => request<{ status: string }>('/v1/memory', { method: 'POST', body: JSON.stringify({ text }) }),
    chat: (messages: ChatMessage[]) =>
      request<{ request_id: string; result: { model: string; content: string } }>('/v1/chat', {
        method: 'POST',
        body: JSON.stringify({ messages }),
      }),
    requestPairingCode: () => request<{ code: string }>('/v1/devices/pair-code', { method: 'POST' }),
    listDevices: () => request<{ devices: Device[] }>('/v1/devices'),
    unpairDevice: (deviceId: string) =>
      request<{ status: string }>(`/v1/devices/${deviceId}`, { method: 'DELETE' }),
    sendDeviceAction: (deviceId: string, task: string) =>
      request<{ action_id: string }>(`/v1/devices/${deviceId}/actions`, {
        method: 'POST', body: JSON.stringify({ task }),
      }),
    pollDeviceAction: (actionId: string) =>
      request<{ action: DeviceAction }>(`/v1/devices/actions/${actionId}`),
    mfaStatus: () => request<{ enabled: boolean }>('/v1/mfa/status'),
    mfaEnroll: () =>
      request<{ secret: string; otpauth_uri: string }>('/v1/mfa/enroll', { method: 'POST', body: '{}' }),
    mfaConfirm: (code: string) =>
      request<{ status: string; backup_codes: string[] }>('/v1/mfa/confirm', {
        method: 'POST', body: JSON.stringify({ code }),
      }),
    mfaDisable: (code: string) =>
      request<{ status: string }>('/v1/mfa/disable', { method: 'POST', body: JSON.stringify({ code }) }),
  };
}

export type KurtClient = ReturnType<typeof createKurtClient>;
