<script setup lang="ts">
import { computed, onMounted, ref } from 'vue';
import {
  hubApi,
  mediaRawUrl,
  type CharacterItem,
  type HubJob,
  type InboxItem,
  type ProviderInfo,
} from './api';

const activeTab = ref<'studio' | 'characters'>('studio');
const toastMsg = ref('');
const toastKind = ref<'info' | 'err'>('info');

const providers = ref<ProviderInfo[]>([]);
const selectedProviderId = ref('magi2');
const inboxDir = ref('');
const inboxItems = ref<InboxItem[]>([]);
const selectedVideoPath = ref('');
const selectedVideoName = ref('');
const selectedAudioPath = ref<string | null>(null);

const characters = ref<CharacterItem[]>([]);
const selectedCharId = ref<string>('');
const selectedImagePaths = ref<string[]>([]);

const ratio = ref('9:16');
const duration = ref(15);
const draftMode = ref(true);
const stylePreset = ref('流行直拍');
const promptText = ref('');
const refineInput = ref('');
const busyPrompt = ref(false);
const busySubmit = ref(false);

const jobs = ref<HubJob[]>([]);
const compareJob = ref<HubJob | null>(null);

const newCharName = ref('');
const newCharBio = ref('');

const currentProvider = computed(
  () => providers.value.find((p) => p.id === selectedProviderId.value) ?? providers.value[0] ?? null,
);
const currentChar = computed(
  () => characters.value.find((c) => c.id === selectedCharId.value) ?? null,
);

function notify(msg: string, kind: 'info' | 'err' = 'info') {
  toastMsg.value = msg;
  toastKind.value = kind;
  window.setTimeout(() => {
    if (toastMsg.value === msg) toastMsg.value = '';
  }, 3200);
}

async function refreshAll() {
  try {
    const [pRes, iRes, cRes, jRes] = await Promise.all([
      hubApi.listProviders(),
      hubApi.scanInbox(30),
      hubApi.listCharacters(),
      hubApi.listJobs(50),
    ]);
    providers.value = pRes.items;
    if (providers.value.length && !providers.value.some((x) => x.id === selectedProviderId.value)) {
      selectedProviderId.value = providers.value[0].id;
    }
    inboxDir.value = iRes.exports_dir;
    inboxItems.value = iRes.items;
    if (!selectedVideoPath.value && iRes.items.length) {
      pickInbox(iRes.items[0]);
    }
    characters.value = cRes.items;
    if (!selectedCharId.value && cRes.items.length) {
      selectedCharId.value = cRes.items[0].id;
    }
    jobs.value = jRes.items;
  } catch (e) {
    notify((e as Error).message, 'err');
  }
}

function pickInbox(item: InboxItem) {
  selectedVideoPath.value = item.video_path;
  selectedVideoName.value = item.name;
  selectedAudioPath.value = item.audio_path;
}

async function onUploadVideo(ev: Event) {
  const input = ev.target as HTMLInputElement;
  const file = input.files?.[0];
  if (!file) return;
  try {
    const res = await hubApi.uploadInbox(file);
    if (res.kind === 'video') {
      selectedVideoPath.value = res.path;
      selectedVideoName.value = res.name;
      notify(`已载入本地视频：${res.name}`);
    } else {
      selectedAudioPath.value = res.path;
      notify(`已挂载本地音轨：${res.name}`);
    }
  } catch (e) {
    notify((e as Error).message, 'err');
  } finally {
    input.value = '';
  }
}

function toggleImage(path: string) {
  const idx = selectedImagePaths.value.indexOf(path);
  if (idx >= 0) selectedImagePaths.value.splice(idx, 1);
  else selectedImagePaths.value.push(path);
}

async function onDraftPrompt() {
  busyPrompt.value = true;
  try {
    const res = await hubApi.draftPrompt({
      character_id: selectedCharId.value || null,
      style: stylePreset.value,
      image_count: selectedImagePaths.value.length,
      video_name: selectedVideoName.value || '参考舞蹈.mp4',
      provider_id: selectedProviderId.value,
    });
    promptText.value = res.prompt;
    notify(`提示词已生成（${res.source}）`);
  } catch (e) {
    notify((e as Error).message, 'err');
  } finally {
    busyPrompt.value = false;
  }
}

async function onRefinePrompt() {
  if (!promptText.value.trim() || !refineInput.value.trim()) return;
  busyPrompt.value = true;
  try {
    const res = await hubApi.refinePrompt(promptText.value, refineInput.value);
    promptText.value = res.prompt;
    refineInput.value = '';
    notify('提示词已按指令微调');
  } catch (e) {
    notify((e as Error).message, 'err');
  } finally {
    busyPrompt.value = false;
  }
}

async function onSubmitJob() {
  if (!selectedVideoPath.value) {
    notify('请先选择参考视频', 'err');
    return;
  }
  if (!promptText.value.trim()) {
    notify('请先生成或填写提示词', 'err');
    return;
  }
  busySubmit.value = true;
  try {
    const res = await hubApi.submitJob({
      provider_id: selectedProviderId.value,
      prompt: promptText.value,
      video_path: selectedVideoPath.value,
      audio_path: selectedAudioPath.value,
      image_paths: selectedImagePaths.value,
      character_id: selectedCharId.value || null,
      ratio: ratio.value,
      duration: duration.value,
      draft: draftMode.value,
    });
    jobs.value = [res.job, ...jobs.value];
    notify(`已提交至 ${res.job.provider_name}`);
    void autoPoll(res.job.id);
  } catch (e) {
    notify((e as Error).message, 'err');
  } finally {
    busySubmit.value = false;
  }
}

async function autoPoll(jobId: string) {
  for (let i = 0; i < 60; i++) {
    await new Promise((r) => window.setTimeout(r, 1500));
    try {
      const res = await hubApi.pollJob(jobId);
      const idx = jobs.value.findIndex((j) => j.id === jobId);
      if (idx >= 0) jobs.value[idx] = res.job;
      if (res.job.status !== 'running') {
        compareJob.value = res.job;
        break;
      }
    } catch {
      break;
    }
  }
}

async function onPollNow(job: HubJob) {
  try {
    const res = await hubApi.pollJob(job.id);
    const idx = jobs.value.findIndex((j) => j.id === job.id);
    if (idx >= 0) jobs.value[idx] = res.job;
    if (res.job.output_videos.length) compareJob.value = res.job;
  } catch (e) {
    notify((e as Error).message, 'err');
  }
}

async function onPromote(job: HubJob) {
  try {
    const res = await hubApi.promoteJob(job.id);
    const idx = jobs.value.findIndex((j) => j.id === job.id);
    if (idx >= 0) jobs.value[idx] = res.job;
    notify('已提交转 1080P 正式成片');
    void autoPoll(job.id);
  } catch (e) {
    notify((e as Error).message, 'err');
  }
}

async function onMux(job: HubJob) {
  try {
    const res = await hubApi.muxJob(job.id);
    const idx = jobs.value.findIndex((j) => j.id === job.id);
    if (idx >= 0) jobs.value[idx] = res.job;
    compareJob.value = res.job;
    notify('音轨合成完成');
  } catch (e) {
    notify((e as Error).message, 'err');
  }
}

async function onRate(job: HubJob, rating: 'good' | 'ok' | 'bad') {
  try {
    const next = job.rating === rating ? '' : rating;
    const res = await hubApi.rateJob(job.id, next, job.note);
    const idx = jobs.value.findIndex((j) => j.id === job.id);
    if (idx >= 0) jobs.value[idx] = res.job;
  } catch (e) {
    notify((e as Error).message, 'err');
  }
}

async function onCreateCharacter() {
  if (!newCharName.value.trim()) return;
  try {
    const res = await hubApi.createCharacter({
      name: newCharName.value.trim(),
      bio: newCharBio.value.trim(),
      color: '#38bdf8',
    });
    characters.value = [res.character, ...characters.value];
    selectedCharId.value = res.character.id;
    newCharName.value = '';
    newCharBio.value = '';
    notify(`已新建角色：${res.character.name}`);
  } catch (e) {
    notify((e as Error).message, 'err');
  }
}

async function onUploadCharAsset(ev: Event) {
  const input = ev.target as HTMLInputElement;
  const files = Array.from(input.files || []);
  if (!files.length || !selectedCharId.value) return;
  try {
    for (const f of files) {
      await hubApi.uploadCharacterAsset(selectedCharId.value, f);
    }
    const cRes = await hubApi.listCharacters();
    characters.value = cRes.items;
    notify(`已上传 ${files.length} 张参考图`);
  } catch (e) {
    notify((e as Error).message, 'err');
  } finally {
    input.value = '';
  }
}

onMounted(() => {
  void refreshAll();
});
</script>

<template>
  <div class="shell">
    <header class="topbar">
      <div class="brand">🎬 AI Video Hub <span class="sub">多模型真人舞蹈生成工作台</span></div>
      <nav class="nav">
        <button :class="{ primary: activeTab === 'studio' }" @click="activeTab = 'studio'">多模型生成台</button>
        <button :class="{ primary: activeTab === 'characters' }" @click="activeTab = 'characters'">角色参考图库</button>
        <button @click="refreshAll">刷新</button>
      </nav>
    </header>

    <div v-if="toastMsg" class="toast" :class="toastKind">{{ toastMsg }}</div>

    <!-- 工作台三栏 -->
    <main v-if="activeTab === 'studio'" class="workbench">
      <!-- 左栏：VMD Studio 收件箱 -->
      <section class="col left">
        <div class="panel-head">
          <strong>1. 参考视频来源</strong>
          <label class="upload-btn">
            + 拖入/选本地视频
            <input type="file" accept="video/*,audio/*" hidden @change="onUploadVideo" />
          </label>
        </div>
        <div class="hint">上游目录：{{ inboxDir }}</div>
        <div class="inbox-list">
          <div
            v-for="item in inboxItems"
            :key="item.id"
            class="inbox-card"
            :class="{ active: selectedVideoPath === item.video_path }"
            @click="pickInbox(item)"
          >
            <div class="title">{{ item.name }}</div>
            <div class="meta">
              <span>{{ item.bucket }}</span>
              <span v-if="item.audio_name">🎵 含同区间音轨</span>
              <span>{{ item.updated_at.slice(5, 16) }}</span>
            </div>
          </div>
          <div v-if="!inboxItems.length" class="empty">暂未扫到 VMD Studio 导出视频，可直接点上方上传本地视频。</div>
        </div>
      </section>

      <!-- 中栏：参考视频 vs AI 成片同屏对比 -->
      <section class="col center">
        <div class="panel-head">
          <strong>2. 同屏预览对比</strong>
          <span class="hint">{{ selectedVideoName || '未选参考视频' }}</span>
        </div>
        <div class="stage-grid">
          <div class="video-box">
            <div class="tag">3D / 动作参考输入</div>
            <video v-if="selectedVideoPath" :src="mediaRawUrl(selectedVideoPath)" controls loop muted />
            <div v-else class="empty">请在左栏选择参考视频</div>
          </div>
          <div class="video-box">
            <div class="tag">
              AI 生成结果
              <span v-if="compareJob">（{{ compareJob.provider_name }} · {{ compareJob.status }}）</span>
            </div>
            <video
              v-if="compareJob && (compareJob.composed_video || compareJob.output_videos[0])"
              :src="mediaRawUrl(compareJob.composed_video || compareJob.output_videos[0])"
              controls
              loop
            />
            <div v-else class="empty">提交任务完成后在此同屏对比</div>
          </div>
        </div>
      </section>

      <!-- 右栏：模型路由 + 角色图 + 提示词 + 队列 -->
      <section class="col right">
        <div class="card">
          <strong>3. 选择 AI 视频模型</strong>
          <div class="provider-list">
            <div
              v-for="p in providers"
              :key="p.id"
              class="provider-card"
              :class="{ active: selectedProviderId === p.id }"
              @click="selectedProviderId = p.id; duration = p.default_duration"
            >
              <div class="p-top">
                <span>{{ p.name }}</span>
                <span class="badge">{{ p.badge }}</span>
              </div>
              <div class="p-desc">{{ p.cost_hint }} · {{ p.mock_mode ? 'Mock 仿真' : '真实接口' }}</div>
            </div>
          </div>
          <div class="row">
            <select v-model="ratio">
              <option v-for="r in currentProvider?.ratios || ['9:16']" :key="r" :value="r">{{ r }}</option>
            </select>
            <input v-model.number="duration" type="number" min="4" max="30" style="width: 90px" />
            <span class="hint">秒</span>
            <label v-if="currentProvider?.supports_draft_to_final" class="chk">
              <input v-model="draftMode" type="checkbox" /> 先出样片
            </label>
          </div>
        </div>

        <div class="card">
          <div class="panel-head">
            <strong>4. 角色参考图（已选 {{ selectedImagePaths.length }}）</strong>
            <select v-model="selectedCharId">
              <option value="">不绑定角色</option>
              <option v-for="c in characters" :key="c.id" :value="c.id">{{ c.name }}</option>
            </select>
          </div>
          <div class="img-grid" v-if="currentChar?.assets.length">
            <div
              v-for="a in currentChar.assets"
              :key="a.id"
              class="thumb"
              :class="{ active: selectedImagePaths.includes(a.path) }"
              @click="toggleImage(a.path)"
            >
              <img :src="mediaRawUrl(a.path)" :alt="a.name" />
            </div>
          </div>
          <div v-else class="hint">切到顶栏「角色参考图库」可上传角色全身图与场景图。</div>
        </div>

        <div class="card">
          <div class="panel-head">
            <strong>5. 提示词与提交</strong>
            <div class="row">
              <select v-model="stylePreset">
                <option value="流行直拍">流行直拍</option>
                <option value="K-pop MV">K-pop MV</option>
                <option value="古风电影感">古风电影感</option>
                <option value="写实 Vlog">写实 Vlog</option>
              </select>
              <button :disabled="busyPrompt" @click="onDraftPrompt">✨ 生成词</button>
            </div>
          </div>
          <textarea v-model="promptText" rows="5" placeholder="点击上方一键生成六段提示词，或直接粘贴修改…" />
          <div class="row">
            <input v-model="refineInput" placeholder="一句话微调（如：换夜景霓虹）" style="flex: 1" />
            <button :disabled="busyPrompt" @click="onRefinePrompt">微调</button>
          </div>
          <button class="primary full" :disabled="busySubmit" @click="onSubmitJob">
            🚀 提交至 {{ currentProvider?.name || 'AI 模型' }}
          </button>
        </div>

        <div class="card jobs">
          <strong>任务与效果台账（{{ jobs.length }}）</strong>
          <div v-for="j in jobs" :key="j.id" class="job-item">
            <div class="p-top">
              <span>{{ j.provider_name }} · {{ j.status }}</span>
              <span class="hint">{{ j.created_at.slice(5, 16) }}</span>
            </div>
            <div class="row">
              <button @click="compareJob = j">预览</button>
              <button v-if="j.status === 'running'" @click="onPollNow(j)">刷新</button>
              <button v-if="j.status === 'draft_done'" @click="onPromote(j)">转1080P</button>
              <button v-if="j.output_videos.length && j.audio_path" @click="onMux(j)">🎵 合音乐</button>
              <button :class="{ primary: j.rating === 'good' }" @click="onRate(j, 'good')">👍好</button>
              <button :class="{ primary: j.rating === 'bad' }" @click="onRate(j, 'bad')">👎差</button>
            </div>
          </div>
        </div>
      </section>
    </main>

    <!-- 角色图库页 -->
    <main v-else class="char-page">
      <div class="card" style="max-width: 960px; margin: 0 auto">
        <strong>新建角色</strong>
        <div class="row">
          <input v-model="newCharName" placeholder="角色名（如 星夜梦）" />
          <input v-model="newCharBio" placeholder="人设简介（外形、反差气质等）" style="flex: 1" />
          <button class="primary" @click="onCreateCharacter">创建角色</button>
        </div>
        <hr style="border-color: var(--line); width: 100%" />
        <div class="row">
          <select v-model="selectedCharId">
            <option v-for="c in characters" :key="c.id" :value="c.id">{{ c.name }} ({{ c.assets.length }} 图)</option>
          </select>
          <label class="upload-btn">
            + 上传该角色参考图
            <input type="file" accept="image/*" multiple hidden @change="onUploadCharAsset" />
          </label>
        </div>
        <div class="img-grid large" v-if="currentChar">
          <div v-for="a in currentChar.assets" :key="a.id" class="thumb">
            <img :src="mediaRawUrl(a.path)" :alt="a.name" />
          </div>
        </div>
      </div>
    </main>
  </div>
</template>

<style scoped>
.shell { display: flex; flex-direction: column; height: 100%; }
.topbar { display: flex; justify-content: space-between; align-items: center; padding: 12px 18px; background: var(--panel); border-bottom: 1px solid var(--line); }
.brand { font-size: 20px; font-weight: 700; }
.sub { font-size: 14px; color: var(--muted); font-weight: 400; margin-left: 8px; }
.nav { display: flex; gap: 10px; }
.toast { position: fixed; top: 14px; left: 50%; transform: translateX(-50%); background: var(--panel-alt); border: 1px solid var(--accent); padding: 8px 18px; border-radius: var(--r-md); z-index: 99; }
.toast.err { border-color: var(--err); color: var(--err); }
.workbench { flex: 1; display: grid; grid-template-columns: 330px 1fr 420px; gap: 12px; padding: 12px; overflow: hidden; }
.col { display: flex; flex-direction: column; gap: 10px; overflow-y: auto; }
.left, .center { background: var(--panel); border: 1px solid var(--line); border-radius: var(--r-md); padding: 12px; }
.card { background: var(--panel); border: 1px solid var(--line); border-radius: var(--r-md); padding: 12px; display: flex; flex-direction: column; gap: 8px; }
.panel-head { display: flex; justify-content: space-between; align-items: center; gap: 8px; }
.upload-btn { background: var(--panel-alt); border: 1px solid var(--line); padding: 6px 10px; border-radius: var(--r-sm); cursor: pointer; font-size: 14px; }
.hint { font-size: 13px; color: var(--muted); word-break: break-all; }
.inbox-list { display: flex; flex-direction: column; gap: 8px; }
.inbox-card, .provider-card, .job-item { border: 1px solid var(--line); border-radius: var(--r-sm); padding: 9px 10px; cursor: pointer; background: var(--panel-alt); }
.inbox-card.active, .provider-card.active { border-color: var(--accent); background: var(--accent-bg); }
.title { font-weight: 600; word-break: break-all; }
.meta { display: flex; gap: 8px; font-size: 13px; color: var(--muted); margin-top: 4px; flex-wrap: wrap; }
.stage-grid { flex: 1; display: grid; grid-template-columns: 1fr 1fr; gap: 10px; min-height: 0; }
.video-box { background: #090c11; border: 1px solid var(--line); border-radius: var(--r-sm); padding: 8px; display: flex; flex-direction: column; gap: 6px; }
.video-box video { width: 100%; height: 100%; max-height: 76vh; object-fit: contain; background: #000; }
.tag { font-size: 14px; color: var(--accent); font-weight: 600; }
.provider-list { display: flex; flex-direction: column; gap: 8px; }
.p-top { display: flex; justify-content: space-between; align-items: center; font-weight: 600; }
.badge { font-size: 12px; color: var(--accent); border: 1px solid var(--accent); padding: 2px 6px; border-radius: 99px; }
.p-desc { font-size: 13px; color: var(--muted); margin-top: 3px; }
.row { display: flex; gap: 8px; align-items: center; flex-wrap: wrap; }
.chk { display: flex; gap: 5px; align-items: center; font-size: 14px; }
.img-grid { display: grid; grid-template-columns: repeat(4, 1fr); gap: 6px; }
.img-grid.large { grid-template-columns: repeat(6, 1fr); }
.thumb { border: 2px solid transparent; border-radius: var(--r-sm); overflow: hidden; aspect-ratio: 3/4; cursor: pointer; background: #000; }
.thumb.active { border-color: var(--accent); }
.thumb img { width: 100%; height: 100%; object-fit: cover; }
.full { width: 100%; padding: 10px; font-size: 16px; }
.empty { color: var(--muted); font-size: 14px; padding: 18px 8px; text-align: center; }
.char-page { padding: 18px; overflow-y: auto; flex: 1; }
</style>
