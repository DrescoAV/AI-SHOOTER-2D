import React, { useState } from 'react'
import './ControlsPanel.css'

const ControlsPanel = ({
  isRunning,
  onStart,
  onStop,
  onStep,
  onReset,
  onRematch,
  config,
  onConfigChange,
  gameOver,
  speed = 1,
  onSpeedChange,
  spawnEditor
}) => {
  const [newAgentTeam, setNewAgentTeam] = useState(1)
  const [newAgentRole, setNewAgentRole] = useState('assault')
  const editorAgents = spawnEditor?.agents || []
  const editorEnabled = Boolean(spawnEditor?.enabled)
  const editorDisabled = Boolean(spawnEditor?.disabled)

  const roleCounts = {
    1: { leader: 0, tank: 0, assault: 0, support: 0 },
    2: { leader: 0, tank: 0, assault: 0, support: 0 }
  }
  editorAgents.forEach(agent => {
    const teamCounts = roleCounts[agent.team_id]
    if (teamCounts && Object.prototype.hasOwnProperty.call(teamCounts, agent.role)) {
      teamCounts[agent.role] += 1
    }
  })

  const canRemoveAgent = (agent) => {
    const teamCounts = roleCounts[agent.team_id] || {}
    return (teamCounts[agent.role] || 0) > 1
  }

  const canAddLeader = (teamId) => {
    const teamCounts = roleCounts[teamId] || {}
    return (teamCounts.leader || 0) < 1
  }
  return (
    <div className="controls-panel">
      <h2>🎮 Controls</h2>
      
      <div className="controls-buttons">
        {gameOver ? (
          <button
            onClick={onRematch}
            className="btn-rematch"
          >
            🔁 Rematch
          </button>
        ) : (
          <button
            onClick={onStart}
            disabled={isRunning}
            className="btn-start"
          >
            ▶️ Start
          </button>
        )}
        <button
          onClick={onStop}
          disabled={!isRunning}
          className="btn-stop"
        >
          ⏹️ Stop
        </button>
        <button
          onClick={onStep}
          disabled={isRunning}
          className="btn-step"
        >
          ⏭️ Step
        </button>
        <button
          onClick={onReset}
          className="btn-reset"
        >
          🔄 Reset
        </button>
      </div>

      <div className="config-section">
        <h3>Configuration</h3>
        
        <div className="config-item">
          <label>Game Mode:</label>
          <select
            value={config.mode}
            onChange={(e) => onConfigChange({ ...config, mode: e.target.value })}
            disabled={isRunning}
          >
            <option value="survival">Survival</option>
            <option value="koth">King of the Hill</option>
            <option value="ctf">Capture the Flag</option>
          </select>
        </div>

        {config.mode === 'koth' && (
          <div className="config-item">
            <label>Respawn cooldown (seconds):</label>
            <input
              type="number"
              value={config.koth_respawn_cooldown}
              onChange={(e) => {
                const value = Math.max(0, parseFloat(e.target.value) || 0)
                onConfigChange({ ...config, koth_respawn_cooldown: value })
              }}
              disabled={isRunning}
              min="0"
              step="0.5"
            />
          </div>
        )}

        {config.mode === 'ctf' && (
          <div className="config-item">
            <label>Respawn cooldown (seconds):</label>
            <input
              type="number"
              value={config.ctf_respawn_cooldown}
              onChange={(e) => {
                const value = Math.max(0, parseFloat(e.target.value) || 0)
                onConfigChange({ ...config, ctf_respawn_cooldown: value })
              }}
              disabled={isRunning}
              min="0"
              step="0.5"
            />
          </div>
        )}

        <div className="config-item">
          <label>Map:</label>
          <select
            value={config.map}
            onChange={(e) => onConfigChange({ ...config, map: e.target.value })}
            disabled={isRunning}
          >
            <option value="default">Default</option>
            <option value="lanes">Lanes</option>
            <option value="crossroads">Crossroads</option>
            <option value="diagonal">Diagonal</option>
          </select>
        </div>

        <div className="config-item">
          <label>Communication:</label>
          <select
            value={config.communication_topology}
            onChange={(e) => onConfigChange({ ...config, communication_topology: e.target.value })}
            disabled={isRunning}
          >
            <option value="none">No communication</option>
            <option value="limited_neighbors">Limited - nearest neighbors</option>
            <option value="limited_hub">Limited - hub/leader</option>
            <option value="unlimited">Unlimited</option>
          </select>
        </div>

        <div className="config-item">
          <label>Max Distance:</label>
          <input
            type="number"
            value={config.max_distance}
            onChange={(e) => onConfigChange({ ...config, max_distance: parseInt(e.target.value) })}
            disabled={isRunning}
            min="100"
            max="1000"
            step="50"
          />
        </div>

        <div className="config-item">
          <label>Rate Limit (msg/sec, empty = unlimited):</label>
          <input
            type="number"
            value={config.rate_limit_per_second}
            onChange={(e) => onConfigChange({ ...config, rate_limit_per_second: e.target.value === '' ? '' : parseInt(e.target.value) || 0 })}
            disabled={isRunning}
            min="0"
            step="1"
          />
        </div>
      </div>

      <div className="config-section">
        <h3>Speed</h3>
        <div className="config-item">
          <label>Game Speed: {Number(speed).toFixed(1)}x</label>
          <input
            type="range"
            min="0.5"
            max="5"
            step="0.1"
            value={speed}
            onChange={(e) => onSpeedChange && onSpeedChange(e.target.value)}
          />
        </div>
      </div>

      <div className="config-section">
        <h3>Spawn Editor</h3>
        <button
          className="btn-spawn-editor"
          onClick={() => spawnEditor?.onToggle && spawnEditor.onToggle()}
          disabled={editorDisabled}
        >
          {editorEnabled ? 'Disable editor' : 'Enable editor'}
        </button>
        {spawnEditor?.error && (
          <div className="spawn-editor__error">{spawnEditor.error}</div>
        )}
        {editorEnabled && (
          <div className="spawn-editor">
            <div className="spawn-editor__note">
              Select an agent, then click on the map to set its position. Press Reset to apply.
            </div>
            <div className="spawn-editor__add">
              <label>Team:</label>
              <select
                value={newAgentTeam}
                onChange={(e) => setNewAgentTeam(parseInt(e.target.value, 10))}
                disabled={editorDisabled}
              >
                <option value={1}>Team 1</option>
                <option value={2}>Team 2</option>
              </select>
              <label>Role:</label>
              <select
                value={newAgentRole}
                onChange={(e) => setNewAgentRole(e.target.value)}
                disabled={editorDisabled}
              >
                <option value="tank">Tank</option>
                <option value="assault">Assault</option>
                <option value="support">Support</option>
              </select>
              <button
                className="btn-add-agent"
                onClick={() => spawnEditor?.onAddAgent && spawnEditor.onAddAgent(newAgentTeam, newAgentRole)}
                disabled={editorDisabled || (newAgentRole === 'leader' && !canAddLeader(newAgentTeam))}
              >
                Add agent
              </button>
            </div>

            <div className="spawn-editor__teams">
              {[1, 2].map(teamId => (
                <div key={teamId} className="spawn-editor__team">
                  <div className="spawn-editor__team-title">Team {teamId}</div>
                  {editorAgents.filter(agent => agent.team_id === teamId).map(agent => (
                    <div
                      key={agent.id}
                      className={`spawn-editor__row ${spawnEditor?.selectedAgentId === agent.id ? 'selected' : ''}`}
                    >
                      <span className="spawn-editor__role">{agent.role}</span>
                      <span className="spawn-editor__pos">
                        ({Math.round(agent.position?.x ?? 0)},{' '}
                        {Math.round(agent.position?.y ?? 0)})
                      </span>
                      <div className="spawn-editor__row-actions">
                        <button
                          className="btn-place-agent"
                          onClick={() => spawnEditor?.onSelectAgent && spawnEditor.onSelectAgent(agent.id)}
                          disabled={editorDisabled}
                        >
                          Place
                        </button>
                        <button
                          className="btn-remove-agent"
                          onClick={() => spawnEditor?.onRemoveAgent && spawnEditor.onRemoveAgent(agent.id)}
                          disabled={editorDisabled || !canRemoveAgent(agent)}
                        >
                          Remove
                        </button>
                      </div>
                    </div>
                  ))}
                </div>
              ))}
            </div>

            <button
              className="btn-clear-spawns"
              onClick={() => spawnEditor?.onClear && spawnEditor.onClear()}
              disabled={editorDisabled}
            >
              Clear custom spawns
            </button>
          </div>
        )}
      </div>

      <div className="legend">
        <h3>Legend</h3>
        <div className="legend-item">
          <span className="color-box team1"></span>
          <span>Team 1 (Blue)</span>
        </div>
        <div className="legend-item">
          <span className="color-box team2"></span>
          <span>Team 2 (Red)</span>
        </div>
        <div className="legend-item">
          <span>👑</span>
          <span>Leader</span>
        </div>
        <div className="legend-item">
          <span>🛡️</span>
          <span>Tank</span>
        </div>
        <div className="legend-item">
          <span>⚔️</span>
          <span>Assault</span>
        </div>
        <div className="legend-item">
          <span>➕</span>
          <span>Support</span>
        </div>
      </div>
    </div>
  )
}

export default ControlsPanel
