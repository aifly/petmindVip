'use client';

import { useEffect, useState } from 'react';
import { useParams, useRouter } from 'next/navigation';
import { ArrowLeft, Share2, Copy, Check, Camera } from 'lucide-react';

interface ContrastRecord {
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

// 根据品牌和产品类型生成模拟的宣传语
function generateMarketingCopy(record: ContrastRecord): string {
  const brand = record.brand || '某品牌';
  const product = record.product_line || '宠物食品';
  const templates = [
    `${brand} ${product}，天然配方，给TA最好的爱`,
    `${brand} ${product}，全球千万宠物主信赖之选`,
    `${brand} ${product}，精选优质原料，科学配比`,
    `${brand} ${product}，100%天然，0添加，守护毛孩子健康`,
  ];
  return templates[Math.floor(Math.random() * templates.length)];
}

export default function ContrastPage() {
  const router = useRouter();
  const params = useParams();
  const [record, setRecord] = useState<ContrastRecord | null>(null);
  const [loading, setLoading] = useState(true);
  const [copied, setCopied] = useState(false);

  useEffect(() => {
    const index = Number(params.index);
    if (isNaN(index)) {
      router.push('/knowledge');
      return;
    }

    fetch(`/api/knowledge/${index}`)
      .then(res => {
        if (!res.ok) throw new Error('not found');
        return res.json();
      })
      .then(data => setRecord(data))
      .catch(() => router.push('/knowledge'))
      .finally(() => setLoading(false));
  }, [params.index, router]);

  const handleCopy = () => {
    if (!record) return;
    const text = `⚠️ ${record.brand} ${record.product_line}\n\n📢 宣传语：${generateMarketingCopy(record)}\n\n🔍 真相：${record.description}\n\n📊 风险等级：${record.risk_level === 'high' ? '🔴 高风险' : record.risk_level === 'medium' ? '🟡 中风险' : '🟢 低风险'}\n📋 问题成分：${record.violation_ingredient}\n\n🔍 数据来源：${record.data_source}\n\n由 PetMind AI 提供审计`;
    navigator.clipboard.writeText(text).then(() => {
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    });
  };

  const handleShare = async () => {
    if (navigator.share) {
      try {
        await navigator.share({
          title: `${record?.brand} 成分真相对比`,
          text: `${record?.brand} 宣传语 vs 真相，差距有多大？`,
          url: window.location.href,
        });
      } catch { /* user cancelled */ }
    } else {
      handleCopy();
    }
  };

  if (loading) {
    return (
      <div className="min-h-screen bg-gray-950 flex items-center justify-center">
        <div className="w-8 h-8 border-2 border-emerald-500 border-t-transparent rounded-full animate-spin" />
      </div>
    );
  }

  if (!record) return null;

  const marketingCopy = generateMarketingCopy(record);
  const riskLabel = record.risk_level === 'high' ? '高风险' : record.risk_level === 'medium' ? '中风险' : '低风险';
  const riskColor = record.risk_level === 'high' ? 'red' : record.risk_level === 'medium' ? 'amber' : 'emerald';

  return (
    <div className="min-h-screen bg-gray-950 text-white">
      {/* 顶部导航 */}
      <div className="flex items-center justify-between px-4 py-3 border-b border-white/10">
        <button
          onClick={() => router.back()}
          className="flex items-center gap-2 text-sm text-gray-400 hover:text-white transition-colors"
        >
          <ArrowLeft className="w-4 h-4" />
          返回
        </button>
        <div className="flex items-center gap-2">
          <button
            onClick={handleCopy}
            className="p-2 rounded-lg hover:bg-white/10 transition-colors"
          >
            {copied ? <Check className="w-4 h-4 text-emerald-400" /> : <Copy className="w-4 h-4 text-gray-400" />}
          </button>
          <button
            onClick={handleShare}
            className="p-2 rounded-lg hover:bg-white/10 transition-colors"
          >
            <Share2 className="w-4 h-4 text-gray-400" />
          </button>
        </div>
      </div>

      {/* 对比卡片主体 - 适合截图分享 */}
      <div className="px-4 py-6 max-w-lg mx-auto">
        {/* 标题 */}
        <div className="text-center mb-6">
          <p className="text-xs text-gray-500 mb-1">PetMind AI · 成分真相对比</p>
          <h1 className="text-lg font-bold">{record.brand} {record.product_line}</h1>
        </div>

        {/* 对比区域 */}
        <div className="relative">
          {/* 左侧 - 品牌宣传语（绿色/柔和） */}
          <div className="rounded-t-2xl bg-gradient-to-br from-emerald-900/40 to-emerald-950/60 border border-emerald-800/30 p-5">
            <div className="flex items-center gap-2 mb-3">
              <span className="text-[10px] font-bold text-emerald-400 bg-emerald-500/20 px-2 py-0.5 rounded-md uppercase tracking-wider">品牌宣传</span>
            </div>
            <p className="text-base text-emerald-100/90 leading-relaxed font-medium">
              &ldquo;{marketingCopy}&rdquo;
            </p>
          </div>

          {/* 中间 VS 分隔 */}
          <div className="relative flex items-center justify-center py-3 bg-gray-900/80 border-x border-white/10">
            <div className="absolute left-0 right-0 h-px bg-gradient-to-r from-transparent via-white/10 to-transparent" />
            <div className="relative z-10 w-12 h-12 rounded-full bg-gradient-to-br from-red-500 to-orange-500 flex items-center justify-center shadow-lg shadow-red-500/30">
              <span className="text-sm font-black text-white tracking-wider">VS</span>
            </div>
            <div className="absolute left-0 right-0 h-px bg-gradient-to-r from-transparent via-white/10 to-transparent" />
          </div>

          {/* 右侧 - 真相（红色/刺眼） */}
          <div className={`rounded-b-2xl bg-gradient-to-br ${riskColor === 'red' ? 'from-red-950/60 to-red-900/40 border-red-800/30' : riskColor === 'amber' ? 'from-amber-950/60 to-amber-900/40 border-amber-800/30' : 'from-gray-900/60 to-gray-800/40 border-gray-700/30'} border p-5`}>
            <div className="flex items-center gap-2 mb-3">
              <span className={`text-[10px] font-bold px-2 py-0.5 rounded-md uppercase tracking-wider ${riskColor === 'red' ? 'text-red-400 bg-red-500/20' : riskColor === 'amber' ? 'text-amber-400 bg-amber-500/20' : 'text-emerald-400 bg-emerald-500/20'}`}>
                真相 · {riskLabel}
              </span>
            </div>
            <p className="text-sm text-gray-200 leading-relaxed mb-3">
              {record.description}
            </p>
            <div className="flex flex-wrap gap-2">
              <span className={`text-[11px] px-2 py-1 rounded-md ${riskColor === 'red' ? 'bg-red-500/15 text-red-300' : riskColor === 'amber' ? 'bg-amber-500/15 text-amber-300' : 'bg-gray-500/15 text-gray-300'}`}>
                问题成分：{record.violation_ingredient}
              </span>
              {record.affected_species && (
                <span className="text-[11px] px-2 py-1 rounded-md bg-white/5 text-gray-400">
                  涉及：{record.affected_species}
                </span>
              )}
            </div>
          </div>
        </div>

        {/* 底部信息 */}
        <div className="mt-6 flex items-center justify-between text-[10px] text-gray-600">
          <span>数据来源：{record.data_source}</span>
          <span>{record.detection_date}</span>
        </div>

        {/* CTA */}
        <div className="mt-8 text-center">
          <button
            onClick={() => router.push('/')}
            className="inline-flex items-center gap-2 px-6 py-3 bg-white text-gray-900 text-sm font-semibold rounded-xl hover:bg-gray-100 transition-colors"
          >
            <Camera className="w-4 h-4" />
            上传成分表，AI 秒出安全报告
          </button>
          <p className="text-[10px] text-gray-600 mt-3">petmind.vip</p>
        </div>
      </div>
    </div>
  );
}
