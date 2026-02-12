"""
Communication module: implements agent messaging with topologies and limits
(distance, rate limiting).
"""

import random
import time
from typing import List, Dict, Optional, Set
from .entities import Agent
from .physics import Vector2D
from .constants import *


class CommunicationNetwork:
    """Handles agent communication with topologies and constraints."""
    
    def __init__(self, topology: str = COMMUNICATION_TYPES['NEIGHBORS'],
                 max_distance: Optional[float] = MESSAGE_MAX_DISTANCE,
                 rate_limit_per_second: Optional[int] = None):
        """Init communication network with topology and limits."""
        self.topology = topology
        self.max_distance = max_distance
        self.rate_limit_per_second = rate_limit_per_second
        self.team_hubs: Dict[int, str] = {}
        
        self.message_log = []
        self.message_count_per_agent = {}
        self.last_reset_time = 0
    
    def send_message(self, sender: Agent, message: dict, agents: List[Agent], 
                    tick_time: float) -> int:
        """Send a message from one agent to others according to topology."""

        if tick_time is None:
            return 0

        if self.topology == COMMUNICATION_TYPES['NONE']:
            return 0
        
        if not sender.alive:
            return 0
        
        if self._is_rate_limited(sender.id, tick_time):
            return 0
        
        recipients = self._get_recipients(sender, agents)
        
        real_timestamp = time.time()
        full_message = {
            'sender_id': sender.id,
            'timestamp': tick_time,
            'real_timestamp': real_timestamp,
            'content': message
        }
        
        delivered_count = 0
        for recipient in recipients:
            if self._can_deliver(sender, recipient):
                recipient.receive_message(full_message)
                delivered_count += 1
        
        sender.send_message(message)
        self.message_log.append({
            'sender_id': sender.id,
            'timestamp': tick_time,
            'real_timestamp': real_timestamp,
            'message': message,
            'recipients': [r.id for r in recipients],
            'delivered_count': delivered_count
        })
        
        self._increment_message_count(sender.id, tick_time)
        
        return delivered_count
    
    def _get_recipients(self, sender: Agent, agents: List[Agent]) -> List[Agent]:
        """Return recipients based on topology."""
        team_agents = [a for a in agents if a.team_id == sender.team_id and a.id != sender.id and a.alive]
        
        if self.topology == COMMUNICATION_TYPES['UNLIMITED']:
            return team_agents
        
        elif self.topology == COMMUNICATION_TYPES['NEIGHBORS']:
            neighbors = []
            for agent in team_agents:
                distance = sender.position.distance_to(agent.position)
                if self.max_distance is None or distance <= self.max_distance:
                    neighbors.append(agent)
            return neighbors
        
        elif self.topology == COMMUNICATION_TYPES['HUB_LEADER']:
            hub = self._resolve_team_hub(sender.team_id, agents)
            if not hub:
                return []
            if hub.id == sender.id:
                return team_agents
            return [hub]

        return []
    
    def _can_deliver(self, sender: Agent, recipient: Agent) -> bool:
        """Check distance and alive status for delivery."""
        if not recipient.alive:
            return False
        
        if self.max_distance is not None:
            distance = sender.position.distance_to(recipient.position)
            if distance > self.max_distance:
                return False
        
        return True
    
    def _is_rate_limited(self, agent_id: str, current_time: float) -> bool:
        """Return True if sender exceeded rate limit window."""
        if self.rate_limit_per_second is None:
            return False
        
        if current_time - self.last_reset_time >= 1.0:
            self.message_count_per_agent = {}
            self.last_reset_time = current_time
        
        count = self.message_count_per_agent.get(agent_id, 0)
        return count >= self.rate_limit_per_second
    
    def _increment_message_count(self, agent_id: str, current_time: float):
        """Increment sender message counter inside the current window."""
        if self.rate_limit_per_second is None:
            return
        
        if current_time - self.last_reset_time >= 1.0:
            self.message_count_per_agent = {}
            self.last_reset_time = current_time
        
        self.message_count_per_agent[agent_id] = self.message_count_per_agent.get(agent_id, 0) + 1
    
    def get_message_log(self) -> List[dict]:
        """Return message history."""
        return self.message_log
    
    def clear_message_log(self):
        """Clear message history."""
        self.message_log = []

    def _resolve_team_hub(self, team_id: int, agents: List[Agent]) -> Optional[Agent]:
        """Return the active hub for the team based on leader or fallback."""
        team_alive = [a for a in agents if a.team_id == team_id and a.alive]
        if not team_alive:
            self.team_hubs.pop(team_id, None)
            return None

        leaders = [a for a in team_alive if a.role == AGENT_ROLES['LEADER']]
        if leaders:
            hub = sorted(leaders, key=lambda a: a.id)[0]
            self.team_hubs[team_id] = hub.id
            return hub

        current_hub_id = self.team_hubs.get(team_id)
        if current_hub_id:
            current = next((a for a in team_alive if a.id == current_hub_id), None)
            if current:
                return current

        hub = random.choice(team_alive)
        self.team_hubs[team_id] = hub.id
        return hub


def create_message(msg_type: str, **kwargs) -> dict:
    """Create a structured message payload."""
    message = {'type': msg_type}
    
    if msg_type == 'MOVE':
        message['target'] = kwargs.get('target', {'x': 0, 'y': 0})
    
    elif msg_type == 'ASSIST':
        message['position'] = kwargs.get('position', {'x': 0, 'y': 0})
        message['priority'] = kwargs.get('priority', 'medium')
    
    elif msg_type == 'FOCUS':
        message['agent_id'] = kwargs.get('agent_id', None)
        message['position'] = kwargs.get('position', {'x': 0, 'y': 0})
    
    elif msg_type == 'STATUS':
        message['hp'] = kwargs.get('hp', 0)
        message['ammo'] = kwargs.get('ammo', 0)
        message['is_reloading'] = kwargs.get('is_reloading', False)
    
    elif msg_type == 'ROLE':
        message['current_role'] = kwargs.get('current_role', 'assault')
        message['switching_to'] = kwargs.get('switching_to', None)

    elif msg_type == 'ZONE':
        message['position'] = kwargs.get('position', {'x': 0, 'y': 0})
        message['radius'] = kwargs.get('radius', 0)
        message['status'] = kwargs.get('status', 'contest')
        message['controlling_team'] = kwargs.get('controlling_team')
    
    return message
