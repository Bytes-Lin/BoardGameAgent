<!-- 定额多座位行动。只显示本次授权的候选，提交后由服务端复核名单。 -->
<script setup lang="ts">
import { computed, ref } from 'vue'

const props = defineProps<{
  candidates: string[]
  count: number
  title: string
  label: (id: string) => string
}>()
const emit = defineEmits<{ submit: [seats: string[]] }>()
const selected = ref<string[]>([])
// 同一阶段内候选也可能更新，提交时只采用仍然合法的勾选。
const seats = computed(() =>
  props.candidates.filter((id) => selected.value.includes(id)),
)
</script>

<template>
  <fieldset>
    <legend>选择 {{ count }} 个座位（已选 {{ seats.length }}）</legend>
    <label v-for="id in candidates" :key="id">
      <input
        v-model="selected"
        type="checkbox"
        :value="id"
        :disabled="seats.length >= count && !selected.includes(id)"
      />
      {{ label(id) }}
    </label>
    <button
      type="button"
      :disabled="seats.length !== count"
      @click="emit('submit', seats)"
    >
      {{ title }}
    </button>
  </fieldset>
</template>
