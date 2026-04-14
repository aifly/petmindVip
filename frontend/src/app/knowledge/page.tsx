'use client';

import { useEffect, useState, useCallback, useRef } from 'react';
import { useRouter } from 'next/navigation';
import {
  ArrowLeft,
  Shield,
  Search,
  Filter,
  Database,
  ChevronLeft,
  ChevronRight,
  AlertTriangle,
  CheckCircle,
  Info,
  ExternalLink,
  Loader2,
  ChevronDown,
  Eye,
} from 'lucide-react';

interface KnowledgeRecord {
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
  crawl_time: string;
}

interface KnowledgeResponse {
  records: KnowledgeRecord[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
  sources: Record<string, number>;
}

function RiskBadge({ level }: { level: string }) {
  const config: Record<string, { color: string; bg: string; text: string }> = {
    high: { color: '#EF4444', bg: '#FEF2F2', text: '高风险' },
    medium: { color: '#F59E0B', bg: '#FFFBEB', text: '中风险' },
    low: { color: '#10B981', bg: '#F0FDF4', text: '低风险' },
  };
  const c = config[level] || config.medium;
  return (
    <span
      className="inline-flex items-center px-2.5 py-1 rounded-full text-xs font-semibold"
      style={{ color: c.color, backgroundColor: c.bg }}
    >
      {c.text}
    </span>
  );
}

function SourceBadge({ source }: { source: string }) {
  const colors: Record<string, string> = {
    FDA: '#3B82F6',
    RASFF: '#8B5CF6',
    '中国农业农村部': '#EF4444',
    '第三方检测': '#10B981',
    Reddit: '#FF6B35',
    AI生成: '#6366F1',
  };
  const color = colors[source] || '#6B7280';
  return (
    <span
      className="inline-flex items-center px-2 py-0.5 rounded text-xs font-medium text-white"
      style={{ backgroundColor: color }}
    >
      {source}
    </span>
  );
}

/* ==================== 自定义下拉选择框 ==================== */

function CustomSelect({
  value,
  onChange,
  options,
  placeholder,
}: {
  value: string;
  onChange: (val: string) => void;
  options: { value: string; label: string; count?: number }[];
  placeholder: string;
}) {
  const [open, setOpen] = useState(false);
  const ref = useRef<HTMLDivElement>(null);

  useEffect(() => {
    function handleClickOutside(e: MouseEvent) {
      if (ref.current && !ref.current.contains(e.target as Node)) {
        setOpen(false);
      }
    }
    document.addEventListener('mousedown', handleClickOutside);
    return () => document.removeEventListener('mousedown', handleClickOutside);
  }, []);

  const selected = options.find((o) => o.value === value);

  return (
    <div ref={ref} className="relative">
      <button
        type="button"
        onClick={() => setOpen(!open)}
        className="flex items-center justify-between gap-2 w-full min-w-[140px] px-4 py-2.5 rounded-xl border border-gray-200 bg-white text-sm text-gray-700 hover:border-gray-300 focus:outline-none focus:ring-2 focus:ring-[#10B981]/20 focus:border-[#10B981] transition-all"
      >
        <span className={selected ? 'text-gray-800 font-medium' : 'text-gray-400'}>
          {selected ? selected.label : placeholder}
        </span>
        <ChevronDown
          className={`w-4 h-4 text-gray-400 shrink-0 transition-transform duration-200 ${open ? 'rotate-180' : ''}`}
        />
      </button>

      {open && (
        <div className="absolute z-50 mt-1.5 w-full min-w-[180px] bg-white rounded-xl border border-gray-200 shadow-lg shadow-black/5 py-1.5 animate-in fade-in slide-in-from-top-1 duration-150">
          {options.map((opt) => (
            <button
              key={opt.value}
              type="button"
              onClick={() => {
                onChange(opt.value);
                setOpen(false);
              }}
              className={`w-full flex items-center justify-between px-4 py-2.5 text-sm transition-colors ${
                opt.value === value
                  ? 'bg-[#10B981]/8 text-[#10B981] font-semibold'
                  : 'text-gray-600 hover:bg-gray-50'
              }`}
            >
              <span>{opt.label}</span>
              {opt.count !== undefined && (
                <span className="text-xs text-gray-400 ml-2">{opt.count}</span>
              )}
              {opt.value === value && (
                <CheckCircle className="w-3.5 h-3.5 text-[#10B981] ml-1.5" />
              )}
            </button>
          ))}
        </div>
      )}
    </div>
  );
}

export default function KnowledgePage() {
  const router = useRouter();
  const [data, setData] = useState<KnowledgeResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [source, setSource] = useState('');
  const [riskLevel, setRiskLevel] = useState('');
  const [keyword, setKeyword] = useState('');
  const [page, setPage] = useState(1);

  const fetchData = useCallback(async () => {
    setLoading(true);
    try {
      const params = new URLSearchParams();
      if (source) params.set('source', source);
      if (riskLevel) params.set('risk_level', riskLevel);
      if (keyword) params.set('keyword', keyword);
      params.set('page', String(page));
      params.set('page_size', '20');

      const resp = await fetch(`/api/knowledge?${params}`);
      const json = await resp.json();
      setData(json);
    } catch {
      setData(null);
    }
    setLoading(false);
  }, [source, riskLevel, keyword, page]);

  useEffect(() => {
    fetchData();
  }, [fetchData]);

  const handleSearch = () => {
    setPage(1);
    fetchData();
  };

  const handleReset = () => {
    setSource('');
    setRiskLevel('');
    setKeyword('');
    setPage(1);
  };

  const openTruthDetail = (index: number) => {
    if (data) {
      sessionStorage.setItem('petguard_knowledge_records', JSON.stringify(data.records));
      router.push(`/knowledge/truth/${index}`);
    }
  };

  // 动态生成数据源选项
  const sourceOptions: { value: string; label: string; count?: number }[] = [
    { value: '', label: '全部来源' },
  ];
  if (data?.sources) {
    Object.entries(data.sources).forEach(([name, count]) => {
      sourceOptions.push({ value: name, label: name, count });
    });
  }

  const riskOptions = [
    { value: '', label: '全部风险' },
    { value: 'high', label: '🔴 高风险' },
    { value: 'medium', label: '🟡 中风险' },
    { value: 'low', label: '🟢 低风险' },
  ];

  return (
    <div className="min-h-screen bg-gray-50/50 py-8 px-4">
      <div className="max-w-4xl mx-auto">
        {/* Back button */}
        <button
          onClick={() => router.push('/')}
          className="flex items-center gap-2 text-gray-500 hover:text-gray-800 transition-colors mb-8 group"
        >
          <ArrowLeft className="w-4 h-4 transition-transform group-hover:-translate-x-1" />
          <span className="text-sm font-medium">返回首页</span>
        </button>

        {/* Page title */}
        <div className="text-center mb-8">
          <div className="flex items-center justify-center gap-2 mb-2">
            <Database className="w-6 h-6 text-[#10B981]" />
            <h1 className="text-2xl font-bold text-[#1A1A2E]">全球宠物粮黑名单</h1>
          </div>
          <p className="text-sm text-gray-400">
            所有审计判断的数据来源，完全公开透明
          </p>
        </div>

        {/* Stats */}
        {data && (
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 mb-6">
            <div className="bg-white rounded-xl p-4 border border-gray-100 text-center">
              <p className="text-2xl font-bold text-[#1A1A2E]">{data.total}</p>
              <p className="text-xs text-gray-400 mt-1">安全记录总数</p>
            </div>
            {Object.entries(data.sources).map(([name, count]) => (
              <div key={name} className="bg-white rounded-xl p-4 border border-gray-100 text-center">
                <p className="text-2xl font-bold text-[#1A1A2E]">{count}</p>
                <p className="text-xs text-gray-400 mt-1">{name}</p>
              </div>
            ))}
          </div>
        )}

        {/* Filters */}
        <div className="bg-white rounded-2xl shadow-sm border border-gray-100 p-5 mb-6">
          <div className="flex items-center gap-2 mb-4">
            <Filter className="w-4 h-4 text-gray-400" />
            <span className="text-sm font-semibold text-[#1A1A2E]">筛选与搜索</span>
          </div>

          <div className="flex flex-col sm:flex-row gap-3">
            {/* Search */}
            <div className="flex-1 relative">
              <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-gray-300" />
              <input
                type="text"
                placeholder="搜索成分、品牌、描述..."
                value={keyword}
                onChange={(e) => setKeyword(e.target.value)}
                onKeyDown={(e) => e.key === 'Enter' && handleSearch()}
                className="w-full pl-10 pr-4 py-2.5 rounded-xl border border-gray-200 text-sm focus:outline-none focus:ring-2 focus:ring-[#10B981]/20 focus:border-[#10B981]"
              />
            </div>

            {/* Source filter */}
            <CustomSelect
              value={source}
              onChange={(val) => { setSource(val); setPage(1); }}
              options={sourceOptions}
              placeholder="全部来源"
            />

            {/* Risk filter */}
            <CustomSelect
              value={riskLevel}
              onChange={(val) => { setRiskLevel(val); setPage(1); }}
              options={riskOptions}
              placeholder="全部风险"
            />

            {/* Buttons */}
            <div className="flex gap-2">
              <button
                onClick={handleSearch}
                className="px-5 py-2.5 bg-[#1A1A2E] text-white rounded-xl text-sm font-medium hover:bg-[#2A2A4E] transition-colors"
              >
                搜索
              </button>
              <button
                onClick={handleReset}
                className="px-4 py-2.5 bg-gray-100 text-gray-600 rounded-xl text-sm hover:bg-gray-200 transition-colors"
              >
                重置
              </button>
            </div>
          </div>
        </div>

        {/* Records list */}
        <div className="space-y-3 mb-6">
          {loading ? (
            <div className="flex items-center justify-center py-20">
              <Loader2 className="w-6 h-6 text-gray-300 animate-spin" />
              <span className="ml-2 text-sm text-gray-400">加载中...</span>
            </div>
          ) : data && data.records.length > 0 ? (
            data.records.map((record, index) => (
              <div
                key={`${record.data_source}-${record.brand}-${record.detection_date}-${index}`}
                className="bg-white rounded-2xl shadow-sm border border-gray-100 p-5 hover:shadow-md transition-all cursor-pointer group"
                onClick={() => openTruthDetail(index)}
              >
                <div className="flex items-start justify-between gap-4">
                  <div className="flex-1 min-w-0">
                    {/* Header */}
                    <div className="flex items-center gap-2 mb-2 flex-wrap">
                      <SourceBadge source={record.data_source} />
                      <RiskBadge level={record.risk_level} />
                      {record.detection_date && (
                        <span className="text-xs text-gray-400">更新时间：{record.detection_date}</span>
                      )}
                    </div>

                    {/* Product & Brand */}
                    {record.brand && (
                      <p className="text-sm font-semibold text-[#1A1A2E] mb-1">
                        {record.brand}
                        {record.product_line && <span className="font-normal text-gray-500"> — {record.product_line}</span>}
                      </p>
                    )}
                    {!record.brand && record.product_line && (
                      <p className="text-sm font-semibold text-[#1A1A2E] mb-1">{record.product_line}</p>
                    )}

                    {/* Violation ingredient */}
                    {record.violation_ingredient && (
                      <div className="flex items-start gap-1.5 mt-2">
                        <AlertTriangle className="w-3.5 h-3.5 text-[#F59E0B] shrink-0 mt-0.5" />
                        <p className="text-sm text-gray-600">
                          <span className="font-medium">问题成分：</span>
                          {record.violation_ingredient}
                        </p>
                      </div>
                    )}

                    {/* Description */}
                    {record.description && (
                      <p className="text-sm text-gray-500 mt-2 line-clamp-2">
                        {record.description}
                      </p>
                    )}

                    {/* Meta */}
                    <div className="flex items-center gap-3 mt-3 text-xs text-gray-400 flex-wrap">
                      {record.company && <span className="whitespace-nowrap">企业: {record.company}</span>}
                      {record.affected_species && <span className="whitespace-nowrap">涉及: {record.affected_species}</span>}
                      {record.source_url && (
                        <a
                          href={record.source_url}
                          target="_blank"
                          rel="noopener noreferrer"
                          className="flex items-center gap-1 text-blue-500 hover:text-blue-700 whitespace-nowrap"
                          onClick={(e) => e.stopPropagation()}
                        >
                          <ExternalLink className="w-3 h-3" />
                          原始链接
                        </a>
                      )}
                      <span className="ml-auto flex items-center gap-1 text-[#10B981] font-semibold sm:opacity-0 sm:group-hover:opacity-100 transition-opacity">
                        <Eye className="w-3.5 h-3.5" />
                        查看真相
                      </span>
                    </div>
                  </div>
                </div>
              </div>
            ))
          ) : (
            <div className="text-center py-20">
              <Database className="w-12 h-12 text-gray-200 mx-auto mb-3" />
              <p className="text-sm text-gray-400">没有找到匹配的记录</p>
            </div>
          )}
        </div>

        {/* Pagination */}
        {data && data.total_pages > 1 && (
          <div className="flex items-center justify-center gap-2 pb-12">
            <button
              onClick={() => setPage((p) => Math.max(1, p - 1))}
              disabled={page <= 1}
              className="flex items-center gap-1 px-4 py-2 rounded-xl border border-gray-200 text-sm disabled:opacity-40 disabled:cursor-not-allowed hover:bg-gray-50"
            >
              <ChevronLeft className="w-4 h-4" />
              上一页
            </button>
            <span className="text-sm text-gray-500">
              第 {page} / {data.total_pages} 页，共 {data.total} 条
            </span>
            <button
              onClick={() => setPage((p) => Math.min(data.total_pages, p + 1))}
              disabled={page >= data.total_pages}
              className="flex items-center gap-1 px-4 py-2 rounded-xl border border-gray-200 text-sm disabled:opacity-40 disabled:cursor-not-allowed hover:bg-gray-50"
            >
              下一页
              <ChevronRight className="w-4 h-4" />
            </button>
          </div>
        )}

        {/* Bottom note */}
        <div className="text-center pb-8">
          <p className="text-xs text-gray-400">
            数据来源于 FDA、RASFF、中国农业农村部等公开监管记录，每日自动更新。
          </p>
        </div>
      </div>
    </div>
  );
}
