import { io } from 'socket.io-client'

const DEFAULT_PORT = 8000

const resolveSocketUrl = () => {
  if (import.meta.env?.VITE_SOCKET_URL) {
    return import.meta.env.VITE_SOCKET_URL
  }

  if (typeof window === 'undefined') {
    return `http://localhost:${DEFAULT_PORT}`
  }

  const { hostname, origin } = window.location
  const loopbackHosts = ['localhost', '127.0.0.1', '0.0.0.0']

  if (loopbackHosts.includes(hostname)) {
    return `${window.location.protocol}//${hostname}:${DEFAULT_PORT}`
  }

  return origin
}

const socket = io(resolveSocketUrl(), {
  transports: ['websocket'],
  autoConnect: true,
  reconnectionAttempts: Infinity
})

const subscribe = (eventName, handler) => {
  if (!handler) return () => {}

  socket.on(eventName, handler)
  return () => socket.off(eventName, handler)
}

export const subscribeToState = (handler) => subscribe('state', handler)

export const subscribeToControlResponses = (handler) =>
  subscribe('control_response', handler)

export const requestStateSnapshot = () => {
  socket.emit('request_state')
}

export const emitControlAction = (action, payload = {}) => {
  socket.emit('control_action', { action, payload })
}

export const emitPlayerInput = (input = {}) => {
  socket.emit('player_input', input)
}

export const subscribeToSocketStatus = (onConnect, onDisconnect) => {
  if (onConnect) {
    socket.on('connect', onConnect)
  }
  if (onDisconnect) {
    socket.on('disconnect', onDisconnect)
  }

  return () => {
    if (onConnect) socket.off('connect', onConnect)
    if (onDisconnect) socket.off('disconnect', onDisconnect)
  }
}

export default socket
