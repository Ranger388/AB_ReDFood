<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import ResultCard from '@/components/ResultCard.vue'
import { api, ApiClientError } from '@/api/client'
import type { SessionDetail } from '@/api/types'
import { useRecommendationStore } from '@/stores/recommendation'
import { formatDateTime, formatLatency, intentLabel } from '@/utils/display'

const route = useRoute()
const router = useRouter()
const store = useRecommendationStore()

const detail = ref<SessionDetail | null>(null)
const loading = ref(false)
const error = ref('')

const session = computed(() => detail.value?.session ?? null)
const result = computed(() => detail.value?.result ?? null)
const recipes = computed(() => result.value?.recipes ?? [])
const restaurants = computed(() => result.value?.restaurants ?? [])
const showRecipes = computed(() => recipes.value.length > 0)
const showRestaurants = computed(() => restaurants.value.length > 0)
const degradedText = computed(() => {
  const reasons = result.value?.degraded_reasons ?? []
  if (reasons.length) return reasons.map((reason) => reason.message).join('；')
  return '该会话生成时部分外部服务不可用，快照保留了降级状态。'
})

async function load() {
  const id = String(route.params.id ?? '')
  if (!id) return
  loading.value = true
  error.value = ''
  detail.value = null
  try {
    detail.value = await api.getSession(id)
  } catch (caught) {
    error.value =
      caught instanceof ApiClientError && caught.status === 404
        ? '这条历史记录可能已被删除，或链接不正确。'
        : caught instanceof ApiClientError
          ? caught.message
          : '历史快照加载失败'
  } finally {
    loading.value = false
  }
}

function rerun() {
  if (!session.value) return
  void store.run(session.value.query)
  void router.push('/')
}

onMounted(() => {
  void load()
})

watch(
  () => route.params.id,
  () => {
    void load()
  },
)
</script>

<template>
  <div class="page-wrap">
    <section class="page-panel is-wide">
      <div class="page-head">
        <div>
          <span class="section-kicker">历史快照</span>
          <h2>{{ session?.title ?? (loading ? '正在读取快照' : '会话不存在') }}</h2>
          <p v-if="session">{{ session.query }}</p>
          <p v-else-if="error">{{ error }}</p>
          <p v-else>历史详情只回放当时保存的结果，不会重新生成。</p>
        </div>
        <button class="secondary-btn" type="button" @click="router.push('/sessions')">
          返回历史
        </button>
      </div>

      <div v-if="loading" class="snapshot-empty" data-test="snapshot-loading">
        <div class="empty-illustration">
          <svg class="icon"><use href="#i-history" /></svg>
        </div>
        <h3>正在读取历史快照</h3>
        <p>结果直接来自后端保存的原始 payload。</p>
      </div>

      <div v-else-if="!detail || !session" class="snapshot-empty" data-test="snapshot-empty">
        <div class="empty-illustration">
          <svg class="icon"><use href="#i-history" /></svg>
        </div>
        <h3>没有找到这次会话</h3>
        <p>{{ error || '历史详情只回放当时保存的结果，不会重新生成。' }}</p>
      </div>

      <template v-else>
        <div class="snapshot-meta">
          <span class="badge">{{ intentLabel(session.intent) }}</span>
          <span class="badge">{{ session.result_count }} 条结果</span>
          <span v-if="session.degraded" class="badge is-degraded">降级快照</span>
          <span class="badge">{{ formatLatency(session.latency_ms) }}</span>
          <span class="snapshot-time">{{ formatDateTime(session.created_at) }}</span>
        </div>

        <div class="page-body">
          <div class="snapshot-note">
            <svg class="icon"><use href="#i-history" /></svg>
            <span>这是当时的推荐结果快照，画像与模型后续变化不会改写它。</span>
          </div>

          <div v-if="result?.decision_summary" class="snapshot-note">
            <svg class="icon"><use href="#i-sparkles" /></svg>
            <span><strong>当时结论：</strong>{{ result.decision_summary }}</span>
          </div>

          <div v-if="result?.degraded" class="degraded-banner">
            <svg class="icon"><use href="#i-alert" /></svg>
            <span><strong>降级快照</strong> {{ degradedText }}</span>
          </div>

          <section v-if="showRecipes" class="detail-group">
            <div class="detail-group-head">
              <h3>在家做</h3>
              <span>{{ recipes.length }} 道食谱 · 按当时约束排序</span>
            </div>
            <div class="recipe-grid">
              <ResultCard
                v-for="item in recipes"
                :key="item.id"
                :item="item"
                :saved="false"
                :rejected="false"
                :selected="false"
                readonly
              />
            </div>
          </section>

          <section v-if="showRestaurants" class="detail-group">
            <div class="detail-group-head">
              <h3>出去吃</h3>
              <span>{{ restaurants.length }} 家餐馆 · 当时的位置与营业状态</span>
            </div>
            <div class="restaurant-list">
              <ResultCard
                v-for="item in restaurants"
                :key="item.id"
                :item="item"
                :saved="false"
                :rejected="false"
                :selected="false"
                readonly
              />
            </div>
          </section>

          <section v-if="!showRecipes && !showRestaurants" class="snapshot-empty">
            <div class="empty-illustration">
              <svg class="icon"><use href="#i-utensils" /></svg>
            </div>
            <h3>这次会话没有可展示的结果</h3>
            <p>快照可能生成失败，原始状态已按后端返回保留。</p>
          </section>

        </div>

        <div class="page-foot">
          <p class="page-note">结果仅作饮食参考，不替代医生或营养师建议。</p>
          <button class="primary-btn" type="button" @click="rerun">用此需求重新推荐</button>
        </div>
      </template>
    </section>
  </div>
</template>
