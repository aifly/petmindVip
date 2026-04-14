import posthog from 'posthog-js'

export function trackUploadStart() {
  posthog.capture('upload_image_start', { timestamp: new Date().toISOString() })
}

export function trackAnalysisComplete(report: { risk_score: number; risk_level: string }) {
  posthog.capture('analysis_complete', {
    risk_score: report.risk_score,
    risk_level: report.risk_level,
    timestamp: new Date().toISOString(),
  })
}

export function trackClickRecommendation(recommendation: string) {
  posthog.capture('click_recommendation', {
    recommendation,
    timestamp: new Date().toISOString(),
  })
}

export function trackViewKnowledgeList(filters?: { source?: string; risk?: string }) {
  posthog.capture('view_knowledge_list', {
    filters,
    timestamp: new Date().toISOString(),
  })
}

export function trackViewTruthDetail(index: number, brand: string, riskLevel: string) {
  posthog.capture('view_truth_detail', {
    index,
    brand,
    risk_level: riskLevel,
    timestamp: new Date().toISOString(),
  })
}

export function trackViewContrastCard(index: number, brand: string) {
  posthog.capture('view_contrast_card', {
    index,
    brand,
    timestamp: new Date().toISOString(),
  })
}

export function trackShareReport(method: string) {
  posthog.capture('share_report', {
    method, // 'web_share_api' | 'clipboard_html'
    timestamp: new Date().toISOString(),
  })
}

export function trackShareTruth(method: string) {
  posthog.capture('share_truth', {
    method, // 'web_share_api' | 'clipboard_url'
    timestamp: new Date().toISOString(),
  })
}

export function trackQuotaExceeded() {
  posthog.capture('quota_exceeded', { timestamp: new Date().toISOString() })
}
