export interface ProviderInfo {
  id: string;
  name: string;
  badge: string;
  description: string;
  supports_draft_to_final: boolean;
  ratios: string[];
  min_duration: number;
  max_duration: number;
  default_duration: number;
  mock_mode: boolean;
  ready: boolean;
  cost_hint: string;
}

export interface InboxItem {
  id: string;
  name: string;
  bucket: string;
  video_path: string;
  rel_path: string;
  audio_path: string | null;
  audio_name: string | null;
  size_bytes: number;
  updated_at: string;
}

export interface CharacterAsset {
  id: string;
  type: string;
  name: string;
  stored: string;
  path: string;
  note: string;
  created_at: string;
}

export interface CharacterItem {
  id: string;
  name: string;
  bio: string;
  color: string;
  tags: string[];
  assets: CharacterAsset[];
  created_at: string;
  updated_at: string;
}

export interface HubJob {
  id: string;
  provider_id: string;
  provider_name: string;
  status: 'running' | 'draft_done' | 'final_done' | 'failed';
  prompt: string;
  video_path: string;
  audio_path: string | null;
  image_paths: string[];
  ratio: string;
  duration: number;
  is_final: boolean;
  draft_task_id: string;
  output_videos: string[];
  composed_video: string | null;
  rating: '' | 'good' | 'ok' | 'bad';
  note: string;
  error: string;
  created_at: string;
  updated_at: string;
}

async function postJson<T>(url: string, body: unknown = {}): Promise<T> {
  const resp = await fetch(url, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  });
  const data = await resp.json().catch(() => ({}));
  if (!resp.ok) {
    throw new Error(data.detail || `请求失败 (${resp.status})`);
  }
  return data as T;
}

export function mediaRawUrl(absPath: string): string {
  return `/api/v1/media/raw?path=${encodeURIComponent(absPath)}`;
}

export const hubApi = {
  listProviders: () => postJson<{ items: ProviderInfo[] }>('/api/v1/providers/list'),
  scanInbox: (limit = 30) => postJson<{ exports_dir: string; items: InboxItem[] }>('/api/v1/inbox/scan', { limit }),
  async uploadInbox(file: File): Promise<{ kind: string; name: string; path: string }> {
    const fd = new FormData();
    fd.append('file', file);
    const resp = await fetch('/api/v1/inbox/upload', { method: 'POST', body: fd });
    const data = await resp.json().catch(() => ({}));
    if (!resp.ok) throw new Error(data.detail || '上传失败');
    return data;
  },
  listJobs: (limit = 50) => postJson<{ items: HubJob[] }>('/api/v1/jobs/list', { limit }),
  submitJob: (payload: {
    provider_id: string;
    prompt: string;
    video_path: string;
    audio_path?: string | null;
    image_paths: string[];
    character_id?: string | null;
    ratio: string;
    duration: number;
    draft: boolean;
  }) => postJson<{ ok: boolean; job: HubJob }>('/api/v1/jobs/submit', payload),
  pollJob: (job_id: string) => postJson<{ ok: boolean; job: HubJob }>('/api/v1/jobs/poll', { job_id }),
  promoteJob: (job_id: string) => postJson<{ ok: boolean; job: HubJob }>('/api/v1/jobs/promote', { job_id }),
  muxJob: (job_id: string) => postJson<{ ok: boolean; job: HubJob }>('/api/v1/jobs/mux', { job_id }),
  rateJob: (job_id: string, rating: '' | 'good' | 'ok' | 'bad', note = '') =>
    postJson<{ ok: boolean; job: HubJob }>('/api/v1/jobs/rate', { job_id, rating, note }),
  deleteJob: (job_id: string) => postJson<{ ok: boolean }>('/api/v1/jobs/delete', { job_id }),
  listCharacters: () => postJson<{ items: CharacterItem[] }>('/api/v1/characters/list'),
  createCharacter: (payload: { name: string; bio: string; color: string }) =>
    postJson<{ ok: boolean; character: CharacterItem }>('/api/v1/characters/create', payload),
  async uploadCharacterAsset(character_id: string, file: File, note = ''): Promise<{ ok: boolean; asset: CharacterAsset }> {
    const fd = new FormData();
    fd.append('character_id', character_id);
    fd.append('asset_type', 'look');
    fd.append('note', note);
    fd.append('file', file);
    const resp = await fetch('/api/v1/characters/upload-asset', { method: 'POST', body: fd });
    const data = await resp.json().catch(() => ({}));
    if (!resp.ok) throw new Error(data.detail || '上传参考图失败');
    return data;
  },
  deleteCharacterAsset: (character_id: string, asset_id: string) =>
    postJson<{ ok: boolean }>('/api/v1/characters/delete-asset', { character_id, asset_id }),
  draftPrompt: (payload: {
    character_id?: string | null;
    style: string;
    image_count: number;
    video_name: string;
    provider_id: string;
  }) => postJson<{ prompt: string; source: string }>('/api/v1/prompt/draft', payload),
  refinePrompt: (current_prompt: string, instruction: string) =>
    postJson<{ prompt: string; source: string }>('/api/v1/prompt/refine', { current_prompt, instruction }),
};
