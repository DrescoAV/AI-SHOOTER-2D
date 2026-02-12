import React, { useRef, useEffect } from 'react'
import { emitPlayerInput } from '../services/socket'
import './GameCanvas.css'

const GameCanvas = ({ gameState, onAgentClick, selectedAgent, agentsOverride, editMode = false, onMapClick }) => {
  const canvasRef = useRef(null)

  useEffect(() => {
    if (!gameState || !canvasRef.current) return

    const canvas = canvasRef.current
    const ctx = canvas.getContext('2d')

    const MAP_WIDTH = 1200
    const MAP_HEIGHT = 800

    canvas.width = MAP_WIDTH
    canvas.height = MAP_HEIGHT

    ctx.fillStyle = '#1a1a1a'
    ctx.fillRect(0, 0, MAP_WIDTH, MAP_HEIGHT)

    const obstaclesToDraw = gameState.obstacles || []
    obstaclesToDraw.forEach(obstacle => {
      if (obstacle.destroyed) return

      if (obstacle.destructible) {
        const maxHp = obstacle.max_hp || obstacle.hp || 100
        const healthRatio = obstacle.hp / maxHp
        ctx.fillStyle = `rgba(139, 69, 19, ${0.3 + healthRatio * 0.5})`
        ctx.strokeStyle = '#8B4513'
      } else {
        ctx.fillStyle = '#555555'
        ctx.strokeStyle = '#777777'
      }

      ctx.fillRect(obstacle.x, obstacle.y, obstacle.width, obstacle.height)
      ctx.strokeRect(obstacle.x, obstacle.y, obstacle.width, obstacle.height)

      if (obstacle.destructible) {
        ctx.fillStyle = '#ffffff'
        ctx.font = '12px monospace'
        ctx.textAlign = 'center'
        ctx.fillText(
          Math.round(obstacle.hp),
          obstacle.x + obstacle.width / 2,
          obstacle.y + obstacle.height / 2 + 4
        )
      }
    })

    if (gameState.game_mode) {
      if (gameState.game_mode.zone) {
        const zone = gameState.game_mode.zone
        ctx.beginPath()
        ctx.arc(zone.center.x, zone.center.y, zone.radius, 0, Math.PI * 2)

        if (zone.controlling_team === 1) {
          ctx.fillStyle = 'rgba(64, 156, 255, 0.2)'
          ctx.strokeStyle = '#409CFF'
        } else if (zone.controlling_team === 2) {
          ctx.fillStyle = 'rgba(255, 64, 64, 0.2)'
          ctx.strokeStyle = '#FF4040'
        } else {
          ctx.fillStyle = 'rgba(128, 128, 128, 0.1)'
          ctx.strokeStyle = '#808080'
        }

        ctx.fill()
        ctx.lineWidth = 2
        ctx.stroke()
      }

      if (gameState.game_mode.flags) {
        Object.values(gameState.game_mode.flags).forEach(flag => {
          const color = flag.team_id === 1 ? '#409CFF' : '#FF4040'
          const homePos = flag.home_position || flag.position

          ctx.strokeStyle = color
          ctx.lineWidth = 2
          ctx.setLineDash([6, 4])
          ctx.beginPath()
          ctx.arc(homePos.x, homePos.y, 32, 0, Math.PI * 2)
          ctx.stroke()
          ctx.setLineDash([])

          ctx.fillStyle = color
          ctx.beginPath()
          ctx.arc(flag.position.x, flag.position.y, flag.radius || 20, 0, Math.PI * 2)
          ctx.fill()

          ctx.fillStyle = '#ffffff'
          ctx.font = 'bold 16px monospace'
          ctx.textAlign = 'center'
          ctx.fillText('FLAG', flag.position.x, flag.position.y + 6)
        })
      }
    }

    if (gameState.projectiles) {
      gameState.projectiles.forEach(projectile => {
        if (!projectile.active) return

        const color = projectile.team_id === 1 ? '#80CAFF' : '#FF8080'

        ctx.fillStyle = color
        ctx.beginPath()
        ctx.arc(projectile.position.x, projectile.position.y, 3, 0, Math.PI * 2)
        ctx.fill()
      })
    }

    const rectEdges = (rect) => ([
      [{ x: rect.x, y: rect.y }, { x: rect.x + rect.width, y: rect.y }],
      [{ x: rect.x + rect.width, y: rect.y }, { x: rect.x + rect.width, y: rect.y + rect.height }],
      [{ x: rect.x + rect.width, y: rect.y + rect.height }, { x: rect.x, y: rect.y + rect.height }],
      [{ x: rect.x, y: rect.y + rect.height }, { x: rect.x, y: rect.y }]
    ])

    const lineIntersection = (p1, p2, p3, p4) => {
      const den = (p4.y - p3.y) * (p2.x - p1.x) - (p4.x - p3.x) * (p2.y - p1.y)
      if (Math.abs(den) < 1e-6) return null
      const ua = ((p4.x - p3.x) * (p1.y - p3.y) - (p4.y - p3.y) * (p1.x - p3.x)) / den
      const ub = ((p2.x - p1.x) * (p1.y - p3.y) - (p2.y - p1.y) * (p1.x - p3.x)) / den
      if (ua < 0 || ua > 1 || ub < 0 || ub > 1) return null
      return {
        x: p1.x + ua * (p2.x - p1.x),
        y: p1.y + ua * (p2.y - p1.y)
      }
    }

    const castRay = (origin, angle, maxDist, obstacles) => {
      const end = {
        x: origin.x + Math.cos(angle) * maxDist,
        y: origin.y + Math.sin(angle) * maxDist
      }
      let closest = end
      obstacles.forEach(rect => {
        rectEdges(rect).forEach(([a, b]) => {
          const hit = lineIntersection(origin, end, a, b)
          if (hit) {
            const dx = hit.x - origin.x
            const dy = hit.y - origin.y
            const dist2 = dx * dx + dy * dy
            const currDx = closest.x - origin.x
            const currDy = closest.y - origin.y
            if (dist2 < (currDx * currDx + currDy * currDy)) {
              closest = hit
            }
          }
        })
      })
      return closest
    }

    const drawVision = (agent, color) => {
      if (!agent?.position) return
      const obstaclesRects = obstaclesToDraw
        .filter(o => !o.destroyed)
        .map(o => ({
          x: o.x,
          y: o.y,
          width: o.width,
          height: o.height
        }))
      const origin = agent.position
      const dirVec = agent.direction || { x: 1, y: 0 }
      const angleCenter = Math.atan2(dirVec.y, dirVec.x)
      const fov = Math.PI / 3
      const rays = 90
      const points = []
      for (let i = 0; i <= rays; i++) {
        const t = i / rays
        const ang = angleCenter - fov / 2 + fov * t
        points.push(castRay(origin, ang, 300, obstaclesRects))
      }
      ctx.save()
      ctx.globalAlpha = 0.12
      ctx.fillStyle = color
      ctx.beginPath()
      ctx.moveTo(origin.x, origin.y)
      points.forEach(p => ctx.lineTo(p.x, p.y))
      ctx.lineTo(origin.x, origin.y)
      ctx.closePath()
      ctx.fill()
      ctx.restore()
    }

    const agentsToDraw = agentsOverride || gameState.agents || []
    const respawnAllowed = Boolean(gameState?.game_mode?.respawn_enabled)
    const isSurvival = gameState?.game_mode?.mode === 'survival'

    agentsToDraw
      .filter(agent => !(agent.alive ?? true))
      .forEach(agent => {
        const isSelected = selectedAgent && selectedAgent.id === agent.id
        const radius = 15
        const respawnRemaining = (!respawnAllowed || isSurvival)
          ? null
          : (typeof agent.respawn_timer === 'number'
            ? Math.max(0, agent.respawn_timer)
            : null)

        ctx.fillStyle = 'rgba(128, 128, 128, 0.3)'
        ctx.beginPath()
        ctx.arc(agent.position.x, agent.position.y, radius, 0, Math.PI * 2)
        ctx.fill()

        ctx.strokeStyle = '#888888'
        ctx.lineWidth = 2
        ctx.stroke()

        if (isSelected) {
          ctx.strokeStyle = '#00ff88'
          ctx.lineWidth = 3
          ctx.beginPath()
          ctx.arc(agent.position.x, agent.position.y, radius + 3, 0, Math.PI * 2)
          ctx.stroke()
        }

        ctx.fillStyle = '#ffb3b3'
        ctx.font = '10px monospace'
        ctx.textAlign = 'center'
        const label = respawnRemaining !== null
          ? `Respawn ${respawnRemaining.toFixed(1)}s`
          : 'Dead'
        ctx.fillText(label, agent.position.x, agent.position.y - 22)
        ctx.fillStyle = '#ffffff'
        ctx.fillText('X', agent.position.x, agent.position.y + 4)
      })

    agentsToDraw
      .filter(agent => agent.alive ?? true)
      .forEach(agent => {
        const isSelected = selectedAgent && selectedAgent.id === agent.id
        const teamColor = agent.team_id === 1 ? '#409CFF' : '#FF4040'

        drawVision(agent, teamColor)

        ctx.fillStyle = teamColor
        ctx.beginPath()
        ctx.arc(agent.position.x, agent.position.y, 15, 0, Math.PI * 2)
        ctx.fill()

        if (isSelected) {
          ctx.strokeStyle = '#00ff88'
          ctx.lineWidth = 3
          ctx.stroke()
        }

        const dirX = agent.direction.x * 20
        const dirY = agent.direction.y * 20

        ctx.strokeStyle = '#ffffff'
        ctx.lineWidth = 2
        ctx.beginPath()
        ctx.moveTo(agent.position.x, agent.position.y)
        ctx.lineTo(agent.position.x + dirX, agent.position.y + dirY)
        ctx.stroke()

        const hpRatio = agent.hp / agent.max_hp
        const barWidth = 30
        const barHeight = 4
        const barX = agent.position.x - barWidth / 2
        const barY = agent.position.y - 25

        ctx.fillStyle = '#333333'
        ctx.fillRect(barX, barY, barWidth, barHeight)

        ctx.fillStyle = hpRatio > 0.6 ? '#00ff00' : hpRatio > 0.3 ? '#ffff00' : '#ff0000'
        ctx.fillRect(barX, barY, barWidth * hpRatio, barHeight)

        ctx.fillStyle = '#ffffff'
        ctx.font = '10px monospace'
        ctx.textAlign = 'center'

        let roleIcon = ''
        if (agent.role === 'leader') roleIcon = '👑'
        else if (agent.role === 'tank') roleIcon = '🛡️'
        else if (agent.role === 'assault') roleIcon = '⚔️'
        else if (agent.role === 'support') roleIcon = '➕'

        ctx.fillText(roleIcon, agent.position.x, agent.position.y - 32)
      })

  }, [gameState, selectedAgent, agentsOverride])

  const handleCanvasClick = (e) => {
    if (!canvasRef.current) return

    const canvas = canvasRef.current
    const rect = canvas.getBoundingClientRect()
    const scaleX = canvas.width / rect.width
    const scaleY = canvas.height / rect.height
    const x = (e.clientX - rect.left) * scaleX
    const y = (e.clientY - rect.top) * scaleY

    const clickRadius = 22
    const agentsToPick = agentsOverride || gameState?.agents || []
    const clickedAgent = agentsToPick
      ?.find(agent => {
        const dx = agent.position.x - x
        const dy = agent.position.y - y
        const distance = Math.sqrt(dx * dx + dy * dy)
        return distance <= clickRadius
      })

    if (clickedAgent) {
      if (onAgentClick) {
        onAgentClick(clickedAgent)
      }
      if (editMode) {
        return
      }
      emitPlayerInput({
        type: 'select_agent',
        agentId: clickedAgent.id,
        team_id: clickedAgent.team_id
      })
      return
    }

    if (editMode) {
      if (onMapClick) {
        onMapClick({ x, y })
      }
      return
    }

    emitPlayerInput({
      type: 'canvas_click',
      position: { x, y }
    })
  }

  return (
    <div className="game-canvas-container">
      <canvas
        ref={canvasRef}
        className="game-canvas"
        onClick={handleCanvasClick}
        onDoubleClick={(e) => e.preventDefault()}
      />
    </div>
  )
}

export default GameCanvas
