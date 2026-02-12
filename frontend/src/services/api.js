import axios from 'axios'

const API_BASE_URL = '/api'

export const getGameState = async () => {
  const response = await axios.get(`${API_BASE_URL}/state`)
  return response.data
}

export const startGame = async () => {
  const response = await axios.post(`${API_BASE_URL}/start`)
  return response.data
}

export const stopGame = async () => {
  const response = await axios.post(`${API_BASE_URL}/stop`)
  return response.data
}

export const pauseGame = async () => {
  const response = await axios.post(`${API_BASE_URL}/pause`)
  return response.data
}

export const resumeGame = async () => {
  const response = await axios.post(`${API_BASE_URL}/resume`)
  return response.data
}

export const stepGame = async (steps = 1) => {
  const response = await axios.post(`${API_BASE_URL}/step`, { steps })
  return response.data
}

export const resetGame = async (config) => {
  if (config) {
    await axios.post(`${API_BASE_URL}/config`, config)
  }
  const response = await axios.post(`${API_BASE_URL}/reset`)
  return response.data
}

export const getAnalytics = async () => {
  const response = await axios.get(`${API_BASE_URL}/analytics`)
  return response.data
}

export const getLogs = async () => {
  const response = await axios.get(`${API_BASE_URL}/logs`)
  return response.data
}

export const getMessages = async (team) => {
  const params = {}
  if (team) {
    params.team = team
  }
  const response = await axios.get(`${API_BASE_URL}/messages`, { params })
  return response.data
}

export const getReplay = async (id) => {
  const params = {}
  if (id !== undefined && id !== null) {
    params.id = id
  }
  const response = await axios.get(`${API_BASE_URL}/replay`, { params })
  return response.data
}

export const getReplayHistory = async () => {
  const response = await axios.get(`${API_BASE_URL}/replay/history`)
  return response.data
}
