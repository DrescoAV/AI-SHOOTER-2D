import React, { useState, useEffect, useCallback } from 'react'
import { getMessages } from '../services/api'
import './MessageLog.css'

const TEAM_FILTERS = [
  { label: 'All Teams', value: null },
  { label: 'Team 1', value: 1 },
  { label: 'Team 2', value: 2 }
]

const MAX_MESSAGES = 40

const MessageLog = ({ isRunning, gameOver }) => {
  const [messages, setMessages] = useState([])
  const [teamCounts, setTeamCounts] = useState({})
  const [selectedTeam, setSelectedTeam] = useState(null)
  const [loading, setLoading] = useState(false)
  const [selectedMessage, setSelectedMessage] = useState(null)

  const fetchMessages = useCallback(async () => {
    try {
      setLoading(true)
      const response = await getMessages(selectedTeam)
      if (response.success) {
        setMessages((response.messages || []).slice(-MAX_MESSAGES))
        setTeamCounts(response.team_counts || {})
      }
    } catch (error) {
      console.error('Error fetching messages:', error)
    } finally {
      setLoading(false)
    }
  }, [selectedTeam])

  useEffect(() => {
    if (!isRunning || gameOver) {
      return
    }

    fetchMessages()
    const interval = setInterval(fetchMessages, 3000)
    return () => clearInterval(interval)
  }, [fetchMessages, isRunning, gameOver])

  useEffect(() => {
    if (!isRunning || gameOver) {
      fetchMessages()
    }
  }, [fetchMessages, isRunning, gameOver])

  return (
    <div className="message-log">
      <div className="message-log__header">
        <h3>Communication Log</h3>
        <div className="message-log__filters">
          {TEAM_FILTERS.map(filter => (
            <button
              key={filter.label}
              className={`filter-btn ${selectedTeam === filter.value ? 'active' : ''}`}
              onClick={() => setSelectedTeam(filter.value)}
            >
              {filter.label}
            </button>
          ))}
        </div>
      </div>
      <div className="message-log__list">
        <div className="message-log__counts">
          <span>T1: {teamCounts[1] || 0}</span>
          <span>T2: {teamCounts[2] || 0}</span>
        </div>
        {loading && <div className="message-log__loading inline">Updating…</div>}
        {messages.length === 0 && (
          <div className="message-log__empty">No messages yet.</div>
        )}
        {messages.length > 0 && (
          <ul>
            {messages.map((msg, index) => (
              <li
                key={`${msg.game_time ?? index}-${index}`}
                className={`team-${msg.sender_team || 'unknown'} ${selectedMessage === msg ? 'selected' : ''}`}
                onClick={() => setSelectedMessage(msg)}
              >
                <div className="msg-meta">
                  <span className="msg-team">Team {msg.sender_team || '?'}</span>
                  <span className="msg-time">
                    Game: {msg.game_time !== undefined ? `${msg.game_time.toFixed(1)}s` : '—'}
                  </span>
                  <span className="msg-id">{msg.sender_id}</span>
                </div>
                <div className="msg-body">
                  <span className="msg-type">{msg.message?.type || 'UNKNOWN'}</span>
                  {msg.message?.agent_id && (
                    <span className="msg-target">→ {msg.message.agent_id}</span>
                  )}
                  {msg.message?.position && (
                    <span className="msg-pos">
                      ({Math.round(msg.message.position.x)},{' '}
                      {Math.round(msg.message.position.y)})
                    </span>
                  )}
                </div>
                <div className="msg-recipients">
                  Recipients ({msg.recipients?.length || 0}):{' '}
                  {msg.recipients && msg.recipients.length > 0
                    ? msg.recipients.map(r => `${r.id || 'unknown'}(T${r.team_id || '?'})`).join(', ')
                    : '—'}
                </div>
                {msg.topology && (
                  <div className="msg-topology">Topology: {msg.topology}</div>
                )}
              </li>
            ))}
          </ul>
        )}
      </div>
      {selectedMessage && (
        <div className="message-log__detail">
          <div className="detail-header">
            <div className="detail-meta">
              <span>Sender: {selectedMessage.sender_id}</span>
              <span>Team: {selectedMessage.sender_team || '?'}</span>
              <span>Game: {selectedMessage.game_time?.toFixed(1) ?? '—'}s</span>
            </div>
            <button onClick={() => setSelectedMessage(null)}>×</button>
          </div>
          <pre>{JSON.stringify(selectedMessage.message, null, 2)}</pre>
        </div>
      )}
    </div>
  )
}

export default MessageLog
