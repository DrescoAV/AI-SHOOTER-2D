"""
Logger module - event logging for the game.
Logs: kill, damage, messages, movement, role changes, etc.
"""

import time
import json
from typing import List, Dict, Any, Optional


class GameLogger:
    """
    Log all events relevant for later analysis during a game session.
    """
    
    def __init__(self):
        """Begin a fresh log session with an empty event list."""
        self.events: List[Dict[str, Any]] = []
        self.session_start_time = time.time()
    
    def log_event(self, event_type: str, data: Dict[str, Any]):
        """
        Record a single event.
        
        Args:
            event_type: Event type (game_start, agent_killed, etc.)
            data: Payload for the event
        """
        event = {
            'type': event_type,
            'timestamp': time.time() - self.session_start_time,
            'data': data
        }
        self.events.append(event)
    
    def get_events_by_type(self, event_type: str) -> List[Dict[str, Any]]:
        """
        Return all events of a given type.
        
        Args:
            event_type: Event type to filter
        
        Returns:
            List of events
        """
        return [e for e in self.events if e['type'] == event_type]
    
    def get_events_by_tick_range(self, start_tick: int, end_tick: int) -> List[Dict[str, Any]]:
        """
        Return events within a tick range.
        
        Args:
            start_tick: Start tick
            end_tick: End tick
        
        Returns:
            List of events
        """
        return [e for e in self.events 
                if 'tick' in e['data'] and start_tick <= e['data']['tick'] <= end_tick]
    
    def get_events_by_agent(self, agent_id: str) -> List[Dict[str, Any]]:
        """
        Return all events for a specific agent.
        
        Args:
            agent_id: Agent identifier
        
        Returns:
            List of events
        """
        return [e for e in self.events 
                if 'agent_id' in e['data'] and e['data']['agent_id'] == agent_id or
                   'victim_id' in e['data'] and e['data']['victim_id'] == agent_id or
                   'attacker_id' in e['data'] and e['data']['attacker_id'] == agent_id or
                   'killer_id' in e['data'] and e['data']['killer_id'] == agent_id]
    
    def get_all_events(self) -> List[Dict[str, Any]]:
        """Return all events."""
        return self.events
    
    def clear(self):
        """Clear all events."""
        self.events = []
        self.session_start_time = time.time()
    
    def save_to_file(self, filepath: str):
        """
        Save logs to a JSON file.
        
        Args:
            filepath: Path to file
        """
        with open(filepath, 'w') as f:
            json.dump(self.events, f, indent=2)
    
    def load_from_file(self, filepath: str):
        """
        Load logs from a JSON file.
        
        Args:
            filepath: Path to file
        """
        with open(filepath, 'r') as f:
            self.events = json.load(f)
    
    def get_summary(self) -> Dict[str, Any]:
        """
        Return a summary of events.
        
        Returns:
            Dictionary with event statistics
        """
        event_counts = {}
        for event in self.events:
            event_type = event['type']
            event_counts[event_type] = event_counts.get(event_type, 0) + 1
        
        return {
            'total_events': len(self.events),
            'event_counts': event_counts,
            'session_duration': time.time() - self.session_start_time
        }
