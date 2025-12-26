import math

def calc_dist(point1, point2):
    """Вычисляет расстояние между двумя точками."""
    return math.sqrt((point2[0] - point1[0]) ** 2 + (point2[1] - point1[1]) ** 2)

def find_closest(point, points):
    """Находит ближайшую точку из списка."""
    if not points:
        return None
    
    closest = None
    min_dist = float('inf')
    
    for p in points:
        if p == point:
            continue
        dist = calc_dist(point, p)
        if dist < min_dist:
            min_dist = dist
            closest = p
    
    return closest if closest is not None else point