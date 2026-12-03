<!-- 公开任务轨道。队长、队伍及匿名结果均来自服务器已发布的任务视图。 -->
<script setup lang="ts">
import { computed } from 'vue'
import type { Mission } from '../protocol'
const props = defineProps<{
  mission: Mission
  round: number
  proposal: number
  live: boolean
  name: (id: string) => string
}>()
const successes = computed(
  () => props.mission.history.filter((quest) => quest.success).length,
)
// 五个位置保留整局比分，详细名单与组队记录跟随游戏交流区所选的提案。
const selected = computed(() =>
  props.mission.proposals.find(
    (p) => p.round === props.round && p.proposal === props.proposal,
  ),
)
const leader = computed(() =>
  props.live ? props.mission.leader : selected.value?.leader,
)
const result = computed(() =>
  selected.value?.approved ? props.mission.history[props.round - 1] : undefined,
)
</script>
<template>
  <section class="surface mission-board" aria-label="任务进度">
    <h2>任务进度</h2>
    <p>成功 {{ successes }} · 失败 {{ mission.history.length - successes }}</p>
    <ol>
      <li
        v-for="(size, i) in mission.sizes"
        :key="i"
        :aria-current="i + 1 === round ? 'step' : undefined"
      >
        <strong>任务 {{ i + 1 }}</strong> · {{ size }} 人
        <small v-if="mission.thresholds[i] === 2">需两张失败牌</small>
        <template v-if="mission.history[i]">
          <span>{{ mission.history[i].success ? '成功' : '失败' }}</span>
        </template>
      </li>
    </ol>
    <p>任务 {{ round }} · 提案 {{ proposal }}{{ live ? '' : '（历史）' }}</p>
    <p v-if="leader">队长 · {{ name(leader) }}</p>
    <p v-if="live">连续否决 {{ mission.rejections }} / 5</p>
    <p v-if="selected">
      {{ selected.automatic ? '超时代选' : '提名队伍' }} ·
      {{ selected.team.map(name).join('、') }}<br />
      {{
        selected.approved === undefined
          ? '表决中'
          : selected.approved
            ? '队伍通过'
            : '队伍被否决'
      }}
    </p>
    <p v-if="result">
      {{ result.success_cards }} 张成功牌 · {{ result.fail_cards }} 张失败牌
    </p>
  </section>
</template>
<style scoped>
.mission-board ol {
  list-style: none;
  padding: 0;
}
.mission-board li {
  padding: 0.45rem 0.65rem;
  border-left: 2px solid var(--line);
}
.mission-board li[aria-current] {
  border-color: var(--accent);
}
.mission-board small {
  display: block;
}
</style>
