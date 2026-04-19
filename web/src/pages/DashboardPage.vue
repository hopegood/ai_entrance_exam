<script setup>
import { ref } from 'vue'
import UploadCard from '../components/UploadCard.vue'
import AnalysisCard from '../components/AnalysisCard.vue'
import StepsBar from '../components/StepsBar.vue'
import TopFlowBar from '../components/TopFlowBar.vue'
import ParentAdviceCard from '../components/ParentAdviceCard.vue'

const analysisState = ref({
  loading: false,
  error: null,
  data: null,
  pageCount: 0,
})

function onAnalysisChange(payload) {
  analysisState.value = { ...analysisState.value, ...payload }
}
</script>

<template>
  <div class="dashboard">
    <TopFlowBar />

    <div class="dashboard__mainGrid">
      <div class="dashboard__stack">
        <UploadCard @analysis-change="onAnalysisChange" />
        <StepsBar />
      </div>
      <div class="dashboard__stack">
        <AnalysisCard
          :data="analysisState.data"
          :loading="analysisState.loading"
          :error="analysisState.error"
          :page-count="analysisState.pageCount"
        />
        <ParentAdviceCard :text="analysisState.data?.parent_communication_advice" />
      </div>
    </div>
  </div>
</template>
