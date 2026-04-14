'use client';

import { useEffect, useState } from 'react';
import { useParams, useRouter } from 'next/navigation';
import {
  ArrowLeft,
  AlertTriangle,
  ShieldAlert,
  ExternalLink,
  Share2,
  Calendar,
  Building2,
  FlaskConical,
  Copy,
  Check,
  ChevronRight,
} from 'lucide-react';

interface TruthRecord {
  data_source: string;
  detection_date: string;
  brand: string;
  product_line: string;
  violation_ingredient: string;
  risk_level: string;
  description: string;
  company: string;
  source_url: string;
  affected_species: string;
}

/* ==================== 风险等级配置 ==================== */

const RISK_CONFIG = {
  high: {
    label: '高危预警',
    emoji: '🚨',
    bgGradient: 'from-red-950 via-red-900 to-gray-950',
    cardBg: 'bg-red-950/40',
    accentColor: '#EF4444',
    accentBg: 'bg-red-500',
    borderAccent: 'border-red-500/30',
    glowColor: 'rgba(239, 68, 68, 0.15)',
    tagBg: 'bg-red-500/20',
    tagText: 'text-red-400',
    alertBanner: 'bg-red-600',
  },
  medium: {
    label: '风险警示',
    emoji: '⚠️',
    bgGradient: 'from-amber-950 via-amber-900 to-gray-950',
    cardBg: 'bg-amber-950/40',
    accentColor: '#F59E0B',
    accentBg: 'bg-amber-500',
    borderAccent: 'border-amber-500/30',
    glowColor: 'rgba(245, 158, 11, 0.15)',
    tagBg: 'bg-amber-500/20',
    tagText: 'text-amber-400',
    alertBanner: 'bg-amber-600',
  },
  low: {
    label: '安全通过',
    emoji: '✅',
    bgGradient: 'from-emerald-950 via-emerald-900 to-gray-950',
    cardBg: 'bg-emerald-950/40',
    accentColor: '#10B981',
    accentBg: 'bg-emerald-500',
    borderAccent: 'border-emerald-500/30',
    glowColor: 'rgba(16, 185, 129, 0.15)',
    tagBg: 'bg-emerald-500/20',
    tagText: 'text-emerald-400',
    alertBanner: 'bg-emerald-600',
  },
};

/* ==================== 分享按钮 ==================== */

function ShareButton() {
  const [copied, setCopied] = useState(false);

  const handleShare = async () => {
    const url = window.location.href;
    if (navigator.share) {
      try {
        await navigator.share({ title: 'PetMind AI 真相预警', url });
        return;
      } catch {
        // fallback
      }
    }
    await navigator.clipboard.writeText(url);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  return (
    <button
      onClick={handleShare}
      className="flex items-center gap-2 px-4 py-2 rounded-xl bg-white/10 backdrop-blur-sm border border-white/10 text-white/80 text-sm hover:bg-white/20 transition-all"
    >
      {copied ? <Check className="w-4 h-4 text-emerald-400" /> : <Share2 className="w-4 h-4" />}
      {copied ? '已复制链接' : '分享真相'}
    </button>
  );
}

/* ==================== 主页面 ==================== */

export default function TruthDetailPage() {
  const router = useRouter();
  const params = useParams();
  const [record, setRecord] = useState<TruthRecord | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const index = Number(params.index);
    if (isNaN(index)) {
      router.push('/knowledge');
      return;
    }

    // 优先从 API 获取（支持直接访问 URL）
    fetch(`/api/knowledge/${index}`)
      .then(res => {
        if (!res.ok) throw new Error('not found');
        return res.json();
      })
      .then(data => setRecord(data))
      .catch(() => {
        // 回退到 sessionStorage（从 knowledge 页面跳转时）
        const stored = sessionStorage.getItem('petguard_knowledge_records');
        if (stored) {
          try {
            const records: TruthRecord[] = JSON.parse(stored);
            if (records[index]) {
              setRecord(records[index]);
              return;
            }
          } catch { /* ignore */ }
        }
        router.push('/knowledge');
      })
      .finally(() => setLoading(false));
  }, [params.index, router]);

  if (loading || !record) {
    return (
      <div className="min-h-screen bg-gray-950 flex items-center justify-center">
        <p className="text-gray-500 text-sm">加载中...</p>
      </div>
    );
  }

  const risk = RISK_CONFIG[record.risk_level as keyof typeof RISK_CONFIG] || RISK_CONFIG.medium;

  return (
    <div className={`min-h-screen bg-gradient-to-b ${risk.bgGradient} text-white`}>
      {/* ===== 顶部导航 ===== */}
      <div className="sticky top-0 z-50 backdrop-blur-md bg-black/30 border-b border-white/5">
        <div className="max-w-lg mx-auto flex items-center justify-between px-4 py-3">
          <button
            onClick={() => router.push('/knowledge')}
            className="flex items-center gap-1.5 text-white/60 hover:text-white transition-colors group"
          >
            <ArrowLeft className="w-4 h-4 transition-transform group-hover:-translate-x-1" />
            <span className="text-sm">返回</span>
          </button>
          <div className="flex items-center gap-2">
            <img src="/favicon.png" alt="" className="w-5 h-5 opacity-60" />
            <span className="text-xs text-white/40 font-medium tracking-wider">PETMIND AI</span>
          </div>
          <ShareButton />
        </div>
      </div>

      {/* ===== 核心内容区（截图重点区域） ===== */}
      <div className="max-w-lg mx-auto px-5 pt-6 pb-4">
        {/* 高危预警横幅 */}
        <div
          className={`${risk.alertBanner} rounded-2xl px-5 py-4 text-center mb-6 animate-fade-in-up shadow-lg`}
          style={{ boxShadow: `0 8px 32px ${risk.glowColor}` }}
        >
          <div className="flex items-center justify-center gap-2 mb-1">
            <ShieldAlert className="w-5 h-5 text-white" />
            <span className="text-xs font-bold tracking-[0.2em] text-white/80 uppercase">
              PetMind AI 安全预警
            </span>
          </div>
          <h1 className="text-2xl font-black text-white tracking-wide">
            {risk.emoji} {risk.label}
          </h1>
        </div>

        {/* 核心违规成分 — 超大字号 */}
        <div className="text-center mb-8 animate-fade-in-up" style={{ animationDelay: '100ms' }}>
          <p className="text-xs text-white/30 uppercase tracking-widest mb-3 font-medium">
            检出风险成分
          </p>
          <h2
            className="text-3xl sm:text-4xl font-black leading-tight px-4"
            style={{ color: risk.accentColor }}
          >
            {record.violation_ingredient || '未知风险'}
          </h2>
        </div>

        {/* 信息卡片组 */}
        <div className="space-y-3 mb-8">
          {/* 品牌与产品 */}
          {(record.brand || record.product_line) && (
            <div
              className={`${risk.cardBg} backdrop-blur-sm rounded-2xl p-5 border ${risk.borderAccent} animate-fade-in-up`}
              style={{ animationDelay: '200ms' }}
            >
              <div className="flex items-center gap-2 mb-3">
                <Building2 className="w-4 h-4 text-white/40" />
                <span className="text-xs text-white/40 uppercase tracking-wider font-semibold">涉及品牌</span>
              </div>
              <p className="text-lg font-bold text-white leading-snug">
                {record.brand || '—'}
              </p>
              {record.product_line && (
                <p className="text-sm text-white/60 mt-1.5">{record.product_line}</p>
              )}
            </div>
          )}

          {/* 风险详情 */}
          {record.description && (
            <div
              className="bg-white/5 backdrop-blur-sm rounded-2xl p-5 border border-white/10 animate-fade-in-up"
              style={{ animationDelay: '300ms' }}
            >
              <div className="flex items-center gap-2 mb-3">
                <FlaskConical className="w-4 h-4 text-white/40" />
                <span className="text-xs text-white/40 uppercase tracking-wider font-semibold">风险详情</span>
              </div>
              <p className="text-sm text-white/80 leading-relaxed">
                {record.description}
              </p>
            </div>
          )}

          {/* 元信息标签 */}
          <div
            className="flex flex-wrap gap-2 animate-fade-in-up"
            style={{ animationDelay: '400ms' }}
          >
            <span className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg ${risk.tagBg} ${risk.tagText} text-xs font-semibold`}>
              <AlertTriangle className="w-3 h-3" />
              {record.risk_level === 'high' ? '高风险' : record.risk_level === 'medium' ? '中风险' : '低风险'}
            </span>
            {record.data_source && (
              <span className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-white/5 text-white/50 text-xs font-medium">
                📡 {record.data_source}
              </span>
            )}
            {record.affected_species && (
              <span className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-white/5 text-white/50 text-xs font-medium">
                🐾 {record.affected_species === 'cat' ? '猫咪' : record.affected_species === 'dog' ? '狗狗' : record.affected_species}
              </span>
            )}
            {record.detection_date && (
              <span className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-white/5 text-white/50 text-xs font-medium">
                <Calendar className="w-3 h-3" />
                {record.detection_date}
              </span>
            )}
          </div>
        </div>

        {/* 权威来源 */}
        {record.source_url && (
          <div
            className="bg-white/5 backdrop-blur-sm rounded-2xl p-5 border border-white/10 mb-6 animate-fade-in-up"
            style={{ animationDelay: '500ms' }}
          >
            <div className="flex items-center justify-between">
              <div>
                <p className="text-xs text-white/30 uppercase tracking-wider font-semibold mb-1">权威来源</p>
                <p className="text-sm text-white/70 font-medium">
                  {record.data_source} 官方记录
                </p>
              </div>
              <a
                href={record.source_url}
                target="_blank"
                rel="noopener noreferrer"
                className="flex items-center gap-1.5 px-4 py-2 rounded-xl bg-white/10 text-white/70 text-xs hover:bg-white/20 transition-colors"
              >
                查看原文
                <ExternalLink className="w-3 h-3" />
              </a>
            </div>
          </div>
        )}

        {/* 生成对比卡片入口 */}
        <div className="mb-6 animate-fade-in-up" style={{ animationDelay: '550ms' }}>
          <button
            onClick={() => router.push(`/knowledge/contrast/${params.index}`)}
            className="w-full flex items-center justify-center gap-2 px-5 py-3 rounded-xl text-sm font-medium border border-white/10 bg-white/5 hover:bg-white/10 text-white/70 hover:text-white transition-all"
          >
            <span className="text-base">⚡</span>
            生成「宣传 vs 真相」对比卡片
          </button>
        </div>

        {/* ===== CTA 引导区（截图重点） ===== */}
        <div
          className="rounded-2xl p-6 text-center border border-white/10 mb-6 animate-fade-in-up"
          style={{
            background: `linear-gradient(135deg, ${risk.glowColor}, transparent)`,
            animationDelay: '600ms',
          }}
        >
          <p className="text-white/40 text-xs mb-2">不确定你家宠物粮是否安全？</p>
          <p className="text-white text-lg font-bold mb-4">
            上传成分表，AI 秒出安全报告
          </p>
          <button
            onClick={() => router.push('/')}
            className="inline-flex items-center gap-2 px-8 py-3 rounded-xl font-bold text-sm text-white transition-all hover:scale-105"
            style={{ backgroundColor: risk.accentColor }}
          >
            立即检测
            <ChevronRight className="w-4 h-4" />
          </button>
          <p className="text-white/25 text-xs mt-3 font-mono">petmind.vip</p>
        </div>

        {/* 底部免责 */}
        <div className="text-center pb-10 animate-fade-in-up" style={{ animationDelay: '700ms' }}>
          <p className="text-[10px] text-white/20 leading-relaxed">
            本预警基于公开监管数据自动生成，仅供参考。<br />
            不构成兽医建议，如有疑虑请咨询专业人士。
          </p>
        </div>
      </div>
    </div>
  );
}
