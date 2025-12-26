from distance import find_closest
from exceptions import EmptyPointsListException, InvalidMethodException

def add_two_points(point1, point2):
    """Складывает две точки."""
    return (point1[0] + point2[0], point1[1] + point2[1])

def process_points(points, method='original'):
    """
    Обрабатывает список точек выбранным методом.
    """
    if not points:
        raise EmptyPointsListException()
    
    if method == 'original':
        return [add_two_points(p, find_closest(p, points)) for p in points]
    
    elif method == 'sequential':
        result = []
        n = len(points)
        for i in range(n):
            next_idx = (i + 1) % n
            result.append(add_two_points(points[i], points[next_idx]))
        return result
    
    elif method == 'min_sum':
        special_point = min(points, key=lambda p: p[0] + p[1])
        return [add_two_points(p, special_point) for p in points]
    
    elif method == 'min_x':
        special_point = min(points, key=lambda p: p[0])
        return [add_two_points(p, special_point) for p in points]
    
    else:
        raise InvalidMethodException(method)