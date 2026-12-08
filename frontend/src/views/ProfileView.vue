<script setup lang="ts">
import { onMounted } from 'vue'
import { useRouter } from 'vue-router'
import ProfileForm from '@/components/ProfileForm.vue'
import { useRecommendationStore } from '@/stores/recommendation'
import { useProfileStore } from '@/stores/profile'
import { useUiStore } from '@/stores/ui'

const router = useRouter()
const store = useRecommendationStore()
const profile = useProfileStore()
const ui = useUiStore()

async function apply() {
  try {
    await profile.save()
    if (!store.lastQuery) {
      ui.toast(
        profile.enabledConstraints.length
          ? `画像已保存：${profile.enabledConstraints.join('、')}`
          : '画像已保存：暂无健康约束',
      )
      void router.push('/')
      return
    }
    ui.toast('画像已更新，正在按新约束重新排序')
    await store.run(store.lastQuery, { addUser: false })
    void router.push('/')
  } catch {
    ui.toast(profile.error || '画像保存失败')
  }
}

onMounted(() => {
  void profile.load().catch(() => undefined)
})
</script>

<template>
  <div class="page-wrap">
    <section class="page-panel">
      <div class="page-head">
        <div>
          <span class="section-kicker">个人资料</span>
          <h2>我的画像</h2>
          <p>口味、预算与健康约束会参与每次推荐的排序。</p>
        </div>
      </div>

      <div class="page-body">
        <ProfileForm />
      </div>

      <div class="page-foot">
        <p class="page-note">结果仅作饮食参考，不替代医生或营养师建议。</p>
        <button class="secondary-btn" type="button" @click="router.push('/')">返回工作台</button>
        <button class="primary-btn" type="button" @click="apply">应用并重新推荐</button>
      </div>
    </section>
  </div>
</template>
