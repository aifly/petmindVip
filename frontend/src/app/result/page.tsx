'use client';

import { useEffect, useState, useRef } from 'react';
import { useRouter } from 'next/navigation';
import {
  ArrowLeft,
  AlertTriangle,
  CheckCircle,
  ThumbsUp,
  ThumbsDown,
  Share2,
  RefreshCw,
  XCircle,
  Info,
  ChevronDown,
  Shield,
  FileText,
  Search,
  Database,
  AlertCircle,
  Copy,
  Check,
} from 'lucide-react';
import type { AuditReport } from '@/lib/api';

/* ==================== 工具函数 ==================== */

function getRiskColor(score: number): string {
  if (score >= 70) return '#EF4444';
  if (score >= 40) return '#F59E0B';
  return '#10B981';
}

function getRiskGradient(score: number): string {
  if (score >= 70) return 'from-red-500 to-rose-600';
  if (score >= 40) return 'from-amber-400 to-orange-500';
  return 'from-emerald-400 to-green-600';
}

function getRiskBgClass(score: number): string {
  if (score >= 70) return 'bg-red-50 border-red-100';
  if (score >= 40) return 'bg-amber-50 border-amber-100';
  return 'bg-emerald-50 border-emerald-100';
}

function getRiskLevelText(level: string): string {
  switch (level) {
    case 'danger': return '高风险';
    case 'warning': return '需关注';
    case 'safe': return '安全';
    default: return level || '未知';
  }
}

function getRiskEmoji(level: string): string {
  switch (level) {
    case 'danger': return '🚨';
    case 'warning': return '⚠️';
    case 'safe': return '✅';
    default: return '🔍';
  }
}

function formatDate(): string {
  const now = new Date();
  return `${now.getFullYear()}.${String(now.getMonth() + 1).padStart(2, '0')}.${String(now.getDate()).padStart(2, '0')}`;
}

/* ==================== 大圆形进度条 ==================== */

function ScoreRing({ score, level }: { score: number; level: string }) {
  const color = getRiskColor(score);
  const size = 220;
  const strokeWidth = 14;
  const radius = (size - strokeWidth) / 2;
  const circumference = 2 * Math.PI * radius;
  const offset = circumference - (score / 100) * circumference;

  return (
    <div className="flex flex-col items-center gap-3">
      <div className="relative" style={{ width: size, height: size }}>
        {/* 背景圆环 */}
        <svg width={size} height={size} className="-rotate-90">
          <circle
            cx={size / 2} cy={size / 2} r={radius}
            fill="none" stroke="#F3F4F6" strokeWidth={strokeWidth}
          />
          {/* 进度圆环 */}
          <circle
            cx={size / 2} cy={size / 2} r={radius}
            fill="none" stroke={color}
            strokeWidth={strokeWidth} strokeLinecap="round"
            strokeDasharray={circumference}
            strokeDashoffset={offset}
            className="transition-all duration-1000 ease-out"
            style={{
              filter: `drop-shadow(0 0 8px ${color}40)`,
            }}
          />
        </svg>
        {/* 中心分数 */}
        <div className="absolute inset-0 flex flex-col items-center justify-center">
          <span
            className="font-black tabular-nums"
            style={{ fontSize: 64, color, lineHeight: 1 }}
          >
            {score}
          </span>
          <span className="text-sm text-gray-400 mt-1 font-medium">/ 100</span>
        </div>
      </div>
      {/* 风险等级标签 */}
      <div
        className="inline-flex items-center gap-2 px-5 py-2 rounded-full font-semibold text-white text-sm shadow-lg"
        style={{ backgroundColor: color }}
      >
        <span className="text-base">{getRiskEmoji(level)}</span>
        <span>{getRiskLevelText(level)}</span>
      </div>
    </div>
  );
}

/* ==================== 数据来源折叠面板 ==================== */

function DataSourceBanner() {
  const [expanded, setExpanded] = useState(false);

  return (
    <div className="rounded-2xl border border-blue-100 bg-gradient-to-r from-blue-50/80 to-indigo-50/80 p-4 mb-5 animate-fade-in-up">
      <button
        onClick={() => setExpanded(!expanded)}
        className="w-full flex items-center gap-3 text-left"
      >
        <div className="w-7 h-7 rounded-lg bg-blue-100 flex items-center justify-center shrink-0">
          <Database className="w-3.5 h-3.5 text-blue-600" />
        </div>
        <div className="flex-1 min-w-0">
          <h3 className="text-xs font-semibold text-blue-900">数据来源与检测说明</h3>
          <p className="text-[10px] text-blue-600/70">基于权威监管机构公开数据</p>
        </div>
        <ChevronDown className={`w-3.5 h-3.5 text-blue-400 transition-transform ${expanded ? 'rotate-180' : ''}`} />
      </button>

      {expanded && (
        <div className="mt-3 pt-3 border-t border-blue-200/50 space-y-2">
          <div className="grid grid-cols-2 gap-1.5">
            {[
              { name: '美国 FDA', desc: '宠物食品召回与安全警报' },
              { name: '欧盟 RASFF', desc: '食品与饲料快速预警系统' },
              { name: '中国农业农村部', desc: '宠物饲料管理办法' },
              { name: '第三方检测机构', desc: '独立实验室检测报告' },
            ].map((src) => (
              <div key={src.name} className="flex items-start gap-1.5 p-2 rounded-lg bg-white/60">
                <Shield className="w-3 h-3 text-blue-500 shrink-0 mt-0.5" />
                <div>
                  <p className="text-[10px] font-semibold text-blue-900">{src.name}</p>
                  <p className="text-[10px] text-blue-600/70">{src.desc}</p>
                </div>
              </div>
            ))}
          </div>
          <div className="flex items-start gap-1.5 p-2 rounded-lg bg-amber-50 border border-amber-200/50">
            <AlertCircle className="w-3.5 h-3.5 text-amber-500 shrink-0 mt-0.5" />
            <p className="text-[10px] text-amber-800 leading-relaxed">
              <strong>检测原理：</strong>AI 识别成分列表，在监管机构公开安全数据库中进行语义检索比对。风险判断仅基于已收录的公开数据。
            </p>
          </div>
          <div className="flex items-start gap-1.5 p-2 rounded-lg bg-gray-50 border border-gray-200/50">
            <Info className="w-3.5 h-3.5 text-gray-400 shrink-0 mt-0.5" />
            <p className="text-[10px] text-gray-500 leading-relaxed">
              <strong>免责声明：</strong>本报告仅供参考，不构成兽医建议。建议结合专业兽医意见做出综合判断。
            </p>
          </div>
        </div>
      )}
    </div>
  );
}

/* ==================== 分享功能 ==================== */

function ShareButton({ report }: { report: AuditReport }) {
  const [copied, setCopied] = useState(false);
  const reportRef = useRef<HTMLDivElement>(null);

  const generateShareHTML = () => {
    const color = getRiskColor(report.risk_score);
    const riskItems = report.problematic_ingredients.map(
      (i) => `    <div style="display:flex;gap:8px;align-items:flex-start;padding:8px 12px;background:#FEF2F2;border-radius:8px;border-left:3px solid #EF4444;margin-bottom:6px;">
        <span style="color:#EF4444;font-weight:600;font-size:13px;">✕</span>
        <div><div style="font-weight:600;font-size:13px;color:#1A1A2E;">${i.name}</div><div style="font-size:12px;color:#6B7280;margin-top:2px;">${i.reason}</div></div>
      </div>`
    ).join('');

    const safeItems = report.safe_ingredients.map(
      (i) => `    <div style="display:flex;gap:8px;align-items:flex-start;padding:8px 12px;background:#F0FDF4;border-radius:8px;border-left:3px solid #10B981;margin-bottom:6px;">
        <span style="color:#10B981;font-weight:600;font-size:13px;">✓</span>
        <div><div style="font-weight:600;font-size:13px;color:#1A1A2E;">${i.name}</div><div style="font-size:12px;color:#6B7280;margin-top:2px;">${i.note}</div></div>
      </div>`
    ).join('');

    return `<!DOCTYPE html>
<html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>PetMind AI 宠物粮健康体检报告</title></head>
<body style="margin:0;padding:20px;background:#F9FAFB;font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,sans-serif;">
<div style="max-width:480px;margin:0 auto;">
  <div style="background:white;border-radius:20px;overflow:hidden;box-shadow:0 4px 24px rgba(0,0,0,0.08);">
    <div style="background:linear-gradient(135deg,#1A1A2E 0%,#2D2D4E 100%);padding:28px 24px;text-align:center;">
      <div style="font-size:14px;color:#10B981;font-weight:600;letter-spacing:2px;margin-bottom:4px;">PETMIND AI</div>
      <div style="font-size:20px;color:white;font-weight:700;">宠物粮健康体检报告</div>
      <div style="font-size:12px;color:rgba(255,255,255,0.5);margin-top:6px;">${formatDate()} · AI 自动分析</div>
    </div>
    <div style="padding:24px;">
      <div style="text-align:center;padding:16px 0;">
        <div style="font-size:56px;font-weight:900;color:${color};line-height:1;">${report.risk_score}<span style="font-size:16px;color:#9CA3AF;font-weight:400;">/100</span></div>
        <div style="display:inline-block;margin-top:8px;padding:4px 16px;border-radius:20px;background:${color};color:white;font-size:13px;font-weight:600;">${getRiskEmoji(report.risk_level)} ${getRiskLevelText(report.risk_level)}</div>
      </div>
      ${report.summary ? `<div style="background:#F9FAFB;border-radius:12px;padding:14px 16px;margin:16px 0;font-size:13px;color:#374151;line-height:1.7;border:1px solid #F3F4F6;"><strong style="color:#1A1A2E;">📋 综合评估：</strong>${report.summary}</div>` : ''}
      ${report.problematic_ingredients.length > 0 ? `<div style="margin:16px 0;"><div style="font-size:14px;font-weight:700;color:#1A1A2E;margin-bottom:10px;display:flex;align-items:center;gap:6px;"><span style="color:#EF4444;">🔴</span> 风险成分（${report.problematic_ingredients.length}项）</div>${riskItems}</div>` : ''}
      ${report.safe_ingredients.length > 0 ? `<div style="margin:16px 0;"><div style="font-size:14px;font-weight:700;color:#1A1A2E;margin-bottom:10px;display:flex;align-items:center;gap:6px;"><span style="color:#10B981;">🟢</span> 优质成分（${report.safe_ingredients.length}项）</div>${safeItems}</div>` : ''}
      <div style="text-align:center;padding-top:16px;border-top:1px solid #F3F4F6;margin-top:20px;">
        <div style="font-size:11px;color:#9CA3AF;">由 PetMind AI 生成 · 仅供参考 · petmind.vip</div>
      </div>
    </div>
  </div>
</div>
</body></html>`;
  };

  const handleShare = async () => {
    const html = generateShareHTML();
    const blob = new Blob([html], { type: 'text/html' });
    const url = URL.createObjectURL(blob);

    if (navigator.share) {
      try {
        await navigator.share({
          title: 'PetMind AI 宠物粮健康体检报告',
          text: `我的宠物粮安全评分：${report.risk_score}/100 (${getRiskLevelText(report.risk_level)})`,
          url: 'https://petmind.vip',
        });
        return;
      } catch {
        // User cancelled share, fall through to clipboard
      }
    }

    // Fallback: copy HTML to clipboard
    try {
      await navigator.clipboard.write([
        new ClipboardItem({
          'text/html': blob,
          'text/plain': new Blob([`PetMind AI 宠物粮健康体检报告\n安全评分：${report.risk_score}/100\n风险等级：${getRiskLevelText(report.risk_level)}\n${report.summary || ''}\n\n来自 petmind.vip`], { type: 'text/plain' }),
        }),
      ]);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    } catch {
      // Last resort: open in new tab
      const w = window.open(url, '_blank');
      if (w) {
        setTimeout(() => URL.revokeObjectURL(url), 60000);
      }
    }
  };

  return (
    <div className="flex items-center gap-3">
      <button
        onClick={handleShare}
        className="flex items-center gap-2 px-5 py-2.5 rounded-xl text-sm font-medium transition-all duration-200 border border-gray-200 bg-white hover:bg-gray-50 hover:border-gray-300 text-gray-600 hover:text-gray-800 shadow-sm"
      >
        {copied ? (
          <>
            <Check className="w-4 h-4 text-[#10B981]" />
            <span className="text-[#10B981]">已复制</span>
          </>
        ) : (
          <>
            <Share2 className="w-4 h-4" />
            <span>分享报告</span>
          </>
        )}
      </button>
      <span className="text-[10px] text-gray-400 hidden sm:inline">💡 也可截图分享到小红书</span>
    </div>
  );
}

/* ==================== 主页面 ==================== */

export default function ResultPage() {
  const router = useRouter();
  const [report, setReport] = useState<AuditReport | null>(null);

  useEffect(() => {
    try {
      const data = localStorage.getItem('petguard_report');
      if (data) {
        setReport(JSON.parse(data));
      } else {
        router.push('/');
      }
    } catch {
      router.push('/');
    }
  }, [router]);

  if (!report) {
    return (
      <div className="flex items-center justify-center min-h-screen">
        <p className="text-gray-400">加载中...</p>
      </div>
    );
  }

  const color = getRiskColor(report.risk_score);
  const hasRisks = report.problematic_ingredients.length > 0;
  const hasSafe = report.safe_ingredients.length > 0;

  return (
    <div className="min-h-screen bg-gradient-to-b from-gray-50 to-gray-100/80 py-6 px-4">
      <div className="max-w-lg mx-auto">

        {/* 顶部导航栏 */}
        <div className="flex items-center justify-between mb-6 animate-fade-in-up">
          <button
            onClick={() => router.push('/')}
            className="flex items-center gap-1.5 text-gray-400 hover:text-gray-700 transition-colors group"
          >
            <ArrowLeft className="w-4 h-4 transition-transform group-hover:-translate-x-1" />
            <span className="text-sm">返回</span>
          </button>
          <ShareButton report={report} />
        </div>

        {/* 报告头部 */}
        <div className="animate-fade-in-up animate-delay-100">
          <div
            className={`rounded-2xl border p-6 text-center ${getRiskBgClass(report.risk_score)}`}
          >
            <div className="flex items-center justify-center gap-2 mb-1">
              <img src="/favicon.png" alt="PetGuard" className="w-5 h-5" />
              <span className="text-[11px] font-semibold tracking-widest text-gray-400 uppercase">
                PetMind AI
              </span>
            </div>
            <h1 className="text-xl font-bold text-[#1A1A2E] mt-1">
              宠物粮健康体检报告
            </h1>
            <p className="text-xs text-gray-400 mt-1">
              {formatDate()} · AI 成分分析
            </p>
          </div>
        </div>

        {/* 大圆形进度条 */}
        <div className="bg-white rounded-2xl border border-gray-100 shadow-sm p-8 my-5 animate-fade-in-up animate-delay-200">
          <ScoreRing score={report.risk_score} level={report.risk_level} />
        </div>

        {/* 金句总结 */}
        {report.summary && (
          <div className="bg-white rounded-2xl border border-gray-100 shadow-sm p-5 mb-5 animate-fade-in-up animate-delay-300">
            <div className="flex items-start gap-3">
              <div
                className="w-8 h-8 rounded-lg flex items-center justify-center shrink-0"
                style={{ backgroundColor: `${color}15` }}
              >
                <FileText className="w-4 h-4" style={{ color }} />
              </div>
              <div className="flex-1">
                <h2 className="text-sm font-bold text-[#1A1A2E] mb-2">📋 综合评估</h2>
                <p className="text-sm text-gray-600 leading-relaxed">
                  {report.summary}
                </p>
              </div>
            </div>
          </div>
        )}

        {/* 数据来源 */}
        <DataSourceBanner />

        {/* 🔴 风险成分（红榜） */}
        {hasRisks && (
          <div className="bg-white rounded-2xl border border-gray-100 shadow-sm p-5 mb-5 animate-fade-in-up animate-delay-400">
            <div className="flex items-center gap-2.5 mb-4">
              <div className="w-8 h-8 rounded-lg bg-red-50 flex items-center justify-center">
                <ThumbsDown className="w-4 h-4 text-[#EF4444]" />
              </div>
              <div className="flex-1">
                <h2 className="text-sm font-bold text-[#1A1A2E]">风险成分</h2>
                <p className="text-[10px] text-gray-400">以下成分存在安全隐患</p>
              </div>
              <span className="text-xs font-bold text-[#EF4444] bg-red-50 px-2.5 py-1 rounded-full">
                {report.problematic_ingredients.length} 项
              </span>
            </div>
            <div className="space-y-2.5">
              {report.problematic_ingredients.map((item, index) => (
                <div
                  key={index}
                  className="relative overflow-hidden rounded-xl bg-gradient-to-r from-red-50/80 to-white border border-red-100/60 p-4"
                  style={{ animationDelay: `${index * 80}ms` }}
                >
                  <div className="absolute left-0 top-0 bottom-0 w-1 bg-[#EF4444] rounded-l-xl" />
                  <div className="flex items-start gap-3 pl-2">
                    <XCircle className="w-4 h-4 text-[#EF4444] shrink-0 mt-0.5" />
                    <div className="flex-1 min-w-0">
                      <p className="font-bold text-sm text-[#1A1A2E]">{item.name}</p>
                      <p className="text-xs text-gray-500 mt-1 leading-relaxed">{item.reason}</p>
                      {item.evidence_source && (
                        <p className="text-[10px] text-gray-400 mt-1.5 flex items-center gap-1">
                          <Search className="w-3 h-3" />
                          {item.evidence_source}
                        </p>
                      )}
                    </div>
                  </div>
                </div>
              ))}
            </div>
          </div>
        )}

        {/* 🟢 优质成分（绿榜） */}
        {hasSafe && (
          <div className="bg-white rounded-2xl border border-gray-100 shadow-sm p-5 mb-5 animate-fade-in-up animate-delay-500">
            <div className="flex items-center gap-2.5 mb-4">
              <div className="w-8 h-8 rounded-lg bg-emerald-50 flex items-center justify-center">
                <ThumbsUp className="w-4 h-4 text-[#10B981]" />
              </div>
              <div className="flex-1">
                <h2 className="text-sm font-bold text-[#1A1A2E]">优质成分</h2>
                <p className="text-[10px] text-gray-400">以下成分安全可靠</p>
              </div>
              <span className="text-xs font-bold text-[#10B981] bg-emerald-50 px-2.5 py-1 rounded-full">
                {report.safe_ingredients.length} 项
              </span>
            </div>
            <div className="space-y-2.5">
              {report.safe_ingredients.map((item, index) => (
                <div
                  key={index}
                  className="relative overflow-hidden rounded-xl bg-gradient-to-r from-emerald-50/80 to-white border border-emerald-100/60 p-4"
                >
                  <div className="absolute left-0 top-0 bottom-0 w-1 bg-[#10B981] rounded-l-xl" />
                  <div className="flex items-start gap-3 pl-2">
                    <CheckCircle className="w-4 h-4 text-[#10B981] shrink-0 mt-0.5" />
                    <div className="flex-1 min-w-0">
                      <p className="font-bold text-sm text-[#1A1A2E]">{item.name}</p>
                      <p className="text-xs text-gray-500 mt-1 leading-relaxed">{item.note}</p>
                    </div>
                  </div>
                </div>
              ))}
            </div>
          </div>
        )}

        {/* 知识库依据 */}
        {report.evidence.length > 0 && (
          <div className="bg-white rounded-2xl border border-gray-100 shadow-sm p-5 mb-5 animate-fade-in-up animate-delay-600">
            <div className="flex items-center gap-2.5 mb-4">
              <div className="w-8 h-8 rounded-lg bg-blue-50 flex items-center justify-center">
                <Search className="w-4 h-4 text-blue-500" />
              </div>
              <div className="flex-1">
                <h2 className="text-sm font-bold text-[#1A1A2E]">知识库依据</h2>
                <p className="text-[10px] text-gray-400">匹配到的监管数据</p>
              </div>
              <span className="text-xs text-gray-400 bg-gray-100 px-2.5 py-1 rounded-full">
                {report.evidence.length} 条
              </span>
            </div>
            <div className="space-y-2">
              {report.evidence.map((item, index) => (
                <div
                  key={index}
                  className="rounded-xl bg-blue-50/50 border border-blue-100/60 p-3.5"
                >
                  <p className="font-semibold text-xs text-blue-900">{item.source}</p>
                  <p className="text-xs text-gray-500 mt-1 leading-relaxed">{item.detail}</p>
                </div>
              ))}
            </div>
          </div>
        )}

        {/* 改进建议 */}
        {report.recommendations.length > 0 && (
          <div className="bg-white rounded-2xl border border-gray-100 shadow-sm p-5 mb-5 animate-fade-in-up animate-delay-700">
            <div className="flex items-center gap-2.5 mb-4">
              <div className="w-8 h-8 rounded-lg bg-amber-50 flex items-center justify-center">
                <Info className="w-4 h-4 text-[#F59E0B]" />
              </div>
              <h2 className="text-sm font-bold text-[#1A1A2E]">改进建议</h2>
            </div>
            <ul className="space-y-2.5">
              {report.recommendations.map((item, index) => (
                <li key={index} className="flex items-start gap-2.5">
                  <div className="w-5 h-5 rounded-full bg-amber-50 flex items-center justify-center shrink-0 mt-0.5">
                    <span className="text-[10px] font-bold text-[#F59E0B]">{index + 1}</span>
                  </div>
                  <span className="text-sm text-gray-600 leading-relaxed">{item}</span>
                </li>
              ))}
            </ul>
          </div>
        )}

        {/* 底部免责 + 重新分析 */}
        <div className="text-center py-6 animate-fade-in-up animate-delay-800">
          <p className="text-[10px] text-gray-400 leading-relaxed mb-5">
            本报告由 PetMind AI 基于公开监管数据自动生成，仅供参考。<br />
            不构成兽医建议，如有健康疑虑请咨询专业兽医。
          </p>
          <button
            onClick={() => {
              localStorage.removeItem('petguard_report');
              router.push('/');
            }}
            className="inline-flex items-center gap-2 px-8 py-3 bg-[#1A1A2E] text-white rounded-xl font-medium text-sm hover:bg-[#2A2A4E] transition-colors shadow-lg shadow-[#1A1A2E]/10"
          >
            <RefreshCw className="w-4 h-4" />
            重新检测
          </button>
        </div>
      </div>
    </div>
  );
}
