<script setup lang="ts">
import { computed } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import ResultCard from '@/components/ResultCard.vue'
import { intentLabel, mockSessions, recipes, restaurants } from '@/data/mock'
import { useRecommendationStore } from '@/stores/recommendation'

const route = useRoute()
const router = useRouter()
const store = useRecommendationStore()

const session = computed(() => mockSessions.find((item) => item.id === route.params.id) ?? null)
const showRecipes = computed(() => session.value !== null && session.value.intent !== 'restaurant')
const showRestaurants = computed(() => session.value !== null && session.value.intent !== 'recipe')

function rerun() {
  if (!session.value) return
  void store.run(session.value.query)
  void router.push('/')
}
</script>

<template>
  <div class="page-wrap">
    <section class="page-panel is-wide">
      <div class="page-head">
        <div>
          <span class="section-kicker">历史快照</span>
          <h2>{{ session?.title ?? '会话不存在' }}</h2>
          <p v-if="session">{{ session.query }}</p>
          <p v-else>这条历史记录可能已被删除，或链接不正确。</p>
        </div>
        <button class="secondary-btn" type="button" @click="router.push('/sessions')">
          返回历史
        </button>
      </div>

      <div v-if="!session" class="snapshot-empty">
        <div class="empty-illustration">
          <svg class="icon"><use href="#i-history" /></svg>
        </div>
        <h3>没有找到这次会话</h3>
        <p>历史详情只回放当时保存的结果，不会重新生成。</p>
      </div>

      <template v-else>
        <div class="snapshot-meta">
          <span class="badge">{{ intentLabel[session.intent] }}</span>
          <span class="badge">{{ session.resultCount }} 条结果</span>
          <span v-if="session.degraded" class="badge is-degraded">降级快照</span>
          <span class="snapshot-time">{{ session.time }}</span>
        </div>

        <div class="page-body">
          <div class="snapshot-note">
            <svg class="icon"><use href="#i-history" /></svg>
            <span>这是当时的推荐结果快照，画像与模型后续变化不会改写它。</span>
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
        </div>

        <div class="page-foot">
          <p class="page-note">结果仅作饮食参考，不替代医生或营养师建议。</p>
          <button class="primary-btn" type="button" @click="rerun">用此需求重新推荐</button>
        </div>
      </template>
    </section>
  </div>
</template>
