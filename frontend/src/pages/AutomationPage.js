import React, { useState, useEffect, useRef, useCallback } from 'react';
import { useParams, useNavigate, useLocation } from 'react-router-dom';
import BrowserControl from '../components/BrowserControl';
import AutomationProgress from '../components/AutomationProgress';
import FormPreview from '../components/FormPreview';
import './AutomationPage.css';

const AutomationPage = () => {
  const { transactionId } = useParams();
  const navigate = useNavigate();
  const location = useLocation();
  
  // Core state management
  const [transactionData, setTransactionData] = useState(null);
  const [automationSession, setAutomationSession] = useState(null);
  const [sessionStatus, setSessionStatus] = useState('idle'); // idle, initializing, running, paused, completed, error
  const [error, setError] = useState(null);
  const [loading, setLoading] = useState(true);
  
  // UI state management
  const [activeTab, setActiveTab] = useState('control');
  const [sidebarVisible, setSidebarVisible] = useState(true);
  const [layoutMode, setLayoutMode] = useState('split'); // split, preview, control
  const [fullscreen, setFullscreen] = useState(false);
  
  // WebSocket connection state
  const [wsConnected, setWsConnected] = useState(false);
  const [reconnectAttempts, setReconnectAttempts] = useState(0);
  const wsRef = useRef(null);
  const reconnectTimeoutRef = useRef(null);
  
  // Component refs for cross-component communication
  const browserControlRef = useRef(null);
  const automationProgressRef = useRef(null);
  const formPreviewRef = useRef(null);
  
  const maxReconnectAttempts = 5;
  const reconnectDelay = 2000;
  
  // Load transaction data
  const loadTransactionData = useCallback(async () => {
    if (!transactionId) {
      setError('No transaction ID provided');
      setLoading(false);
      return;
    }
    
    try {
      const token = localStorage.getItem('authToken');
      if (!token) {
        navigate('/login');
        return;
      }
      
      const response = await fetch(`/api/transactions/${transactionId}`, {
        headers: {
          'Authorization': `Bearer ${token}`,
          'Content-Type': 'application/json'
        }
      });
      
      if (!response.ok) {
        if (response.status === 401) {
          navigate('/login');
          return;
        }
        throw new Error(`Failed to load transaction: ${response.status}`);
      }
      
      const data = await response.json();
      setTransactionData(data);
      setError(null);
    } catch (err) {
      console.error('Error loading transaction:', err);
      setError(`Failed to load transaction: ${err.message}`);
    } finally {
      setLoading(false);
    }
  }, [transactionId, navigate]);
  
  // WebSocket connection management
  const connectWebSocket = useCallback(() => {
    if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
      return;
    }
    
    try {
      const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
      const wsUrl = `${protocol}//${window.location.host}/ws/automation`;
      
      wsRef.current = new WebSocket(wsUrl);
      
      wsRef.current.onopen = () => {
        console.log('WebSocket connected');
        setWsConnected(true);
        setReconnectAttempts(0);
        
        // Subscribe to automation updates if we have a session
        if (automationSession) {
          wsRef.current.send(JSON.stringify({
            type: 'subscribe',
            session_id: automationSession.id
          }));
        }
      };
      
      wsRef.current.onmessage = (event) => {
        try {
          const message = JSON.parse(event.data);
          handleWebSocketMessage(message);
        } catch (err) {
          console.error('Error parsing WebSocket message:', err);
        }
      };
      
      wsRef.current.onclose = (event) => {
        console.log('WebSocket closed:', event.code, event.reason);
        setWsConnected(false);
        
        // Attempt to reconnect unless it was a clean close
        if (event.code !== 1000 && reconnectAttempts < maxReconnectAttempts) {
          reconnectTimeoutRef.current = setTimeout(() => {
            setReconnectAttempts(prev => prev + 1);
            connectWebSocket();
          }, reconnectDelay * Math.pow(2, reconnectAttempts));
        }
      };
      
      wsRef.current.onerror = (error) => {
        console.error('WebSocket error:', error);
        setWsConnected(false);
      };
    } catch (err) {
      console.error('Error creating WebSocket connection:', err);
      setWsConnected(false);
    }
  }, [automationSession, reconnectAttempts]);
  
  // Handle incoming WebSocket messages
  const handleWebSocketMessage = useCallback((message) => {
    switch (message.type) {
      case 'session_status':
        setSessionStatus(message.status);
        if (message.session) {
          setAutomationSession(prev => ({ ...prev, ...message.session }));
        }
        break;
        
      case 'progress_update':
        // Forward to AutomationProgress component
        if (automationProgressRef.current) {
          automationProgressRef.current.handleProgressUpdate(message);
        }
        break;
        
      case 'screenshot_update':
        // Forward to FormPreview component
        if (formPreviewRef.current) {
          formPreviewRef.current.handleScreenshotUpdate(message);
        }
        break;
        
      case 'field_update':
        // Forward to FormPreview component for field overlay updates
        if (formPreviewRef.current) {
          formPreviewRef.current.handleFieldUpdate(message);
        }
        break;
        
      case 'error':
        setError(message.error);
        setSessionStatus('error');
        break;
        
      case 'session_complete':
        setSessionStatus('completed');
        if (message.session) {
          setAutomationSession(prev => ({ ...prev, ...message.session }));
        }
        break;
        
      default:
        console.log('Unknown message type:', message.type);
    }
  }, []);
  
  // Send WebSocket message
  const sendWebSocketMessage = useCallback((message) => {
    if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
      wsRef.current.send(JSON.stringify(message));
    } else {
      console.warn('WebSocket not connected, cannot send message:', message);
    }
  }, []);
  
  // Handle automation session creation
  const handleSessionCreated = useCallback((session) => {
    setAutomationSession(session);
    setSessionStatus('initializing');
    
    // Subscribe to updates for this session
    if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
      wsRef.current.send(JSON.stringify({
        type: 'subscribe',
        session_id: session.id
      }));
    }
  }, []);
  
  // Handle automation control actions
  const handleControlAction = useCallback(async (action, params = {}) => {
    if (!automationSession) {
      console.warn('No automation session available for action:', action);
      return;
    }
    
    try {
      const token = localStorage.getItem('authToken');
      const response = await fetch(`/api/automation/sessions/${automationSession.id}/${action}`, {
        method: 'POST',
        headers: {
          'Authorization': `Bearer ${token}`,
          'Content-Type': 'application/json'
        },
        body: JSON.stringify(params)
      });
      
      if (!response.ok) {
        throw new Error(`Failed to ${action} automation: ${response.status}`);
      }
      
      const result = await response.json();
      
      // Send WebSocket notification for immediate UI feedback
      sendWebSocketMessage({
        type: 'control_action',
        action,
        params,
        session_id: automationSession.id
      });
      
      return result;
    } catch (err) {
      console.error(`Error executing ${action}:`, err);
      setError(`Failed to ${action} automation: ${err.message}`);
      throw err;
    }
  }, [automationSession, sendWebSocketMessage]);
  
  // Layout management
  const handleLayoutChange = useCallback((newLayout) => {
    setLayoutMode(newLayout);
    
    // Auto-switch tabs based on layout
    if (newLayout === 'preview') {
      setActiveTab('preview');
    } else if (newLayout === 'control') {
      setActiveTab('control');
    }
  }, []);
  
  const toggleFullscreen = useCallback(() => {
    if (!document.fullscreenElement) {
      document.documentElement.requestFullscreen();
      setFullscreen(true);
    } else {
      document.exitFullscreen();
      setFullscreen(false);
    }
  }, []);
  
  // Keyboard shortcuts
  useEffect(() => {
    const handleKeyPress = (event) => {
      // Only handle shortcuts if not in input field
      if (event.target.tagName === 'INPUT' || event.target.tagName === 'TEXTAREA') {
        return;
      }
      
      if (event.ctrlKey) {
        switch (event.key) {
          case '1':
            event.preventDefault();
            setActiveTab('control');
            break;
          case '2':
            event.preventDefault();
            setActiveTab('progress');
            break;
          case '3':
            event.preventDefault();
            setActiveTab('preview');
            break;
          case 's':
            event.preventDefault();
            if (sessionStatus === 'idle' || sessionStatus === 'error') {
              browserControlRef.current?.startAutomation();
            }
            break;
          case 'p':
            event.preventDefault();
            if (sessionStatus === 'running') {
              handleControlAction('pause');
            } else if (sessionStatus === 'paused') {
              handleControlAction('resume');
            }
            break;
          case 'q':
            event.preventDefault();
            if (sessionStatus === 'running' || sessionStatus === 'paused') {
              handleControlAction('stop');
            }
            break;
          case 'f':
            event.preventDefault();
            toggleFullscreen();
            break;
        }
      }
      
      if (event.key === 'Escape' && fullscreen) {
        document.exitFullscreen();
        setFullscreen(false);
      }
    };
    
    document.addEventListener('keydown', handleKeyPress);
    return () => document.removeEventListener('keydown', handleKeyPress);
  }, [sessionStatus, fullscreen, handleControlAction, toggleFullscreen]);
  
  // Handle fullscreen changes
  useEffect(() => {
    const handleFullscreenChange = () => {
      setFullscreen(!!document.fullscreenElement);
    };
    
    document.addEventListener('fullscreenchange', handleFullscreenChange);
    return () => document.removeEventListener('fullscreenchange', handleFullscreenChange);
  }, []);
  
  // Initialize component
  useEffect(() => {
    loadTransactionData();
    connectWebSocket();
    
    return () => {
      if (reconnectTimeoutRef.current) {
        clearTimeout(reconnectTimeoutRef.current);
      }
      if (wsRef.current) {
        wsRef.current.close(1000, 'Component unmounting');
      }
    };
  }, [loadTransactionData, connectWebSocket]);
  
  // Re-subscribe to session updates when session changes
  useEffect(() => {
    if (automationSession && wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
      wsRef.current.send(JSON.stringify({
        type: 'subscribe',
        session_id: automationSession.id
      }));
    }
  }, [automationSession]);
  
  // Loading state
  if (loading) {
    return (
      <div className="automation-page automation-page--loading">
        <div className="loading-container">
          <div className="loading-spinner">⚙️</div>
          <div className="loading-text">Loading transaction data...</div>
        </div>
      </div>
    );
  }
  
  // Error state
  if (error && !transactionData) {
    return (
      <div className="automation-page automation-page--error">
        <div className="error-container">
          <div className="error-icon">⚠️</div>
          <div className="error-message">{error}</div>
          <div className="error-actions">
            <button 
              className="btn btn-primary" 
              onClick={() => window.location.reload()}
            >
              Retry
            </button>
            <button 
              className="btn btn-secondary" 
              onClick={() => navigate('/transactions')}
            >
              Back to Transactions
            </button>
          </div>
        </div>
      </div>
    );
  }
  
  return (
    <div className={`automation-page ${fullscreen ? 'automation-page--fullscreen' : ''}`}>
      {/* Header */}
      <div className="automation-header">
        <div className="header-left">
          <button 
            className="btn btn-link back-button"
            onClick={() => navigate('/transactions')}
            title="Back to Transactions"
          >
            ← Back
          </button>
          <div className="transaction-info">
            <h1 className="page-title">
              Tax Form Automation
              {transactionData && (
                <span className="transaction-id">#{transactionData.id}</span>
              )}
            </h1>
            {transactionData && (
              <div className="transaction-details">
                <span className="detail-item">
                  <strong>Amount:</strong> €{transactionData.amount}
                </span>
                <span className="detail-item">
                  <strong>Type:</strong> {transactionData.transaction_type}
                </span>
                {transactionData.description && (
                  <span className="detail-item">
                    <strong>Description:</strong> {transactionData.description}
                  </span>
                )}
              </div>
            )}
          </div>
        </div>
        
        <div className="header-center">
          <div className="session-status">
            <div className={`status-indicator status-indicator--${sessionStatus}`}>
              <div className="status-dot"></div>
              <span className="status-text">
                {sessionStatus === 'idle' && 'Ready'}
                {sessionStatus === 'initializing' && 'Initializing...'}
                {sessionStatus === 'running' && 'Running'}
                {sessionStatus === 'paused' && 'Paused'}
                {sessionStatus === 'completed' && 'Completed'}
                {sessionStatus === 'error' && 'Error'}
              </span>
            </div>
            
            <div className={`connection-status ${wsConnected ? 'connected' : 'disconnected'}`}>
              <div className="connection-dot"></div>
              <span className="connection-text">
                {wsConnected ? 'Connected' : 'Disconnected'}
              </span>
            </div>
          </div>
        </div>
        
        <div className="header-right">
          <div className="layout-controls">
            <button
              className={`btn btn-sm ${layoutMode === 'split' ? 'btn-primary' : 'btn-secondary'}`}
              onClick={() => handleLayoutChange('split')}
              title="Split View"
            >
              ⊞
            </button>
            <button
              className={`btn btn-sm ${layoutMode === 'preview' ? 'btn-primary' : 'btn-secondary'}`}
              onClick={() => handleLayoutChange('preview')}
              title="Preview Only"
            >
              🖼️
            </button>
            <button
              className={`btn btn-sm ${layoutMode === 'control' ? 'btn-primary' : 'btn-secondary'}`}
              onClick={() => handleLayoutChange('control')}
              title="Control Only"
            >
              🎛️
            </button>
          </div>
          
          <button
            className="btn btn-sm btn-secondary"
            onClick={toggleFullscreen}
            title="Toggle Fullscreen (Ctrl+F)"
          >
            {fullscreen ? '🗗' : '🗖'}
          </button>
          
          <button
            className="btn btn-sm btn-secondary"
            onClick={() => setSidebarVisible(!sidebarVisible)}
            title="Toggle Sidebar"
          >
            {sidebarVisible ? '→' : '←'}
          </button>
        </div>
      </div>
      
      {/* Error Banner */}
      {error && (
        <div className="error-banner">
          <div className="error-content">
            <span className="error-icon">⚠️</span>
            <span className="error-text">{error}</span>
            <button 
              className="btn btn-sm btn-link"
              onClick={() => setError(null)}
            >
              Dismiss
            </button>
          </div>
        </div>
      )}
      
      {/* Main Content */}
      <div className="automation-content">
        {/* Control Panel */}
        <div className={`control-panel ${layoutMode === 'preview' ? 'control-panel--hidden' : ''}`}>
          <div className="panel-tabs">
            <button
              className={`tab-button ${activeTab === 'control' ? 'tab-button--active' : ''}`}
              onClick={() => setActiveTab('control')}
            >
              Control
              <span className="tab-shortcut">Ctrl+1</span>
            </button>
            <button
              className={`tab-button ${activeTab === 'progress' ? 'tab-button--active' : ''}`}
              onClick={() => setActiveTab('progress')}
            >
              Progress
              <span className="tab-shortcut">Ctrl+2</span>
            </button>
          </div>
          
          <div className="panel-content">
            {activeTab === 'control' && (
              <BrowserControl
                ref={browserControlRef}
                transactionData={transactionData}
                onSessionCreated={handleSessionCreated}
                onControlAction={handleControlAction}
                sessionStatus={sessionStatus}
                wsConnected={wsConnected}
                sendWebSocketMessage={sendWebSocketMessage}
              />
            )}
            
            {activeTab === 'progress' && (
              <AutomationProgress
                ref={automationProgressRef}
                automationSession={automationSession}
                sessionStatus={sessionStatus}
                wsConnected={wsConnected}
                sendWebSocketMessage={sendWebSocketMessage}
              />
            )}
          </div>
        </div>
        
        {/* Preview Panel */}
        <div className={`preview-panel ${layoutMode === 'control' ? 'preview-panel--hidden' : ''}`}>
          <div className="preview-header">
            <h3>Live Preview</h3>
            <span className="preview-shortcut">Ctrl+3</span>
          </div>
          
          <FormPreview
            ref={formPreviewRef}
            automationSession={automationSession}
            sessionStatus={sessionStatus}
            wsConnected={wsConnected}
            sendWebSocketMessage={sendWebSocketMessage}
            sidebarVisible={sidebarVisible}
          />
        </div>
      </div>
      
      {/* Keyboard Shortcuts Help */}
      <div className="shortcuts-help">
        <div className="shortcuts-content">
          <div className="shortcut-group">
            <span className="shortcut-label">Navigation:</span>
            <span className="shortcut-key">Ctrl+1/2/3</span>
          </div>
          <div className="shortcut-group">
            <span className="shortcut-label">Control:</span>
            <span className="shortcut-key">Ctrl+S/P/Q</span>
          </div>
          <div className="shortcut-group">
            <span className="shortcut-label">View:</span>
            <span className="shortcut-key">Ctrl+F</span>
          </div>
        </div>
      </div>
    </div>
  );
};

export default AutomationPage;