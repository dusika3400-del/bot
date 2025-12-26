#!/usr/bin/env python3
"""
Telegram бот для обработки точек.
Интеграция существующей логики обработки точек в Telegram.
"""

import logging
import os
import sqlite3
import random
from datetime import datetime
from enum import Enum
from typing import List, Tuple

from telegram import (
    Update, InlineKeyboardButton, InlineKeyboardMarkup,
    ReplyKeyboardMarkup, KeyboardButton
)
from telegram.ext import (
    Application, CommandHandler, MessageHandler, CallbackQueryHandler,
    ContextTypes, ConversationHandler, filters
)
from dotenv import load_dotenv

# Загружаем переменные окружения
load_dotenv()

# Конфигурация
TOKEN = os.getenv('TELEGRAM_BOT_TOKEN')
if not TOKEN:
    print("ОШИБКА: Токен бота не найден!")
    print("Создайте файл .env и добавьте: TELEGRAM_BOT_TOKEN=ваш_токен")
    exit(1)

# Настройка логирования
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO,
    handlers=[
        logging.FileHandler('bot.log', encoding='utf-8'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# Состояния для ConversationHandler
class States(Enum):
    MAIN_MENU = 1
    INPUT_POINTS = 2
    CHOOSE_METHOD = 3
    VIEW_RESULT = 4
    COMPARE_METHODS = 5

# ====== МАТЕМАТИЧЕСКИЕ ФУНКЦИИ ======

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

import math

def calc_dist(point1: Tuple[float, float], point2: Tuple[float, float]) -> float:
    """Вычисляет расстояние между двумя точками."""
    return math.sqrt((point2[0] - point1[0]) ** 2 + (point2[1] - point1[1]) ** 2)

def find_closest(point: Tuple[float, float], points: List[Tuple[float, float]]) -> Tuple[float, float]:
    """Находит ближайшую точку из списка."""
    if not points:
        return None
    
    # Исключаем саму точку из поиска
    other_points = [p for p in points if p != point]
    if not other_points:
        return point  # Если других точек нет, возвращаем саму точку
    
    closest = min(other_points, key=lambda p: calc_dist(point, p))
    return closest

def add_two_points(point1: Tuple[float, float], point2: Tuple[float, float]) -> Tuple[float, float]:
    """Складывает две точки."""
    return (point1[0] + point2[0], point1[1] + point2[1])

def process_points(points: List[Tuple[float, float]], method: str = 'original') -> List[Tuple[float, float]]:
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

# ====== БАЗА ДАННЫХ ======

def init_database():
    """Инициализация базы данных."""
    conn = sqlite3.connect('bot_database.db')
    cursor = conn.cursor()
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS users (
            user_id INTEGER PRIMARY KEY,
            username TEXT,
            first_name TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS operations (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            points TEXT,
            method TEXT,
            result TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users (user_id)
        )
    ''')
    conn.commit()
    conn.close()

def save_user(user_id: int, username: str, first_name: str):
    """Сохраняет пользователя в БД."""
    conn = sqlite3.connect('bot_database.db')
    cursor = conn.cursor()
    cursor.execute('''
        INSERT OR IGNORE INTO users (user_id, username, first_name)
        VALUES (?, ?, ?)
    ''', (user_id, username, first_name))
    conn.commit()
    conn.close()

def save_operation(user_id: int, points: List[Tuple], method: str, result: List[Tuple]):
    """Сохраняет операцию в БД."""
    conn = sqlite3.connect('bot_database.db')
    cursor = conn.cursor()
    cursor.execute('''
        INSERT INTO operations (user_id, points, method, result)
        VALUES (?, ?, ?, ?)
    ''', (user_id, str(points), method, str(result)))
    conn.commit()
    conn.close()

def get_user_history(user_id: int, limit: int = 5):
    """Получает историю операций пользователя."""
    conn = sqlite3.connect('bot_database.db')
    cursor = conn.cursor()
    cursor.execute('''
        SELECT method, points, result, created_at
        FROM operations
        WHERE user_id = ?
        ORDER BY created_at DESC
        LIMIT ?
    ''', (user_id, limit))
    results = cursor.fetchall()
    conn.close()
    return results

# ====== КЛАВИАТУРЫ ======

def get_main_keyboard():
    """Клавиатура главного меню."""
    keyboard = [
        [KeyboardButton("Ввести точки")],
        [KeyboardButton("Случайные точки")],
        [KeyboardButton("Сравнить методы")],
        [KeyboardButton("История"), KeyboardButton("Помощь")]
    ]
    return ReplyKeyboardMarkup(keyboard, resize_keyboard=True)

def get_methods_keyboard():
    """Inline-клавиатура выбора метода."""
    keyboard = [
        [
            InlineKeyboardButton("1. Ближайшая точка", callback_data="method_original"),
            InlineKeyboardButton("2. Следующая точка", callback_data="method_sequential")
        ],
        [
            InlineKeyboardButton("3. Мин. сумма X+Y", callback_data="method_min_sum"),
            InlineKeyboardButton("4. Мин. координата X", callback_data="method_min_x")
        ],
        [InlineKeyboardButton("Назад", callback_data="back_to_main")]
    ]
    return InlineKeyboardMarkup(keyboard)

def get_back_keyboard():
    """Клавиатура с кнопкой Назад."""
    keyboard = [[KeyboardButton("Назад")]]
    return ReplyKeyboardMarkup(keyboard, resize_keyboard=True)

# ====== ВСПОМОГАТЕЛЬНЫЕ ФУНКЦИИ ======

def parse_point(point_str: str) -> Tuple[float, float]:
    """Парсит строку с точкой."""
    point_str = point_str.strip()
    
    if ',' not in point_str:
        raise InvalidInputFormatException(f"Нет запятой в '{point_str}'")
    
    parts = point_str.split(',', 1)
    if len(parts) != 2:
        raise InvalidInputFormatException(f"Неправильный формат: '{point_str}'")
    
    try:
        x = float(parts[0].strip())
    except ValueError:
        raise InvalidNumberException(parts[0], "координата X")
    
    try:
        y = float(parts[1].strip())
    except ValueError:
        raise InvalidNumberException(parts[1], "координата Y")
    
    return (x, y)

def format_points(points: List[Tuple[float, float]]) -> str:
    """Форматирует список точек для отображения."""
    if not points:
        return "[]"
    
    # Ограничиваем вывод для больших списков
    if len(points) > 10:
        first_five = points[:5]
        last_five = points[-5:] if len(points) > 10 else []
        formatted = "[" + ", ".join(f"({x:.2f}, {y:.2f})" for x, y in first_five)
        if last_five:
            formatted += ", ..., " + ", ".join(f"({x:.2f}, {y:.2f})" for x, y in last_five)
        formatted += "]"
        return formatted
    else:
        return "[" + ", ".join(f"({x:.2f}, {y:.2f})" for x, y in points) + "]"

def get_calculation_details(points: List[Tuple[float, float]], method: str, result: List[Tuple[float, float]]) -> str:
    """Возвращает детали расчета для выбранного метода."""
    details = ""
    
    if method == 'original':
        for i, point in enumerate(points):
            closest = find_closest(point, points)
            details += f"{point} + {closest} = {result[i]}\n"
    
    elif method == 'sequential':
        n = len(points)
        for i in range(n):
            next_idx = (i + 1) % n
            details += f"{points[i]} + {points[next_idx]} = {result[i]}\n"
    
    elif method == 'min_sum':
        special = min(points, key=lambda p: p[0] + p[1])
        for i, point in enumerate(points):
            details += f"{point} + {special} = {result[i]}\n"
    
    elif method == 'min_x':
        special = min(points, key=lambda p: p[0])
        for i, point in enumerate(points):
            details += f"{point} + {special} = {result[i]}\n"
    
    return details

# ====== ОБРАБОТЧИКИ КОМАНД ======

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработчик команды /start."""
    user = update.effective_user
    save_user(user.id, user.username, user.first_name)
    
    welcome_text = (
        f"Привет, {user.first_name}!\n\n"
        "Я бот для обработки точек.\n"
        "Я могу сложить каждую точку с другой точкой по разным правилам.\n\n"
        "Доступные методы:\n"
        "1. Ближайшая по расстоянию\n"
        "2. Следующая точка в массиве\n"
        "3. Точка с минимальной суммой координат\n"
        "4. Точка с минимальной координатой X\n\n"
        "Формат ввода точек: x1,y1 x2,y2 x3,y3\n"
        "Или по одной: 1,2 затем 3,4\n\n"
        "Используйте кнопки меню для навигации!"
    )
    
    await update.message.reply_text(
        welcome_text,
        reply_markup=get_main_keyboard(),
        parse_mode='HTML'
    )
    return States.MAIN_MENU

async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработчик команды /help."""
    help_text = (
        "Справка по использованию бота\n\n"
        "Формат точек:\n"
        "• 1,2 3,4 5,6 - несколько точек через пробел\n"
        "• 1.5,2.3 - десятичные числа\n"
        "• По одной точке через Enter\n\n"
        "Методы обработки:\n"
        "1. Ближайшая точка - к каждой точке прибавляется ближайшая к ней по расстоянию\n"
        "2. Следующая точка - каждая точка складывается со следующей в массиве\n"
        "3. Мин. сумма координат - каждая точка складывается с точкой, у которой минимальна сумма x+y\n"
        "4. Мин. координата X - каждая точка складывается с точкой, у которой минимален X\n\n"
        "История - просмотр последних 5 операций\n\n"
        "Случайные точки - автоматическая генерация точек\n\n"
        "Сравнение методов - обработка одних и тех же точек всеми методами\n\n"
        "Проблемы?\n"
        "• Используйте формат: число,число\n"
        "• Минимум 2 точки\n"
        "• Разделитель - запятая, без пробелов\n"
        "• Десятичные числа через точку: 1.5,2.3"
    )
    
    await update.message.reply_text(
        help_text,
        reply_markup=get_back_keyboard(),
        parse_mode='HTML'
    )
    return States.MAIN_MENU

# ====== ВВОД ТОЧЕК ======

async def input_points(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Начало ввода точек."""
    await update.message.reply_text(
        "Введите точки:\n\n"
        "Формат: x1,y1 x2,y2 ...\n"
        "Пример: 1,2 3,4 5,6\n"
        "Или вводите по одной точке через Enter\n\n"
        "Для отмены введите: /cancel\n"
        "Для завершения ввода: /done",
        reply_markup=get_back_keyboard(),
        parse_mode='HTML'
    )
    
    # Инициализируем список точек в контексте
    context.user_data['points'] = []
    return States.INPUT_POINTS

async def handle_points_input(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработка ввода точек."""
    user_input = update.message.text.strip()
    
    # Проверка на команды
    if user_input.lower() == '/done':
        return await finish_input(update, context)
    if user_input.lower() == '/cancel':
        return await cancel_input(update, context)
    
    try:
        # Парсим ввод
        points_list = []
        
        if ' ' in user_input:
            # Несколько точек через пробел
            for point_str in user_input.split():
                point = parse_point(point_str)
                points_list.append(point)
        else:
            # Одна точка
            point = parse_point(user_input)
            points_list.append(point)
        
        # Добавляем точки к существующим
        if 'points' not in context.user_data:
            context.user_data['points'] = []
        
        context.user_data['points'].extend(points_list)
        
        # Сообщаем пользователю
        points_count = len(context.user_data['points'])
        
        await update.message.reply_text(
            f"Добавлено {len(points_list)} точек\n"
            f"Всего точек: {points_count}\n\n"
            f"Текущие точки:\n{format_points(context.user_data['points'])}\n\n"
            "Введите еще точки или:\n"
            "/done - завершить ввод\n"
            "/cancel - отменить",
            reply_markup=get_back_keyboard(),
            parse_mode='HTML'
        )
        
    except (InvalidInputFormatException, InvalidNumberException) as e:
        await update.message.reply_text(
            f"Ошибка: {e}\n\n"
            "Правильный формат: число,число\n"
            "Пример: 1.5,2.3",
            parse_mode='HTML'
        )
    except Exception as e:
        logger.error(f"Ошибка обработки ввода: {e}")
        await update.message.reply_text(
            f"Ошибка обработки: {str(e)}"
        )
    
    return States.INPUT_POINTS

async def finish_input(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Завершение ввода точек."""
    points = context.user_data.get('points', [])
    
    if len(points) < 2:
        await update.message.reply_text(
            "Нужно минимум 2 точки!\n"
            "Пожалуйста, введите еще точки.",
            reply_markup=get_back_keyboard()
        )
        return States.INPUT_POINTS
    
    context.user_data['points'] = points
    
    # Предлагаем выбрать метод
    await update.message.reply_text(
        f"Ввод завершен!\n"
        f"Всего точек: {len(points)}\n\n"
        f"Ваши точки:\n{format_points(points)}\n\n"
        "Выберите метод обработки:",
        reply_markup=get_methods_keyboard(),
        parse_mode='HTML'
    )
    
    return States.CHOOSE_METHOD

async def cancel_input(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Отмена ввода точек."""
    if 'points' in context.user_data:
        del context.user_data['points']
    
    await update.message.reply_text(
        "Ввод отменен.\n"
        "Возвращаемся в главное меню.",
        reply_markup=get_main_keyboard()
    )
    return States.MAIN_MENU

# ====== ОБРАБОТКА МЕТОДОВ ======

async def handle_method_selection(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработка выбора метода."""
    query = update.callback_query
    await query.answer()
    
    method = query.data.replace('method_', '')
    
    if method == 'back_to_main':
        await query.edit_message_text(
            "Возвращаемся в главное меню.",
            reply_markup=None
        )
        await context.bot.send_message(
            chat_id=query.message.chat_id,
            text="Главное меню:",
            reply_markup=get_main_keyboard()
        )
        return States.MAIN_MENU
    
    points = context.user_data.get('points', [])
    
    if not points:
        await query.edit_message_text(
            "Ошибка: нет точек для обработки!",
            reply_markup=None
        )
        return States.MAIN_MENU
    
    try:
        # Обрабатываем точки
        result = process_points(points, method)
        
        # Сохраняем в историю
        save_operation(
            user_id=update.effective_user.id,
            points=points,
            method=method,
            result=result
        )
        
        # Формируем результат
        method_names = {
            'original': '1. Ближайшая точка',
            'sequential': '2. Следующая точка',
            'min_sum': '3. Мин. сумма X+Y',
            'min_x': '4. Мин. координата X'
        }
        
        # Детализация расчета
        details = get_calculation_details(points, method, result)
        
        result_text = (
            f"Результат обработки\n\n"
            f"Метод: {method_names[method]}\n"
            f"Исходные точки ({len(points)}):\n"
            f"{format_points(points)}\n\n"
            f"Детали расчета:\n{details}\n\n"
            f"Результат ({len(result)}):\n"
            f"{format_points(result)}\n\n"
            f"Операция сохранена в истории."
        )
        
        keyboard = [
            [InlineKeyboardButton("Обработать еще", callback_data="process_more")],
            [InlineKeyboardButton("Сравнить методы", callback_data="compare_methods")],
            [InlineKeyboardButton("В главное меню", callback_data="back_to_main")]
        ]
        
        await query.edit_message_text(
            result_text,
            reply_markup=InlineKeyboardMarkup(keyboard),
            parse_mode='HTML'
        )
        
    except Exception as e:
        logger.error(f"Ошибка обработки: {e}")
        await query.edit_message_text(
            f"Ошибка обработки: {str(e)}",
            reply_markup=None
        )
    
    return States.VIEW_RESULT

async def handle_result_actions(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработка действий после получения результата."""
    query = update.callback_query
    await query.answer()
    
    action = query.data
    
    if action == 'process_more':
        await query.edit_message_text(
            "Выберите метод обработки для текущих точек:",
            reply_markup=get_methods_keyboard()
        )
        return States.CHOOSE_METHOD
    
    elif action == 'compare_methods':
        points = context.user_data.get('points', [])
        if points:
            return await show_methods_comparison(update, context, points)
    
    elif action == 'back_to_main':
        await query.edit_message_text(
            "Возвращаемся в главное меню.",
            reply_markup=None
        )
        await context.bot.send_message(
            chat_id=query.message.chat_id,
            text="Главное меню:",
            reply_markup=get_main_keyboard()
        )
        return States.MAIN_MENU
    
    return States.VIEW_RESULT

# ====== СЛУЧАЙНЫЕ ТОЧКИ ======

async def random_points(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Генерация случайных точек."""
    # Генерируем от 3 до 8 случайных точек
    n = random.randint(3, 8)
    points = [(random.uniform(-10, 10), random.uniform(-10, 10)) for _ in range(n)]
    
    # Округляем для читаемости
    points = [(round(x, 2), round(y, 2)) for x, y in points]
    
    context.user_data['points'] = points
    
    await update.message.reply_text(
        f"Сгенерировано {n} случайных точек:\n\n"
        f"{format_points(points)}\n\n"
        "Выберите метод обработки:",
        reply_markup=get_methods_keyboard(),
        parse_mode='HTML'
    )
    
    return States.CHOOSE_METHOD

# ====== СРАВНЕНИЕ МЕТОДОВ ======

async def compare_methods(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Меню сравнения методов."""
    if 'points' not in context.user_data:
        await update.message.reply_text(
            "Сравнение методов\n\n"
            "Сначала введите точки, чтобы сравнить методы обработки.",
            reply_markup=get_main_keyboard(),
            parse_mode='HTML'
        )
        return States.MAIN_MENU
    
    points = context.user_data['points']
    return await show_methods_comparison(update, context, points)

async def show_methods_comparison(update: Update, context: ContextTypes.DEFAULT_TYPE, points: List[Tuple]):
    """Показывает сравнение всех методов."""
    methods = ['original', 'sequential', 'min_sum', 'min_x']
    method_names = {
        'original': '1. Ближайшая точка',
        'sequential': '2. Следующая точка',
        'min_sum': '3. Мин. сумма X+Y',
        'min_x': '4. Мин. координата X'
    }
    
    comparison_text = "Сравнение методов обработки\n\n"
    comparison_text += f"Точки ({len(points)}):\n"
    comparison_text += f"{format_points(points)}\n\n"
    
    results = {}
    
    for method in methods:
        try:
            result = process_points(points, method)
            results[method] = result
        except Exception as e:
            results[method] = f"Ошибка: {str(e)}"
    
    for method in methods:
        comparison_text += f"{method_names[method]}\n"
        if isinstance(results[method], str):
            comparison_text += f"{results[method]}\n\n"
        else:
            comparison_text += f"{format_points(results[method])}\n\n"
    
    keyboard = [
        [InlineKeyboardButton("Выбрать метод", callback_data="choose_method")],
        [InlineKeyboardButton("В главное меню", callback_data="back_to_main")]
    ]
    
    if isinstance(update, Update) and update.message:
        await update.message.reply_text(
            comparison_text,
            reply_markup=InlineKeyboardMarkup(keyboard),
            parse_mode='HTML'
        )
    else:
        # Это callback query
        query = update.callback_query
        await query.edit_message_text(
            comparison_text,
            reply_markup=InlineKeyboardMarkup(keyboard),
            parse_mode='HTML'
        )
    
    return States.COMPARE_METHODS

# ====== ИСТОРИЯ ОПЕРАЦИЙ ======

async def show_history(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Показывает историю операций пользователя."""
    user_id = update.effective_user.id
    history = get_user_history(user_id)
    
    if not history:
        await update.message.reply_text(
            "История пуста.\n"
            "Выполните хотя бы одну операцию обработки точек.",
            reply_markup=get_back_keyboard()
        )
        return States.MAIN_MENU
    
    history_text = "История операций\n\n"
    
    for i, (method, points_str, result_str, created_at) in enumerate(history, 1):
        method_names = {
            'original': '1. Ближайшая точка',
            'sequential': '2. Следующая точка',
            'min_sum': '3. Мин. сумма X+Y',
            'min_x': '4. Мин. координата X'
        }
        
        history_text += f"Операция #{i}\n"
        history_text += f"Время: {created_at[:16]}\n"
        history_text += f"Метод: {method_names.get(method, method)}\n"
        
        try:
            points = eval(points_str)
            if len(points) > 3:
                points_display = str(points[:3]) + "..."
            else:
                points_display = str(points)
            history_text += f"Точки: {points_display}\n"
        except:
            history_text += f"Точки: {points_str[:50]}...\n"
        
        history_text += "\n"
    
    await update.message.reply_text(
        history_text,
        reply_markup=get_back_keyboard(),
        parse_mode='HTML'
    )
    
    return States.MAIN_MENU

# ====== КНОПКА "НАЗАД" ======

async def handle_back(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработка кнопки Назад."""
    await update.message.reply_text(
        "Главное меню:",
        reply_markup=get_main_keyboard()
    )
    return States.MAIN_MENU

# ====== ОБРАБОТКА CALLBACK_QUERY ======

async def handle_callback_query(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработчик для кнопки choose_method."""
    query = update.callback_query
    await query.answer()
    
    if query.data == 'choose_method':
        await query.edit_message_text(
            "Выберите метод обработки:",
            reply_markup=get_methods_keyboard()
        )
        return States.CHOOSE_METHOD
    
    return States.COMPARE_METHODS

# ====== ОСНОВНАЯ ФУНКЦИЯ ======

def main():
    """Запуск бота."""
    # Инициализация БД
    init_database()
    
    # Создаем приложение
    application = Application.builder().token(TOKEN).build()
    
    # Conversation Handler
    conv_handler = ConversationHandler(
        entry_points=[CommandHandler('start', start)],
        states={
            States.MAIN_MENU: [
                MessageHandler(filters.Text("Ввести точки"), input_points),
                MessageHandler(filters.Text("Случайные точки"), random_points),
                MessageHandler(filters.Text("Сравнить методы"), compare_methods),
                MessageHandler(filters.Text("История"), show_history),
                MessageHandler(filters.Text("Помощь"), help_command),
                MessageHandler(filters.Text("Назад"), handle_back),
                CommandHandler('help', help_command),
            ],
            States.INPUT_POINTS: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, handle_points_input),
                CommandHandler('done', finish_input),
                CommandHandler('cancel', cancel_input),
            ],
            States.CHOOSE_METHOD: [
                CallbackQueryHandler(handle_method_selection, pattern='^method_'),
            ],
            States.VIEW_RESULT: [
                CallbackQueryHandler(handle_result_actions, pattern='^(process_more|compare_methods|back_to_main)$'),
            ],
            States.COMPARE_METHODS: [
                CallbackQueryHandler(handle_callback_query, pattern='^choose_method$'),
                CallbackQueryHandler(handle_result_actions, pattern='^back_to_main$'),
            ],
        },
        fallbacks=[CommandHandler('start', start)],
    )
    
    application.add_handler(conv_handler)
    
    # Запуск бота
    print("=" * 50)
    print("Бот запущен...")
    print("Ссылка на бота: https://t.me/ваш_бот_username (замените на реальный)")
    print("Время запуска:", datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
    print("Логи пишутся в файл: bot.log")
    print("База данных: bot_database.db")
    print("Для остановки нажмите Ctrl+C")
    print("=" * 50)
    
    application.run_polling(allowed_updates=Update.ALL_TYPES)

if __name__ == '__main__':
    main()