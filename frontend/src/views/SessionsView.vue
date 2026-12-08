<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { api, ApiClientError } from '@/api/client'
import type { Intent, SessionSummary } from '@/api/types'
import { formatDateTime, formatLatency, intentLabel } from '@/utils/display'

const router = useRouter()

const filters: Array<{ key: 'all' | Intent; label: string }> = [
  { key: 'all', label: '全部' },
  { key: 'recipe', label: '食谱' },
  { key: 'restaurant', label: '餐馆' },
  { key: 'both', label: '双场景' },
]

const activeFilter = ref<'all' | Intent>('all')
const sessions = ref<SessionSummary[]>([])
const loading = ref(false)
const loadingMore = ref(false)
const error = ref('')
const page = ref(1)
const hasNext = ref(false)
let requestSeq = 0

async function load(reset = false) {
  const seq = ++requestSeq
  if (reset) {
    loading.value = true
    page.value = 1
  } else {
    loadingMore.value = true
  }
  error.value = ''
  try {
    const response = await api.listSessions({
      page: page.value,
      page_size: 20,
      intent: activeFilter.value === 'all' ? undefined : activeFilter.value,
    })
    if (seq !== requestSeq) return
    sessions.value = reset ? response.items : [...sessions.value, ...response.items]
    hasNext.value = response.has_next
  } catch (caught) {
    if (seq !== requestSeq) return
    error.value = caught instanceof ApiClientError ? caught.message : '历史会话加载失败'
  } finally {
    if (seq === requestSeq) {
      loading.value = false
      loadingMore.value = false
    }
  }
}

function setFilter(key: 'all' | Intent) {
  if (activeFilter.value === key) return
  activeFilter.value = key
  void load(true)
}

function loadMore() {
  if (!hasNext.value || loadingMore.value) return
  page.value += 1
  void load(false)
}

function openSession(id: string) {
  void router.push(`/sessions/${id}`)
}

onMounted(() => {
  void load(true)
})
</script>

<template>
  <div class="page-wrap">
    <section class="page-panel">
      <div class="page-head">
        <div>
          <span class="section-kicker">会话</span>
          <h2>历史记录</h2>
          <p>回放的是当时保存的推荐快照，不会按新模型或新画像重新生成。</p>
        </div>
        <div class="tabs" role="tablist" aria-label="会话筛选">
          <button
            v-for="filter in filters"
            :key="filter.key"
            class="tab"
            :class="{ active: activeFilter === filter.key }"
            type="button"
            role="tab"
            :aria-selected="activeFilter === filter.key"
            @click="setFilter(filter.key)"
          >
            {{ filter.label }}
          </button>
        </div>
      </div>

      <div v-if="loading" class="snapshot-empty" data-test="sessions-loading">
        <div class="empty-illustration">
          <svg class="icon"><use href="#i-history" /></svg>
        </div>
        <h3>正在读取历史会话</h3>
        <p>快照来自后端，按创建时间倒序排列。</p>
      </div>

      <div v-else-if="error" class="snapshot-empty" data-test="sessions-error">
        <div class="empty-illustration">
          <svg class="icon"><use href="#i-alert" /></svg>
        </div>
        <h3>历史会话暂时不可用</h3>
        <p>{{ error }}</p>
        <button class="primary-btn" type="button" @click="load(true)">重新加载</button>
      </div>

      <div v-else-if="!sessions.length" class="snapshot-empty" data-test="sessions-empty">
        <div class="empty-illustration">
          <svg class="icon"><use href="#i-history" /></svg>
        </div>
        <h3>还没有历史会话</h3>
        <p>在工作台提交一次需求后，这里会出现当时的推荐快照。</p>
      </div>

      <template v-else>
        <div class="session-list">
          <button
            v-for="session in sessions"
            :key="session.id"
            class="session-card"
            type="button"
            @click="openSession(session.id)"
          >
            <span class="session-time">{{ formatDateTime(session.created_at) }}</span>
            <strong>{{ session.title }}</strong>
            <small>{{ session.query }}</small>
            <span class="session-meta">
              <span class="badge">{{ intentLabel(session.intent) }}</span>
              <span class="badge">{{ session.result_count }} 条结果</span>
              <span v-if="session.degraded" class="badge is-degraded">降级</span>
              <span class="badge">{{ formatLatency(session.latency_ms) }}</span>
            </span>
          </button>
        </div>

        <div v-if="hasNext" class="page-foot">
          <button class="secondary-btn" type="button" :disabled="loadingMore" @click="loadMore">
            {{ loadingMore ? '加载中…' : '加载更早的会话' }}
          </button>
        </div>
      </template>
    </section>
  </div>
</template>
