<script setup lang="ts">
import { computed } from 'vue'
import type { StudentScheduleEntry } from '../api'

type Day = { key: string; label: string; dayLabel: string; isToday: boolean; entries: StudentScheduleEntry[] }
type Slot = { label: string; start: number; end: number }
const props = defineProps<{ days: Day[]; periods: Readonly<Partial<Record<number, readonly [string, string]>>> }>()
const emit = defineEmits<{ select: [entry: StudentScheduleEntry] }>()

function minutes(value: string) {
  const [hour = 0, minute = 0] = value.split(':').map(Number)
  return hour * 60 + minute
}

function clock(value: number) {
  return `${String(Math.floor(value / 60)).padStart(2, '0')}:${String(value % 60).padStart(2, '0')}`
}

const slots = computed(() => {
  const result: Slot[] = []
  for (const [number, time] of Object.entries(props.periods)) {
    if (time) result.push({ label: number, start: minutes(time[0]), end: minutes(time[1]) })
  }
  const first = result[0]
  const last = result.at(-1)
  if (!first || !last) return result
  const entries = props.days.flatMap(day => day.entries)
  const start = Math.min(first.start, ...entries.map(entry => minutes(entry.start_time)))
  const end = Math.max(last.end, ...entries.map(entry => minutes(entry.end_time)))
  if (start < first.start) result.unshift({ label: '早间', start, end: first.start })
  if (end > last.end) result.push({ label: '延时', start: last.end, end })
  return result
})

function position(time: number) {
  for (const [index, slot] of slots.value.entries()) {
    const next = slots.value[index + 1]
    if (time <= slot.end) {
      const height = next && next.start > slot.end ? 0.96 : 1
      return index + height * Math.max(0, time - slot.start) / (slot.end - slot.start)
    }
    if (next && time < next.start) return index + 0.96 + 0.04 * (time - slot.end) / (next.start - slot.end)
  }
  return slots.value.length
}

function tone(topic: string) {
  let hash = 0
  for (const char of topic) hash = (Math.imul(hash, 31) + char.charCodeAt(0)) >>> 0
  return hash % 6
}

const columns = computed(() => props.days.map(day => {
  const entries = day.entries
    .map(entry => ({ entry, start: minutes(entry.start_time), end: minutes(entry.end_time) }))
    .sort((a, b) => a.start - b.start || a.end - b.end)
  let activeEnd = -1
  let lanes: number[] = []
  let group = { columns: 1 }
  const cards = entries.map(({ entry, start, end }) => {
    if (start >= activeEnd) {
      lanes = []
      group = { columns: 1 }
    }
    let lane = lanes.findIndex(value => value <= start)
    if (lane === -1) lane = lanes.length
    lanes[lane] = end
    activeEnd = Math.max(activeEnd, end)
    group.columns = lanes.length
    return { entry, lane, group, top: position(start), bottom: position(end), tone: tone(entry.topic) }
  })
  return { ...day, cards }
}))
</script>

<template>
  <div class="schedule-grid" aria-label="每周节次课表">
    <div class="schedule-head">
      <span class="period-heading">节次</span>
      <header v-for="day in days" :key="day.key" class="grid-day" :class="{ 'is-today': day.isToday }" :aria-current="day.isToday ? 'date' : undefined">
        <strong>{{ day.label }}</strong>
        <time :datetime="day.key">{{ day.dayLabel }}</time>
      </header>
    </div>
    <div class="schedule-body">
      <div class="period-axis">
        <div v-for="slot in slots" :key="slot.label" class="axis-slot" :class="{ 'is-break': slot.label === '6' || slot.label === '11' }">
          <strong>{{ slot.label }}</strong>
          <span>{{ clock(slot.start) }}</span>
          <span>{{ clock(slot.end) }}</span>
        </div>
      </div>
      <div v-for="day in columns" :key="day.key" class="grid-column" :class="{ 'is-today': day.isToday }">
        <div v-for="slot in slots" :key="slot.label" class="grid-cell" :class="{ 'is-break': slot.label === '6' || slot.label === '11' }" aria-hidden="true"></div>
        <button
          v-for="card in day.cards"
          :key="`${card.entry.personal_id ?? 's' + card.entry.session_id}-${card.entry.date}-${card.entry.start_time}`"
          type="button"
          class="lesson grid-lesson"
          :data-tone="card.tone"
          :style="{
            '--top': card.top, '--bottom': card.bottom,
            '--lane': card.lane, '--lanes': card.group.columns,
          }"
          :aria-label="`${card.entry.topic}，${day.label} ${card.entry.start_time} 至 ${card.entry.end_time}`"
          @click="emit('select', card.entry)"
        >
          <span class="grid-lesson-title">{{ card.entry.topic }}</span>
          <span v-if="card.entry.location || card.entry.mode === 'online'" class="grid-lesson-location">{{ card.entry.location || '线上' }}</span>
          <span v-if="card.entry.status === 'rescheduled' || card.entry.status === 'makeup'" class="grid-lesson-status">{{ card.entry.status === 'rescheduled' ? '调课' : '补课' }}</span>
        </button>
      </div>
    </div>
  </div>
</template>

<style scoped>
.schedule-grid { --slot-size: 64px; --axis-width: 66px; overflow: hidden; border: 1px solid var(--line); border-radius: 14px; background: var(--panel); }
.schedule-head, .schedule-body { display: grid; grid-template-columns: var(--axis-width) repeat(7, minmax(0, 1fr)); }
.schedule-head { align-items: stretch; border-bottom: 1px solid var(--line); background: var(--surface-soft, var(--panel)); }
.period-heading, .grid-day { display: grid; justify-items: center; align-content: center; gap: 2px; min-width: 0; text-align: center; padding: 8px 0; font-size: 13px; }
.period-heading, .grid-day time { color: var(--muted); font-size: 11px; }
.grid-day.is-today { color: var(--accent-deep); background: color-mix(in srgb, var(--accent) 13%, var(--panel)); box-shadow: inset 0 -2px var(--accent); }
.grid-day.is-today time { color: inherit; }
.period-axis { background: var(--surface-soft, var(--panel)); }
.axis-slot, .grid-cell { height: var(--slot-size); box-sizing: border-box; border-bottom: 1px solid var(--line); }
.axis-slot:last-child, .grid-cell:last-of-type { border-bottom: 0; }
.axis-slot { display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 2px; color: var(--muted); font-size: 11px; font-variant-numeric: tabular-nums; }
.axis-slot strong { color: var(--text); font-size: 13px; }
.grid-column { position: relative; min-width: 0; border-left: 1px solid var(--line); }
.grid-column.is-today { background: color-mix(in srgb, var(--accent) 4%, var(--panel)); }
.is-break { border-top: 1px solid var(--line); }
.grid-lesson { --tone: #514dc4; position: absolute; inset-block-start: calc(var(--top) * var(--slot-size) + 2px); height: max(16px, calc((var(--bottom) - var(--top)) * var(--slot-size) - 4px)); inset-inline-start: calc(100% * var(--lane) / var(--lanes) + 2px); width: calc(100% / var(--lanes) - 4px); display: flex; flex-direction: column; gap: 3px; align-items: stretch; min-width: 0; overflow: hidden; padding: 6px 7px; border: 0; border-inline-start: 3px solid var(--tone); border-radius: 7px; color: var(--text); background: color-mix(in srgb, var(--tone) 16%, var(--panel)); text-align: start; cursor: pointer; font: inherit; }
.grid-lesson:hover { background: color-mix(in srgb, var(--tone) 25%, var(--panel)); z-index: 1; }
.grid-lesson:focus-visible { outline: 2px solid var(--tone); outline-offset: -2px; z-index: 1; }
.grid-lesson[data-tone="1"] { --tone: #028172; }
.grid-lesson[data-tone="2"] { --tone: #b15a12; }
.grid-lesson[data-tone="3"] { --tone: #ae426c; }
.grid-lesson[data-tone="4"] { --tone: #2b6cba; }
.grid-lesson[data-tone="5"] { --tone: #6b5d19; }
.grid-lesson-title, .grid-lesson-location { display: -webkit-box; -webkit-box-orient: vertical; overflow: hidden; overflow-wrap: anywhere; }
.grid-lesson-title { -webkit-line-clamp: 4; font-size: 13px; font-weight: 650; line-height: 1.3; }
.grid-lesson-location { -webkit-line-clamp: 2; color: var(--muted); font-size: 11px; line-height: 1.25; }
.grid-lesson-status { font-size: 10px; font-weight: 600; }
@media (max-width: 680px) {
  .schedule-grid { --slot-size: 78px; --axis-width: 41px; border-radius: 9px; }
  .grid-day { font-size: 11px; }
  .grid-day time, .period-heading, .axis-slot { font-size: 9px; }
  .grid-lesson { padding: 4px 3px; border-inline-start-width: 2px; border-radius: 5px; }
  .grid-lesson-title { font-size: 11px; }
  .grid-lesson-location, .grid-lesson-status { font-size: 9px; }
}
</style>
