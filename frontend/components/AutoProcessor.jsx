import React, { useState, useRef, useCallback } from 'react';

/**
 * LogPanel – CI/CD-style console output (black background, green text).
 * Automatically scrolls to the latest log entry.
 */
export function LogPanel({ logs }) {
  const bottomRef = useRef(null);

  React.useEffect(() => {
    if (bottomRef.current) {
      bottomRef.current.scrollIntoView({ behavior: 'smooth' });
    }
  }, [logs]);

  return (
    <div className="bg-black rounded-lg p-4 h-48 overflow-y-auto font-mono text-sm select-text">
      {logs.length === 0 && (
        <span className="text-gray-600">等待任务开始...</span>
      )}
      {logs.map((log, idx) => (
        <div key={idx} className="leading-6">
          <span className="text-gray-500">[{log.time}]</span>{' '}
          <span className="text-green-400">{log.message}</span>
        </div>
      ))}
      <div ref={bottomRef} />
    </div>
  );
}

/**
 * AutoProcessor – iterates through sentence data, rewrites heavy sentences
 * via /rewrite_heavy, auto-stops when heavy ratio drops below 5%, and
 * scrolls to the sentence currently being processed.
 *
 * Props:
 *   data     {Array}    – array of sentence objects
 *   setData  {Function} – React state setter for data
 */
export default function AutoProcessor({ data = [], setData }) {
  const [logs, setLogs] = useState([]);
  const [isRunning, setIsRunning] = useState(false);
  const sentenceRefs = useRef({});

  const addLog = useCallback((message) => {
    const time = new Date().toLocaleTimeString('zh-CN', { hour12: false });
    setLogs((prev) => [...prev, { time, message }]);
  }, []);

  const autoProcess = useCallback(async () => {
    if (isRunning) return;
    setIsRunning(true);
    setLogs([]);
    addLog('🚀 自动处理流程启动...');

    // Work on a local copy so we can read up-to-date values inside the loop
    let current = data.map((s) => ({ ...s }));

    for (let i = 0; i < current.length; i++) {
      // Re-calculate heavy ratio at the start of each iteration
      const heavyCount = current.filter((s) => s.level === 'heavy').length;
      const heavyRatio = current.length > 0 ? heavyCount / current.length : 0;

      if (heavyRatio < 0.05) {
        addLog(
          `✅ 已达到优化目标（heavy 比例: ${(heavyRatio * 100).toFixed(1)}%），自动停止`
        );
        break;
      }

      const sentence = current[i];
      if (sentence.level !== 'heavy') continue;

      // Scroll the DOM element for this sentence into view
      const el = sentenceRefs.current[sentence.id];
      if (el) {
        el.scrollIntoView({ behavior: 'smooth', block: 'center' });
      }

      addLog(
        `⚙️  正在优化句子 ID=${sentence.id}（相似度 ${
          sentence.similarity != null ? sentence.similarity : 'N/A'
        }）...`
      );

      try {
        const resp = await fetch('/rewrite_heavy', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ id: sentence.id, text: sentence.text }),
        });

        if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
        const result = await resp.json();

        // Update the local copy
        current = current.map((s) =>
          s.id === sentence.id
            ? {
                ...s,
                rewritten: result.rewritten,
                level: result.level ?? 'safe',
              }
            : s
        );

        // Propagate to React state so the UI re-renders
        setData([...current]);

        addLog(
          `✅ 句子 ID=${sentence.id} 改写完成：${
            result.rewritten ? result.rewritten.slice(0, 50) : ''
          }${result.rewritten && result.rewritten.length > 50 ? '...' : ''}`
        );
      } catch (err) {
        addLog(`❌ 句子 ID=${sentence.id} 改写失败：${err.message}`);
      }
    }

    const finalHeavy = current.filter((s) => s.level === 'heavy').length;
    const finalRatio = current.length > 0 ? finalHeavy / current.length : 0;
    addLog(
      `🏁 处理完毕。当前 heavy 比例: ${(finalRatio * 100).toFixed(1)}%（${finalHeavy} / ${current.length} 句）`
    );

    setIsRunning(false);
  }, [data, isRunning, addLog, setData]);

  // Level badge colour helper
  const levelClasses = (level) => {
    switch (level) {
      case 'heavy':
        return {
          card: 'border-red-400 bg-red-50',
          badge: 'bg-red-500 text-white',
        };
      case 'medium':
        return {
          card: 'border-yellow-400 bg-yellow-50',
          badge: 'bg-yellow-500 text-white',
        };
      default:
        return {
          card: 'border-green-400 bg-green-50',
          badge: 'bg-green-500 text-white',
        };
    }
  };

  return (
    <div className="space-y-4">
      {/* Controls */}
      <div className="flex items-center gap-3">
        <button
          onClick={autoProcess}
          disabled={isRunning || data.length === 0}
          className="px-4 py-2 bg-blue-600 text-white rounded-lg hover:bg-blue-700
                     disabled:opacity-50 disabled:cursor-not-allowed font-medium
                     transition-colors duration-150"
        >
          {isRunning ? '⚙️  处理中...' : '🚀 自动处理'}
        </button>
        {isRunning && (
          <span className="text-sm text-gray-500 animate-pulse">
            正在自动优化重度 AI 句子，请稍候...
          </span>
        )}
      </div>

      {/* Log panel */}
      <LogPanel logs={logs} />

      {/* Sentence list */}
      <div className="space-y-2">
        {data.map((sentence) => {
          const cls = levelClasses(sentence.level);
          return (
            <div
              key={sentence.id}
              ref={(el) => {
                sentenceRefs.current[sentence.id] = el;
              }}
              className={`p-3 rounded-lg border text-sm transition-all duration-300 ${cls.card}`}
            >
              {/* Header row */}
              <div className="flex items-center gap-2 mb-1 flex-wrap">
                <span
                  className={`text-xs font-bold px-2 py-0.5 rounded ${cls.badge}`}
                >
                  {(sentence.level ?? 'safe').toUpperCase()}
                </span>
                <span className="text-xs text-gray-500">ID = {sentence.id}</span>
                {sentence.similarity != null && (
                  <span className="text-xs text-gray-400">
                    相似度: {sentence.similarity}
                  </span>
                )}
              </div>

              {/* Original text */}
              <p className="text-gray-700">{sentence.text}</p>

              {/* Rewritten text (only shown when it differs from the original) */}
              {sentence.rewritten && sentence.rewritten !== sentence.text && (
                <p className="mt-1 text-blue-700 border-t border-blue-200 pt-1">
                  ↳ {sentence.rewritten}
                </p>
              )}
            </div>
          );
        })}
      </div>
    </div>
  );
}
