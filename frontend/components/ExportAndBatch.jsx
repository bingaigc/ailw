import React, { useState, useRef } from 'react';

/**
 * ExportAndBatch – two-section component:
 *   1. Export a PDF report for the current sentence data.
 *   2. Batch-upload multiple .docx files for pipeline processing.
 *
 * Props:
 *   data {Array} – array of sentence objects (used for PDF export)
 */
export default function ExportAndBatch({ data = [] }) {
  // ── PDF export state ────────────────────────────────────────────────────────
  const [isExporting, setIsExporting] = useState(false);
  const [exportError, setExportError] = useState(null);

  // ── Batch upload state ──────────────────────────────────────────────────────
  const [isUploading, setIsUploading] = useState(false);
  const [batchResults, setBatchResults] = useState(null);
  const [batchError, setBatchError] = useState(null);

  const fileInputRef = useRef(null);

  // ── PDF export ──────────────────────────────────────────────────────────────
  const exportPdf = async () => {
    setIsExporting(true);
    setExportError(null);

    try {
      const resp = await fetch('/export_pdf', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ sentences: data }),
      });

      if (!resp.ok) {
        const msg = await resp.text().catch(() => `HTTP ${resp.status}`);
        throw new Error(msg);
      }

      const blob = await resp.blob();
      const url = URL.createObjectURL(blob);
      const anchor = document.createElement('a');
      anchor.href = url;
      anchor.download = 'report.pdf';
      document.body.appendChild(anchor);
      anchor.click();
      anchor.remove();
      URL.revokeObjectURL(url);
    } catch (err) {
      setExportError(`导出失败: ${err.message}`);
    } finally {
      setIsExporting(false);
    }
  };

  // ── Batch upload ────────────────────────────────────────────────────────────
  const batchUpload = async (e) => {
    e.preventDefault();

    const files = fileInputRef.current?.files;
    if (!files || files.length === 0) {
      setBatchError('请先选择至少一个 .docx 文件。');
      return;
    }

    setIsUploading(true);
    setBatchError(null);
    setBatchResults(null);

    const formData = new FormData();
    for (const file of files) {
      formData.append('files', file);
    }

    try {
      const resp = await fetch('/batch_process', {
        method: 'POST',
        body: formData,
      });

      if (!resp.ok) {
        const msg = await resp.text().catch(() => `HTTP ${resp.status}`);
        throw new Error(msg);
      }

      const result = await resp.json();
      setBatchResults(result);
    } catch (err) {
      setBatchError(`批量处理失败: ${err.message}`);
    } finally {
      setIsUploading(false);
    }
  };

  // ── Score badge colour ──────────────────────────────────────────────────────
  const scoreColor = (score) => {
    if (score >= 80) return 'text-green-600';
    if (score >= 60) return 'text-yellow-600';
    return 'text-red-600';
  };

  // ── Spinner SVG ─────────────────────────────────────────────────────────────
  const Spinner = () => (
    <svg
      className="animate-spin h-4 w-4"
      viewBox="0 0 24 24"
      fill="none"
      aria-hidden="true"
    >
      <circle
        className="opacity-25"
        cx="12"
        cy="12"
        r="10"
        stroke="currentColor"
        strokeWidth="4"
      />
      <path
        className="opacity-75"
        fill="currentColor"
        d="M4 12a8 8 0 018-8v8H4z"
      />
    </svg>
  );

  return (
    <div className="space-y-6">
      {/* ── Section 1: Export PDF ─────────────────────────────────────────── */}
      <div className="bg-white rounded-xl border border-gray-200 p-5 shadow-sm">
        <h2 className="text-lg font-semibold text-gray-800 mb-1">
          📄 导出检测报告
        </h2>
        <p className="text-sm text-gray-500 mb-4">
          生成包含总体概览、分布图表与改写对比的 PDF 报告（Turnitin 风格）。
        </p>

        <button
          onClick={exportPdf}
          disabled={isExporting || data.length === 0}
          className="inline-flex items-center gap-2 px-5 py-2 bg-indigo-600 text-white
                     rounded-lg hover:bg-indigo-700 disabled:opacity-50
                     disabled:cursor-not-allowed font-medium transition-colors duration-150"
        >
          {isExporting ? (
            <>
              <Spinner />
              生成中...
            </>
          ) : (
            '⬇️  导出 PDF 报告'
          )}
        </button>

        {exportError && (
          <p className="mt-3 text-sm text-red-600">{exportError}</p>
        )}
      </div>

      {/* ── Section 2: Batch Upload ───────────────────────────────────────── */}
      <div className="bg-white rounded-xl border border-gray-200 p-5 shadow-sm">
        <h2 className="text-lg font-semibold text-gray-800 mb-1">
          📂 批量文档处理
        </h2>
        <p className="text-sm text-gray-500 mb-4">
          上传多个 .docx 文件，系统将自动运行检测 Pipeline 并汇总结果。
        </p>

        <form onSubmit={batchUpload} className="space-y-4">
          <input
            ref={fileInputRef}
            type="file"
            multiple
            accept=".docx"
            className="block w-full text-sm text-gray-700
                       file:mr-4 file:py-2 file:px-4
                       file:rounded-lg file:border-0
                       file:text-sm file:font-semibold
                       file:bg-indigo-50 file:text-indigo-700
                       hover:file:bg-indigo-100"
          />
          <button
            type="submit"
            disabled={isUploading}
            className="inline-flex items-center gap-2 px-5 py-2 bg-green-600 text-white
                       rounded-lg hover:bg-green-700 disabled:opacity-50
                       disabled:cursor-not-allowed font-medium transition-colors duration-150"
          >
            {isUploading ? (
              <>
                <Spinner />
                处理中...
              </>
            ) : (
              '🚀 开始批量处理'
            )}
          </button>
        </form>

        {/* Error */}
        {batchError && (
          <div className="mt-4 p-3 bg-red-50 border border-red-300 rounded-lg text-red-700 text-sm">
            ❌ {batchError}
          </div>
        )}

        {/* Results */}
        {batchResults && (
          <div className="mt-5 space-y-3">
            <h3 className="font-semibold text-gray-700">处理结果：</h3>
            {batchResults.results?.length === 0 && (
              <p className="text-sm text-gray-400">无结果返回。</p>
            )}
            {batchResults.results?.map((r, idx) => (
              <div
                key={idx}
                className="p-3 bg-gray-50 border border-gray-200 rounded-lg text-sm"
              >
                {r.error ? (
                  <div>
                    <span className="font-medium text-gray-800">📄 {r.filename}</span>
                    <span className="ml-2 text-red-500 text-xs">错误: {r.error}</span>
                  </div>
                ) : (
                  <>
                    <div className="font-medium text-gray-800 mb-1.5">
                      📄 {r.filename}
                    </div>
                    <div className="flex flex-wrap gap-x-4 gap-y-1 text-xs">
                      <span className="text-gray-500">总句数: {r.total}</span>
                      <span className="text-red-600 font-medium">
                        Heavy: {r.heavy}
                      </span>
                      <span className="text-yellow-600 font-medium">
                        Medium: {r.medium}
                      </span>
                      <span className="text-green-600 font-medium">
                        Safe: {r.safe}
                      </span>
                      <span
                        className={`font-bold ${scoreColor(r.score)}`}
                      >
                        综合评分: {r.score} / 100
                      </span>
                    </div>
                  </>
                )}
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
