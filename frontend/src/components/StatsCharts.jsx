import React, { useMemo } from 'react'
import {
  Chart as ChartJS,
  CategoryScale,
  LinearScale,
  PointElement,
  LineElement,
  BarElement,
  Filler,
  Tooltip,
  Legend,
  Title
} from 'chart.js'
import { Line, Bar } from 'react-chartjs-2'
import './StatsCharts.css'

ChartJS.register(
  CategoryScale,
  LinearScale,
  PointElement,
  LineElement,
  BarElement,
  Filler,
  Tooltip,
  Legend,
  Title
)

const TEAM_COLORS = {
  1: '#409CFF',
  2: '#FF4040'
}

const lineDataset = (label, color, data) => ({
  label,
  data,
  borderColor: color,
  backgroundColor: color,
  pointRadius: 0,
  borderWidth: 2,
  tension: 0.2,
  fill: false
})

const barDataset = (label, color, data) => ({
  label,
  data,
  backgroundColor: color,
  borderColor: color,
  borderWidth: 1
})

const buildTooltipCallbacks = (rounds) => ({
  callbacks: {
    title: (items) => {
      const idx = items?.[0]?.dataIndex ?? 0
      const round = rounds[idx]
      if (!round) return ''
      return `Round ${round.index}`
    },
    afterBody: (items) => {
      const idx = items?.[0]?.dataIndex ?? 0
      const round = rounds[idx]
      if (!round) return []
      const winner = round.winner ? `Team ${round.winner}` : 'Tie'
      return [
        `Mode: ${round.mode}`,
        `Map: ${round.map}`,
        `Comm: ${round.communication_label || round.communication}`,
        `Winner: ${winner}`
      ]
    }
  }
})

const baseOptions = ({
  title,
  stacked = false,
  yLabel = '',
  min = 0,
  max = null,
  rounds = []
}) => ({
  responsive: true,
  maintainAspectRatio: false,
  animation: false,
  plugins: {
    legend: {
      display: true,
      position: 'top',
      labels: {
        color: '#cccccc',
        boxWidth: 12,
        usePointStyle: true,
        pointStyle: 'circle'
      }
    },
    title: {
      display: Boolean(title),
      text: title,
      color: '#ffffff',
      font: { size: 12, weight: '600' }
    },
    tooltip: {
      mode: 'index',
      intersect: false,
      ...buildTooltipCallbacks(rounds)
    }
  },
  interaction: {
    mode: 'index',
    intersect: false
  },
  scales: {
    x: {
      ticks: { color: '#aaaaaa', maxTicksLimit: 8 },
      grid: { color: 'rgba(255,255,255,0.06)' },
      stacked,
      title: {
        display: true,
        text: 'Round',
        color: '#aaaaaa',
        font: { size: 11, weight: '600' }
      }
    },
    y: {
      ticks: { color: '#aaaaaa' },
      grid: { color: 'rgba(255,255,255,0.08)' },
      stacked,
      min,
      max: typeof max === 'number' ? max : undefined,
      title: {
        display: Boolean(yLabel),
        text: yLabel,
        color: '#aaaaaa',
        font: { size: 11, weight: '600' }
      }
    }
  }
})

const StatsCharts = ({ rounds }) => {
  const series = useMemo(() => {
    if (!rounds || rounds.length === 0) return null

    const labels = rounds.map(round => `R${round.index}`)
    const duration = rounds.map(round => round.duration || 0)
    const damage1 = rounds.map(round => round.team1.damage || 0)
    const damage2 = rounds.map(round => round.team2.damage || 0)
    const kills1 = rounds.map(round => round.team1.kills || 0)
    const kills2 = rounds.map(round => round.team2.kills || 0)
    const shots1 = rounds.map(round => round.team1.shots || 0)
    const shots2 = rounds.map(round => round.team2.shots || 0)
    const distance1 = rounds.map(round => round.team1.distance || 0)
    const distance2 = rounds.map(round => round.team2.distance || 0)
    const aliveAvg1 = rounds.map(round => round.team1.alive_avg || 0)
    const aliveAvg2 = rounds.map(round => round.team2.alive_avg || 0)

    const kothControl1 = rounds.map(round => (
      round.mode === 'koth' ? round.team1.control_time || 0 : null
    ))
    const kothControl2 = rounds.map(round => (
      round.mode === 'koth' ? round.team2.control_time || 0 : null
    ))
    const ctfCaptures1 = rounds.map(round => (
      round.mode === 'ctf' ? round.team1.captures || 0 : null
    ))
    const ctfCaptures2 = rounds.map(round => (
      round.mode === 'ctf' ? round.team2.captures || 0 : null
    ))

    return {
      labels,
      duration,
      damage1,
      damage2,
      kills1,
      kills2,
      shots1,
      shots2,
      distance1,
      distance2,
      aliveAvg1,
      aliveAvg2,
      kothControl1,
      kothControl2,
      ctfCaptures1,
      ctfCaptures2,
      hasKoth: rounds.some(round => round.mode === 'koth'),
      hasCtf: rounds.some(round => round.mode === 'ctf')
    }
  }, [rounds])

  if (!series) {
    return (
      <div className="stats-charts">
        <h3>Charts</h3>
        <div className="charts-empty">
          Run matches and use Rematch to build persistent charts. Reset clears them.
        </div>
      </div>
    )
  }

  const maxDuration = Math.max(...series.duration, 1)
  const maxDamage = Math.max(...series.damage1, ...series.damage2, 1)
  const maxKills = Math.max(...series.kills1, ...series.kills2, 1)
  const maxShots = Math.max(...series.shots1, ...series.shots2, 1)
  const maxDistance = Math.max(...series.distance1, ...series.distance2, 1)
  const maxAlive = Math.max(...series.aliveAvg1, ...series.aliveAvg2, 1)
  const maxControl = Math.max(...series.kothControl1.filter(Boolean), ...series.kothControl2.filter(Boolean), 1)
  const maxCaptures = Math.max(...series.ctfCaptures1.filter(Boolean), ...series.ctfCaptures2.filter(Boolean), 1)

  return (
    <div className="stats-charts">
      <h3>Charts</h3>

      <div className="chart-block">
        <Line
          options={baseOptions({ title: 'Round Duration', yLabel: 'Seconds', max: maxDuration, rounds })}
          data={{
            labels: series.labels,
            datasets: [
              lineDataset('Duration', '#ffaa00', series.duration)
            ]
          }}
        />
      </div>

      <div className="chart-block">
        <Bar
          options={baseOptions({ title: 'Damage per Round', yLabel: 'Damage', max: maxDamage, rounds })}
          data={{
            labels: series.labels,
            datasets: [
              barDataset('Team 1', TEAM_COLORS[1], series.damage1),
              barDataset('Team 2', TEAM_COLORS[2], series.damage2)
            ]
          }}
        />
      </div>

      <div className="chart-block">
        <Bar
          options={baseOptions({ title: 'Kills per Round', yLabel: 'Kills', max: maxKills, rounds })}
          data={{
            labels: series.labels,
            datasets: [
              barDataset('Team 1', TEAM_COLORS[1], series.kills1),
              barDataset('Team 2', TEAM_COLORS[2], series.kills2)
            ]
          }}
        />
      </div>

      <div className="chart-block">
        <Line
          options={baseOptions({ title: 'Average Alive', yLabel: 'Agents', max: maxAlive, rounds })}
          data={{
            labels: series.labels,
            datasets: [
              lineDataset('Team 1', TEAM_COLORS[1], series.aliveAvg1),
              lineDataset('Team 2', TEAM_COLORS[2], series.aliveAvg2)
            ]
          }}
        />
      </div>

      <div className="chart-block">
        <Bar
          options={baseOptions({ title: 'Shots per Round', yLabel: 'Shots', max: maxShots, rounds })}
          data={{
            labels: series.labels,
            datasets: [
              barDataset('Team 1', TEAM_COLORS[1], series.shots1),
              barDataset('Team 2', TEAM_COLORS[2], series.shots2)
            ]
          }}
        />
      </div>

      <div className="chart-block">
        <Line
          options={baseOptions({ title: 'Distance Traveled', yLabel: 'Distance', max: maxDistance, rounds })}
          data={{
            labels: series.labels,
            datasets: [
              lineDataset('Team 1', TEAM_COLORS[1], series.distance1),
              lineDataset('Team 2', TEAM_COLORS[2], series.distance2)
            ]
          }}
        />
      </div>

      {series.hasKoth && (
        <div className="chart-block">
          <Bar
            options={baseOptions({ title: 'KOTH Control Time', yLabel: 'Seconds', max: maxControl, stacked: true, rounds })}
            data={{
              labels: series.labels,
              datasets: [
                barDataset('Team 1', TEAM_COLORS[1], series.kothControl1),
                barDataset('Team 2', TEAM_COLORS[2], series.kothControl2)
              ]
            }}
          />
        </div>
      )}

      {series.hasCtf && (
        <div className="chart-block">
          <Bar
            options={baseOptions({ title: 'CTF Captures', yLabel: 'Captures', max: maxCaptures, rounds })}
            data={{
              labels: series.labels,
              datasets: [
                barDataset('Team 1', TEAM_COLORS[1], series.ctfCaptures1),
                barDataset('Team 2', TEAM_COLORS[2], series.ctfCaptures2)
              ]
            }}
          />
        </div>
      )}
    </div>
  )
}

export default StatsCharts
