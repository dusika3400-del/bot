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

class InvalidMenuChoiceException(Exception):
    """Неправильный выбор в меню."""
    def __init__(self, choice):
        super().__init__(f"Неизвестный выбор: '{choice}'")