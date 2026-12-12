<script setup>
import { ref, watch } from 'vue'
import { fetchRepresentative } from '../api/client'
import { counties } from '../data/counties'

// County of the signed-in buyer; guests pick one here to find their representative
const props = defineProps({ territoryId: { type: String, default: '' } })

const pickedId = ref('')
const rep = ref(null)
const failed = ref(false)

watch(
  () => props.territoryId || pickedId.value,
  async (id) => {
    rep.value = null
    failed.value = false
    if (!id) return
    try {
      const data = await fetchRepresentative(id)
      // Ignore a late response for a county that is no longer selected
      if (id === (props.territoryId || pickedId.value)) rep.value = data
    } catch {
      failed.value = true
    }
  },
  { immediate: true }
)
</script>

<template>
  <div class="rep-contact">
    <select v-if="!territoryId" v-model="pickedId" aria-label="Your county / city">
      <option value="" disabled>Select your county / city</option>
      <option v-for="c in counties" :key="c.id" :value="c.id">{{ c.name }}</option>
    </select>
    <div v-if="rep">
      <strong>{{ rep.name }}</strong> ({{ rep.title }})<br />
      {{ rep.county }} · Northwind ext. <strong>{{ rep.extension || '—' }}</strong>
    </div>
    <div v-else-if="failed">Unable to load your representative. Please try again later.</div>
  </div>
</template>

<style scoped>
.rep-contact {
  margin-top: 6px;
  padding: 8px 10px;
  border-radius: 6px;
  background: #f1f5f9;
  color: #0f172a;
  font-size: 12px;
  font-weight: 400;
  line-height: 1.5;
}

.rep-contact select {
  width: 100%;
  height: 30px;
  border: 1px solid #cbd5e1;
  border-radius: 6px;
  font-size: 12px;
}
</style>
