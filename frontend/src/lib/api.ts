// 部署时通过 Nginx 反向代理，前端直接用相对路径
const API_BASE = '';

export interface AuditReport {
  risk_score: number;
  risk_level: string;
  problematic_ingredients: Array<{
    name: string;
    reason: string;
    evidence_source: string;
  }>;
  safe_ingredients: Array<{
    name: string;
    note: string;
  }>;
  evidence: Array<{
    source: string;
    detail: string;
  }>;
  recommendations: string[];
  summary: string;
}

export interface QuotaInfo {
  used: number;
  limit: number;
  remaining: number;
}

async function getAuthToken(): Promise<string | null> {
  try {
    // @ts-ignore - Clerk injects on window
    if (window.Clerk && window.Clerk.session) {
      // @ts-ignore
      return await window.Clerk.session.getToken();
    }
  } catch {
    // Clerk not loaded yet
  }
  return null;
}

export async function auditPetFood(file: File): Promise<AuditReport> {
  const formData = new FormData();
  formData.append('image', file);

  const token = await getAuthToken();
  const headers: Record<string, string> = {};
  if (token) {
    headers['Authorization'] = `Bearer ${token}`;
  }

  const response = await fetch(`${API_BASE}/api/audit`, {
    method: 'POST',
    headers,
    body: formData,
  });

  if (response.status === 429) {
    const errData = await response.json().catch(() => ({}));
    throw new Error(errData.detail || '今日免费额度已用完，明天再来吧！');
  }

  if (response.status === 401) {
    throw new Error('请先登录后再进行检测');
  }

  if (!response.ok) {
    const errData = await response.json().catch(() => ({}));
    throw new Error(errData.detail || `分析失败: ${response.statusText}`);
  }

  return response.json();
}

export async function getQuota(): Promise<QuotaInfo> {
  const token = await getAuthToken();
  const headers: Record<string, string> = {};
  if (token) {
    headers['Authorization'] = `Bearer ${token}`;
  }

  const response = await fetch(`${API_BASE}/api/quota`, {
    headers,
  });

  if (!response.ok) {
    throw new Error('获取额度失败');
  }

  return response.json();
}
