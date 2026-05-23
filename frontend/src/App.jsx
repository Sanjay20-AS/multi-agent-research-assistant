import React, { useState, useEffect } from 'react';
import TopicInput from './components/TopicInput';
import AgentProgress from './components/AgentProgress';
import ReportViewer from './components/ReportViewer';
import './App.css';

const API_BASE_URL = import.meta.env.VITE_API_URL || 'http://localhost:8080';

export default function App() {
  const [sessionId, setSessionId] = useState(null);
  const [topic, setTopic] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [result, setResult] = useState(null);
  const [status, setStatus] = useState(null);

  // Handle research submission
  const handleResearch = async (inputTopic) => {
    setTopic(inputTopic);
    setSessionId(null);
    setResult(null);
    setError(null);
    setStatus(null);
    setLoading(true);

    try {
      const response = await fetch(`${API_BASE_URL}/research`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({ topic: inputTopic }),
      });

      if (!response.ok) {
        throw new Error('Failed to start research');
      }

      const data = await response.json();
      setSessionId(data.session_id);
      setResult(data.result);
      setLoading(false);
    } catch (err) {
      setError(err.message || 'An error occurred');
      setLoading(false);
    }
  };

  // Poll status updates
  useEffect(() => {
    if (!sessionId || !loading) return;

    const pollInterval = setInterval(async () => {
      try {
        const response = await fetch(`${API_BASE_URL}/status/${sessionId}`);
        if (!response.ok) throw new Error('Failed to fetch status');

        const statusData = await response.json();
        setStatus(statusData);

        // Update result when completed
        if (statusData.result) {
          setResult(statusData.result);
          setLoading(false);
        }

        // Handle errors
        if (statusData.error) {
          setError(statusData.error);
          setLoading(false);
        }
      } catch (err) {
        console.error('Status poll error:', err);
      }
    }, 2000);

    return () => clearInterval(pollInterval);
  }, [sessionId, loading]);

  return (
    <div className="app">
      <div className="app-container">
        {!result ? (
          <>
            <TopicInput
              onSubmit={handleResearch}
              loading={loading}
              error={error}
              onRetry={() => {
                setError(null);
                setLoading(false);
              }}
            />
            {loading && status && (
              <AgentProgress status={status} />
            )}
          </>
        ) : (
          <>
            <button
              className="back-button"
              onClick={() => {
                setResult(null);
                setSessionId(null);
                setTopic('');
                setStatus(null);
              }}
            >
              ← New Research
            </button>
            <ReportViewer result={result} />
          </>
        )}
      </div>
    </div>
  );
}
