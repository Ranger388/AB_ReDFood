<script setup lang="ts">
import { cuisineOptions, spiceOptions, useProfileStore } from '@/stores/profile'

const profile = useProfileStore()
</script>

<template>
  <section class="profile-block">
    <div class="block-head">
      <h3>口味偏好</h3>
      <span class="soft-label">软约束</span>
    </div>
    <div class="choice-row">
      <button
        v-for="level in spiceOptions"
        :key="level"
        type="button"
        class="choice"
        :class="{ active: profile.spice === level }"
        @click="profile.spice = level"
      >
        {{ level }}
      </button>
    </div>
    <div class="choice-row">
      <button
        v-for="cuisine in cuisineOptions"
        :key="cuisine"
        type="button"
        class="choice"
        :class="{ active: profile.cuisines.includes(cuisine) }"
        @click="profile.toggleCuisine(cuisine)"
      >
        {{ cuisine }}
      </button>
    </div>
  </section>

  <section class="profile-block">
    <div class="block-head">
      <h3>预算与人数</h3>
      <span class="soft-label">软约束</span>
    </div>
    <label class="range-row" for="budgetRange">
      <span>人均预算</span>
      <strong>¥{{ profile.budget }}</strong>
    </label>
    <input
      id="budgetRange"
      v-model.number="profile.budget"
      type="range"
      min="30"
      max="200"
      step="10"
    />
    <div class="range-scale"><span>¥30</span><span>¥200</span></div>
  </section>

  <section class="profile-block">
    <div class="block-head">
      <h3>健康与忌口</h3>
      <span class="hard-label">硬约束优先</span>
    </div>
    <label class="switch-row">
      <span><strong>花生过敏</strong><small>匹配食谱时直接过滤</small></span>
      <input v-model="profile.constraints.peanut" type="checkbox" />
      <i></i>
    </label>
    <label class="switch-row">
      <span><strong>低脂目标</strong><small>排序时提高清淡做法权重</small></span>
      <input v-model="profile.constraints.lowFat" type="checkbox" />
      <i></i>
    </label>
    <label class="switch-row">
      <span><strong>控糖目标</strong><small>关注糖与精制碳水</small></span>
      <input v-model="profile.constraints.sugar" type="checkbox" />
      <i></i>
    </label>
  </section>

  <div class="constraint-summary">
    <svg class="icon"><use href="#i-leaf" /></svg>
    <span>{{ profile.summary }}</span>
  </div>
</template>
