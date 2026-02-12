"""
Physics utilities: vector math, collisions, and line-of-sight helpers.
"""

import math
from typing import Tuple, Optional, List

class Vector2D:
    """Simple 2D vector with helper math methods."""
    
    def __init__(self, x: float = 0, y: float = 0):
        """Create a vector with x and y components."""
        self.x = x
        self.y = y
    
    def __add__(self, other: 'Vector2D') -> 'Vector2D':
        """Add two vectors component-wise."""
        return Vector2D(self.x + other.x, self.y + other.y)
    
    def __sub__(self, other: 'Vector2D') -> 'Vector2D':
        """Subtract another vector component-wise."""
        return Vector2D(self.x - other.x, self.y - other.y)
    
    def __mul__(self, scalar: float) -> 'Vector2D':
        """Scale this vector by a numeric factor."""
        return Vector2D(self.x * scalar, self.y * scalar)
    
    def __truediv__(self, scalar: float) -> 'Vector2D':
        """Divide this vector by a scalar, protecting against zero."""
        if scalar == 0:
            return Vector2D(0, 0)
        return Vector2D(self.x / scalar, self.y / scalar)
    
    def magnitude(self) -> float:
        """Return the vector length."""
        return math.sqrt(self.x ** 2 + self.y ** 2)
    
    def normalize(self) -> 'Vector2D':
        """Return a normalized vector (length 1) in the same direction."""
        mag = self.magnitude()
        if mag == 0:
            return Vector2D(0, 0)
        return self / mag
    
    def dot(self, other: 'Vector2D') -> float:
        """Dot product with another vector."""
        return self.x * other.x + self.y * other.y
    
    def distance_to(self, other: 'Vector2D') -> float:
        """Distance to another vector."""
        return (self - other).magnitude()
    
    def angle(self) -> float:
        """Angle in radians."""
        return math.atan2(self.y, self.x)
    
    def rotate(self, angle: float) -> 'Vector2D':
        """Rotate by a given angle (radians)."""
        cos_a = math.cos(angle)
        sin_a = math.sin(angle)
        return Vector2D(
            self.x * cos_a - self.y * sin_a,
            self.x * sin_a + self.y * cos_a
        )
    
    def to_dict(self) -> dict:
        """Serialize to dict."""
        return {'x': self.x, 'y': self.y}
    
    @staticmethod
    def from_dict(data: dict) -> 'Vector2D':
        """Create a vector from dict data."""
        return Vector2D(data.get('x', 0), data.get('y', 0))
    
    def __repr__(self):
        """Readable string representation for debugging."""
        return f"Vector2D({self.x:.2f}, {self.y:.2f})"


class Rectangle:
    """Axis-aligned rectangle (used for obstacles)."""
    
    def __init__(self, x: float, y: float, width: float, height: float):
        """Create a rectangle defined by top-left corner and size."""
        self.x = x
        self.y = y
        self.width = width
        self.height = height
    
    def get_center(self) -> Vector2D:
        """Rectangle center."""
        return Vector2D(self.x + self.width / 2, self.y + self.height / 2)
    
    def contains_point(self, point: Vector2D) -> bool:
        """True if a point lies inside the rectangle."""
        return (self.x <= point.x <= self.x + self.width and
                self.y <= point.y <= self.y + self.height)
    
    def to_dict(self) -> dict:
        """Serialize to dict."""
        return {
            'x': self.x,
            'y': self.y,
            'width': self.width,
            'height': self.height
        }


def circle_circle_collision(pos1: Vector2D, radius1: float,
                           pos2: Vector2D, radius2: float) -> bool:
    """Return True if two circles intersect."""
    distance = pos1.distance_to(pos2)
    return distance < (radius1 + radius2)


def circle_rectangle_collision(circle_pos: Vector2D, circle_radius: float,
                               rect: Rectangle) -> bool:
    """Return True if a circle intersects a rectangle."""
    closest_x = max(rect.x, min(circle_pos.x, rect.x + rect.width))
    closest_y = max(rect.y, min(circle_pos.y, rect.y + rect.height))
    
    closest_point = Vector2D(closest_x, closest_y)
    distance = circle_pos.distance_to(closest_point)
    
    return distance < circle_radius


def line_rectangle_intersection(start: Vector2D, end: Vector2D, 
                                rect: Rectangle) -> bool:
    """Return True if a line segment intersects a rectangle (used for LOS)."""
    def line_line_intersection(p1: Vector2D, p2: Vector2D, 
                              p3: Vector2D, p4: Vector2D) -> bool:
        """Check if two line segments intersect."""
        denom = ((p4.y - p3.y) * (p2.x - p1.x) - 
                (p4.x - p3.x) * (p2.y - p1.y))
        
        if abs(denom) < 1e-10:
            return False
        
        ua = ((p4.x - p3.x) * (p1.y - p3.y) - 
              (p4.y - p3.y) * (p1.x - p3.x)) / denom
        ub = ((p2.x - p1.x) * (p1.y - p3.y) - 
              (p2.y - p1.y) * (p1.x - p3.x)) / denom
        
        return 0 <= ua <= 1 and 0 <= ub <= 1
    
    corners = [
        Vector2D(rect.x, rect.y),
        Vector2D(rect.x + rect.width, rect.y),
        Vector2D(rect.x + rect.width, rect.y + rect.height),
        Vector2D(rect.x, rect.y + rect.height)
    ]
    
    for i in range(4):
        if line_line_intersection(start, end, corners[i], corners[(i + 1) % 4]):
            return True
    
    if rect.contains_point(start) or rect.contains_point(end):
        return True
    
    return False


def point_in_cone(point: Vector2D, cone_origin: Vector2D, 
                 cone_direction: Vector2D, cone_angle: float,
                 max_distance: float) -> bool:
    """Return True if a point is inside a vision cone."""
    to_point = point - cone_origin
    distance = to_point.magnitude()
    
    if distance > max_distance or distance < 1e-6:
        return False
    
    to_point_normalized = to_point.normalize()
    dot_product = cone_direction.dot(to_point_normalized)
    
    angle_between = math.acos(max(-1, min(1, dot_product)))
    
    return angle_between <= cone_angle / 2


def clamp_position_to_bounds(position: Vector2D, width: float, 
                            height: float, margin: float = 0) -> Vector2D:
    """Clamp a position inside given bounds with optional margin."""
    return Vector2D(
        max(margin, min(position.x, width - margin)),
        max(margin, min(position.y, height - margin))
    )


def calculate_angle_between_vectors(v1: Vector2D, v2: Vector2D) -> float:
    """Angle in radians between two vectors."""
    dot = v1.dot(v2)
    mag1 = v1.magnitude()
    mag2 = v2.magnitude()
    
    if mag1 < 1e-6 or mag2 < 1e-6:
        return 0
    
    cos_angle = dot / (mag1 * mag2)
    cos_angle = max(-1, min(1, cos_angle))
    
    return math.acos(cos_angle)
