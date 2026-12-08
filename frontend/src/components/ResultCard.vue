<script setup lang="ts">
import { computed, ref } from 'vue'
import type { FoodItem } from '@/types'

const props = defineProps<{
  item: FoodItem
  saved: boolean
  rejected: boolean
  selected: boolean
  readonly?: boolean
}>()

const emit = defineEmits<{
  save: [id: string]
  reject: [id: string]
  detail: [id: string]
  select: [id: string]
}>()

const imageBroken = ref(false)

const cardClass = computed(() => [
  'result-card',
  props.item.type === 'recipe' ? 'recipe-card' : 'restaurant-card',
  { selected: props.selected, rejected: props.rejected, readonly: props.readonly },
])

const scoreText = computed(() => `${Math.round(props.item.score * 100)}% 匹配`)

function onCardClick() {
  emit('select', props.item.id)
}
</script>

<template>
  <article :class="cardClass" :data-id="item.id" :data-type="item.type" @click="onCardClick">
    <template v-if="item.type === 'recipe'">
      <div
        class="recipe-image recipe-cover"
        :class="`cover-${item.cover.tone}`"
        role="img"
        :aria-label="`${item.title}：${item.cover.chips.join('、')}`"
      >
        <span class="cover-mark" aria-hidden="true">{{ item.cover.mark }}</span>
        <span class="cover-kicker">{{ item.cover.kicker }}</span>
        <div class="cover-chips">
          <span v-for="chip in item.cover.chips" :key="chip" class="cover-chip">{{ chip }}</span>
        </div>
      </div>
    </template>

    <template v-else>
      <div class="restaurant-image">
        <img
          v-if="!imageBroken"
          :src="item.image"
          :alt="item.title"
          loading="lazy"
          @error="imageBroken = true"
        />
        <span v-else class="image-fallback">
          <svg class="icon"><use href="#i-utensils" /></svg>
        </span>
      </div>
    </template>

    <div class="card-body">
      <div class="card-title-row">
        <h4>{{ item.title }}</h4>
        <span class="score-pill">{{ scoreText }}</span>
      </div>

      <div class="meta-row">
        <span
          v-for="(meta, index) in item.meta"
          :key="meta"
          :class="{ 'status-open': item.type === 'restaurant' && index === 0 }"
        >
          {{ meta }}
        </span>
      </div>

      <div class="tag-row">
        <span
          v-for="tag in item.tags"
          :key="tag"
          class="tag"
          :class="{ health: item.type === 'recipe' && tag === '低脂' }"
        >
          {{ tag }}
        </span>
      </div>

      <p class="reason">{{ item.reason }}</p>
      <p class="evidence">{{ item.evidence }}</p>

      <div v-if="!readonly" class="card-actions" @click.stop>
        <button
          class="action-btn"
          :class="{ saved }"
          type="button"
          @click="emit('save', item.id)"
        >
          <svg class="icon"><use href="#i-bookmark" /></svg>
          {{ saved ? '已收藏' : '收藏' }}
        </button>
        <button
          class="action-btn"
          :class="{ rejected }"
          type="button"
          @click="emit('reject', item.id)"
        >
          <svg class="icon"><use href="#i-x" /></svg>
          {{ rejected ? '已否决' : '否决' }}
        </button>
        <button class="action-btn" type="button" @click="emit('detail', item.id)">查看详情</button>
      </div>
    </div>
  </article>
</template>
