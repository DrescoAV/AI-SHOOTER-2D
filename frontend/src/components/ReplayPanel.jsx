import React from 'react'
import './ReplayPanel.css'

const ReplayPanel = ({
  replayData,
  replayIndex,
  replayState,
  replayHistory = [],
  selectedReplayId,
  isReplayMode,
  isRunning,
  isPlaying,
  replaySpeed = 1,
  onLoadReplay,
  onRefreshHistory,
  onSelectReplay,
  onTogglePlay,
  onStepBack,
  onStepForward,
  onSeek,
  onExitReplay,
  onReplaySpeedChange,
  error
}) => {
  const totalFrames = replayData.length
  const hasSavedReplays = replayHistory.length > 0
  const frameLabel = totalFrames ? `${replayIndex + 1} / ${totalFrames}` : '0 / 0'
  const tickValue = typeof replayState?.tick === 'number' ? replayState.tick : null
  const timeValue = typeof replayState?.game_time === 'number' ? replayState.game_time : null
  const canControl = totalFrames > 0
  const atStart = replayIndex <= 0
  const atEnd = totalFrames > 0 && replayIndex >= totalFrames - 1
  const statusText = isReplayMode
    ? 'Replay active'
    : (canControl ? 'Replay loaded' : (hasSavedReplays ? 'Replay saved' : 'No replay'))
  const statusClass = isReplayMode
    ? 'active'
    : (canControl ? 'ready' : (hasSavedReplays ? 'ready' : 'idle'))

  const formatReplayLabel = (entry) => {
    const parts = []
    if (entry.mode) parts.push(entry.mode)
    if (entry.map) parts.push(entry.map)
    if (typeof entry.game_time === 'number') parts.push(`${entry.game_time.toFixed(1)}s`)
    if (typeof entry.frame_count === 'number') parts.push(`${entry.frame_count} frames`)
    const suffix = parts.length ? ` - ${parts.join(' | ')}` : ''
    return `Replay ${entry.id}${suffix}`
  }

  const canLoad = hasSavedReplays && selectedReplayId !== null

  const handleReplaySelect = (event) => {
    if (!onSelectReplay) return
    const rawValue = event.target.value
    if (rawValue === '') {
      onSelectReplay(null)
      return
    }
    const nextId = parseInt(rawValue, 10)
    onSelectReplay(Number.isNaN(nextId) ? null : nextId)
  }

  return (
    <div className="replay-panel">
      <div className="replay-header">
        <h2>Replay</h2>
        <span className={`replay-status ${statusClass}`}>{statusText}</span>
      </div>

      <div className="replay-history">
        <label>Saved Replays</label>
        <div className="replay-history-controls">
          <select
            value={selectedReplayId ?? ''}
            onChange={handleReplaySelect}
            disabled={isRunning || !hasSavedReplays}
          >
            {!hasSavedReplays && <option value="">No saved replays</option>}
            {hasSavedReplays && replayHistory.map((entry) => (
              <option key={entry.id} value={entry.id}>
                {formatReplayLabel(entry)}
              </option>
            ))}
          </select>
          <button
            onClick={() => onRefreshHistory && onRefreshHistory()}
            className="btn-replay-refresh"
            disabled={isRunning || !onRefreshHistory}
          >
            Refresh
          </button>
        </div>
      </div>

      <div className="replay-controls">
        <button
          onClick={() => onLoadReplay && onLoadReplay(selectedReplayId)}
          className="btn-replay-load"
          disabled={isRunning || !canLoad}
        >
          Load Replay
        </button>
        <button
          onClick={onTogglePlay}
          className="btn-replay-play"
          disabled={isRunning || !canControl}
        >
          {isPlaying ? 'Stop' : 'Play'}
        </button>
        <button
          onClick={onStepBack}
          className="btn-replay-step"
          disabled={isRunning || !canControl || atStart}
        >
          Prev
        </button>
        <button
          onClick={onStepForward}
          className="btn-replay-step"
          disabled={isRunning || !canControl || atEnd}
        >
          Next
        </button>
        {isReplayMode && (
          <button
            onClick={onExitReplay}
            className="btn-replay-exit"
            disabled={isRunning}
          >
            Back to Live
          </button>
        )}
      </div>

      <div className="replay-speed">
        <label>Playback Speed: {Number(replaySpeed).toFixed(1)}x</label>
        <input
          type="range"
          min="0.5"
          max="5"
          step="0.1"
          value={replaySpeed}
          onChange={(event) => onReplaySpeedChange && onReplaySpeedChange(event.target.value)}
        />
      </div>

      <div className="replay-slider">
        <input
          type="range"
          min="0"
          max={Math.max(0, totalFrames - 1)}
          step="1"
          value={Math.min(replayIndex, Math.max(0, totalFrames - 1))}
          onChange={(event) => onSeek(parseInt(event.target.value, 10))}
          disabled={isRunning || !canControl}
        />
        <div className="replay-meta">
          <span>Frame: {frameLabel}</span>
          <span>Tick: {tickValue !== null ? tickValue : '--'}</span>
          <span>Time: {timeValue !== null ? `${timeValue.toFixed(1)}s` : '--'}</span>
        </div>
      </div>

      {error && <div className="replay-error">{error}</div>}
      {!isRunning && !canControl && !error && !hasSavedReplays && (
        <div className="replay-note">Run a match and stop it to capture replay data.</div>
      )}
      {!isRunning && !canControl && !error && hasSavedReplays && (
        <div className="replay-note">Select a saved replay and load it.</div>
      )}
      {isRunning && (
        <div className="replay-note">Stop the match to load replay data.</div>
      )}
    </div>
  )
}

export default ReplayPanel
