<script setup lang="ts">
import { computed } from 'vue'
import { useRoute } from 'vue-router'
import AppLayout from './layouts/AppLayout.vue'
import AssistantPet from './components/AssistantPet.vue'

const route = useRoute()

/** Pages that render full-screen without sidebar/topbar */
const isFullPage = computed(() => {
  const name = route.name as string
  return !name || ['login', 'register', 'landing', 'profile-setup'].includes(name)
})
</script>

<template>
  <AppLayout v-if="!isFullPage">
    <router-view />
  </AppLayout>
  <router-view v-else />
  <!-- 小智为全局浮窗：登录/注册/落地页等所有页面均可拖动、可隐藏 -->
  <AssistantPet />
</template>
