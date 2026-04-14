import Link from 'next/link';

export default function NotFound() {
  return (
    <div className="flex flex-col items-center justify-center min-h-screen px-4 bg-white">
      <div className="text-center animate-fade-in-up">
        <div className="text-8xl font-bold text-gray-100 mb-4">404</div>
        <h1 className="text-xl font-semibold text-gray-800 mb-2">页面不存在</h1>
        <p className="text-sm text-gray-400 mb-8 max-w-xs">
          您访问的页面可能已被移动或删除
        </p>
        <Link
          href="/"
          className="inline-flex items-center gap-2 px-6 py-3 bg-[#1A1A2E] text-white text-sm font-medium rounded-xl hover:bg-[#1A1A2E]/80 transition-colors"
        >
          <svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M10 19l-7-7m0 0l7-7m-7 7h18" />
          </svg>
          返回首页
        </Link>
      </div>
    </div>
  );
}
