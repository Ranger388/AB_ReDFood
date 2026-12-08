import { ref } from 'vue'
import { defineStore } from 'pinia'

export const useUiStore = defineStore('ui', () => {
  const toastText = ref('')
  const toastVisible = ref(false)
  let timer: number | undefined

  function toast(text: string) {
    toastText.value = text
    toastVisible.value = true
    window.clearTimeout(timer)
    timer = window.setTimeout(() => {
      toastVisible.value = false
    }, 2600)
  }

  return { toastText, toastVisible, toast }
})
