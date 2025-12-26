# points_logic.py
"""
Полная логика обработки точек для бота.
"""

import math

# Исключения
class InvalidInputFormatException(Exception):
    """Неправильный формат ввода."""
    def __init__(self, input_str):
        super().__init__(f"Неправильный формат: '{input_str}'. Ожидается формат: x,y")

class InvalidNumberException(Exception):
    """Неправильное число."""
    def __init__(self, value, field_name):
        super().__init__(f"'{value}' - неправильное значение для {field_name}. Нужно число.")

class EmptyPointsListException(Exception):
    """Пустой список точек."""
    def __init__(self):
        super().__init__("Список точек пуст")

class InvalidMethodException(Exception):
    """Неправильный метод."""
    def __init__(self, method):
        super().__init__(f"Неизвестный метод: '{method}'")

# Функции расстояния
def calc_dist(point1, point2):
    """Вычисляет расстояние между двумя точками."""
    return math.sqrt((point2[0] - point1[0]) ** 2 + (point2[1] - point1[1]) ** 2)

def find_closest(point, points):
    """Находит ближайшую точку из списка."""
    if not points:
        return None
    
    # Исключаем саму точку из поиска
    other_points = [p for p in points if p != point]
    if not other_points:
        return point  # Если других точек нет, возвращаем саму точку
    
    closest = min(other_points, key=lambda p: calc_dist(point, p))
    return closest

# Операции с точками
def add_two_points(point1, point2):
    """Складывает две точки."""
    return (point1[0] + point2[0], point1[1] + point2[1])

# Основная функция обработки
def process_points(points, method='original'):
    """
    Обрабатывает список точек выбранным методом.
    
    Аргументы:
        points: список кортежей [(x1, y1), (x2, y2), ...]
        method: метод обработки:
            - 'original': ближайшая по расстоянию
            - 'sequential': следующая точка в массиве
            - 'min_sum': минимальная сумма координат
            - 'min_x': минимальная координата X
    
    Возвращает:
        список точек после обработки
    """
    if not points:
        raise EmptyPointsListException()
    
    if method == 'original':
        # Ближайшая по расстоянию
        return [add_two_points(p, find_closest(p, points)) for p in points]
    
    elif method == 'sequential':
        # Следующая точка в массиве
        result = []
        n = len(points)
        for i in range(n):
            next_idx = (i + 1) % n
            result.append(add_two_points(points[i], points[next_idx]))
        return result
    
    elif method == 'min_sum':
        # Точка с минимальной суммой координат
        special_point = min(points, key=lambda p: p[0] + p[1])
        return [add_two_points(p, special_point) for p in points]
    
    elif method == 'min_x':
        # Точка с минимальной координатой X
        special_point = min(points, key=lambda p: p[0])
        return [add_two_points(p, special_point) for p in points]
    
    else:
        raise InvalidMethodException(method)