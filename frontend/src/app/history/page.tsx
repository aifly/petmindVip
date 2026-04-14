'use client';

import { useState, useEffect } from 'react';
import { useRouter } from 'next/navigation';
import { ArrowLeft, Clock, ChevronRight, Trash2, AlertTriangle, CheckCircle2 } from 'lucide-react';

interface HistoryItem {
  id: string;
  timestamp: string;
  risk_score: number;
  risk_level: string;
  brand_name: string;
  summary: string;
}

const MAX_HISTORY = 20;

function getHistory(): HistoryItem[] {
  if (typeof window === 'undefined') return [];
  try {
    return JSON.parse(localStorage.getItem('petguard_history') || '[]');
  } catch { return []; }
}

function addHistory(report: Record<string, unknown>) {
  const history = getHistory();
  const item: HistoryItem = {
    id: Date.now().toString(),
    timestamp: new Date().toISOString(),
    risk_score: (report.risk_score as number) || 0,
    risk_level: (report.risk_level as string) || 'unknown',
    brand_name: (report.brand_name as string) || '未知品牌',
    summary: (report.summary as string) || '',
  };
  history.unshift(item);
  if (history.length > MAX_HISTORY) history.pop();
  localStorage.setItem('petguard_history', JSON.stringify(history));
}

export { getHistory, addHistory };

export default function HistoryPage() {
  const router = useRouter();
  const [history, setHistory] = useState<HistoryItem[]>([]);

  useEffect(() => {
    setHistory(getHistory());
  }, []);

  const handleClear = () => {
    if (confirm('确定要清空所有检测记录吗？')) {
      localStorage.removeItem('petguard_history');
      setHistory([]);
    }
  };

  const handleView = (item: HistoryItem) => {
    // 找到对应的报告（如果还在 localStorage 中）
    const reports = JSON.parse(localStorage.getItem('petguard_reports_all') || '[]');
    const report = reports.find((r: Record<string, unknown>) =>
      r.risk_score === item.risk_score && r.brand_name === item.brand_name
    );
    if (report) {
      localStorage.setItem('petguard_report', JSON.stringify(report));
      router.push('/result');
    }
  };

  const riskColor = (level: string) => {
    if (level === 'high' || level === 'danger') return 'text-red-500 bg-red-50';
    if (level === 'medium' || level === 'warning') return 'text-amber-500 bg-amber-50';
    return 'text-emerald-500 bg-emerald-50';
  };

  const riskLabel = (level: string) => {
    if (level === 'high' || level === 'danger') return '高风险';
    if (level === 'medium' || level === 'warning') return '中风险';
    if (level === 'low' || level === 'safe') return '低风险';
    return '未知';
  };

  return (
    <div className="min-h-screen bg-gray-50">
      {/* 顶部导航 */}
      <div className="sticky top-0 z-50 bg-white border-b border-gray-100">
        <div className="max-w-lg mx-auto flex items-center justify-between px-4 py-3">
          <button
            onClick={() => router.push('/')}
            className="flex items-center gap-1.5 text-gray-500 hover:text-gray-800 transition-colors"
          >
            <ArrowLeft className="w-4 h-4" />
            <span className="text-sm">返回首页</span>
          </button>
          <h1 className="text-base font-semibold text-gray-800">检测记录</h1>
          {history.length > 0 && (
            <button
              onClick={handleClear}
              className="flex items-center gap-1 text-xs text-gray-400 hover:text-red-500 transition-colors"
            >
              <Trash2 className="w-3.5 h-3.5" />
              清空
            </button>
          )}
        </div>
      </div>

      {/* 列表 */}
      <div className="max-w-lg mx-auto px-4 py-4">
        {history.length === 0 ? (
          <div className="text-center py-20">
            <Clock className="w-12 h-12 text-gray-200 mx-auto mb-4" />
            <p className="text-sm text-gray-400">暂无检测记录</p>
            <p className="text-xs text-gray-300 mt-1">上传宠物粮成分表后，记录会出现在这里</p>
          </div>
        ) : (
          <div className="space-y-3">
            {history.map((item) => (
              <div
                key={item.id}
                onClick={() => handleView(item)}
                className="bg-white rounded-xl border border-gray-100 p-4 hover:shadow-md transition-all cursor-pointer group"
              >
                <div className="flex items-start justify-between">
                  <div className="flex-1 min-w-0">
                    <div className="flex items-center gap-2 mb-1">
                      <span className="text-sm font-semibold text-gray-800 truncate">
                        {item.brand_name}
                      </span>
                      <span className={`text-[10px] font-bold px-1.5 py-0.5 rounded-md ${riskColor(item.risk_level)}`}>
                        {riskLabel(item.risk_level)}
                      </span>
                    </div>
                    {item.summary && (
                      <p className="text-xs text-gray-400 line-clamp-2 mt-1">{item.summary}</p>
                    )}
                    <p className="text-[10px] text-gray-300 mt-2">
                      {new Date(item.timestamp).toLocaleString('zh-CN')}
                    </p>
                  </div>
                  <ChevronRight className="w-4 h-4 text-gray-300 group-hover:text-gray-500 transition-colors mt-1 shrink-0" />
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
