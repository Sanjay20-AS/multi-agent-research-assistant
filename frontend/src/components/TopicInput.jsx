import React, { useState } from 'react';
import './TopicInput.css';

export default function TopicInput({ onSubmit, loading, error, onRetry }) {
  const [topic, setTopic] = useState('');

  const handleSubmit = (e) => {
    e.preventDefault();
    if (topic.trim() && !loading) {
      onSubmit(topic.trim());
      setTopic('');
    }
  };

  const handleKeyDown = (e) => {
    if (e.key === 'Enter' && e.ctrlKey && !loading) {
      handleSubmit(e);
    }
  };

  return (
    <div className="topic-input-container">
      <h1 className="topic-input-title">Multi-Agent Research Assistant</h1>
      <p className="topic-input-subtitle">
        Enter any topic — our AI agents will research, verify, and report
      </p>

      {error && (
        <div className="error-state">
          <div className="error-message">
            <span className="error-icon">⚠️</span>
            <div>
              <p className="error-title">Research Failed</p>
              <p className="error-text">{error}</p>
            </div>
          </div>
          <button
            className="retry-button"
            onClick={onRetry}
          >
            Try Again
          </button>
        </div>
      )}

      <form onSubmit={handleSubmit} className="topic-input-form">
        <div className="input-wrapper">
          <input
            type="text"
            value={topic}
            onChange={(e) => setTopic(e.target.value)}
            onKeyDown={handleKeyDown}
            placeholder="e.g., Climate change effects on agriculture, AI in healthcare..."
            className="topic-input-field"
            disabled={loading}
            autoFocus
          />
          <button
            type="submit"
            className={`research-button ${loading ? 'loading' : ''}`}
            disabled={loading || !topic.trim()}
          >
            {loading ? (
              <>
                <span className="pulse-dot"></span>
                Researching...
              </>
            ) : (
              <>
                <span className="search-icon">🔍</span>
                Research
              </>
            )}
          </button>
        </div>
        <p className="input-hint">
          Ctrl + Enter to search
        </p>
      </form>
    </div>
  );
}
