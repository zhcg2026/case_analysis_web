<template>
  <div class="history-page">
    <div class="page-header">
      <div>
        <h1>平台大事记</h1>
        <p>运城市智慧城市管理平台服务中心 · 记录平台建设与发展的重要时刻</p>
      </div>
      <div class="history-total">共 {{ filteredEvents.length }} 条</div>
    </div>

    <div class="history-toolbar">
      <div class="year-tabs">
        <button :class="{ active: selectedYear === 'all' }" @click="selectedYear = 'all'">全部</button>
        <button v-for="year in years" :key="year" :class="{ active: selectedYear === year }" @click="selectedYear = year">
          {{ year }} <small>{{ yearCounts[year] }}</small>
        </button>
      </div>
      <label class="search-box">
        <span>⌕</span>
        <input v-model.trim="keyword" type="search" placeholder="搜索大事记" />
      </label>
      <select v-model="sortOrder" class="sort-select" aria-label="时间顺序">
        <option value="desc">时间由近到远</option>
        <option value="asc">时间由远到近</option>
      </select>
    </div>

    <div v-if="loading" class="state">正在加载…</div>
    <div v-else-if="error" class="state error">{{ error }}</div>
    <div v-else-if="!filteredEvents.length" class="state">暂无匹配的大事记</div>
    <div v-else class="timeline-card">
      <div v-for="group in groupedEvents" :key="group.year" class="year-group">
        <div class="year-heading"><strong>{{ group.year }}</strong><span>{{ group.items.length }} 条记录</span></div>
        <article v-for="event in group.items" :key="event.id" class="event-row">
          <div class="event-dot"></div>
          <time>{{ event.event_time }}</time>
          <p>{{ event.content }}</p>
        </article>
      </div>
    </div>
  </div>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'
import axios from 'axios'

const events = ref([])
const loading = ref(false)
const error = ref('')
const keyword = ref('')
const selectedYear = ref('all')
const sortOrder = ref('desc')

const years = computed(() => [...new Set(events.value.map(item => String(item.event_time || '').slice(0, 4)).filter(Boolean))].sort((a, b) => Number(b) - Number(a)))
const yearCounts = computed(() => events.value.reduce((result, item) => {
  const year = String(item.event_time || '').slice(0, 4)
  result[year] = (result[year] || 0) + 1
  return result
}, {}))
const filteredEvents = computed(() => {
  const q = keyword.value.toLowerCase()
  return events.value
    .filter(item => selectedYear.value === 'all' || String(item.event_time || '').startsWith(selectedYear.value))
    .filter(item => !q || `${item.event_time} ${item.content}`.toLowerCase().includes(q))
    .sort((a, b) => {
      const diff = (Number(a.sort_key) || 0) - (Number(b.sort_key) || 0)
      return sortOrder.value === 'asc' ? diff || a.id - b.id : -diff || b.id - a.id
    })
})
const groupedEvents = computed(() => {
  const groups = []
  for (const event of filteredEvents.value) {
    const year = String(event.event_time || '').slice(0, 4) || '其他'
    let group = groups.find(item => item.year === year)
    if (!group) {
      group = { year, items: [] }
      groups.push(group)
    }
    group.items.push(event)
  }
  return groups
})

async function loadEvents() {
  loading.value = true
  error.value = ''
  try {
    const { data } = await axios.get('/api/platform-events')
    events.value = data.events || []
  } catch (e) {
    error.value = '大事记加载失败，请稍后重试'
  } finally {
    loading.value = false
  }
}

onMounted(loadEvents)
</script>

<style scoped>
.history-page { padding: var(--space-6); max-width: 1280px; margin: 0 auto; }
.page-header { display: flex; align-items: flex-start; justify-content: space-between; gap: var(--space-4); margin-bottom: var(--space-5); }
.page-header h1 { margin: 0 0 6px; font-size: 24px; color: var(--text-primary); }
.page-header p { margin: 0; color: var(--text-secondary); font-size: 13px; }
.history-total { color: var(--text-tertiary); font-size: 13px; padding-top: 9px; }
.history-toolbar { display: flex; align-items: center; gap: var(--space-3); flex-wrap: wrap; margin-bottom: var(--space-4); }
.year-tabs { display: flex; gap: 4px; flex-wrap: wrap; flex: 1; }
.year-tabs button { border: 1px solid var(--border-lighter); background: var(--bg-card); color: var(--text-secondary); border-radius: 6px; padding: 7px 11px; cursor: pointer; }
.year-tabs button.active { border-color: var(--primary-300); background: var(--primary-50); color: var(--primary-600); }
.year-tabs small { color: var(--text-tertiary); margin-left: 3px; }
.search-box { display: flex; align-items: center; gap: 7px; width: 210px; border: 1px solid var(--border); border-radius: 6px; padding: 7px 10px; background: var(--bg-card); color: var(--text-tertiary); }
.search-box input { border: 0; outline: 0; width: 100%; color: var(--text-primary); background: transparent; }
.sort-select { border: 1px solid var(--border); border-radius: 6px; padding: 8px 10px; color: var(--text-secondary); background: var(--bg-card); }
.timeline-card { border: 1px solid var(--border-lighter); border-radius: var(--radius-lg); background: var(--bg-card); padding: 24px 30px; }
.year-group + .year-group { margin-top: 30px; }
.year-heading { display: flex; align-items: baseline; gap: 10px; margin-bottom: 18px; }
.year-heading strong { color: var(--primary-500); font-size: 26px; font-weight: 600; }
.year-heading span { color: var(--text-tertiary); font-size: 12px; }
.event-row { position: relative; display: grid; grid-template-columns: 105px 1fr; gap: 18px; margin-left: 6px; padding: 0 0 23px 27px; border-left: 1px solid var(--primary-100); }
.event-row:last-child { border-left-color: transparent; padding-bottom: 5px; }
.event-dot { position: absolute; left: -5px; top: 4px; width: 8px; height: 8px; border: 2px solid var(--primary-300); border-radius: 50%; background: var(--bg-card); }
.event-row:first-of-type .event-dot { background: var(--primary-500); border-color: var(--primary-500); }
.event-row time { color: var(--text-tertiary); font-size: 12px; line-height: 1.8; }
.event-row p { margin: 0; color: var(--text-primary); line-height: 1.8; }
.state { padding: 70px 20px; text-align: center; color: var(--text-tertiary); background: var(--bg-card); border: 1px solid var(--border-lighter); border-radius: var(--radius-lg); }
.state.error { color: var(--danger); }
@media (max-width: 700px) {
  .history-page { padding: var(--space-4); }
  .page-header h1 { font-size: 21px; }
  .history-toolbar { display: block; }
  .year-tabs { margin-bottom: 10px; flex-wrap: nowrap; overflow-x: auto; }
  .year-tabs button { white-space: nowrap; }
  .search-box { width: 100%; margin-bottom: 10px; }
  .sort-select { width: 100%; }
  .timeline-card { padding: 18px 16px; }
  .event-row { grid-template-columns: 1fr; gap: 1px; padding-left: 20px; }
  .event-row p { font-size: 13px; }
}
</style>
