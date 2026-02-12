import React from 'react'
import StatsCharts from './StatsCharts'
import './StatsPanel.css'

const StatsPanel = ({ gameState, analytics, teamWins, roundSeries }) => {
  if (!gameState) {
    return (
      <div className="stats-panel">
        <h2>Statistics</h2>
        <p className="no-data">No game data available</p>
      </div>
    )
  }

  const team1Agents = gameState.agents?.filter(a => a.team_id === 1) || []
  const team2Agents = gameState.agents?.filter(a => a.team_id === 2) || []

  const team1Alive = team1Agents.filter(a => a.alive).length
  const team2Alive = team2Agents.filter(a => a.alive).length

  const team1Kills = team1Agents.reduce((sum, a) => sum + a.kills, 0)
  const team2Kills = team2Agents.reduce((sum, a) => sum + a.kills, 0)

  const team1Damage = team1Agents.reduce((sum, a) => sum + a.damage_dealt, 0)
  const team2Damage = team2Agents.reduce((sum, a) => sum + a.damage_dealt, 0)
  const modeState = gameState.game_mode || {}
  const isSurvival = modeState.mode === 'survival'
  const isCTF = modeState.mode === 'ctf'
  const gameOver = Boolean(modeState.game_over)
  const winnerText = modeState.winner ? `Team ${modeState.winner}` : (gameOver ? 'Tie' : null)
  const winnerClass = modeState.winner ? `team-${modeState.winner}` : 'tie'
  const ctfGoal = modeState.win_captures || 3
  const lastCaptureTeam = modeState.last_capture_team
  const resolutionText = (() => {
    if (!gameOver) return null
    if (modeState.resolution === 'time_limit') {
      if (modeState.resolution_detail === 'alive_count') return 'Time expired - more agents alive'
      if (modeState.resolution_detail === 'damage') return 'Time expired - higher total damage'
      if (modeState.resolution_detail === 'damage_tie') return 'Time expired - perfect tie'
      return 'Time expired'
    }
    if (modeState.resolution === 'elimination') {
      if (modeState.resolution_detail === 'team_1_eliminated') return 'Team 1 eliminated'
      if (modeState.resolution_detail === 'team_2_eliminated') return 'Team 2 eliminated'
      if (modeState.resolution_detail === 'double_elimination') return 'Both teams eliminated'
      return 'Elimination'
    }
    return null
  })()

  return (
    <div className="stats-panel">
      <h2>Statistics</h2>

      <div className="game-status">
        <div className="status-item">
          <span className="label">Mode:</span>
          <span className="value">{gameState.game_mode?.mode || 'N/A'}</span>
        </div>
        <div className="status-item">
          <span className="label">Tick:</span>
          <span className="value">{gameState.tick}</span>
        </div>
        <div className="status-item">
          <span className="label">Time:</span>
          <span className="value">{gameState.game_time?.toFixed(1)}s</span>
        </div>
        {isSurvival && (
          <div className="status-item">
            <span className="label">Limit:</span>
            <span className="value">
              {modeState.time_limit ? `${Number(modeState.time_limit).toFixed(0)}s` : 'Until a team dies'}
            </span>
          </div>
        )}
        {isSurvival && modeState.time_limit && (
          <div className="status-item">
            <span className="label">Remaining:</span>
            <span className="value">{Math.max(0, Number(modeState.remaining_time || 0)).toFixed(1)}s</span>
          </div>
        )}
        {isCTF && (
          <div className="status-item">
            <span className="label">Objective:</span>
            <span className="value">First to {ctfGoal} captures</span>
          </div>
        )}
        {winnerText && (
          <div className="status-item winner">
            <span className="label">Winner:</span>
            <span className={`value ${winnerClass}`}>
              {winnerText}
            </span>
          </div>
        )}
        {resolutionText && (
          <div className="status-item">
            <span className="label">Decision:</span>
            <span className="value">{resolutionText}</span>
          </div>
        )}
      </div>

      <div className="team-comparison">
        <h3>Team Comparison</h3>

        <div className="comparison-row">
          <div className="team-stat team-1">
            <span className="team-label">Team 1</span>
            <span className="team-value">{team1Alive}/{team1Agents.length}</span>
          </div>
          <div className="stat-name">Alive</div>
          <div className="team-stat team-2">
            <span className="team-value">{team2Alive}/{team2Agents.length}</span>
            <span className="team-label">Team 2</span>
          </div>
        </div>

        <div className="comparison-row">
          <div className="team-stat team-1">
            <span className="team-value">{team1Kills}</span>
          </div>
          <div className="stat-name">Kills</div>
          <div className="team-stat team-2">
            <span className="team-value">{team2Kills}</span>
          </div>
        </div>

        <div className="comparison-row">
          <div className="team-stat team-1">
            <span className="team-value">{team1Damage}</span>
          </div>
          <div className="stat-name">Damage</div>
          <div className="team-stat team-2">
            <span className="team-value">{team2Damage}</span>
          </div>
        </div>

        <div className="comparison-row">
          <div className="team-stat team-1">
            <span className="team-value">{gameState.team_wins?.[1] || 0}</span>
          </div>
          <div className="stat-name">Wins</div>
          <div className="team-stat team-2">
            <span className="team-value">{gameState.team_wins?.[2] || 0}</span>
          </div>
        </div>

      </div>

      {gameState.game_mode?.mode === 'koth' && gameState.game_mode.team_points && (
        <div className="mode-specific">
          <h3>KOTH Points</h3>
          <div className="points-display">
            <div className="points-team team-1">
              <span className="label">Team 1</span>
              <span className="value">{gameState.game_mode.team_points[1]}</span>
            </div>
            <div className="points-team team-2">
              <span className="label">Team 2</span>
              <span className="value">{gameState.game_mode.team_points[2]}</span>
            </div>
          </div>
          {typeof gameState.game_mode.respawn_cooldown === 'number' && (
            <div className="capture-note">
              Respawn cooldown: {gameState.game_mode.respawn_cooldown.toFixed(1)}s
            </div>
          )}
        </div>
      )}

      {gameState.game_mode?.mode === 'ctf' && gameState.game_mode.captures && (
        <div className="mode-specific">
          <h3>Flag Captures</h3>
          <div className="points-display">
            <div className="points-team team-1">
              <span className="label">Team 1</span>
              <span className="value">
                {(gameState.game_mode.captures[1] || 0)}/{ctfGoal}
              </span>
            </div>
            <div className="points-team team-2">
              <span className="label">Team 2</span>
              <span className="value">
                {(gameState.game_mode.captures[2] || 0)}/{ctfGoal}
              </span>
            </div>
          </div>
          {lastCaptureTeam && (
            <div className="capture-note">
              Last capture: <span className={`team-${lastCaptureTeam}`}>Team {lastCaptureTeam}</span>
            </div>
          )}
          {typeof gameState.game_mode.respawn_cooldown === 'number' && (
            <div className="capture-note">
              Respawn cooldown: {gameState.game_mode.respawn_cooldown.toFixed(1)}s
            </div>
          )}
        </div>
      )}

      {analytics && (
        <div className="analytics-section">
          <h3>Analytics</h3>
          <div className="analytics-grid">
            {analytics.team_summary && (
              <>
                <div className="analytics-item">
                  <span className="label">T1 Avg HP</span>
                  <span className="value">{analytics.team_summary.team1.avg_hp_remaining}</span>
                </div>
                <div className="analytics-item">
                  <span className="label">T2 Avg HP</span>
                  <span className="value">{analytics.team_summary.team2.avg_hp_remaining}</span>
                </div>
                <div className="analytics-item">
                  <span className="label">T1 Survival</span>
                  <span className="value">{analytics.team_summary.team1.avg_survival_time}s</span>
                </div>
                <div className="analytics-item">
                  <span className="label">T2 Survival</span>
                  <span className="value">{analytics.team_summary.team2.avg_survival_time}s</span>
                </div>
              </>
            )}
          </div>
        </div>
      )}

      <StatsCharts rounds={roundSeries} />
    </div>
  )
}

export default StatsPanel
