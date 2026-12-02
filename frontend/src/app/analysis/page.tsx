'use client';

import { useState } from 'react';

export default function AnalysisPage() {
  const [loading, setLoading] = useState(false);
  const [runs, setRuns] = useState<any[]>([]);
  const [context, setContext] = useState<any>(null);

  const loadRuns = async () => {
    setLoading(true);
    try {
      const res = await fetch('/api/analysis/runs');
      const data = await res.json();
      setRuns(data.runs || []);
    } catch (error) {
      console.error('Failed to load runs:', error);
    } finally {
      setLoading(false);
    }
  };

  const loadContext = async () => {
    try {
      const res = await fetch('/api/analysis/context');
      const data = await res.json();
      setContext(data);
    } catch (error) {
      console.error('Failed to load context:', error);
    }
  };

  const startRun = async () => {
    setLoading(true);
    try {
      const res = await fetch('/api/analysis/runs', { method: 'POST' });
      const data = await res.json();
      alert(`Run queued: ${data.task_id}`);
      loadRuns();
    } catch (error) {
      alert(`Error: ${error}`);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="p-6 max-w-6xl">
      <h1 className="text-3xl font-bold mb-6">Analysis Phase</h1>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-6 mb-8">
        <div className="bg-white dark:bg-gray-800 p-4 rounded-lg border border-gray-200 dark:border-gray-700">
          <h2 className="text-lg font-semibold mb-4">Analysis Runs</h2>
          <button
            onClick={() => { loadContext(); loadRuns(); }}
            disabled={loading}
            className="px-4 py-2 bg-blue-600 text-white rounded hover:bg-blue-700 disabled:opacity-50 mr-2"
          >
            {loading ? 'Loading...' : 'Refresh'}
          </button>
          <button
            onClick={startRun}
            disabled={loading}
            className="px-4 py-2 bg-green-600 text-white rounded hover:bg-green-700 disabled:opacity-50"
          >
            {loading ? 'Starting...' : 'Start Run'}
          </button>
          <div className="mt-4 text-sm text-gray-600 dark:text-gray-400">
            Total runs: {runs.length}
          </div>
        </div>

        <div className="bg-white dark:bg-gray-800 p-4 rounded-lg border border-gray-200 dark:border-gray-700">
          <h2 className="text-lg font-semibold mb-4">Analysis Context</h2>
          {context && (
            <div className="text-sm space-y-2">
              <div>Build Phase: {context.build_phase}</div>
              <div>Roster Keywords: {context.active_roster?.length || 0}</div>
              <div>Priority Keywords: {context.priority_keywords?.length || 0}</div>
            </div>
          )}
          {!context && (
            <button
              onClick={loadContext}
              className="px-4 py-2 bg-gray-600 text-white rounded hover:bg-gray-700 text-sm"
            >
              Load Context
            </button>
          )}
        </div>
      </div>

      {runs.length > 0 && (
        <div className="bg-white dark:bg-gray-800 p-4 rounded-lg border border-gray-200 dark:border-gray-700">
          <h2 className="text-lg font-semibold mb-4">Recent Runs</h2>
          <div className="space-y-3">
            {runs.map((run) => (
              <div key={run.id} className="p-3 bg-gray-50 dark:bg-gray-700 rounded">
                <div className="flex justify-between items-start">
                  <div>
                    <div className="font-medium">{run.summary || 'Run ' + run.id.slice(0, 8)}</div>
                    <div className="text-xs text-gray-500 dark:text-gray-400">
                      Status: <span className={run.status === 'completed' ? 'text-green-600' : 'text-blue-600'}>{run.status}</span>
                    </div>
                  </div>
                  <div className="text-xs text-right">
                    <div>Keywords: {run.keyword_count}</div>
                    <div>High revenue: {run.high_revenue_count}</div>
                    <div>Needs review: {run.requires_review_count}</div>
                  </div>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
