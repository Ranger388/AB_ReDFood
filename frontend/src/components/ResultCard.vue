<script setup lang="ts">
import { computed, ref } from 'vue'
import type { FoodItem } from '@/api/types'
import { recipeCover, recipeMeta, restaurantMeta } from '@/utils/display'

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

const cover = computed(() => (props.item.type === 'recipe' ? recipeCover(props.item) : null))
const meta = computed(() =>
  props.item.type === 'recipe' ? recipeMeta(props.item) : restaurantMeta(props.item),
)
const evidenceText = computed(() =>
  props.item.evidence
    .slice(0, 2)
    .map((item) => item.label)
    .join(' · '),
)
const scoreText = computed(() => `${Math.round(props.item.score * 100)}% 匹配`)

function onCardClick() {
  emit('select', props.item.id)
}
</script>

<template>
  <article :class="cardClass" :data-id="item.id" :data-type="item.type" @click="onCardClick">
    <template v-if="item.type === 'recipe' && cover">
      <div
        class="recipe-image recipe-cover"
        :class="`cover-${cover.tone}`"
        role="img"
        :aria-label="`${item.title}：${cover.chips.join('、')}`"
      >
        <span class="cover-mark" aria-hidden="true">{{ cover.mark }}</span>
        <span class="cover-kicker">{{ cover.kicker }}</span>
        <div class="cover-chips">
          <span v-for="chip in cover.chips" :key="chip" class="cover-chip">{{ chip }}</span>
        </div>
      </div>
    </template>

    <template v-else>
      <div class="restaurant-image">
        <img
          v-if="item.image_url && !imageBroken"
          :src="item.image_url"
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
          v-for="(entry, index) in meta"
          :key="entry"
          :class="{ 'status-open': item.type === 'restaurant' && index === 0 }"
        >
          {{ entry }}
        </span>
      </div>

      <div class="tag-row">
        <span
          v-for="tag in item.tags"
          :key="tag"
          class="tag"
          :class="{ health: item.type === 'recipe' && /低脂|清淡|高纤维/.test(tag) }"
        >
          {{ tag }}
        </span>
      </div>

      <p class="reason">{{ item.reason }}</p>
      <p class="evidence">依据：{{ evidenceText }}</p>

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
