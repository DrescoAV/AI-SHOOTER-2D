import React from 'react'
import './AgentInspector.css'

const AgentInspector = ({ agent }) => {
  if (!agent) {
    return (
      <div className="agent-inspector">
        <h2>Agent Inspector</h2>
        <p className="no-selection">Click on an agent to inspect</p>
      </div>
    )
  }

  const hpPercentage = (agent.hp / agent.max_hp) * 100
  const ammoPercentage = (agent.ammo / agent.max_ammo) * 100
  const respawnRemaining = typeof agent.respawn_timer === 'number'
    ? Math.max(0, agent.respawn_timer)
    : null

  return (
    <div className="agent-inspector">
      <h2>Agent Inspector</h2>

      <div className="agent-header">
        <div className="agent-id">{agent.id}</div>
        <div className={`team-badge team-${agent.team_id}`}>
          Team {agent.team_id}
        </div>
      </div>

      <div className="agent-role">
        <span className="role-icon">
          {agent.role === 'leader' && '👑'}
          {agent.role === 'tank' && '🛡️'}
          {agent.role === 'assault' && '⚔️'}
          {agent.role === 'support' && '➕'}
        </span>
        <span className="role-name">{agent.role.toUpperCase()}</span>
      </div>

      <div className="agent-stats">
        <div className="stat-row">
          <span className="stat-label">Status:</span>
          <span className={`stat-value ${agent.alive ? 'alive' : 'dead'}`}>
            {agent.alive ? 'Alive' : 'Dead'}
          </span>
        </div>
        {!agent.alive && respawnRemaining !== null && (
          <div className="stat-row">
            <span className="stat-label">Respawn in:</span>
            <span className="stat-value">
              {`${respawnRemaining.toFixed(1)}s`}
            </span>
          </div>
        )}

        <div className="stat-row">
          <span className="stat-label">HP:</span>
          <div className="stat-bar-container">
            <div className="stat-bar hp" style={{ width: `${hpPercentage}%` }}></div>
            <span className="stat-value">{agent.hp}/{agent.max_hp}</span>
          </div>
        </div>

        <div className="stat-row">
          <span className="stat-label">Ammo:</span>
          <div className="stat-bar-container">
            <div className="stat-bar ammo" style={{ width: `${ammoPercentage}%` }}></div>
            <span className="stat-value">{agent.ammo}/{agent.max_ammo}</span>
          </div>
        </div>

        <div className="stat-row">
          <span className="stat-label">Reloading:</span>
          <span className="stat-value">{agent.is_reloading ? 'Yes' : 'No'}</span>
        </div>
      </div>

      <div className="agent-attributes">
        <h3>Core Attributes</h3>
        <div className="stat-grid">
          <div className="stat-item">
            <span className="stat-label">Max HP</span>
            <span className="stat-value large">{agent.max_hp}</span>
          </div>
          <div className="stat-item">
            <span className="stat-label">Speed</span>
            <span className="stat-value large">{agent.speed}</span>
          </div>
          <div className="stat-item">
            <span className="stat-label">Damage / Shot</span>
            <span className="stat-value large">{agent.damage}</span>
          </div>
          <div className="stat-item">
            <span className="stat-label">Max Ammo</span>
            <span className="stat-value large">{agent.max_ammo}</span>
          </div>
          <div className="stat-item">
            <span className="stat-label">Reload Time</span>
            <span className="stat-value large">{agent.reload_time?.toFixed ? agent.reload_time.toFixed(2) : agent.reload_time}s</span>
          </div>
          <div className="stat-item">
            <span className="stat-label">Fire Cooldown</span>
            <span className="stat-value large">{agent.fire_cooldown?.toFixed ? agent.fire_cooldown.toFixed(2) : agent.fire_cooldown}s</span>
          </div>
          <div className="stat-item">
            <span className="stat-label">LoS Radius</span>
            <span className="stat-value large">{agent.los_radius}</span>
          </div>
          <div className="stat-item">
            <span className="stat-label">LoS Angle</span>
            <span className="stat-value large">
              {agent.los_angle ? Math.round((agent.los_angle * 180) / Math.PI) : '-'}
              °
            </span>
          </div>
        </div>
      </div>

      <div className="combat-stats">
        <h3>Combat Stats</h3>
        <div className="stat-grid">
          <div className="stat-item">
            <span className="stat-label">Kills</span>
            <span className="stat-value large">{agent.kills}</span>
          </div>
          <div className="stat-item">
            <span className="stat-label">Deaths</span>
            <span className="stat-value large">{agent.deaths}</span>
          </div>
          <div className="stat-item">
            <span className="stat-label">Damage Dealt</span>
            <span className="stat-value large">{agent.damage_dealt}</span>
          </div>
          <div className="stat-item">
            <span className="stat-label">Damage Taken</span>
            <span className="stat-value large">{agent.damage_taken}</span>
          </div>
          <div className="stat-item">
            <span className="stat-label">Shots Fired</span>
            <span className="stat-value large">{agent.shots_fired}</span>
          </div>
          <div className="stat-item">
            <span className="stat-label">Distance Traveled</span>
            <span className="stat-value large">{Math.round(agent.distance_traveled)}</span>
          </div>
        </div>
      </div>

      <div className="position-info">
        <h3>Position</h3>
        <div className="position-values">
          <span>X: {Math.round(agent.position.x)}</span>
          <span>Y: {Math.round(agent.position.y)}</span>
        </div>
      </div>
    </div>
  )
}

export default AgentInspector
