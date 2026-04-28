import axios from 'axios'

const BASE = '/api/v1'

export async function getDomainConfigs() {
  const { data } = await axios.get(`${BASE}/domain-config`)
  // Backend returns array — normalise to { job: DomainConfig, loan: DomainConfig }
  return Object.fromEntries(data.map((cfg) => [cfg.domain, cfg]))
}

export async function getDomainConfig(domain) {
  const { data } = await axios.get(`${BASE}/domain-config/${domain}`)
  return data  // DomainConfig
}

export async function uploadModel(modelFile, domain, datasetFile = null) {
  const formData = new FormData()
  formData.append('model_file', modelFile)
  formData.append('domain', domain)
  if (datasetFile) formData.append('dataset_file', datasetFile)
  const { data } = await axios.post(`${BASE}/upload`, formData, {
    headers: { 'Content-Type': 'multipart/form-data' },
  })
  return data  // { file_id, audit_id }
}

export async function triggerAnalysis(auditId, domain) {
  const { data } = await axios.post(`${BASE}/analyse`, { audit_id: auditId, domain })
  return data
}

export async function getAnalysisResult(auditId) {
  const { data } = await axios.get(`${BASE}/analyse/${auditId}`)
  return data
}

export async function getAudits(domain = null) {
  const params = domain ? `?domain=${domain}` : ''
  const { data } = await axios.get(`${BASE}/audits${params}`)
  return data  // AuditSummary[]
}

export async function sendChatMessage(auditId, domain, message, history) {
  const { data } = await axios.post(`${BASE}/chat`, {
    audit_id: auditId,
    domain,
    message,
    history,
  })
  return data  // { reply, history }
}
