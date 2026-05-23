import React from 'react';
import './AgentProgress.css';

export default function AgentProgress({ status }) {
  const stages = [
    { key: 'searching', label: 'Searching Web', icon: '🔍' },
    { key: 'fetching', label: 'Fetching Pages', icon: '📄' },
    { key: 'fact_checking', label: 'Fact Checking', icon: '✓' },
    { key: 'exporting', label: 'Exporting Report', icon: '📊' },
  ];

  const getStageStatus = (stageKey) => {
    const currentStage = status?.current_stage?.toLowerCase() || '';
    const stageIndex = stages.findIndex(s => s.key === stageKey);
    const currentIndex = stages.findIndex(s => currentStage.includes(s.key));

    if (currentIndex > stageIndex) return 'done';
    if (currentIndex === stageIndex) return 'active';
    return 'pending';
  };

  return (
    <div className="agent-progress-container">
      <div className="progress-header">
        <h2 className="progress-title">Research in Progress</h2>
        <p className="progress-subtitle">
          {status?.current_stage || 'Initializing'}...
        </p>
      </div>

      <div className="stepper">
        {stages.map((stage, index) => {
          const stageStatus = getStageStatus(stage.key);

          return (
            <div key={stage.key} className="stepper-item">
              <div className={`stepper-step ${stageStatus}`}>
                {stageStatus === 'done' ? (
                  <span className="step-icon">✓</span>
                ) : (
                  <span className="step-icon">{stage.icon}</span>
                )}
              </div>

              <div className="step-content">
                <h3 className="step-label">{stage.label}</h3>
                {stageStatus === 'active' && (
                  <div className="step-indicator">
                    <div className="loading-dots">
                      <span></span>
                      <span></span>
                      <span></span>
                    </div>
                  </div>
                )}
                {stageStatus === 'done' && (
                  <p className="step-status">Completed</p>
                )}
                {stageStatus === 'pending' && (
                  <p className="step-status">Waiting...</p>
                )}
              </div>

              {index < stages.length - 1 && (
                <div className={`stepper-connector ${stageStatus === 'done' ? 'done' : ''}`}></div>
              )}
            </div>
          );
        })}
      </div>
    </div>
  );
}
