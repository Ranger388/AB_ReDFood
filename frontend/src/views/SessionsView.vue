<script setup lang="ts">
import { computed, ref } from 'vue'
import { useRouter } from 'vue-router'
import { intentLabel, mockSessions } from '@/data/mock'
import type { Intent } from '@/types'

const router = useRouter()

const filters: Array<{ key: 'all' | Intent; label: string }> = [
  { key: 'all', label: '全部' },
  { key: 'recipe', label: '食谱' },
  { key: 'restaurant', label: '餐馆' },
  { key: 'both', label: '双场景' },
]

const activeFilter = ref<'all' | Intent>('all')

const visibleSessions = computed(() =>
  activeFilter.value === 'all'
    ? mockSessions
    : mockSessions.filter((session) => session.intent === activeFilter.value),
)

function openSession(id: string) {
  void router.push(`/sessions/${id}`)
}
</script>

<template>
  <div class="page-wrap">
    <section class="page-panel">
      <div class="page-head">
        <div>
          <span class="section-kicker">会话</span>
          <h2>历史记录</h2>
          <p>回放的是当时的推荐结果，不会按新模型重新生成。</p>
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
            @click="activeFilter = filter.key"
          >
            {{ filter.label }}
          </button>
        </div>
      </div>

      <div class="session-list">
        <button
          v-for="session in visibleSessions"
          :key="session.id"
          class="session-card"
          type="button"
          @click="openSession(session.id)"
        >
          <span class="session-time">{{ session.time }}</span>
          <strong>{{ session.title }}</strong>
          <small>{{ session.query }}</small>
          <span class="session-meta">
            <span class="badge">{{ intentLabel[session.intent] }}</span>
            <span class="badge">{{ session.resultCount }} 条结果</span>
            <span v-if="session.degraded" class="badge is-degraded">降级</span>
          </span>
        </button>
      </div>
    </section>
  </div>
</template>
