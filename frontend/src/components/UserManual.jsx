import React from 'react'
import './UserManual.css'

const MANUAL_SECTIONS = [
  {
    title: 'About the game',
    body: '8ToGo is a top-down arena where two AI teams fight short rounds. You do not control agents directly; you use the UI to start rounds, watch them, and review results.'
  },
  {
    title: 'Top bar',
    list: [
      'WS Connected / WS Offline shows the live connection state.',
      'Tick, Time, Mode, and Map update in real time; in CTF you also see capture progress.',
      'The Manual button opens this guide anytime.'
    ]
  },
  {
    title: 'Round controls',
    list: [
      'Start - starts the simulation.',
      'Stop - ends the current round and saves a replay to history.',
      'Step - advances one tick when the game is stopped.',
      'Reset - rebuilds the round with current settings, applies spawns, and resets scores.',
      'Rematch - appears after the round ends; starts a new round and keeps wins.'
    ]
  },
  {
    title: 'Round setup',
    list: [
      'Game Mode: Survival (no respawn), King of the Hill (control zone), Capture the Flag (flag).',
      'Respawn cooldown: seconds until respawn (KOTH/CTF only).',
      'Map: Default, Lanes, Crossroads, Diagonal.',
      'Communication: none, limited neighbors, limited hub/leader, unlimited.',
      'Max Distance and Rate Limit apply only to limited modes; empty Rate Limit = unlimited.',
      'Changes apply after Reset.'
    ]
  },
  {
    title: 'Speed',
    list: [
      'Game Speed adjusts live round speed between 0.5x and 5x.',
      'Playback Speed is separate and controls only the replay.'
    ]
  },
  {
    title: 'Spawn Editor',
    list: [
      'Enable editor turns on edit mode; you need a loaded map (Reset).',
      'The editor is locked during an active round.',
      'Select an agent (Place button), then click the map to change its position.',
      'Add agent allows tank/assault/support; each team must keep at least one of each role.',
      'Leader is unique per team and cannot be removed if it would be the only one.',
      'Clear custom spawns restores default spawns.',
      'Changes apply in-game after Reset.'
    ]
  },
  {
    title: 'What you see on the map',
    list: [
      'Teams are color-coded: Team 1 (Blue), Team 2 (Red).',
      'Role icons appear above agents; HP is shown as a bar; facing is marked with a line.',
      'The vision cone shows LoS; destructible obstacles show HP.',
      'Projectiles are colored dots matching team colors.',
      'KOTH: the control zone is marked and changes color by team.',
      'CTF: you see flags and base capture circles.',
      'Eliminated agents show Dead or the respawn timer (if enabled).'
    ]
  },
  {
    title: 'Selection and Agent Inspector',
    list: [
      'Click an agent to select; it is highlighted on the map.',
      'Status, respawn timer, HP, and ammo update in real time.',
      'Attributes: max HP, speed, damage/shot, reload, fire cooldown, LoS radius/angle.',
      'Combat stats: kills, deaths, damage, shots, distance.',
      'Current position (X, Y).'
    ]
  },
  {
    title: 'Statistics and results',
    list: [
      'In Statistics you see mode, tick, round time, and limits (Survival) or objective (CTF).',
      'Team comparison: alive, kills, damage, wins.',
      'Mode info: KOTH points, CTF captures, and respawn cooldown.',
      'At the end, the winner and reason appear (time/elimination).',
      'Analytics appears after Stop (average HP, average survival time).',
      'Charts fill over multiple rounds with Rematch; Reset clears them.'
    ]
  },
  {
    title: 'Communication Log',
    list: [
      'Messages between agents, with team filter and T1/T2 counters.',
      'Click a message for the full payload (type, target, position).',
      'Updates periodically while a round is running and shows recipients/topology.'
    ]
  },
  {
    title: 'Replay',
    list: [
      'The last 5 rounds are kept in memory (until backend restart).',
      'Pick a saved replay, press Refresh if you want an updated list, then Load Replay.',
      'Play/Stop, Prev/Next, and a slider to navigate frames.',
      'Playback Speed changes replay speed; tick and time appear under the slider.',
      'Back to Live returns to the current match.',
      'For a new replay, run a round and press Stop.'
    ]
  }
]

const UserManual = ({ open, onClose }) => {
  if (!open) return null

  return (
    <div className="manual-overlay" onClick={onClose}>
      <div className="manual-modal" onClick={(event) => event.stopPropagation()}>
        <div className="manual-header">
          <div>
            <div className="manual-title">User Manual</div>
            <div className="manual-subtitle">How to use the UI during a round</div>
          </div>
          <button className="manual-close" onClick={onClose}>
            Close
          </button>
        </div>
        <div className="manual-body">
          {MANUAL_SECTIONS.map((section) => (
            <div key={section.title} className="manual-section">
              <h3>{section.title}</h3>
              {section.body && <p>{section.body}</p>}
              {section.list && (
                <ul>
                  {section.list.map((item) => (
                    <li key={item}>{item}</li>
                  ))}
                </ul>
              )}
              {section.code && (
                <pre className="manual-code">
                  {section.code}
                </pre>
              )}
            </div>
          ))}
        </div>
      </div>
    </div>
  )
}

export default UserManual
