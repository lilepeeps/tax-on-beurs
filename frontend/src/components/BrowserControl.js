/**
 * BrowserControl Component
 * 
 * React component for controlling browser automation sessions with start/pause/cancel controls
 * and real-time progress display. Integrates with WebSocket for live automation updates.
 * 
 * Features:
 * - Session control buttons (start, pause, resume, cancel)
 * - Real-time status display with WebSocket integration
 * - Progress tracking with visual indicators
 * - Browser selection and configuration
 * - Speed control for automation execution
 * - Error handling and user feedback
 * - Session recovery and retry mechanisms
 * 
 * Props:
 * - sessionId: Automation session ID for control
 * - transactionData: Transaction data to be automated
 * - onStatusChange: Callback for status updates
 * - onError: Error handling callback
 * - onComplete: Completion callback
 * - websocketUrl: WebSocket endpoint URL
 * - initialConfig: Initial automation configuration
 * 
 * Usage:
 *   <BrowserControl 
 *     sessionId="session_123"
 *     transactionData={transactions}
 *     onStatusChange={handleStatusChange}
 *     onError={handleError}
 *     onComplete={handleComplete}
 *     websocketUrl="ws://localhost:5000/automation"
 *   />
 */

import React, { useState, useEffect, useCallback, useRef } from 'react';
import './BrowserControl.css';

// Automation status constants
const AUTOMATION_STATUS = {
  IDLE: 'idle',
  INITIALIZING: 'initializing',
  RUNNING: 'running',
  PAUSED: 'paused',
  COMPLETED: 'completed',
  FAILED: 'failed',
  CANCELLED: 'cancelled',
  RECOVERING: 'recovering'
};

// Browser options for automation
const BROWSER_OPTIONS = [
  { value: 'chromium', label: 'Chrome/Chromium', icon: '🌐' },
  { value: 'firefox', label: 'Firefox', icon: '🦊' },
  { value: 'webkit', label: 'Safari/WebKit', icon: '🧭' }
];

// Speed presets for automation
const SPEED_PRESETS = [
  { value: 0.5, label: 'Slow (0.5x)', description: 'More reliable, easier to follow' },
  { value: 1.0, label: 'Normal (1.0x)', description: 'Balanced speed and reliability' },
  { value: 2.0, label: 'Fast (2.0x)', description: 'Faster execution, less visible' },
  { value: 3.0, label: 'Very Fast (3.0x)', description: 'Maximum speed, may be less reliable' }
];

const BrowserControl = ({
  sessionId,
  transactionData = [],
  onStatusChange = () => {},
  onError = () => {},
  onComplete = () => {},
  websocketUrl = null,
  initialConfig = {}
}) => {
  // Component state
  const [status, setStatus] = useState(AUTOMATION_STATUS.IDLE);
  const [isConnected, setIsConnected] = useState(false);
  const [progress, setProgress] = useState(0);
  const [currentAction, setCurrentAction] = useState('');
  const [errorMessage, setErrorMessage] = useState('');
  const [lastUpdateTime, setLastUpdateTime] = useState(null);
  const [sessionMetrics, setSessionMetrics] = useState({});
  
  // Configuration state
  const [config, setConfig] = useState({
    browser: 'chromium',
    headless: false,
    speed: 1.0,
    autoRetry: true,
    maxRetries: 3,
    timeout: 30000,
    ...initialConfig
  });
  
  // Control state
  const [isStarting, setIsStarting] = useState(false);
  const [isPausing, setIsPausing] = useState(false);
  const [isCancelling, setIsCancelling] = useState(false);
  const [showAdvanced, setShowAdvanced] = useState(false);
  
  // WebSocket and refs
  const wsRef = useRef(null);
  const heartbeatIntervalRef = useRef(null);
  const reconnectTimeoutRef = useRef(null);
  const reconnectAttempts = useRef(0);
  const maxReconnectAttempts = 5;

  // Initialize WebSocket connection
  useEffect(() => {
    if (websocketUrl && sessionId) {
      connectWebSocket();
    }
    
    return () => {
      cleanupWebSocket();
    };
  }, [websocketUrl, sessionId]);

  // Handle status changes
  useEffect(() => {
    onStatusChange(status, {
      progress,
      currentAction,
      metrics: sessionMetrics,
      lastUpdate: lastUpdateTime
    });
  }, [status, progress, currentAction, sessionMetrics, lastUpdateTime, onStatusChange]);

  // WebSocket connection management
  const connectWebSocket = useCallback(() => {
    try {
      if (wsRef.current?.readyState === WebSocket.OPEN) {
        return; // Already connected
      }

      const wsUrl = `${websocketUrl}?session_id=${sessionId}`;
      wsRef.current = new WebSocket(wsUrl);

      wsRef.current.onopen = () => {
        console.log('WebSocket connected to automation session');
        setIsConnected(true);
        setErrorMessage('');
        reconnectAttempts.current = 0;
        
        // Start heartbeat
        startHeartbeat();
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
        console.error('WebSocket error:', error);
        setErrorMessage('Connection error occurred');
      };

      wsRef.current.onclose = (event) => {
        console.log('WebSocket connection closed:', event.code, event.reason);
        setIsConnected(false);
        stopHeartbeat();
        
        // Attempt reconnection if not manually closed
        if (event.code !== 1000 && reconnectAttempts.current < maxReconnectAttempts) {
          const delay = Math.min(1000 * Math.pow(2, reconnectAttempts.current), 10000);
          reconnectAttempts.current++;
          
          console.log(`Reconnecting in ${delay}ms (attempt ${reconnectAttempts.current})`);
          reconnectTimeoutRef.current = setTimeout(() => {
            connectWebSocket();
          }, delay);
        } else if (reconnectAttempts.current >= maxReconnectAttempts) {
          setErrorMessage('Connection lost. Please refresh the page.');
        }
      };

    } catch (error) {
      console.error('Error creating WebSocket connection:', error);
      setErrorMessage('Failed to establish connection');
    }
  }, [websocketUrl, sessionId]);

  const cleanupWebSocket = useCallback(() => {
    stopHeartbeat();
    
    if (reconnectTimeoutRef.current) {
      clearTimeout(reconnectTimeoutRef.current);
    }
    
    if (wsRef.current) {
      wsRef.current.close(1000, 'Component unmounting');
      wsRef.current = null;
    }
    
    setIsConnected(false);
  }, []);

  // Heartbeat management
  const startHeartbeat = () => {
    heartbeatIntervalRef.current = setInterval(() => {
      if (wsRef.current?.readyState === WebSocket.OPEN) {
        wsRef.current.send(JSON.stringify({
          type: 'heartbeat',
          timestamp: new Date().toISOString()
        }));
      }
    }, 30000); // 30 second heartbeat
  };

  const stopHeartbeat = () => {
    if (heartbeatIntervalRef.current) {
      clearInterval(heartbeatIntervalRef.current);
      heartbeatIntervalRef.current = null;
    }
  };

  // Handle incoming WebSocket messages
  const handleWebSocketMessage = useCallback((message) => {
    const { message_type, data, timestamp } = message;
    
    setLastUpdateTime(new Date(timestamp));

    switch (message_type) {
      case 'status_change':
        setStatus(data.status);
        if (data.error) {
          setErrorMessage(data.error);
          onError(data.error);
        }
        break;

      case 'progress_update':
        setProgress(data.progress || 0);
        setCurrentAction(data.action || '');
        if (data.metrics) {
          setSessionMetrics(data.metrics);
        }
        break;

      case 'action_complete':
        setCurrentAction(data.action || '');
        break;

      case 'session_complete':
        setStatus(AUTOMATION_STATUS.COMPLETED);
        setProgress(100);
        setCurrentAction('Automation completed successfully');
        onComplete(data);
        break;

      case 'error_occurred':
        setErrorMessage(data.error || 'An error occurred');
        if (data.critical) {
          setStatus(AUTOMATION_STATUS.FAILED);
        }
        onError(data);
        break;

      case 'connection_established':
        console.log('WebSocket connection confirmed:', data);
        break;

      case 'heartbeat_response':
        // Connection is alive
        break;

      default:
        console.log('Unknown WebSocket message type:', message_type);
    }
  }, [onError, onComplete]);

  // Send command to automation service
  const sendCommand = useCallback(async (command, data = {}) => {
    try {
      if (!wsRef.current || wsRef.current.readyState !== WebSocket.OPEN) {
        throw new Error('WebSocket not connected');
      }

      const message = {
        type: 'user_command',
        command,
        data,
        timestamp: new Date().toISOString()
      };

      wsRef.current.send(JSON.stringify(message));
      return true;
    } catch (error) {
      console.error('Error sending command:', error);
      setErrorMessage(`Failed to send ${command} command`);
      return false;
    }
  }, []);

  // Control actions
  const handleStart = async () => {
    if (!transactionData || transactionData.length === 0) {
      setErrorMessage('No transaction data available for automation');
      return;
    }

    setIsStarting(true);
    setErrorMessage('');

    try {
      // Send start command with configuration
      const success = await sendCommand('start', {
        config,
        transactionData,
        sessionId
      });

      if (success) {
        setStatus(AUTOMATION_STATUS.INITIALIZING);
        setCurrentAction('Initializing browser automation...');
      }
    } catch (error) {
      console.error('Error starting automation:', error);
      setErrorMessage('Failed to start automation');
    } finally {
      setIsStarting(false);
    }
  };

  const handlePause = async () => {
    setIsPausing(true);
    
    try {
      const success = await sendCommand('pause', {
        reason: 'User requested pause'
      });

      if (success) {
        setCurrentAction('Pausing automation...');
      }
    } catch (error) {
      console.error('Error pausing automation:', error);
      setErrorMessage('Failed to pause automation');
    } finally {
      setIsPausing(false);
    }
  };

  const handleResume = async () => {
    setErrorMessage('');
    
    try {
      const success = await sendCommand('resume');
      
      if (success) {
        setCurrentAction('Resuming automation...');
      }
    } catch (error) {
      console.error('Error resuming automation:', error);
      setErrorMessage('Failed to resume automation');
    }
  };

  const handleCancel = async () => {
    if (!confirm('Are you sure you want to cancel the automation? This cannot be undone.')) {
      return;
    }

    setIsCancelling(true);
    
    try {
      const success = await sendCommand('cancel', {
        reason: 'User requested cancellation'
      });

      if (success) {
        setCurrentAction('Cancelling automation...');
      }
    } catch (error) {
      console.error('Error cancelling automation:', error);
      setErrorMessage('Failed to cancel automation');
    } finally {
      setIsCancelling(false);
    }
  };

  const handleSpeedChange = async (newSpeed) => {
    try {
      const success = await sendCommand('speed_change', {
        speed: newSpeed
      });

      if (success) {
        setConfig(prev => ({ ...prev, speed: newSpeed }));
      }
    } catch (error) {
      console.error('Error changing speed:', error);
      setErrorMessage('Failed to change automation speed');
    }
  };

  // UI helper functions
  const getStatusColor = () => {
    switch (status) {
      case AUTOMATION_STATUS.RUNNING: return '#28a745';
      case AUTOMATION_STATUS.PAUSED: return '#ffc107';
      case AUTOMATION_STATUS.COMPLETED: return '#28a745';
      case AUTOMATION_STATUS.FAILED: return '#dc3545';
      case AUTOMATION_STATUS.CANCELLED: return '#6c757d';
      case AUTOMATION_STATUS.RECOVERING: return '#17a2b8';
      default: return '#6c757d';
    }
  };

  const getStatusIcon = () => {
    switch (status) {
      case AUTOMATION_STATUS.RUNNING: return '▶️';
      case AUTOMATION_STATUS.PAUSED: return '⏸️';
      case AUTOMATION_STATUS.COMPLETED: return '✅';
      case AUTOMATION_STATUS.FAILED: return '❌';
      case AUTOMATION_STATUS.CANCELLED: return '🛑';
      case AUTOMATION_STATUS.RECOVERING: return '🔄';
      case AUTOMATION_STATUS.INITIALIZING: return '⚙️';
      default: return '⭕';
    }
  };

  const canStart = () => {
    return status === AUTOMATION_STATUS.IDLE && 
           transactionData.length > 0 && 
           isConnected && 
           !isStarting;
  };

  const canPause = () => {
    return status === AUTOMATION_STATUS.RUNNING && 
           isConnected && 
           !isPausing;
  };

  const canResume = () => {
    return status === AUTOMATION_STATUS.PAUSED && 
           isConnected;
  };

  const canCancel = () => {
    return (status === AUTOMATION_STATUS.RUNNING || 
            status === AUTOMATION_STATUS.PAUSED || 
            status === AUTOMATION_STATUS.INITIALIZING) && 
           isConnected && 
           !isCancelling;
  };

  return (
    <div className="browser-control">
      <div className="control-header">
        <h3>Browser Automation Control</h3>
        <div className="connection-status">
          <span 
            className={`status-indicator ${isConnected ? 'connected' : 'disconnected'}`}
            title={isConnected ? 'Connected to automation service' : 'Disconnected from automation service'}
          >
            {isConnected ? '🟢' : '🔴'}
          </span>
        </div>
      </div>

      {/* Status Display */}
      <div className="status-section">
        <div className="status-display" style={{ borderLeftColor: getStatusColor() }}>
          <div className="status-main">
            <span className="status-icon">{getStatusIcon()}</span>
            <div className="status-text">
              <div className="status-label">{status.toUpperCase()}</div>
              <div className="current-action">{currentAction || 'No active automation'}</div>
            </div>
          </div>
          
          {progress > 0 && (
            <div className="progress-display">
              <div className="progress-bar">
                <div 
                  className="progress-fill"
                  style={{ width: `${progress}%`, backgroundColor: getStatusColor() }}
                />
              </div>
              <span className="progress-text">{progress.toFixed(1)}%</span>
            </div>
          )}
        </div>

        {lastUpdateTime && (
          <div className="last-update">
            Last update: {lastUpdateTime.toLocaleTimeString()}
          </div>
        )}
      </div>

      {/* Error Display */}
      {errorMessage && (
        <div className="error-section">
          <div className="error-message">
            <span className="error-icon">⚠️</span>
            {errorMessage}
          </div>
        </div>
      )}

      {/* Control Buttons */}
      <div className="control-buttons">
        <button
          className="btn btn-primary btn-start"
          onClick={handleStart}
          disabled={!canStart()}
          title={!isConnected ? 'Not connected to automation service' : 
                 transactionData.length === 0 ? 'No transaction data available' : 
                 'Start browser automation'}
        >
          {isStarting ? '🔄 Starting...' : '▶️ Start Automation'}
        </button>

        <button
          className="btn btn-warning btn-pause"
          onClick={handlePause}
          disabled={!canPause()}
          title="Pause automation"
        >
          {isPausing ? '🔄 Pausing...' : '⏸️ Pause'}
        </button>

        <button
          className="btn btn-success btn-resume"
          onClick={handleResume}
          disabled={!canResume()}
          title="Resume automation"
        >
          ▶️ Resume
        </button>

        <button
          className="btn btn-danger btn-cancel"
          onClick={handleCancel}
          disabled={!canCancel()}
          title="Cancel automation"
        >
          {isCancelling ? '🔄 Cancelling...' : '🛑 Cancel'}
        </button>
      </div>

      {/* Configuration Section */}
      <div className="config-section">
        <div className="config-header">
          <h4>Automation Settings</h4>
          <button
            className="btn-link"
            onClick={() => setShowAdvanced(!showAdvanced)}
            title="Toggle advanced settings"
          >
            {showAdvanced ? '🔼 Hide Advanced' : '🔽 Show Advanced'}
          </button>
        </div>

        <div className="config-basic">
          {/* Browser Selection */}
          <div className="config-group">
            <label>Browser:</label>
            <select
              value={config.browser}
              onChange={(e) => setConfig(prev => ({ ...prev, browser: e.target.value }))}
              disabled={status !== AUTOMATION_STATUS.IDLE}
            >
              {BROWSER_OPTIONS.map(option => (
                <option key={option.value} value={option.value}>
                  {option.icon} {option.label}
                </option>
              ))}
            </select>
          </div>

          {/* Speed Control */}
          <div className="config-group">
            <label>Speed:</label>
            <select
              value={config.speed}
              onChange={(e) => handleSpeedChange(parseFloat(e.target.value))}
            >
              {SPEED_PRESETS.map(preset => (
                <option key={preset.value} value={preset.value} title={preset.description}>
                  {preset.label}
                </option>
              ))}
            </select>
          </div>
        </div>

        {showAdvanced && (
          <div className="config-advanced">
            {/* Headless Mode */}
            <div className="config-group">
              <label>
                <input
                  type="checkbox"
                  checked={config.headless}
                  onChange={(e) => setConfig(prev => ({ ...prev, headless: e.target.checked }))}
                  disabled={status !== AUTOMATION_STATUS.IDLE}
                />
                Headless Mode (no browser window)
              </label>
            </div>

            {/* Auto Retry */}
            <div className="config-group">
              <label>
                <input
                  type="checkbox"
                  checked={config.autoRetry}
                  onChange={(e) => setConfig(prev => ({ ...prev, autoRetry: e.target.checked }))}
                  disabled={status !== AUTOMATION_STATUS.IDLE}
                />
                Auto Retry on Errors
              </label>
            </div>

            {/* Max Retries */}
            <div className="config-group">
              <label>Max Retries:</label>
              <input
                type="number"
                min="1"
                max="10"
                value={config.maxRetries}
                onChange={(e) => setConfig(prev => ({ ...prev, maxRetries: parseInt(e.target.value) }))}
                disabled={status !== AUTOMATION_STATUS.IDLE}
              />
            </div>

            {/* Timeout */}
            <div className="config-group">
              <label>Timeout (seconds):</label>
              <input
                type="number"
                min="10"
                max="300"
                value={config.timeout / 1000}
                onChange={(e) => setConfig(prev => ({ ...prev, timeout: parseInt(e.target.value) * 1000 }))}
                disabled={status !== AUTOMATION_STATUS.IDLE}
              />
            </div>
          </div>
        )}
      </div>

      {/* Session Metrics */}
      {Object.keys(sessionMetrics).length > 0 && (
        <div className="metrics-section">
          <h4>Session Metrics</h4>
          <div className="metrics-grid">
            {sessionMetrics.fieldsCompleted !== undefined && (
              <div className="metric-item">
                <label>Fields Completed:</label>
                <span>{sessionMetrics.fieldsCompleted} / {sessionMetrics.fieldsTotal || 0}</span>
              </div>
            )}
            {sessionMetrics.duration && (
              <div className="metric-item">
                <label>Duration:</label>
                <span>{Math.round(sessionMetrics.duration / 1000)}s</span>
              </div>
            )}
            {sessionMetrics.errorsOccurred !== undefined && (
              <div className="metric-item">
                <label>Errors:</label>
                <span>{sessionMetrics.errorsOccurred}</span>
              </div>
            )}
          </div>
        </div>
      )}

      {/* Transaction Data Summary */}
      {transactionData.length > 0 && (
        <div className="data-summary">
          <h4>Transaction Data</h4>
          <p>{transactionData.length} transaction(s) ready for automation</p>
          {transactionData.length > 0 && (
            <details>
              <summary>View transaction data</summary>
              <pre className="data-preview">
                {JSON.stringify(transactionData.slice(0, 3), null, 2)}
                {transactionData.length > 3 && '\n... and more'}
              </pre>
            </details>
          )}
        </div>
      )}
    </div>
  );
};

export default BrowserControl;