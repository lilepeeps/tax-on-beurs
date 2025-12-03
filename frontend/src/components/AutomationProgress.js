/**
 * AutomationProgress Component
 * 
 * React component for displaying real-time automation progress, action status,
 * and session metrics with WebSocket integration. Provides detailed visibility
 * into automation execution with live updates.
 * 
 * Features:
 * - Real-time progress visualization with animated indicators
 * - Live action status with step-by-step progress tracking
 * - Session metrics display (timing, success rates, errors)
 * - WebSocket integration for live updates
 * - Transaction-specific progress tracking
 * - Form field completion status
 * - Error and warning notifications
 * - Performance metrics and analytics
 * - Exportable progress reports
 * 
 * Props:
 * - sessionId: Automation session ID to track
 * - showDetails: Whether to show detailed progress information
 * - onActionClick: Callback for action item clicks (for debugging)
 * - onExport: Callback for exporting progress data
 * - websocketUrl: WebSocket endpoint URL
 * - refreshInterval: Progress refresh interval (milliseconds)
 * 
 * Usage:
 *   <AutomationProgress 
 *     sessionId="session_123"
 *     showDetails={true}
 *     onActionClick={handleActionClick}
 *     onExport={handleExport}
 *     websocketUrl="ws://localhost:5000/automation"
 *   />
 */

import React, { useState, useEffect, useCallback, useRef } from 'react';
import './AutomationProgress.css';

// Progress message types
const PROGRESS_MESSAGE_TYPES = {
  PROGRESS_UPDATE: 'progress_update',
  STATUS_CHANGE: 'status_change',
  ACTION_COMPLETE: 'action_complete',
  ELEMENT_FOUND: 'element_found',
  ELEMENT_INTERACTION: 'element_interaction',
  FORM_FIELD_FILLED: 'form_field_filled',
  PAGE_NAVIGATION: 'page_navigation',
  ERROR_OCCURRED: 'error_occurred',
  WARNING_ISSUED: 'warning_issued',
  RETRY_ATTEMPT: 'retry_attempt'
};

// Action status types
const ACTION_STATUS = {
  PENDING: 'pending',
  IN_PROGRESS: 'in_progress',
  COMPLETED: 'completed',
  FAILED: 'failed',
  SKIPPED: 'skipped',
  RETRYING: 'retrying'
};

// Default metrics structure
const DEFAULT_METRICS = {
  totalActions: 0,
  completedActions: 0,
  failedActions: 0,
  skippedActions: 0,
  retriedActions: 0,
  duration: 0,
  averageActionTime: 0,
  successRate: 0,
  errorsOccurred: 0,
  warningsIssued: 0,
  transactionsProcessed: 0,
  fieldsCompleted: 0,
  fieldsTotal: 0,
  pageNavigations: 0
};

const AutomationProgress = ({
  sessionId,
  showDetails = true,
  onActionClick = () => {},
  onExport = null,
  websocketUrl = null,
  refreshInterval = 1000
}) => {
  // Progress state
  const [isConnected, setIsConnected] = useState(false);
  const [overallProgress, setOverallProgress] = useState(0);
  const [currentPhase, setCurrentPhase] = useState('');
  const [currentAction, setCurrentAction] = useState('');
  const [sessionMetrics, setSessionMetrics] = useState(DEFAULT_METRICS);
  const [actionHistory, setActionHistory] = useState([]);
  const [progressHistory, setProgressHistory] = useState([]);
  const [errorLog, setErrorLog] = useState([]);
  const [warningLog, setWarningLog] = useState([]);
  
  // UI state
  const [expandedActions, setExpandedActions] = useState(new Set());
  const [showErrorDetails, setShowErrorDetails] = useState(false);
  const [showMetricsDetails, setShowMetricsDetails] = useState(false);
  const [selectedTab, setSelectedTab] = useState('progress'); // progress, actions, metrics, logs
  const [autoScroll, setAutoScroll] = useState(true);
  
  // WebSocket and refs
  const wsRef = useRef(null);
  const actionListRef = useRef(null);
  const lastUpdateTime = useRef(new Date());
  const progressUpdateInterval = useRef(null);

  // Initialize WebSocket connection
  useEffect(() => {
    if (websocketUrl && sessionId) {
      connectWebSocket();
      startProgressUpdates();
    }
    
    return () => {
      cleanupWebSocket();
      stopProgressUpdates();
    };
  }, [websocketUrl, sessionId]);

  // Auto-scroll to latest action
  useEffect(() => {
    if (autoScroll && actionListRef.current) {
      actionListRef.current.scrollTop = actionListRef.current.scrollHeight;
    }
  }, [actionHistory, autoScroll]);

  // WebSocket connection management
  const connectWebSocket = useCallback(() => {
    try {
      if (wsRef.current?.readyState === WebSocket.OPEN) {
        return;
      }

      const wsUrl = `${websocketUrl}?session_id=${sessionId}`;
      wsRef.current = new WebSocket(wsUrl);

      wsRef.current.onopen = () => {
        console.log('AutomationProgress: WebSocket connected');
        setIsConnected(true);
      };

      wsRef.current.onmessage = (event) => {
        try {
          const message = JSON.parse(event.data);
          handleWebSocketMessage(message);
        } catch (error) {
          console.error('Error parsing WebSocket message:', error);
        }
      };

      wsRef.current.onerror = (error) => {
        console.error('AutomationProgress: WebSocket error:', error);
        setIsConnected(false);
      };

      wsRef.current.onclose = () => {
        console.log('AutomationProgress: WebSocket connection closed');
        setIsConnected(false);
      };

    } catch (error) {
      console.error('Error creating WebSocket connection:', error);
      setIsConnected(false);
    }
  }, [websocketUrl, sessionId]);

  const cleanupWebSocket = useCallback(() => {
    if (wsRef.current) {
      wsRef.current.close();
      wsRef.current = null;
    }
    setIsConnected(false);
  }, []);

  // Progress update timer
  const startProgressUpdates = () => {
    progressUpdateInterval.current = setInterval(() => {
      updateDuration();
    }, refreshInterval);
  };

  const stopProgressUpdates = () => {
    if (progressUpdateInterval.current) {
      clearInterval(progressUpdateInterval.current);
      progressUpdateInterval.current = null;
    }
  };

  const updateDuration = () => {
    setSessionMetrics(prev => ({
      ...prev,
      duration: Date.now() - lastUpdateTime.current.getTime()
    }));
  };

  // Handle incoming WebSocket messages
  const handleWebSocketMessage = useCallback((message) => {
    const { message_type, data, timestamp } = message;
    const messageTime = new Date(timestamp);
    
    lastUpdateTime.current = messageTime;

    switch (message_type) {
      case PROGRESS_MESSAGE_TYPES.PROGRESS_UPDATE:
        handleProgressUpdate(data, messageTime);
        break;

      case PROGRESS_MESSAGE_TYPES.STATUS_CHANGE:
        handleStatusChange(data, messageTime);
        break;

      case PROGRESS_MESSAGE_TYPES.ACTION_COMPLETE:
        handleActionComplete(data, messageTime);
        break;

      case PROGRESS_MESSAGE_TYPES.ELEMENT_FOUND:
        handleElementAction(data, messageTime, 'element_found');
        break;

      case PROGRESS_MESSAGE_TYPES.ELEMENT_INTERACTION:
        handleElementAction(data, messageTime, 'element_interaction');
        break;

      case PROGRESS_MESSAGE_TYPES.FORM_FIELD_FILLED:
        handleFormFieldFilled(data, messageTime);
        break;

      case PROGRESS_MESSAGE_TYPES.PAGE_NAVIGATION:
        handlePageNavigation(data, messageTime);
        break;

      case PROGRESS_MESSAGE_TYPES.ERROR_OCCURRED:
        handleError(data, messageTime);
        break;

      case PROGRESS_MESSAGE_TYPES.WARNING_ISSUED:
        handleWarning(data, messageTime);
        break;

      case PROGRESS_MESSAGE_TYPES.RETRY_ATTEMPT:
        handleRetryAttempt(data, messageTime);
        break;

      default:
        console.log('Unknown progress message type:', message_type);
    }
  }, []);

  // Progress update handlers
  const handleProgressUpdate = (data, timestamp) => {
    setOverallProgress(data.progress || 0);
    setCurrentPhase(data.phase || '');
    setCurrentAction(data.action || '');
    
    if (data.metrics) {
      setSessionMetrics(prev => ({ ...prev, ...data.metrics }));
    }

    // Store progress history point
    setProgressHistory(prev => [
      ...prev.slice(-99), // Keep last 100 points
      {
        timestamp,
        progress: data.progress || 0,
        phase: data.phase || '',
        action: data.action || ''
      }
    ]);
  };

  const handleStatusChange = (data, timestamp) => {
    setCurrentPhase(data.status || '');
    
    addActionToHistory({
      id: `status_${Date.now()}`,
      type: 'status_change',
      description: `Status changed to: ${data.status}`,
      status: ACTION_STATUS.COMPLETED,
      timestamp,
      details: data
    });
  };

  const handleActionComplete = (data, timestamp) => {
    const actionId = data.action_id || `action_${Date.now()}`;
    
    updateActionInHistory(actionId, {
      status: data.success ? ACTION_STATUS.COMPLETED : ACTION_STATUS.FAILED,
      endTime: timestamp,
      duration: data.duration,
      result: data.result,
      error: data.error
    });

    // Update metrics
    setSessionMetrics(prev => ({
      ...prev,
      completedActions: prev.completedActions + (data.success ? 1 : 0),
      failedActions: prev.failedActions + (data.success ? 0 : 1),
      averageActionTime: calculateAverageActionTime()
    }));
  };

  const handleElementAction = (data, timestamp, actionType) => {
    addActionToHistory({
      id: data.action_id || `element_${Date.now()}`,
      type: actionType,
      description: `${actionType.replace('_', ' ').toUpperCase()}: ${data.element_type || 'element'} - ${data.selector || 'unknown selector'}`,
      status: ACTION_STATUS.IN_PROGRESS,
      timestamp,
      details: {
        elementType: data.element_type,
        selector: data.selector,
        xpath: data.xpath,
        text: data.text,
        attributes: data.attributes
      }
    });
  };

  const handleFormFieldFilled = (data, timestamp) => {
    addActionToHistory({
      id: data.action_id || `field_${Date.now()}`,
      type: 'form_field_filled',
      description: `Field filled: ${data.field_name} = "${data.field_value || ''}"`,
      status: data.success ? ACTION_STATUS.COMPLETED : ACTION_STATUS.FAILED,
      timestamp,
      details: {
        fieldName: data.field_name,
        fieldValue: data.field_value,
        fieldType: data.field_type,
        validation: data.validation,
        selector: data.selector
      }
    });

    // Update field metrics
    setSessionMetrics(prev => ({
      ...prev,
      fieldsCompleted: prev.fieldsCompleted + (data.success ? 1 : 0),
      fieldsTotal: Math.max(prev.fieldsTotal, data.field_index || 0)
    }));
  };

  const handlePageNavigation = (data, timestamp) => {
    addActionToHistory({
      id: data.action_id || `nav_${Date.now()}`,
      type: 'page_navigation',
      description: `Navigation: ${data.from_url || 'unknown'} → ${data.to_url || 'unknown'}`,
      status: ACTION_STATUS.COMPLETED,
      timestamp,
      details: {
        fromUrl: data.from_url,
        toUrl: data.to_url,
        method: data.method,
        duration: data.duration
      }
    });

    setSessionMetrics(prev => ({
      ...prev,
      pageNavigations: prev.pageNavigations + 1
    }));
  };

  const handleError = (data, timestamp) => {
    const error = {
      id: `error_${Date.now()}`,
      timestamp,
      message: data.error || 'Unknown error',
      type: data.error_type || 'general',
      severity: data.severity || 'error',
      context: data.context,
      actionId: data.action_id,
      recovery: data.recovery_suggestion
    };

    setErrorLog(prev => [error, ...prev.slice(0, 99)]); // Keep last 100 errors
    
    setSessionMetrics(prev => ({
      ...prev,
      errorsOccurred: prev.errorsOccurred + 1
    }));

    // Update related action if exists
    if (data.action_id) {
      updateActionInHistory(data.action_id, {
        status: ACTION_STATUS.FAILED,
        error: data.error
      });
    }
  };

  const handleWarning = (data, timestamp) => {
    const warning = {
      id: `warning_${Date.now()}`,
      timestamp,
      message: data.warning || 'Unknown warning',
      type: data.warning_type || 'general',
      context: data.context,
      actionId: data.action_id
    };

    setWarningLog(prev => [warning, ...prev.slice(0, 99)]); // Keep last 100 warnings
    
    setSessionMetrics(prev => ({
      ...prev,
      warningsIssued: prev.warningsIssued + 1
    }));
  };

  const handleRetryAttempt = (data, timestamp) => {
    addActionToHistory({
      id: `retry_${Date.now()}`,
      type: 'retry_attempt',
      description: `Retry attempt ${data.attempt_number || 1} for: ${data.original_action || 'unknown action'}`,
      status: ACTION_STATUS.RETRYING,
      timestamp,
      details: {
        originalActionId: data.action_id,
        attemptNumber: data.attempt_number,
        maxAttempts: data.max_attempts,
        reason: data.reason
      }
    });

    setSessionMetrics(prev => ({
      ...prev,
      retriedActions: prev.retriedActions + 1
    }));
  };

  // Action history management
  const addActionToHistory = (action) => {
    setActionHistory(prev => [
      ...prev.slice(-199), // Keep last 200 actions
      {
        ...action,
        startTime: action.timestamp,
        duration: 0
      }
    ]);
  };

  const updateActionInHistory = (actionId, updates) => {
    setActionHistory(prev => 
      prev.map(action => 
        action.id === actionId 
          ? { ...action, ...updates }
          : action
      )
    );
  };

  // Utility functions
  const calculateAverageActionTime = () => {
    const completedActions = actionHistory.filter(
      action => action.status === ACTION_STATUS.COMPLETED && action.duration
    );
    
    if (completedActions.length === 0) return 0;
    
    const totalTime = completedActions.reduce((sum, action) => sum + (action.duration || 0), 0);
    return Math.round(totalTime / completedActions.length);
  };

  const calculateSuccessRate = () => {
    const total = sessionMetrics.completedActions + sessionMetrics.failedActions;
    return total > 0 ? Math.round((sessionMetrics.completedActions / total) * 100) : 0;
  };

  const formatDuration = (ms) => {
    if (!ms) return '0s';
    
    const seconds = Math.floor(ms / 1000);
    const minutes = Math.floor(seconds / 60);
    const hours = Math.floor(minutes / 60);
    
    if (hours > 0) {
      return `${hours}h ${minutes % 60}m ${seconds % 60}s`;
    } else if (minutes > 0) {
      return `${minutes}m ${seconds % 60}s`;
    } else {
      return `${seconds}s`;
    }
  };

  const formatTimestamp = (timestamp) => {
    return new Date(timestamp).toLocaleTimeString();
  };

  const getActionStatusColor = (status) => {
    switch (status) {
      case ACTION_STATUS.COMPLETED: return '#28a745';
      case ACTION_STATUS.FAILED: return '#dc3545';
      case ACTION_STATUS.IN_PROGRESS: return '#007bff';
      case ACTION_STATUS.RETRYING: return '#ffc107';
      case ACTION_STATUS.SKIPPED: return '#6c757d';
      default: return '#6c757d';
    }
  };

  const getActionStatusIcon = (status) => {
    switch (status) {
      case ACTION_STATUS.COMPLETED: return '✅';
      case ACTION_STATUS.FAILED: return '❌';
      case ACTION_STATUS.IN_PROGRESS: return '🔄';
      case ACTION_STATUS.RETRYING: return '🔁';
      case ACTION_STATUS.SKIPPED: return '⏭️';
      default: return '⏳';
    }
  };

  // Event handlers
  const toggleActionExpanded = (actionId) => {
    setExpandedActions(prev => {
      const newSet = new Set(prev);
      if (newSet.has(actionId)) {
        newSet.delete(actionId);
      } else {
        newSet.add(actionId);
      }
      return newSet;
    });
  };

  const handleExportData = () => {
    if (onExport) {
      const exportData = {
        sessionId,
        timestamp: new Date().toISOString(),
        metrics: sessionMetrics,
        progress: overallProgress,
        actions: actionHistory,
        errors: errorLog,
        warnings: warningLog,
        progressHistory
      };
      onExport(exportData);
    }
  };

  // Tab content components
  const renderProgressTab = () => (
    <div className="progress-tab">
      <div className="progress-overview">
        <div className="progress-circle">
          <svg width="120" height="120" className="progress-ring">
            <circle
              cx="60"
              cy="60"
              r="50"
              fill="none"
              stroke="#e9ecef"
              strokeWidth="8"
            />
            <circle
              cx="60"
              cy="60"
              r="50"
              fill="none"
              stroke="#007bff"
              strokeWidth="8"
              strokeDasharray={`${2 * Math.PI * 50}`}
              strokeDashoffset={`${2 * Math.PI * 50 * (1 - overallProgress / 100)}`}
              transform="rotate(-90 60 60)"
              className="progress-ring-fill"
            />
          </svg>
          <div className="progress-text">
            <span className="progress-percentage">{overallProgress.toFixed(1)}%</span>
            <span className="progress-label">Complete</span>
          </div>
        </div>
        
        <div className="progress-details">
          <div className="progress-info">
            <div className="info-item">
              <span className="info-label">Current Phase:</span>
              <span className="info-value">{currentPhase || 'Idle'}</span>
            </div>
            <div className="info-item">
              <span className="info-label">Current Action:</span>
              <span className="info-value">{currentAction || 'None'}</span>
            </div>
            <div className="info-item">
              <span className="info-label">Duration:</span>
              <span className="info-value">{formatDuration(sessionMetrics.duration)}</span>
            </div>
            <div className="info-item">
              <span className="info-label">Success Rate:</span>
              <span className="info-value">{calculateSuccessRate()}%</span>
            </div>
          </div>
        </div>
      </div>

      <div className="field-progress">
        <h4>Form Field Progress</h4>
        <div className="field-progress-bar">
          <div 
            className="field-progress-fill"
            style={{ width: `${sessionMetrics.fieldsTotal > 0 ? (sessionMetrics.fieldsCompleted / sessionMetrics.fieldsTotal) * 100 : 0}%` }}
          />
        </div>
        <div className="field-progress-text">
          {sessionMetrics.fieldsCompleted} / {sessionMetrics.fieldsTotal} fields completed
        </div>
      </div>
    </div>
  );

  const renderActionsTab = () => (
    <div className="actions-tab">
      <div className="actions-header">
        <h4>Action History ({actionHistory.length})</h4>
        <div className="actions-controls">
          <label className="auto-scroll-label">
            <input
              type="checkbox"
              checked={autoScroll}
              onChange={(e) => setAutoScroll(e.target.checked)}
            />
            Auto-scroll
          </label>
        </div>
      </div>
      
      <div className="actions-list" ref={actionListRef}>
        {actionHistory.length === 0 ? (
          <div className="no-actions">No actions recorded yet</div>
        ) : (
          actionHistory.map(action => (
            <div
              key={action.id}
              className={`action-item ${expandedActions.has(action.id) ? 'expanded' : ''}`}
              onClick={() => {
                toggleActionExpanded(action.id);
                onActionClick(action);
              }}
            >
              <div className="action-header">
                <span className="action-icon">
                  {getActionStatusIcon(action.status)}
                </span>
                <div className="action-main">
                  <div className="action-description">{action.description}</div>
                  <div className="action-meta">
                    <span className="action-time">{formatTimestamp(action.timestamp)}</span>
                    {action.duration && (
                      <span className="action-duration">({action.duration}ms)</span>
                    )}
                    <span 
                      className="action-status"
                      style={{ color: getActionStatusColor(action.status) }}
                    >
                      {action.status}
                    </span>
                  </div>
                </div>
                <div className="action-toggle">
                  {expandedActions.has(action.id) ? '▼' : '▶'}
                </div>
              </div>
              
              {expandedActions.has(action.id) && action.details && (
                <div className="action-details">
                  <pre>{JSON.stringify(action.details, null, 2)}</pre>
                </div>
              )}
              
              {action.error && (
                <div className="action-error">
                  <strong>Error:</strong> {action.error}
                </div>
              )}
            </div>
          ))
        )}
      </div>
    </div>
  );

  const renderMetricsTab = () => (
    <div className="metrics-tab">
      <div className="metrics-grid">
        <div className="metric-card">
          <div className="metric-header">
            <h4>Actions</h4>
          </div>
          <div className="metric-content">
            <div className="metric-item">
              <span className="metric-label">Total:</span>
              <span className="metric-value">{sessionMetrics.totalActions}</span>
            </div>
            <div className="metric-item">
              <span className="metric-label">Completed:</span>
              <span className="metric-value success">{sessionMetrics.completedActions}</span>
            </div>
            <div className="metric-item">
              <span className="metric-label">Failed:</span>
              <span className="metric-value error">{sessionMetrics.failedActions}</span>
            </div>
            <div className="metric-item">
              <span className="metric-label">Retried:</span>
              <span className="metric-value warning">{sessionMetrics.retriedActions}</span>
            </div>
          </div>
        </div>

        <div className="metric-card">
          <div className="metric-header">
            <h4>Performance</h4>
          </div>
          <div className="metric-content">
            <div className="metric-item">
              <span className="metric-label">Duration:</span>
              <span className="metric-value">{formatDuration(sessionMetrics.duration)}</span>
            </div>
            <div className="metric-item">
              <span className="metric-label">Avg Action Time:</span>
              <span className="metric-value">{sessionMetrics.averageActionTime}ms</span>
            </div>
            <div className="metric-item">
              <span className="metric-label">Success Rate:</span>
              <span className="metric-value">{calculateSuccessRate()}%</span>
            </div>
            <div className="metric-item">
              <span className="metric-label">Page Navigations:</span>
              <span className="metric-value">{sessionMetrics.pageNavigations}</span>
            </div>
          </div>
        </div>

        <div className="metric-card">
          <div className="metric-header">
            <h4>Issues</h4>
          </div>
          <div className="metric-content">
            <div className="metric-item">
              <span className="metric-label">Errors:</span>
              <span className="metric-value error">{sessionMetrics.errorsOccurred}</span>
            </div>
            <div className="metric-item">
              <span className="metric-label">Warnings:</span>
              <span className="metric-value warning">{sessionMetrics.warningsIssued}</span>
            </div>
          </div>
        </div>
      </div>
    </div>
  );

  const renderLogsTab = () => (
    <div className="logs-tab">
      <div className="logs-section">
        <h4>Errors ({errorLog.length})</h4>
        <div className="log-list">
          {errorLog.length === 0 ? (
            <div className="no-logs">No errors recorded</div>
          ) : (
            errorLog.map(error => (
              <div key={error.id} className="log-item error-log">
                <div className="log-header">
                  <span className="log-icon">❌</span>
                  <span className="log-time">{formatTimestamp(error.timestamp)}</span>
                  <span className="log-type">{error.type}</span>
                </div>
                <div className="log-message">{error.message}</div>
                {error.recovery && (
                  <div className="log-recovery">
                    <strong>Suggestion:</strong> {error.recovery}
                  </div>
                )}
              </div>
            ))
          )}
        </div>
      </div>

      <div className="logs-section">
        <h4>Warnings ({warningLog.length})</h4>
        <div className="log-list">
          {warningLog.length === 0 ? (
            <div className="no-logs">No warnings recorded</div>
          ) : (
            warningLog.map(warning => (
              <div key={warning.id} className="log-item warning-log">
                <div className="log-header">
                  <span className="log-icon">⚠️</span>
                  <span className="log-time">{formatTimestamp(warning.timestamp)}</span>
                  <span className="log-type">{warning.type}</span>
                </div>
                <div className="log-message">{warning.message}</div>
              </div>
            ))
          )}
        </div>
      </div>
    </div>
  );

  return (
    <div className="automation-progress">
      <div className="progress-header">
        <h3>Automation Progress</h3>
        <div className="progress-controls">
          <div className="connection-indicator">
            <span className={`connection-dot ${isConnected ? 'connected' : 'disconnected'}`} />
            <span className="connection-text">
              {isConnected ? 'Live' : 'Offline'}
            </span>
          </div>
          {onExport && (
            <button
              className="btn btn-secondary btn-export"
              onClick={handleExportData}
              title="Export progress data"
            >
              📊 Export
            </button>
          )}
        </div>
      </div>

      <div className="progress-tabs">
        <div className="tab-headers">
          {[
            { id: 'progress', label: 'Progress', icon: '📈' },
            { id: 'actions', label: 'Actions', icon: '⚡' },
            { id: 'metrics', label: 'Metrics', icon: '📊' },
            { id: 'logs', label: 'Logs', icon: '📋' }
          ].map(tab => (
            <button
              key={tab.id}
              className={`tab-header ${selectedTab === tab.id ? 'active' : ''}`}
              onClick={() => setSelectedTab(tab.id)}
            >
              <span className="tab-icon">{tab.icon}</span>
              <span className="tab-label">{tab.label}</span>
              {tab.id === 'logs' && (errorLog.length + warningLog.length > 0) && (
                <span className="tab-badge">{errorLog.length + warningLog.length}</span>
              )}
            </button>
          ))}
        </div>

        <div className="tab-content">
          {selectedTab === 'progress' && renderProgressTab()}
          {selectedTab === 'actions' && renderActionsTab()}
          {selectedTab === 'metrics' && renderMetricsTab()}
          {selectedTab === 'logs' && renderLogsTab()}
        </div>
      </div>
    </div>
  );
};

export default AutomationProgress;