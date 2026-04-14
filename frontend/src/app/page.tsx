'use client';

import { useState, useRef, useCallback, useEffect } from 'react';
import { useRouter } from 'next/navigation';
import { Upload, Loader2, Database, Camera, Sparkles, FileCheck, CheckCircle2, Shield, Globe, AlertTriangle, Lock, Gift, ImageIcon, Clock } from 'lucide-react';
import { SignInButton, SignUpButton, UserButton, useUser, useClerk } from '@clerk/nextjs';
import { auditPetFood, getQuota, type AuditReport, type QuotaInfo } from '@/lib/api';
import { trackUploadStart, trackAnalysisComplete } from '@/lib/analytics';
import { addHistory } from '@/app/history/page';

/* ==================== 信任背书 Badge 组件 ==================== */
function TrustBadge({ icon, text }: { icon: React.ReactNode; text: string }) {
  return (
    <div className="flex items-center gap-2 px-4 py-2.5 bg-gray-50 rounded-full border border-gray-100">
      <CheckCircle2 className="w-4 h-4 text-emerald-500 shrink-0" />
      <span className="text-sm text-gray-600 font-medium">{text}</span>
    </div>
  );
}

/* ==================== 工作流程步骤组件 ==================== */
function FlowStep({ 
  icon, 
  title, 
  description, 
  stepNumber 
}: { 
  icon: React.ReactNode; 
  title: string; 
  description: string; 
  stepNumber: number;
}) {
  return (
    <div className="flex flex-col items-center text-center animate-fade-in-up" style={{ animationDelay: `${stepNumber * 150}ms` }}>
      <div className="w-14 h-14 rounded-2xl bg-gradient-to-br from-emerald-50 to-emerald-100 flex items-center justify-center mb-3 shadow-sm">
        {icon}
      </div>
      <h3 className="text-sm font-semibold text-gray-800 mb-1">{title}</h3>
      <p className="text-xs text-gray-500 max-w-[120px]">{description}</p>
    </div>
  );
}

/* ==================== 流程连接线 ==================== */
function FlowConnector() {
  return (
    <div className="flex items-center px-2">
      <div className="w-8 h-px bg-gradient-to-r from-emerald-200 to-emerald-300"></div>
      <svg className="w-4 h-4 text-emerald-300 -ml-1" fill="none" viewBox="0 0 24 24" stroke="currentColor">
        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 5l7 7-7 7" />
      </svg>
    </div>
  );
}

export default function HomePage() {
  const router = useRouter();
  const fileInputRef = useRef<HTMLInputElement>(null);
  const [loading, setLoading] = useState(false);
  const [loadingStep, setLoadingStep] = useState(0);
  const [error, setError] = useState<string | null>(null);
  const [dragOver, setDragOver] = useState(false);
  const [quota, setQuota] = useState<QuotaInfo | null>(null);
  const { isSignedIn, isLoaded } = useUser();

  useEffect(() => {
    if (isLoaded && isSignedIn) {
      getQuota()
        .then(setQuota)
        .catch(() => {});
    }
  }, [isLoaded, isSignedIn]);

  const { openSignIn } = useClerk();

  const handleFile = useCallback(async (file: File) => {
    if (!isSignedIn) {
      openSignIn();
      return;
    }

    if (!file.type.startsWith('image/')) {
      setError('请上传图片文件（JPG、PNG 格式）');
      return;
    }

    setLoading(true);
    setLoadingStep(1);
    setError(null);

    try {
      trackUploadStart();
      // 模拟分步进度（实际 API 是单次请求，用定时器模拟阶段感）
      const stepTimer = setTimeout(() => setLoadingStep(2), 2000);
      const report: AuditReport = await auditPetFood(file);
      clearTimeout(stepTimer);
      setLoadingStep(3);
      trackAnalysisComplete(report);
      localStorage.setItem('petguard_report', JSON.stringify(report));
      addHistory(report as unknown as Record<string, unknown>);
      await new Promise(r => setTimeout(r, 400)); // 让用户看到"生成报告"步骤
      router.push('/result');
    } catch (err) {
      setError(err instanceof Error ? err.message : '分析失败，请稍后重试');
    } finally {
      setLoading(false);
    }
  }, [router]);

  const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (file) {
      handleFile(file);
    }
  };

  const handleDrop = (e: React.DragEvent<HTMLDivElement>) => {
    e.preventDefault();
    setDragOver(false);
    const file = e.dataTransfer.files?.[0];
    if (file) {
      handleFile(file);
    }
  };

  const handleDragOver = (e: React.DragEvent<HTMLDivElement>) => {
    e.preventDefault();
    setDragOver(true);
  };

  const handleDragLeave = (e: React.DragEvent<HTMLDivElement>) => {
    e.preventDefault();
    setDragOver(false);
  };

  const handleClick = () => {
    if (!loading) {
      fileInputRef.current?.click();
    }
  };

  return (
    <div className="flex flex-col items-center justify-center min-h-screen px-4 py-12 relative bg-gradient-to-b from-white via-gray-50/30 to-white">
      {/* User Bar - Top Right */}
      <div className="absolute top-4 right-4 flex items-center gap-3">
        {isLoaded && isSignedIn ? (
          <>
            {quota && (
              <span className="text-xs text-gray-600 bg-gradient-to-r from-amber-50 to-orange-50 px-4 py-2 rounded-full border border-amber-200/60 shadow-sm font-medium inline-flex items-center gap-1.5">
                <Gift className="w-3.5 h-3.5 text-amber-500" />
                <span className="text-amber-700">今日赠送免费额度</span>
                <span className="mx-0.5 text-amber-300">·</span>
                <span className="text-gray-800 font-semibold">{quota.remaining}/{quota.limit}</span>
              </span>
            )}
            <button
              onClick={() => router.push('/history')}
              className="text-xs text-gray-500 hover:text-[#10B981] transition-colors flex items-center gap-1"
            >
              <Clock className="w-3.5 h-3.5" />
              检测记录
            </button>
            <UserButton />
          </>
        ) : isLoaded ? (
          <div className="flex flex-col items-end gap-1.5">
            <div className="flex items-center gap-2">
              <SignInButton mode="modal">
                <button className="text-sm px-4 py-2 rounded-xl bg-[#1A1A2E] text-white hover:bg-[#1A1A2E]/80 transition-colors">
                  登录
                </button>
              </SignInButton>
              <SignUpButton mode="modal">
                <button className="text-sm px-4 py-2 rounded-xl bg-[#10B981] text-white hover:bg-[#10B981]/80 transition-colors">
                  注册
                </button>
              </SignUpButton>
            </div>
            <span className="text-[10px] text-gray-400">支持邮箱注册</span>
          </div>
        ) : null}
      </div>

      {/* Header - 升级版 */}
      <div className="text-center mb-10 animate-fade-in-up">
        {/* Logo */}
        <div className="flex items-center justify-center gap-3 mb-6">
          <img src="/favicon.png" alt="PetMind AI" className="w-12 h-12 drop-shadow-sm" />
          <h1 className="text-4xl font-bold text-[#1A1A2E] tracking-tight">
            PetMind AI
          </h1>
        </div>
        
        {/* 主标题 - 情感冲击 */}
        <h2 className="text-2xl sm:text-3xl font-bold text-gray-900 mb-3 leading-tight tracking-tight">
          别让你的爱变成伤害
        </h2>
        <p className="text-lg text-emerald-600 font-medium mb-4">
          AI 实时审计，揭开宠物粮成分真相
        </p>
        
        {/* 副标题 - 权威背书 */}
        <p className="text-sm text-gray-500 max-w-md mx-auto leading-relaxed">
          依托 FDA、RASFF 等全球权威数据库，为您提供专业、透明的成分安全分析
        </p>
      </div>

      {/* Upload Zone - 优化版 */}
      <div
        onClick={handleClick}
        onDrop={handleDrop}
        onDragOver={handleDragOver}
        onDragLeave={handleDragLeave}
        className={`
          upload-zone relative flex flex-col items-center justify-center
          w-full max-w-lg h-72 rounded-2xl cursor-pointer
          border-2 border-dashed transition-all duration-500
          animate-fade-in-up
          ${dragOver
            ? 'border-[#10B981] bg-emerald-50 scale-[1.02] shadow-lg shadow-emerald-100'
            : 'border-gray-200 hover:border-[#10B981] hover:bg-emerald-50/50 hover:shadow-md'
          }
          ${loading ? 'pointer-events-none opacity-60' : ''}
        `}
        style={{ animationDelay: '100ms' }}
      >
        <input
          ref={fileInputRef}
          type="file"
          accept="image/jpeg,image/png,image/jpg"
          onChange={handleFileChange}
          className="hidden"
        />

        {loading ? (
          <div className="flex flex-col items-center gap-5">
            {/* 分步进度指示器 */}
            <div className="flex items-center gap-2">
              {[
                { icon: <Upload className="w-3.5 h-3.5" />, label: '上传' },
                { icon: <Sparkles className="w-3.5 h-3.5" />, label: '分析' },
                { icon: <FileCheck className="w-3.5 h-3.5" />, label: '报告' },
              ].map((step, i) => (
                <div key={i} className="flex items-center gap-2">
                  <div className={`flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium transition-all duration-500 ${
                    loadingStep > i
                      ? 'bg-emerald-100 text-emerald-700'
                      : loadingStep === i
                        ? 'bg-emerald-50 text-emerald-600 ring-2 ring-emerald-200'
                        : 'bg-gray-50 text-gray-300'
                  }`}>
                    {loadingStep > i ? (
                      <CheckCircle2 className="w-3.5 h-3.5" />
                    ) : (
                      step.icon
                    )}
                    {step.label}
                  </div>
                  {i < 2 && (
                    <div className={`w-6 h-px transition-colors duration-500 ${loadingStep > i ? 'bg-emerald-300' : 'bg-gray-200'}`} />
                  )}
                </div>
              ))}
            </div>
            {/* 动态提示文案 */}
            <div className="text-center">
              <Loader2 className="w-10 h-10 text-[#10B981] animate-spin mx-auto mb-3" />
              <p className="text-base text-gray-700 font-medium">
                {loadingStep === 1 && '正在上传图片...'}
                {loadingStep === 2 && 'AI 正在深度分析成分...'}
                {loadingStep === 3 && '正在生成安全报告...'}
              </p>
              <p className="text-xs text-gray-400 mt-1">
                {loadingStep === 1 && '请稍候'}
                {loadingStep === 2 && '正在比对 FDA、RASFF 等全球数据库'}
                {loadingStep === 3 && '即将完成'}
              </p>
            </div>
          </div>
        ) : (
          <div className="flex flex-col items-center gap-4 px-6">
            <div className="w-16 h-16 rounded-2xl bg-gradient-to-br from-emerald-50 to-emerald-100 flex items-center justify-center shadow-sm transition-transform hover:scale-105">
              <Upload className="w-7 h-7 text-[#10B981]" strokeWidth={1.5} />
            </div>
            <div className="text-center">
              <p className="text-lg text-gray-700 font-medium mb-1">
                拖拽或点击上传宠物粮成分表图片
              </p>
              <p className="text-sm text-gray-400 mb-3">
                支持 JPG、PNG 格式
              </p>
              {/* 示例图占位符 + 指引 */}
              <div className="flex items-center gap-3 px-4 py-3 bg-gray-50/80 rounded-xl border border-gray-100">
                <div className="w-14 h-10 rounded-md bg-white border border-gray-200 flex flex-col items-center justify-center gap-0.5 opacity-60 shrink-0">
                  <div className="w-8 h-0.5 bg-gray-300 rounded"></div>
                  <div className="w-6 h-0.5 bg-gray-200 rounded"></div>
                  <div className="w-7 h-0.5 bg-gray-300 rounded"></div>
                  <div className="w-5 h-0.5 bg-gray-200 rounded"></div>
                </div>
                <p className="text-xs text-gray-500 text-left leading-relaxed">
                  像这样拍摄<span className="font-semibold text-gray-600">配料表区域</span>
                  <span className="text-gray-400 ml-1">→</span>
                </p>
              </div>
            </div>
          </div>
        )}
      </div>

      {/* 知识库入口 - 浅色融入式卡片 */}
      <button
        onClick={() => router.push('/knowledge')}
        className="mt-6 w-full max-w-lg group animate-fade-in-up"
        style={{ animationDelay: '150ms' }}
      >
        <div className="flex items-center gap-3.5 px-5 py-3.5 bg-white rounded-2xl border border-gray-100 shadow-sm transition-all duration-300 hover:shadow-md hover:border-emerald-200 active:scale-[0.99]">
          <div className="w-10 h-10 rounded-xl bg-emerald-50 flex items-center justify-center shrink-0 group-hover:bg-emerald-100 transition-colors">
            <Database className="w-5 h-5 text-emerald-600" />
          </div>
          <div className="flex-1 text-left">
            <h3 className="text-sm font-semibold text-gray-800 group-hover:text-emerald-700 transition-colors">全球宠物粮黑名单</h3>
            <p className="text-[11px] text-gray-400 mt-0.5">157 条风险记录 · FDA / RASFF / 农业农村部</p>
          </div>
          <svg className="w-4 h-4 text-gray-300 group-hover:text-emerald-500 group-hover:translate-x-0.5 transition-all shrink-0" fill="none" viewBox="0 0 24 24" stroke="currentColor">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 5l7 7-7 7" />
          </svg>
        </div>
      </button>

      {/* Trust Badges - 信任背书 */}
      <div className="flex flex-wrap justify-center gap-3 mt-8 animate-fade-in-up" style={{ animationDelay: '200ms' }}>
        <TrustBadge icon={<Globe className="w-4 h-4" />} text="实时同步 FDA 记录" />
        <TrustBadge icon={<Shield className="w-4 h-4" />} text="覆盖欧盟 RASFF 库" />
        <TrustBadge icon={<FileCheck className="w-4 h-4" />} text="整合国内农业部数据" />
      </div>

      {/* Error Message */}
      {error && (
        <div className="mt-6 max-w-lg w-full animate-fade-in-up">
          <div className="flex items-center gap-3 bg-red-50 border border-red-200 rounded-xl px-5 py-4">
            <AlertTriangle className="w-5 h-5 text-red-500 shrink-0" />
            <p className="text-sm text-red-700">{error}</p>
          </div>
        </div>
      )}

      {/* Aha! Moment - 审计预演模块 */}
      <div className="mt-14 w-full max-w-lg animate-fade-in-up" style={{ animationDelay: '250ms' }}>
        <p className="text-center text-sm text-gray-400 mb-5">
          看看 AI 是如何审计的 <span className="text-gray-300">→</span>
        </p>
        <div className="bg-gray-50/60 rounded-2xl border border-gray-100 p-5 sm:p-6">
          {/* 桌面端横向 / 移动端纵向 */}
          <div className="flex flex-col sm:flex-row items-center gap-4 sm:gap-5">
            {/* 左侧 - 输入端：模拟成分表照片 */}
            <div className="flex flex-col items-center gap-2 shrink-0">
              <div className="w-28 h-20 sm:w-32 sm:h-22 rounded-xl bg-white border border-gray-200 shadow-sm overflow-hidden relative">
                {/* 模拟成分表内容 */}
                <div className="absolute inset-0 p-3 flex flex-col justify-center gap-1.5">
                  <div className="text-[8px] font-bold text-gray-400 uppercase tracking-wider">Ingredients</div>
                  <div className="space-y-1">
                    <div className="h-1 bg-gray-200 rounded-full w-full"></div>
                    <div className="h-1 bg-gray-150 rounded-full w-11/12"></div>
                    <div className="h-1 bg-gray-200 rounded-full w-10/12"></div>
                    <div className="h-1 bg-red-200 rounded-full w-8/12"></div>
                    <div className="h-1 bg-gray-150 rounded-full w-9/12"></div>
                  </div>
                </div>
                {/* 角标 */}
                <div className="absolute top-1.5 right-1.5 w-4 h-4 rounded-full bg-emerald-100 flex items-center justify-center">
                  <Camera className="w-2.5 h-2.5 text-emerald-500" />
                </div>
              </div>
              <span className="text-[10px] text-gray-400 font-medium">上传照片</span>
            </div>

            {/* 中间 - 过程端 */}
            <div className="flex flex-col items-center gap-1.5 py-1">
              <div className="w-8 h-8 rounded-full bg-gradient-to-br from-emerald-50 to-emerald-100 flex items-center justify-center">
                <Sparkles className="w-4 h-4 text-emerald-500" />
              </div>
              <span className="text-[10px] text-gray-400">AI 深度审计</span>
            </div>

            {/* 右侧 - 输出端：模拟分析卡片 */}
            <div className="flex flex-col items-center gap-2 shrink-0 w-full sm:w-auto">
              <div className="w-full sm:w-52 rounded-xl bg-white border border-red-100 shadow-sm overflow-hidden">
                {/* 卡片头部 - 红色风险条 */}
                <div className="bg-gradient-to-r from-red-50 to-red-100/80 px-4 py-2 border-b border-red-100">
                  <span className="inline-flex items-center gap-1 text-[10px] font-bold text-red-600 bg-red-100/80 px-2 py-0.5 rounded-md">
                    <AlertTriangle className="w-3 h-3" />
                    风险：高
                  </span>
                </div>
                {/* 卡片内容 */}
                <div className="px-4 py-3 space-y-2">
                  <p className="text-xs text-gray-700 leading-relaxed">
                    检测到含有 <span className="font-bold text-red-600">诱食剂</span>，不建议给幼猫食用
                  </p>
                  <div className="flex items-center gap-1">
                    <CheckCircle2 className="w-3 h-3 text-emerald-500" />
                    <span className="text-[10px] text-gray-400">基于 FDA 数据</span>
                  </div>
                </div>
              </div>
              <span className="text-[10px] text-gray-400 font-medium">安全报告</span>
            </div>
          </div>
        </div>
      </div>

      {/* Workflow Guide - 三步流程 */}
      <div className="mt-16 w-full max-w-lg animate-fade-in-up" style={{ animationDelay: '300ms' }}>
        <div className="flex items-center justify-center">
          <FlowStep 
            stepNumber={1}
            icon={<Camera className="w-6 h-6 text-emerald-600" />}
            title="拍照上传"
            description="拍摄宠物粮成分表"
          />
          <FlowConnector />
          <FlowStep 
            stepNumber={2}
            icon={<Sparkles className="w-6 h-6 text-emerald-600" />}
            title="AI 深度审计"
            description="智能识别风险成分"
          />
          <FlowConnector />
          <FlowStep 
            stepNumber={3}
            icon={<FileCheck className="w-6 h-6 text-emerald-600" />}
            title="获取安全报告"
            description="详细的成分分析结果"
          />
        </div>
      </div>

      {/* Footer hint */}
      <div className="mt-12 text-center animate-fade-in-up" style={{ animationDelay: '400ms' }}>
        <p className="text-xs text-gray-400 inline-flex items-center gap-1.5">
          <Lock className="w-3 h-3" />
          隐私保护：上传的图片仅用于实时 AI 分析，不会被存储或分享
        </p>
      </div>
    </div>
  );
}
