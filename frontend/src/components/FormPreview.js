/**
 * FormPreview Component
 * 
 * React component for showing live browser screenshots and form field population
 * progress during automation. Provides real-time visual feedback of automation
 * execution with interactive preview capabilities.
 * 
 * Features:
 * - Live browser screenshot display with real-time updates
 * - Form field highlighting and progress visualization
 * - Interactive preview with zoom and pan capabilities
 * - Element identification and inspection
 * - Screenshot history and comparison
 * - Field population status overlay
 * - Error highlighting and visual feedback
 * - Click-to-inspect element functionality
 * - Screenshot export and annotation
 * - Performance optimized image handling
 * 
 * Props:
 * - sessionId: Automation session ID to monitor
 * - showFieldOverlay: Whether to show form field overlays
 * - enableInteraction: Allow user interaction with preview
 * - onElementClick: Callback for element clicks (debugging)
 * - onScreenshotSave: Callback for screenshot save requests
 * - websocketUrl: WebSocket endpoint URL
 * - updateInterval: Screenshot update interval (milliseconds)
 * - maxHistory: Maximum screenshots to keep in history
 * 
 * Usage:
 *   <FormPreview 
 *     sessionId="session_123"
 *     showFieldOverlay={true}
 *     enableInteraction={true}
 *     onElementClick={handleElementClick}
 *     onScreenshotSave={handleScreenshotSave}
 *     websocketUrl="ws://localhost:5000/automation"
 *   />
 */

import React, { useState, useEffect, useCallback, useRef } from 'react';
import './FormPreview.css';

// Screenshot message types
const SCREENSHOT_MESSAGE_TYPES = {
  SCREENSHOT_UPDATE: 'screenshot_update',
  ELEMENT_FOUND: 'element_found',
  ELEMENT_INTERACTION: 'element_interaction',
  FORM_FIELD_FILLED: 'form_field_filled',
  PAGE_NAVIGATION: 'page_navigation',
  ERROR_OCCURRED: 'error_occurred'
};

// Field status types for overlay visualization
const FIELD_STATUS = {
  PENDING: 'pending',
  IN_PROGRESS: 'in_progress',
  COMPLETED: 'completed',
  FAILED: 'failed',
  HIGHLIGHTED: 'highlighted'
};

const FormPreview = ({
  sessionId,
  showFieldOverlay = true,
  enableInteraction = false,
  onElementClick = () => {},
  onScreenshotSave = null,
  websocketUrl = null,
  updateInterval = 2000,
  maxHistory = 10
}) => {
  // Screenshot state
  const [currentScreenshot, setCurrentScreenshot] = useState(null);
  const [screenshotHistory, setScreenshotHistory] = useState([]);
  const [isConnected, setIsConnected] = useState(false);
  const [isLoading, setIsLoading] = useState(false);
  const [lastUpdateTime, setLastUpdateTime] = useState(null);
  
  // Field overlay state
  const [formFields, setFormFields] = useState([]);
  const [highlightedElement, setHighlightedElement] = useState(null);
  const [activeElements, setActiveElements] = useState([]);
  const [completedFields, setCompletedFields] = useState(new Set());
  const [failedFields, setFailedFields] = useState(new Set());
  
  // Preview interaction state
  const [zoomLevel, setZoomLevel] = useState(1);
  const [panOffset, setPanOffset] = useState({ x: 0, y: 0 });
  const [isDragging, setIsDragging] = useState(false);
  const [dragStart, setDragStart] = useState({ x: 0, y: 0 });
  const [showHistory, setShowHistory] = useState(false);
  const [selectedHistoryIndex, setSelectedHistoryIndex] = useState(-1);
  
  // UI state
  const [showControls, setShowControls] = useState(true);
  const [showElementInfo, setShowElementInfo] = useState(false);
  const [selectedElement, setSelectedElement] = useState(null);
  const [screenshotDimensions, setScreenshotDimensions] = useState({ width: 0, height: 0 });
  
  // Refs
  const wsRef = useRef(null);
  const previewRef = useRef(null);
  const canvasRef = useRef(null);
  const updateTimeoutRef = useRef(null);

  // Initialize WebSocket connection
  useEffect(() => {
    if (websocketUrl && sessionId) {
      connectWebSocket();
    }
    
    return () => {
      cleanupWebSocket();
      if (updateTimeoutRef.current) {
        clearTimeout(updateTimeoutRef.current);
      }
    };
  }, [websocketUrl, sessionId]);

  // Request periodic screenshot updates
  useEffect(() => {
    if (isConnected && !currentScreenshot) {
      requestScreenshot();
    }
    
    const scheduleNextUpdate = () => {
      updateTimeoutRef.current = setTimeout(() => {
        if (isConnected) {
          requestScreenshot();
          scheduleNextUpdate();
        }
      }, updateInterval);
    };
    
    if (isConnected) {
      scheduleNextUpdate();
    }
    
    return () => {
      if (updateTimeoutRef.current) {
        clearTimeout(updateTimeoutRef.current);
      }
    };
  }, [isConnected, updateInterval]);

  // WebSocket connection management
  const connectWebSocket = useCallback(() => {
    try {
      if (wsRef.current?.readyState === WebSocket.OPEN) {
        return;
      }

      const wsUrl = `${websocketUrl}?session_id=${sessionId}`;
      wsRef.current = new WebSocket(wsUrl);

      wsRef.current.onopen = () => {
        console.log('FormPreview: WebSocket connected');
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
        console.error('FormPreview: WebSocket error:', error);
        setIsConnected(false);
      };

      wsRef.current.onclose = () => {
        console.log('FormPreview: WebSocket connection closed');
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

  // Handle incoming WebSocket messages
  const handleWebSocketMessage = useCallback((message) => {
    const { message_type, data, timestamp } = message;
    
    setLastUpdateTime(new Date(timestamp));

    switch (message_type) {
      case SCREENSHOT_MESSAGE_TYPES.SCREENSHOT_UPDATE:
        handleScreenshotUpdate(data, timestamp);
        break;

      case SCREENSHOT_MESSAGE_TYPES.ELEMENT_FOUND:
        handleElementFound(data, timestamp);
        break;

      case SCREENSHOT_MESSAGE_TYPES.ELEMENT_INTERACTION:
        handleElementInteraction(data, timestamp);
        break;

      case SCREENSHOT_MESSAGE_TYPES.FORM_FIELD_FILLED:
        handleFormFieldFilled(data, timestamp);
        break;

      case SCREENSHOT_MESSAGE_TYPES.PAGE_NAVIGATION:
        handlePageNavigation(data, timestamp);
        break;

      case SCREENSHOT_MESSAGE_TYPES.ERROR_OCCURRED:
        handleErrorOccurred(data, timestamp);
        break;

      default:
        console.log('Unknown screenshot message type:', message_type);
    }
  }, []);

  // Message handlers
  const handleScreenshotUpdate = (data, timestamp) => {
    if (data.screenshot) {
      setIsLoading(false);
      
      const screenshot = {
        id: `screenshot_${Date.now()}`,
        data: data.screenshot,
        timestamp: new Date(timestamp),
        format: data.format || 'png',
        metadata: {
          url: data.url,
          title: data.title,
          dimensions: data.dimensions,
          viewport: data.viewport
        }
      };
      
      setCurrentScreenshot(screenshot);
      
      if (data.dimensions) {
        setScreenshotDimensions(data.dimensions);
      }
      
      // Add to history
      setScreenshotHistory(prev => {
        const newHistory = [screenshot, ...prev.slice(0, maxHistory - 1)];
        return newHistory;
      });
      
      // Reset selected history when new screenshot arrives
      setSelectedHistoryIndex(-1);
    }
  };

  const handleElementFound = (data, timestamp) => {
    if (data.bounds && showFieldOverlay) {
      setHighlightedElement({
        id: data.element_id || `element_${Date.now()}`,
        bounds: data.bounds,
        selector: data.selector,
        elementType: data.element_type,
        status: FIELD_STATUS.HIGHLIGHTED,
        timestamp: new Date(timestamp)
      });
      
      // Auto-hide highlight after 3 seconds
      setTimeout(() => {
        setHighlightedElement(null);
      }, 3000);
    }
  };

  const handleElementInteraction = (data, timestamp) => {
    if (data.bounds && showFieldOverlay) {
      const element = {
        id: data.element_id || `interaction_${Date.now()}`,
        bounds: data.bounds,
        selector: data.selector,
        elementType: data.element_type,
        interactionType: data.interaction_type,
        status: FIELD_STATUS.IN_PROGRESS,
        timestamp: new Date(timestamp)
      };
      
      setActiveElements(prev => {
        const filtered = prev.filter(e => e.id !== element.id);
        return [...filtered, element];
      });
    }
  };

  const handleFormFieldFilled = (data, timestamp) => {
    const fieldId = data.field_name || data.element_id;
    
    if (fieldId) {
      if (data.success) {
        setCompletedFields(prev => new Set([...prev, fieldId]));
        setFailedFields(prev => {
          const newSet = new Set(prev);
          newSet.delete(fieldId);
          return newSet;
        });
      } else {
        setFailedFields(prev => new Set([...prev, fieldId]));
      }
      
      // Update active elements
      setActiveElements(prev => 
        prev.map(element => 
          element.selector === data.selector || element.id === fieldId
            ? { 
                ...element, 
                status: data.success ? FIELD_STATUS.COMPLETED : FIELD_STATUS.FAILED,
                value: data.field_value 
              }
            : element
        )
      );
    }
  };

  const handlePageNavigation = (data, timestamp) => {
    // Clear overlays on page navigation
    setFormFields([]);
    setActiveElements([]);
    setHighlightedElement(null);
    setCompletedFields(new Set());
    setFailedFields(new Set());
    
    // Request new screenshot
    setTimeout(() => requestScreenshot(), 1000);
  };

  const handleErrorOccurred = (data, timestamp) => {
    if (data.element_bounds && showFieldOverlay) {
      setHighlightedElement({
        id: `error_${Date.now()}`,
        bounds: data.element_bounds,
        selector: data.selector,
        error: data.error,
        status: FIELD_STATUS.FAILED,
        timestamp: new Date(timestamp)
      });
    }
  };

  // WebSocket command functions
  const requestScreenshot = () => {
    if (wsRef.current?.readyState === WebSocket.OPEN) {
      setIsLoading(true);
      wsRef.current.send(JSON.stringify({
        type: 'request_screenshot',
        timestamp: new Date().toISOString()
      }));
    }
  };

  const requestElementInspection = (coordinates) => {
    if (wsRef.current?.readyState === WebSocket.OPEN) {
      wsRef.current.send(JSON.stringify({
        type: 'inspect_element',
        coordinates,
        timestamp: new Date().toISOString()
      }));
    }
  };

  // Preview interaction handlers
  const handlePreviewClick = (event) => {
    if (!enableInteraction) return;
    
    const rect = previewRef.current.getBoundingClientRect();
    const x = (event.clientX - rect.left - panOffset.x) / zoomLevel;
    const y = (event.clientY - rect.top - panOffset.y) / zoomLevel;
    
    const coordinates = { x, y };
    
    // Request element inspection
    requestElementInspection(coordinates);
    
    // Call external handler
    onElementClick(coordinates, currentScreenshot);
  };

  const handleMouseDown = (event) => {
    if (!enableInteraction) return;
    
    setIsDragging(true);
    setDragStart({
      x: event.clientX - panOffset.x,
      y: event.clientY - panOffset.y
    });
  };

  const handleMouseMove = (event) => {
    if (!isDragging) return;
    
    setPanOffset({
      x: event.clientX - dragStart.x,
      y: event.clientY - dragStart.y
    });
  };

  const handleMouseUp = () => {
    setIsDragging(false);
  };

  const handleWheel = (event) => {
    if (!enableInteraction) return;
    
    event.preventDefault();
    
    const zoomFactor = event.deltaY > 0 ? 0.9 : 1.1;
    const newZoom = Math.max(0.1, Math.min(5, zoomLevel * zoomFactor));
    
    setZoomLevel(newZoom);
  };

  // Control functions
  const resetView = () => {
    setZoomLevel(1);
    setPanOffset({ x: 0, y: 0 });
  };

  const zoomIn = () => {
    setZoomLevel(prev => Math.min(5, prev * 1.2));
  };

  const zoomOut = () => {
    setZoomLevel(prev => Math.max(0.1, prev * 0.8));
  };

  const saveScreenshot = () => {
    if (currentScreenshot && onScreenshotSave) {
      onScreenshotSave(currentScreenshot);
    }
  };

  const selectHistoryScreenshot = (index) => {
    if (index === -1) {
      setSelectedHistoryIndex(-1);
    } else if (screenshotHistory[index]) {
      setSelectedHistoryIndex(index);
    }
  };

  // Get current displayed screenshot
  const displayedScreenshot = selectedHistoryIndex >= 0 
    ? screenshotHistory[selectedHistoryIndex]
    : currentScreenshot;

  // Render field overlay
  const renderFieldOverlay = () => {
    if (!showFieldOverlay || !displayedScreenshot) return null;
    
    const elements = [];
    
    // Render highlighted element
    if (highlightedElement && selectedHistoryIndex === -1) {
      elements.push(
        <div
          key={`highlight_${highlightedElement.id}`}
          className={`field-overlay highlight ${highlightedElement.status}`}
          style={{
            left: `${highlightedElement.bounds.x * zoomLevel + panOffset.x}px`,
            top: `${highlightedElement.bounds.y * zoomLevel + panOffset.y}px`,
            width: `${highlightedElement.bounds.width * zoomLevel}px`,
            height: `${highlightedElement.bounds.height * zoomLevel}px`,
          }}
          title={`${highlightedElement.elementType}: ${highlightedElement.selector}`}
        >
          {highlightedElement.error && (
            <div className="field-error-indicator">⚠️</div>
          )}
        </div>
      );
    }
    
    // Render active elements
    if (selectedHistoryIndex === -1) {
      activeElements.forEach(element => {
        if (element.bounds) {
          elements.push(
            <div
              key={`active_${element.id}`}
              className={`field-overlay active ${element.status}`}
              style={{
                left: `${element.bounds.x * zoomLevel + panOffset.x}px`,
                top: `${element.bounds.y * zoomLevel + panOffset.y}px`,
                width: `${element.bounds.width * zoomLevel}px`,
                height: `${element.bounds.height * zoomLevel}px`,
              }}
              title={`${element.elementType}: ${element.selector}${element.value ? ` = ${element.value}` : ''}`}
            >
              {element.status === FIELD_STATUS.IN_PROGRESS && (
                <div className="field-progress-indicator">🔄</div>
              )}
              {element.status === FIELD_STATUS.COMPLETED && (
                <div className="field-success-indicator">✅</div>
              )}
              {element.status === FIELD_STATUS.FAILED && (
                <div className="field-error-indicator">❌</div>
              )}
            </div>
          );
        }
      });
    }
    
    return elements;
  };

  const formatTimestamp = (timestamp) => {
    return timestamp.toLocaleTimeString();
  };

  return (
    <div className="form-preview">
      <div className="preview-header">
        <h3>Form Preview</h3>
        <div className="preview-controls">
          <div className="connection-status">
            <span className={`status-dot ${isConnected ? 'connected' : 'disconnected'}`} />
            <span className="status-text">
              {isConnected ? 'Live' : 'Offline'}
            </span>
          </div>
          
          {enableInteraction && (
            <div className="view-controls">
              <button
                className="btn btn-sm"
                onClick={zoomOut}
                title="Zoom out"
                disabled={zoomLevel <= 0.1}
              >
                🔍−
              </button>
              <span className="zoom-level">{Math.round(zoomLevel * 100)}%</span>
              <button
                className="btn btn-sm"
                onClick={zoomIn}
                title="Zoom in"
                disabled={zoomLevel >= 5}
              >
                🔍+
              </button>
              <button
                className="btn btn-sm"
                onClick={resetView}
                title="Reset view"
              >
                🎯
              </button>
            </div>
          )}
          
          <div className="action-controls">
            {currentScreenshot && (
              <button
                className="btn btn-sm"
                onClick={requestScreenshot}
                title="Refresh screenshot"
                disabled={isLoading}
              >
                {isLoading ? '🔄' : '🔄'}
              </button>
            )}
            
            {onScreenshotSave && displayedScreenshot && (
              <button
                className="btn btn-sm"
                onClick={saveScreenshot}
                title="Save screenshot"
              >
                💾
              </button>
            )}
            
            <button
              className="btn btn-sm"
              onClick={() => setShowHistory(!showHistory)}
              title="Screenshot history"
            >
              📚
            </button>
            
            <button
              className="btn btn-sm"
              onClick={() => setShowFieldOverlay(!showFieldOverlay)}
              title="Toggle field overlay"
            >
              {showFieldOverlay ? '👁️' : '👁️‍🗨️'}
            </button>
          </div>
        </div>
      </div>

      <div className="preview-content">
        <div className="preview-main">
          <div 
            className="screenshot-container"
            ref={previewRef}
            onClick={handlePreviewClick}
            onMouseDown={handleMouseDown}
            onMouseMove={handleMouseMove}
            onMouseUp={handleMouseUp}
            onMouseLeave={handleMouseUp}
            onWheel={handleWheel}
          >
            {displayedScreenshot ? (
              <>
                <img
                  src={`data:image/${displayedScreenshot.format};base64,${displayedScreenshot.data}`}
                  alt="Browser screenshot"
                  className="screenshot-image"
                  style={{
                    transform: `scale(${zoomLevel}) translate(${panOffset.x / zoomLevel}px, ${panOffset.y / zoomLevel}px)`,
                    cursor: isDragging ? 'grabbing' : enableInteraction ? 'grab' : 'default'
                  }}
                  onLoad={(e) => {
                    if (!screenshotDimensions.width) {
                      setScreenshotDimensions({
                        width: e.target.naturalWidth,
                        height: e.target.naturalHeight
                      });
                    }
                  }}
                />
                {renderFieldOverlay()}
                
                {selectedHistoryIndex >= 0 && (
                  <div className="history-indicator">
                    📸 History: {formatTimestamp(screenshotHistory[selectedHistoryIndex].timestamp)}
                  </div>
                )}
              </>
            ) : (
              <div className="no-screenshot">
                {isLoading ? (
                  <div className="loading-indicator">
                    <div className="loading-spinner">🔄</div>
                    <div className="loading-text">Loading screenshot...</div>
                  </div>
                ) : isConnected ? (
                  <div className="no-screenshot-message">
                    <div className="no-screenshot-icon">📷</div>
                    <div className="no-screenshot-text">No screenshot available</div>
                    <button className="btn btn-primary" onClick={requestScreenshot}>
                      Request Screenshot
                    </button>
                  </div>
                ) : (
                  <div className="disconnected-message">
                    <div className="disconnected-icon">🔌</div>
                    <div className="disconnected-text">Not connected to automation service</div>
                  </div>
                )}
              </div>
            )}
          </div>
        </div>

        {showHistory && (
          <div className="preview-sidebar">
            <div className="history-panel">
              <h4>Screenshot History</h4>
              <div className="history-list">
                <div
                  className={`history-item ${selectedHistoryIndex === -1 ? 'active' : ''}`}
                  onClick={() => selectHistoryScreenshot(-1)}
                >
                  <div className="history-thumbnail">
                    {currentScreenshot ? (
                      <img
                        src={`data:image/${currentScreenshot.format};base64,${currentScreenshot.data}`}
                        alt="Current screenshot"
                      />
                    ) : (
                      <div className="no-thumbnail">📷</div>
                    )}
                  </div>
                  <div className="history-info">
                    <div className="history-label">Current</div>
                    <div className="history-time">
                      {lastUpdateTime ? formatTimestamp(lastUpdateTime) : 'N/A'}
                    </div>
                  </div>
                </div>
                
                {screenshotHistory.map((screenshot, index) => (
                  <div
                    key={screenshot.id}
                    className={`history-item ${selectedHistoryIndex === index ? 'active' : ''}`}
                    onClick={() => selectHistoryScreenshot(index)}
                  >
                    <div className="history-thumbnail">
                      <img
                        src={`data:image/${screenshot.format};base64,${screenshot.data}`}
                        alt={`Screenshot ${index + 1}`}
                      />
                    </div>
                    <div className="history-info">
                      <div className="history-label">#{index + 1}</div>
                      <div className="history-time">
                        {formatTimestamp(screenshot.timestamp)}
                      </div>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          </div>
        )}
      </div>

      {displayedScreenshot?.metadata && (
        <div className="preview-footer">
          <div className="screenshot-info">
            <span className="info-item">
              <strong>URL:</strong> {displayedScreenshot.metadata.url || 'N/A'}
            </span>
            <span className="info-item">
              <strong>Title:</strong> {displayedScreenshot.metadata.title || 'N/A'}
            </span>
            <span className="info-item">
              <strong>Size:</strong> {screenshotDimensions.width} × {screenshotDimensions.height}
            </span>
            <span className="info-item">
              <strong>Time:</strong> {formatTimestamp(displayedScreenshot.timestamp)}
            </span>
          </div>
        </div>
      )}
    </div>
  );
};

export default FormPreview;