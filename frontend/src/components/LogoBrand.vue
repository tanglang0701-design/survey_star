<template>
  <div class="logo-brand" :class="{ light }" :style="{ fontSize: size + 'px' }">
    <img :src="logoSrc" alt="surveyStar" class="logo-img" />
    <span v-if="!iconOnly" class="logo-text brand-name">surveyStar</span>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'

const props = withDefaults(
  defineProps<{
    size?: number
    light?: boolean
    iconOnly?: boolean
  }>(),
  { size: 22, light: false, iconOnly: false },
)

const logoSrc = '/logo.png'
const size = computed(() => props.size)
const light = computed(() => props.light)
</script>

<style scoped>
.logo-brand {
  display: inline-flex;
  align-items: center;
  gap: 0.45em;
  line-height: 1.25;
  user-select: none;
}
.logo-img {
  width: 1.75em;
  height: 1.75em;
  border-radius: 0.45em;
  display: block;
  box-shadow: 0 2px 8px rgba(84, 82, 214, 0.25);
}
.logo-text {
  font-size: 1.05em;
  line-height: 1.3;
  padding: 1px 0 2px;
  display: inline-block;
}
.logo-brand.light .logo-text {
  background: linear-gradient(120deg, #ffffff 10%, #e0e7ff 100%);
  -webkit-background-clip: text;
  background-clip: text;
  color: transparent;
}
</style>
