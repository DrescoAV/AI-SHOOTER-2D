import React, { useState, useEffect, useCallback, useRef } from 'react'
import GameCanvas from './components/GameCanvas'
import ControlsPanel from './components/ControlsPanel'
import ReplayPanel from './components/ReplayPanel'
import AgentInspector from './components/AgentInspector'
import StatsPanel from './components/StatsPanel'
import MessageLog from './components/MessageLog'
import UserManual from './components/UserManual'
import { getAnalytics, getReplay, getReplayHistory } from './services/api'
import {
  subscribeToState,
  subscribeToControlResponses,
  subscribeToSocketStatus,
  requestStateSnapshot,
  emitControlAction
} from './services/socket'
import './App.css'

const DEFAULT_KOTH_RESPAWN_COOLDOWN = 6
const DEFAULT_CTF_RESPAWN_COOLDOWN = 6
const REPLAY_BASE_FRAME_MS = 1000 / 60
const MAP_WIDTH = 1200
const MAP_HEIGHT = 800
const AGENT_RADIUS = 15
const TEAM_BASES = {
  1: { x: 150, y: 400 },
  2: { x: 1050, y: 400 }
}
const COMM_LABELS = {
  none: 'No communication',
  limited_neighbors: 'Limited - nearest neighbors',
  limited_hub: 'Limited - hub/leader',
  unlimited: 'Unlimited'
}
const MAP_LABELS = {
  'default': 'Default',
  lanes: 'Lanes',
  crossroads: 'Crossroads',
  diagonal: 'Diagonal'
}

const clampValue = (value, min, max) => Math.max(min, Math.min(max, value))
const buildTeamTotals = (agents = []) => {
  const totals = {
    1: { damage: 0, kills: 0, shots: 0, distance: 0 },
    2: { damage: 0, kills: 0, shots: 0, distance: 0 }
  }

  agents.forEach(agent => {
    const teamTotals = totals[agent.team_id]
    if (!teamTotals) return
    teamTotals.damage += Number(agent.damage_dealt) || 0
    teamTotals.kills += Number(agent.kills) || 0
    teamTotals.shots += Number(agent.shots_fired) || 0
    teamTotals.distance += Number(agent.distance_traveled) || 0
  })

  return totals
}

const countAliveByTeam = (agents = []) => {
  const counts = { 1: 0, 2: 0 }
  agents.forEach(agent => {
    if (!agent.alive) return
    if (counts[agent.team_id] !== undefined) {
      counts[agent.team_id] += 1
    }
  })
  return counts
}

const computeZonePresence = (agents = [], zone) => {
  if (!zone?.center || typeof zone.radius !== 'number') {
    return { 1: false, 2: false }
  }
  const radiusSq = zone.radius * zone.radius
  const center = zone.center
  let team1 = false
  let team2 = false

  agents.forEach(agent => {
    if (!agent.alive) return
    const dx = (agent.position?.x ?? 0) - center.x
    const dy = (agent.position?.y ?? 0) - center.y
    if ((dx * dx + dy * dy) <= radiusSq) {
      if (agent.team_id === 1) team1 = true
      if (agent.team_id === 2) team2 = true
    }
  })

  return { 1: team1, 2: team2 }
}

function App() {
  const [gameState, setGameState] = useState(null)
  const [liveGameState, setLiveGameState] = useState(null)
  const [selectedAgentId, setSelectedAgentId] = useState(null)
  const [analytics, setAnalytics] = useState(null)
  const [isRunning, setIsRunning] = useState(false)
  const [teamWins, setTeamWins] = useState({1: 0, 2: 0})
  const [roundSeries, setRoundSeries] = useState([])
  const [replayData, setReplayData] = useState([])
  const [replayIndex, setReplayIndex] = useState(0)
  const [isReplayMode, setIsReplayMode] = useState(false)
  const [isReplayPlaying, setIsReplayPlaying] = useState(false)
  const [gameSpeed, setGameSpeed] = useState(1.0)
  const [replaySpeed, setReplaySpeed] = useState(1.0)
  const [replayError, setReplayError] = useState(null)
  const [replayHistory, setReplayHistory] = useState([])
  const [selectedReplayId, setSelectedReplayId] = useState(null)
  const [showManual, setShowManual] = useState(false)
  const replayModeRef = useRef(false)
  const replayIndexRef = useRef(0)
  const replayIndexFloatRef = useRef(0)
  const roundAccumulatorRef = useRef(null)
  const roundIndexRef = useRef(0)
  const configRef = useRef(null)
  const spawnAgentIdRef = useRef(0)
  const [spawnEditorEnabled, setSpawnEditorEnabled] = useState(false)
  const [spawnEditorAgents, setSpawnEditorAgents] = useState(null)
  const [spawnEditorObstacles, setSpawnEditorObstacles] = useState(null)
  const [spawnEditorError, setSpawnEditorError] = useState(null)
  const [placingAgentId, setPlacingAgentId] = useState(null)
  const [config, setConfig] = useState({
    mode: 'survival',
    map: 'default',
    communication_topology: 'limited_neighbors',
    max_distance: 500,
    rate_limit_per_second: '',
    survival_time_limit: null,
    koth_respawn_cooldown: DEFAULT_KOTH_RESPAWN_COOLDOWN,
    ctf_respawn_cooldown: DEFAULT_CTF_RESPAWN_COOLDOWN
  })
  const [socketConnected, setSocketConnected] = useState(false)

  useEffect(() => {
    configRef.current = config
  }, [config])

  const fetchAnalytics = useCallback(async () => {
    try {
      const data = await getAnalytics()
      if (data.success) {
        setAnalytics(data.analytics)
      }
    } catch (error) {
      console.error('Error fetching analytics:', error)
    }
  }, [])

  const fetchReplay = useCallback(async (requestedId = null) => {
    setReplayError(null)
    try {
      const replayId = requestedId ?? selectedReplayId
      const data = await getReplay(replayId)
      if (data.success && Array.isArray(data.replay_data)) {
        const frames = data.replay_data
        setReplayData(frames)
        setIsReplayPlaying(false)
        if (data.replay_meta?.id) {
          setSelectedReplayId(data.replay_meta.id)
        }
        if (frames.length > 0) {
          const lastIndex = frames.length - 1
          setReplayIndex(lastIndex)
          replayIndexFloatRef.current = lastIndex
          replayIndexRef.current = lastIndex
          setIsReplayMode(true)
        } else {
          setReplayIndex(0)
          replayIndexFloatRef.current = 0
          replayIndexRef.current = 0
          setIsReplayMode(false)
        }
      } else {
        setReplayData([])
        setReplayIndex(0)
        replayIndexFloatRef.current = 0
        replayIndexRef.current = 0
        setIsReplayMode(false)
        setIsReplayPlaying(false)
        setReplayError(data.error || 'Replay unavailable')
      }
    } catch (error) {
      console.error('Error fetching replay:', error)
      setReplayData([])
      setReplayIndex(0)
      replayIndexFloatRef.current = 0
      replayIndexRef.current = 0
      setIsReplayMode(false)
      setIsReplayPlaying(false)
      setReplayError('Failed to fetch replay')
    }
  }, [selectedReplayId])

  const fetchReplayHistory = useCallback(async () => {
    setReplayError(null)
    try {
      const data = await getReplayHistory()
      if (data.success && Array.isArray(data.replays)) {
        setReplayHistory(data.replays)
      } else {
        setReplayHistory([])
      }
    } catch (error) {
      console.error('Error fetching replay history:', error)
      setReplayHistory([])
      setReplayError('Failed to fetch replay history')
    }
  }, [])

  const finalizeRound = useCallback((accumulator, state, agents) => {
    if (!accumulator) return
    const totals = buildTeamTotals(agents)
    const baseTotals = accumulator.base_totals || {
      1: { damage: 0, kills: 0, shots: 0, distance: 0 },
      2: { damage: 0, kills: 0, shots: 0, distance: 0 }
    }
    const sampleCount = accumulator.alive_samples || 0
    const aliveAvg1 = sampleCount ? accumulator.alive_sum[1] / sampleCount : 0
    const aliveAvg2 = sampleCount ? accumulator.alive_sum[2] / sampleCount : 0
    const mode = state.game_mode?.mode || accumulator.mode || 'unknown'
    const captures = state.game_mode?.captures || {}
    const roundIndex = roundIndexRef.current + 1
    const diffValue = (value, base) => Math.max(0, (value || 0) - (base || 0))

    const roundSummary = {
      index: roundIndex,
      mode,
      map: accumulator.map,
      communication: accumulator.communication,
      communication_label: accumulator.communication_label,
      duration: Number(state.game_time || 0),
      winner: state.game_mode?.winner ?? null,
      team1: {
        damage: diffValue(totals[1].damage, baseTotals[1].damage),
        kills: diffValue(totals[1].kills, baseTotals[1].kills),
        shots: diffValue(totals[1].shots, baseTotals[1].shots),
        distance: diffValue(totals[1].distance, baseTotals[1].distance),
        alive_avg: aliveAvg1,
        control_time: mode === 'koth' ? accumulator.control_time[1] : 0,
        captures: mode === 'ctf' ? (captures[1] || 0) : 0
      },
      team2: {
        damage: diffValue(totals[2].damage, baseTotals[2].damage),
        kills: diffValue(totals[2].kills, baseTotals[2].kills),
        shots: diffValue(totals[2].shots, baseTotals[2].shots),
        distance: diffValue(totals[2].distance, baseTotals[2].distance),
        alive_avg: aliveAvg2,
        control_time: mode === 'koth' ? accumulator.control_time[2] : 0,
        captures: mode === 'ctf' ? (captures[2] || 0) : 0
      }
    }

    roundIndexRef.current = roundIndex
    setRoundSeries(prev => [...prev, roundSummary])
    roundAccumulatorRef.current = null
  }, [])

  const updateRoundTracking = useCallback((state) => {
    if (!state || replayModeRef.current) return

    const running = Boolean(state.running)
    const gameOver = Boolean(state.game_mode?.game_over)
    const tick = typeof state.tick === 'number' ? state.tick : null
    const gameTime = typeof state.game_time === 'number' ? state.game_time : null
    const agents = state.agents || []

    if (roundAccumulatorRef.current) {
      const prevTick = roundAccumulatorRef.current.last_tick
      const prevTime = roundAccumulatorRef.current.last_time
      if ((tick !== null && tick < prevTick) || (gameTime !== null && gameTime < prevTime)) {
        roundAccumulatorRef.current = null
      }
    }

    if (!roundAccumulatorRef.current && running) {
      const cfg = configRef.current || {}
      const mapValue = cfg.map || 'unknown'
      const commValue = cfg.communication_topology || 'unknown'
      roundAccumulatorRef.current = {
        mode: state.game_mode?.mode || cfg.mode || 'unknown',
        map: MAP_LABELS[mapValue] || mapValue,
        communication: commValue,
        communication_label: COMM_LABELS[commValue] || commValue,
        base_totals: buildTeamTotals(agents),
        alive_sum: { 1: 0, 2: 0 },
        alive_samples: 0,
        control_time: { 1: 0, 2: 0 },
        last_time: gameTime ?? 0,
        last_tick: (tick ?? 0) - 1
      }
    }

    const accumulator = roundAccumulatorRef.current
    if (!accumulator) return

    const nextTick = tick ?? accumulator.last_tick + 1
    if (nextTick <= accumulator.last_tick) {
      if (gameOver) {
        finalizeRound(accumulator, state, agents)
      }
      return
    }

    const dt = gameTime !== null ? Math.max(0, gameTime - accumulator.last_time) : 0
    const aliveCounts = countAliveByTeam(agents)
    accumulator.alive_sum[1] += aliveCounts[1]
    accumulator.alive_sum[2] += aliveCounts[2]
    accumulator.alive_samples += 1

    if (accumulator.mode === 'koth' && state.game_mode?.zone && dt > 0) {
      const presence = computeZonePresence(agents, state.game_mode.zone)
      if (presence[1] && !presence[2]) {
        accumulator.control_time[1] += dt
      } else if (presence[2] && !presence[1]) {
        accumulator.control_time[2] += dt
      }
    }

    accumulator.last_time = gameTime ?? accumulator.last_time
    accumulator.last_tick = nextTick

    if (gameOver) {
      finalizeRound(accumulator, state, agents)
    }
  }, [finalizeRound])

  useEffect(() => {
    replayModeRef.current = isReplayMode
  }, [isReplayMode])

  useEffect(() => {
    fetchReplayHistory()
  }, [fetchReplayHistory])

  useEffect(() => {
    if (replayHistory.length === 0) {
      if (selectedReplayId !== null) {
        setSelectedReplayId(null)
      }
      return
    }

    const exists = replayHistory.some(entry => entry.id === selectedReplayId)
    if (!exists) {
      setSelectedReplayId(replayHistory[replayHistory.length - 1].id)
    }
  }, [replayHistory, selectedReplayId])

  useEffect(() => {
    const unsubscribe = subscribeToState((payload) => {
      let data = payload

      if (typeof data === 'string') {
        try {
          data = JSON.parse(data)
        } catch (parseError) {
          console.error('Failed to parse state payload:', parseError)
          return
        }
      }

      const state = data?.state ?? data
      if (state) {
        updateRoundTracking(state)
        setLiveGameState(state)
        setIsRunning(Boolean(state.running))
        if (!replayModeRef.current) {
          setGameState(state)
        }
      }
    })

    requestStateSnapshot()
    return unsubscribe
  }, [updateRoundTracking])

  useEffect(() => {
    const unsubscribe = subscribeToControlResponses((response) => {
      if (!response) return

      if (response.success && response.state) {
        setLiveGameState(response.state)
        setIsRunning(Boolean(response.state.running))
        if (!replayModeRef.current) {
          setGameState(response.state)
        }
      } else if (!response.success) {
        console.error(`Control action ${response.action || 'unknown'} failed:`, response.error)
      }

      if (response.success && response.action === 'stop') {
        fetchAnalytics()
      }

      if (response.success && ['stop', 'reset', 'rematch'].includes(response.action)) {
        fetchReplayHistory()
      }
    })

    return unsubscribe
  }, [fetchAnalytics, fetchReplayHistory])

  useEffect(() => {
    const cleanup = subscribeToSocketStatus(
      () => {
        setSocketConnected(true)
        requestStateSnapshot()
      },
      () => setSocketConnected(false)
    )
    return cleanup
  }, [])

  useEffect(() => {
    if (isRunning && isReplayMode) {
      setIsReplayMode(false)
      setIsReplayPlaying(false)
    }
  }, [isRunning, isReplayMode])

  useEffect(() => {
    if (isRunning && spawnEditorEnabled) {
      setSpawnEditorEnabled(false)
      setPlacingAgentId(null)
    }
  }, [isRunning, spawnEditorEnabled])

  useEffect(() => {
    setReplayIndex(prevIndex => {
      if (replayData.length === 0) return 0
      return Math.min(prevIndex, replayData.length - 1)
    })
  }, [replayData.length])

  useEffect(() => {
    replayIndexRef.current = replayIndex
  }, [replayIndex])

  useEffect(() => {
    if (!isReplayMode && liveGameState) {
      setGameState(liveGameState)
    }
  }, [isReplayMode, liveGameState])

  useEffect(() => {
    if (!isReplayMode) {
      setIsReplayPlaying(false)
      return
    }

    const frame = replayData[replayIndex]
    if (frame) {
      setGameState(frame)
    }
  }, [isReplayMode, replayData, replayIndex])

  useEffect(() => {
    if (!isReplayMode || !isReplayPlaying || replayData.length === 0) return

    const speed = Math.max(0.5, Math.min(5, replaySpeed || 1))
    const intervalMs = REPLAY_BASE_FRAME_MS
    const timer = setInterval(() => {
      replayIndexFloatRef.current += speed
      const nextIndex = Math.floor(replayIndexFloatRef.current)
      if (nextIndex >= replayData.length) {
        replayIndexFloatRef.current = replayData.length - 1
        replayIndexRef.current = replayData.length - 1
        setIsReplayPlaying(false)
        setReplayIndex(replayData.length - 1)
        return
      }
      if (nextIndex !== replayIndexRef.current) {
        setReplayIndex(nextIndex)
      }
    }, intervalMs)

    return () => clearInterval(timer)
  }, [isReplayMode, isReplayPlaying, replayData.length, replaySpeed])

  const exitReplay = useCallback(() => {
    setIsReplayPlaying(false)
    setIsReplayMode(false)
    replayIndexFloatRef.current = 0
    replayIndexRef.current = 0
  }, [])

  const handleReplaySeek = useCallback((index) => {
    if (replayData.length === 0) return
    const nextIndex = Math.max(0, Math.min(index, replayData.length - 1))
    setIsReplayMode(true)
    setIsReplayPlaying(false)
    setReplayIndex(nextIndex)
    replayIndexFloatRef.current = nextIndex
    replayIndexRef.current = nextIndex
  }, [replayData.length])

  const handleReplayStep = useCallback((delta) => {
    if (replayData.length === 0) return
    setIsReplayMode(true)
    setIsReplayPlaying(false)
    setReplayIndex(prevIndex => {
      const nextIndex = Math.max(0, Math.min(prevIndex + delta, replayData.length - 1))
      replayIndexFloatRef.current = nextIndex
      replayIndexRef.current = nextIndex
      return nextIndex
    })
  }, [replayData.length])

  const handleReplayPlayToggle = useCallback(() => {
    if (replayData.length === 0) return
    if (isReplayPlaying) {
      setIsReplayPlaying(false)
      return
    }
    setIsReplayMode(true)
    setReplayIndex(prevIndex => {
      const nextIndex = prevIndex >= replayData.length - 1 ? 0 : prevIndex
      replayIndexFloatRef.current = nextIndex
      return nextIndex
    })
    setIsReplayPlaying(true)
  }, [replayData.length, isReplayPlaying])

  const clampSpeed = useCallback((value) => (
    Math.max(0.5, Math.min(5, value))
  ), [])

  const getRoleCounts = useCallback((agents) => {
    const base = { leader: 0, tank: 0, assault: 0, support: 0 }
    const counts = {
      1: { ...base },
      2: { ...base }
    }
    if (!agents) return counts
    agents.forEach(agent => {
      const teamCounts = counts[agent.team_id]
      if (teamCounts && Object.prototype.hasOwnProperty.call(teamCounts, agent.role)) {
        teamCounts[agent.role] += 1
      }
    })
    return counts
  }, [])

  const initSpawnEditorFromState = useCallback(() => {
    setSpawnEditorError(null)
    if (!gameState?.agents || !gameState?.obstacles) {
      setSpawnEditorError('Load a map first (press Reset).')
      return false
    }

    const agents = gameState.agents.map(agent => ({
      id: agent.id,
      team_id: agent.team_id,
      role: agent.role,
      position: {
        x: agent.position?.x ?? 0,
        y: agent.position?.y ?? 0
      },
      direction: agent.direction || (agent.team_id === 1 ? { x: 1, y: 0 } : { x: -1, y: 0 }),
      hp: agent.hp ?? agent.max_hp ?? 100,
      max_hp: agent.max_hp ?? agent.hp ?? 100,
      alive: true
    }))

    const obstacles = gameState.obstacles.map(obstacle => ({ ...obstacle }))

    setSpawnEditorAgents(agents)
    setSpawnEditorObstacles(obstacles)
    if (agents.length > 0) {
      setPlacingAgentId(agents[0].id)
    }
    return true
  }, [gameState])

  const handleSpawnEditorToggle = useCallback(() => {
    setSpawnEditorError(null)
    if (spawnEditorEnabled) {
      setSpawnEditorEnabled(false)
      setPlacingAgentId(null)
      return
    }
    if (spawnEditorAgents && spawnEditorObstacles) {
      setSpawnEditorEnabled(true)
      if (!placingAgentId && spawnEditorAgents.length > 0) {
        setPlacingAgentId(spawnEditorAgents[0].id)
      }
      return
    }
    const ready = initSpawnEditorFromState()
    if (ready) {
      setSpawnEditorEnabled(true)
    }
  }, [spawnEditorEnabled, spawnEditorAgents, spawnEditorObstacles, placingAgentId, initSpawnEditorFromState])

  const handleSpawnEditorClear = useCallback(() => {
    setSpawnEditorEnabled(false)
    setSpawnEditorAgents(null)
    setSpawnEditorObstacles(null)
    setSpawnEditorError(null)
    setPlacingAgentId(null)
  }, [])

  const handleAddSpawnAgent = useCallback((teamId, role) => {
    if (!spawnEditorAgents) {
      setSpawnEditorError('Enable the editor before adding agents.')
      return
    }
    const counts = getRoleCounts(spawnEditorAgents)
    if (role === 'leader' && counts[teamId]?.leader >= 1) {
      setSpawnEditorError('Only one leader per team is allowed.')
      return
    }

    const teamCount = spawnEditorAgents.filter(agent => agent.team_id === teamId).length
    const base = TEAM_BASES[teamId] || { x: MAP_WIDTH / 2, y: MAP_HEIGHT / 2 }
    const offsetX = ((teamCount % 3) - 1) * 28
    const offsetY = (Math.floor(teamCount / 3) % 3 - 1) * 28
    const position = {
      x: clampValue(base.x + offsetX, AGENT_RADIUS, MAP_WIDTH - AGENT_RADIUS),
      y: clampValue(base.y + offsetY, AGENT_RADIUS, MAP_HEIGHT - AGENT_RADIUS)
    }

    const id = `custom_${spawnAgentIdRef.current + 1}`
    spawnAgentIdRef.current += 1
    const newAgent = {
      id,
      team_id: teamId,
      role,
      position,
      direction: teamId === 1 ? { x: 1, y: 0 } : { x: -1, y: 0 },
      hp: 100,
      max_hp: 100,
      alive: true
    }

    setSpawnEditorAgents(prev => (prev ? [...prev, newAgent] : [newAgent]))
    setPlacingAgentId(id)
    setSpawnEditorError(null)
  }, [spawnEditorAgents, getRoleCounts])

  const handleRemoveSpawnAgent = useCallback((agentId) => {
    if (!spawnEditorAgents) return
    const target = spawnEditorAgents.find(agent => agent.id === agentId)
    if (!target) return
    const counts = getRoleCounts(spawnEditorAgents)
    const roleCount = counts[target.team_id]?.[target.role] ?? 0
    if (roleCount <= 1) {
      setSpawnEditorError('Each team must keep at least one of each role.')
      return
    }
    setSpawnEditorAgents(prev => prev.filter(agent => agent.id !== agentId))
    if (placingAgentId === agentId) {
      setPlacingAgentId(null)
    }
    setSpawnEditorError(null)
  }, [spawnEditorAgents, placingAgentId, getRoleCounts])

  const handleSpawnMapClick = useCallback((position) => {
    if (!spawnEditorEnabled || !placingAgentId || !spawnEditorAgents) return
    const nextPos = {
      x: clampValue(position.x, AGENT_RADIUS, MAP_WIDTH - AGENT_RADIUS),
      y: clampValue(position.y, AGENT_RADIUS, MAP_HEIGHT - AGENT_RADIUS)
    }
    setSpawnEditorAgents(prev => prev.map(agent => (
      agent.id === placingAgentId ? { ...agent, position: nextPos } : agent
    )))
  }, [spawnEditorEnabled, placingAgentId, spawnEditorAgents])

  const buildCustomMapPayload = useCallback(() => {
    if (!spawnEditorAgents || !spawnEditorObstacles) return null
    const obstacles = spawnEditorObstacles.map(obstacle => {
      const destructible = Boolean(obstacle.destructible)
      const rawMax = Number(obstacle.max_hp)
      const rawHp = Number(obstacle.hp)
      let hp = 100
      if (Number.isFinite(rawMax) && rawMax > 0) {
        hp = rawMax
      } else if (Number.isFinite(rawHp) && rawHp > 0) {
        hp = rawHp
      }
      return {
        x: obstacle.x,
        y: obstacle.y,
        width: obstacle.width,
        height: obstacle.height,
        destructible,
        hp
      }
    })
    const agents = spawnEditorAgents.map(agent => ({
      team_id: agent.team_id,
      role: agent.role,
      x: clampValue(agent.position?.x ?? 0, AGENT_RADIUS, MAP_WIDTH - AGENT_RADIUS),
      y: clampValue(agent.position?.y ?? 0, AGENT_RADIUS, MAP_HEIGHT - AGENT_RADIUS)
    }))
    return { obstacles, agents }
  }, [spawnEditorAgents, spawnEditorObstacles])

  const handleGameSpeedChange = useCallback((value) => {
    const parsed = parseFloat(value)
    if (!Number.isFinite(parsed)) return
    const nextSpeed = clampSpeed(parsed)
    setGameSpeed(nextSpeed)
    emitControlAction('set_speed', { speed: nextSpeed })
  }, [clampSpeed])

  const handleReplaySpeedChange = useCallback((value) => {
    const parsed = parseFloat(value)
    if (!Number.isFinite(parsed)) return
    setReplaySpeed(clampSpeed(parsed))
  }, [clampSpeed])

  const handleStart = useCallback(() => {
    exitReplay()
    emitControlAction('start')
    requestStateSnapshot()
  }, [exitReplay])

  const handleStop = useCallback(() => {
    emitControlAction('stop')
    requestStateSnapshot()
  }, [])

  const handleStep = useCallback(() => {
    emitControlAction('step', { steps: 1 })
    requestStateSnapshot()
  }, [])

  const handleRematch = useCallback(() => {
    exitReplay()
    setReplayData([])
    setReplayIndex(0)
    emitControlAction('rematch')
    setAnalytics(null)
    requestStateSnapshot()
  }, [exitReplay])

  const handleReset = useCallback(() => {
    exitReplay()
    setReplayData([])
    setReplayIndex(0)
    setRoundSeries([])
    roundIndexRef.current = 0
    roundAccumulatorRef.current = null
    const topologyMap = { none: 'none', limited_neighbors: 'neighbors', limited_hub: 'hub_leader', unlimited: 'unlimited' }
    const backendTopology = topologyMap[config.communication_topology] || 'neighbors'
    const rateLimit = config.rate_limit_per_second === '' ? null : (parseInt(config.rate_limit_per_second, 10) || 0)
    const parseCooldown = (value, fallback) => {
      const n = parseFloat(value)
      return Number.isFinite(n) && n >= 0 ? n : fallback
    }
    const customMapPayload = buildCustomMapPayload()

    const sanitizedConfig = {
      ...config,
      communication_topology: backendTopology,
      max_distance: backendTopology === 'unlimited' ? null : (parseInt(config.max_distance, 10) || 0),
      rate_limit_per_second: backendTopology === 'unlimited' ? null : rateLimit,
      custom_map: customMapPayload,
      survival_time_limit:
        config.mode === 'survival' && config.survival_time_limit !== ''
          ? Math.max(0, parseFloat(config.survival_time_limit) || 0)
          : null,
      koth_respawn_cooldown: parseCooldown(config.koth_respawn_cooldown, DEFAULT_KOTH_RESPAWN_COOLDOWN),
      ctf_respawn_cooldown: parseCooldown(config.ctf_respawn_cooldown, DEFAULT_CTF_RESPAWN_COOLDOWN)
    }

    emitControlAction('reset', { config: sanitizedConfig })
    setAnalytics(null)
    requestStateSnapshot()
  }, [config, exitReplay, buildCustomMapPayload])


  const handleAgentClick = (agent) => {
    if (spawnEditorEnabled) {
      setPlacingAgentId(agent?.id || null)
      return
    }
    setSelectedAgentId(agent?.id || null)
  }

  const selectedLiveAgent =
    gameState?.agents?.find(a => a.id === selectedAgentId) || null
  const displayAgents = spawnEditorEnabled && spawnEditorAgents
    ? spawnEditorAgents
    : (gameState?.agents || [])
  const selectedDisplayAgent = spawnEditorEnabled
    ? (spawnEditorAgents?.find(a => a.id === placingAgentId) || null)
    : selectedLiveAgent
  const gameOverFlag = liveGameState?.game_mode?.game_over ?? gameState?.game_mode?.game_over

  const resultMessage = (() => {
    const modeState = gameState?.game_mode
    if (!modeState?.game_over) return null

    const baseResult = modeState.winner
      ? `Team ${modeState.winner} wins`
      : 'Tie'

    let reason = ''
    if (modeState.resolution === 'time_limit') {
      if (modeState.resolution_detail === 'alive_count') reason = 'time expired - more agents alive'
      else if (modeState.resolution_detail === 'damage') reason = 'time expired - higher total damage'
      else if (modeState.resolution_detail === 'damage_tie') reason = 'time expired - perfect tie'
      else reason = 'time expired'
    } else if (modeState.resolution === 'elimination') {
      if (modeState.resolution_detail === 'team_1_eliminated') reason = 'Team 1 eliminated'
      else if (modeState.resolution_detail === 'team_2_eliminated') reason = 'Team 2 eliminated'
      else if (modeState.resolution_detail === 'double_elimination') reason = 'both teams eliminated'
      else reason = 'elimination'
    }

    return `Match ended: ${baseResult}${reason ? ` (${reason})` : ''}`
  })()

  return (
    <div className="app">
      <header className="app-header">
        <h1>8ToGo - 2D AI Shooter</h1>
        <div className="header-actions">
          <div className="game-info">
            <span className={`socket-status ${socketConnected ? 'online' : 'offline'}`}>
              {socketConnected ? 'WS Connected' : 'WS Offline'}
            </span>
            {gameState && (
              <>
                <span>Tick: {gameState.tick}</span>
                <span>Time: {gameState.game_time?.toFixed(1)}s</span>
                <span>Mode: {gameState.game_mode?.mode || 'N/A'}</span>
                <span>Map: {config.map}</span>
                {gameState.game_mode?.mode === 'ctf' && (
                  <span>
                    Captures: {(gameState.game_mode?.captures?.[1] || 0)}/{gameState.game_mode?.win_captures || 3} vs {(gameState.game_mode?.captures?.[2] || 0)}/{gameState.game_mode?.win_captures || 3}
                  </span>
                )}
              </>
            )}
          </div>
          <button
            className="manual-button"
            onClick={() => setShowManual(true)}
          >
            User Manual
          </button>
        </div>
      </header>

      {resultMessage && (
        <div className="game-result-banner">
          <span>{resultMessage}</span>
        </div>
      )}

      <div className="app-content">
        <div className="left-panel">
          <ControlsPanel
            isRunning={isRunning}
            onStart={handleStart}
            onStop={handleStop}
            onStep={handleStep}
            onReset={handleReset}
            onRematch={handleRematch}
            config={config}
            onConfigChange={setConfig}
            gameOver={gameOverFlag}
            speed={gameSpeed}
            onSpeedChange={handleGameSpeedChange}
            spawnEditor={{
              enabled: spawnEditorEnabled,
              agents: spawnEditorAgents || [],
              selectedAgentId: placingAgentId,
              error: spawnEditorError,
              onToggle: handleSpawnEditorToggle,
              onClear: handleSpawnEditorClear,
              onSelectAgent: setPlacingAgentId,
              onAddAgent: handleAddSpawnAgent,
              onRemoveAgent: handleRemoveSpawnAgent,
              disabled: isRunning
            }}
          />
          <ReplayPanel
            replayData={replayData}
            replayIndex={replayIndex}
            replayState={replayData[replayIndex]}
            replayHistory={replayHistory}
            selectedReplayId={selectedReplayId}
            isReplayMode={isReplayMode}
            isRunning={isRunning}
            isPlaying={isReplayPlaying}
            replaySpeed={replaySpeed}
            onLoadReplay={fetchReplay}
            onRefreshHistory={fetchReplayHistory}
            onSelectReplay={setSelectedReplayId}
            onTogglePlay={handleReplayPlayToggle}
            onStepBack={() => handleReplayStep(-1)}
            onStepForward={() => handleReplayStep(1)}
            onSeek={handleReplaySeek}
            onExitReplay={exitReplay}
            onReplaySpeedChange={handleReplaySpeedChange}
            error={replayError}
          />
          <AgentInspector agent={selectedLiveAgent} />
        </div>

        <div className="center-panel">
          <GameCanvas
            gameState={gameState}
            onAgentClick={handleAgentClick}
            selectedAgent={selectedDisplayAgent}
            agentsOverride={displayAgents}
            editMode={spawnEditorEnabled}
            onMapClick={handleSpawnMapClick}
          />
        </div>

        <div className="right-panel">
          <StatsPanel 
            gameState={gameState}
            analytics={analytics}
            teamWins={teamWins}
            roundSeries={roundSeries}
          />
          <MessageLog
            isRunning={isRunning}
            gameOver={gameOverFlag}
          />
        </div>
      </div>
      <UserManual
        open={showManual}
        onClose={() => setShowManual(false)}
      />
    </div>
  )
}

export default App
