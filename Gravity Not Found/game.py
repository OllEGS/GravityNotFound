import pygame
import sys
import json
import os

# -----------------------------
# Константы
# -----------------------------
SCREEN_WIDTH = 960
SCREEN_HEIGHT = 540
TILE_SIZE = 40
HUD_HEIGHT = 60        # верхняя панель интерфейса
FPS = 60

GRAVITY_STRENGTH = 1800  # пикс/с^2
MOVE_SPEED = 260         # пикс/с по поверхности
JUMP_SPEED = 550         # начальная скорость прыжка
MAX_GRAVITY_CHARGES = 9

PROGRESS_FILE = "progress.json"

# Направления гравитации
GRAV_DOWN = "down"
GRAV_UP = "up"
GRAV_LEFT = "left"
GRAV_RIGHT = "right"

# Цвета (RGB)
COLOR_BG = (10, 10, 20)
COLOR_UI_BG = (15, 15, 35)

COLOR_WALL = (70, 80, 110)
COLOR_WALL_EDGE = (110, 120, 160)

COLOR_PLAYER = (235, 215, 80)
COLOR_PLAYER_EDGE = (255, 255, 160)

COLOR_ZERO_G = (50, 120, 170)
COLOR_BATTERY = (60, 210, 90)
COLOR_BATTERY_EDGE = (200, 255, 200)

COLOR_INVERTER = (220, 140, 60)
COLOR_INVERTER_EDGE = (255, 210, 120)

COLOR_PORTAL = (190, 90, 210)
COLOR_PORTAL_INNER = (80, 20, 100)

COLOR_TEXT = (230, 230, 230)

# -----------------------------
# Описание уровней (ASCII-карты, 24x12)
# -----------------------------

LEVELS = [
    # Уровень 1 — тренировка
    [
        "########################",
        "#P   #######       B   #",
        "#    #     #   ZZZZZ   #",
        "#    # ZZZ #   Z   Z   #",
        "#    # ZZZ #   Z G Z   #",
        "#    # ZZZ #   Z   Z   #",
        "#    ##### #   ZZZZZ   #",
        "#          #           #",
        "#   B   ^  #     B     #",
        "#   ###########   ######",
        "#                      #",
        "########################",
    ],
    # Уровень 2
    [
        "########################",
        "#P       ZZZZ      B   #",
        "#        Z  Z      #####",
        "#   #### Z  Z          #",
        "#   #    ZZZZ      B   #",
        "#   #                  #",
        "#   #  ^      #######  #",
        "#   #######   Z  G  Z   #",
        "#         #   Z ZZ Z   #",
        "#   B     #   Z    Z   #",
        "#         #   ZZZZZ    #",
        "########################",
    ],
    # Уровень 3 — боковая гравитация и инверторы
    [
        "########################",
        "#P   >   ZZZZ   ####  G#",
        "#    #   Z  Z   #  B  ##",
        "#    #   Z  Z   #     ##",
        "#    #   ZZZZ   #  ^  ##",
        "#    #          ####  ##",
        "#    #######  ZZZZ   B##",
        "#          #  Z  Z    ##",
        "#   B  <   #  Z  Z    ##",
        "#          #  ZZZZ    ##",
        "#   ####################",
        "########################",
    ],
    # Уровень 4
    [
        "########################",
        "#P   ZZZZ   #####   B G#",
        "#    Z  Z   #   #   ####",
        "#    Z  Z   # Z #      #",
        "#    ZZZZ   # Z #   B  #",
        "#          Z# Z #      #",
        "#   ^   ####### ZZZZ   #",
        "#       Z      Z   Z   #",
        "#   ####Z  B   Z   Z   #",
        "#   #   Z      Z   Z   #",
        "#   #   ZZZZ   ZZZZZ   #",
        "########################",
    ],
    # Уровень 5 — самый сложный
    [
        "########################",
        "#P  ZZZZ   #####   B  G#",
        "#   Z  Z   # ^ #  ######",
        "#   Z  Z   #   #       #",
        "#   ZZZZ   ### ####    #",
        "#        B   v    #    #",
        "#   #######   #######  #",
        "#   #  ZZZZ   Z   Z  B #",
        "#   #  Z  Z   Z < Z  ###",
        "#   #  Z  Z   Z   Z  ###",
        "#   #  ZZZZ   ZZZZZ  ###",
        "########################",
    ]
]

# -----------------------------
# Вспомогательные функции
# -----------------------------

def grav_vector(direction):
    """Вернуть (gx, gy) — направление гравитации."""
    if direction == GRAV_DOWN:
        return (0, GRAVITY_STRENGTH)
    if direction == GRAV_UP:
        return (0, -GRAVITY_STRENGTH)
    if direction == GRAV_LEFT:
        return (-GRAVITY_STRENGTH, 0)
    if direction == GRAV_RIGHT:
        return (GRAVITY_STRENGTH, 0)
    return (0, GRAVITY_STRENGTH)


def direction_name(direction):
    return {
        GRAV_DOWN: "Вниз",
        GRAV_UP: "Вверх",
        GRAV_LEFT: "Влево",
        GRAV_RIGHT: "Вправо",
    }.get(direction, "Вниз")


# -----------------------------
# Классы игровых объектов
# -----------------------------

class Level:
    def __init__(self, map_data):
        self.map_data = map_data

        self.walls = []
        self.zero_zones = []
        self.batteries = []
        self.inverters = []  # (rect, direction)
        self.portals = []

        self.player_start = None

        self._parse_map()

    def _parse_map(self):
        for y, row in enumerate(self.map_data):
            for x, ch in enumerate(row):
                world_x = x * TILE_SIZE
                world_y = y * TILE_SIZE
                rect = pygame.Rect(world_x, world_y, TILE_SIZE, TILE_SIZE)

                if ch == "#":
                    self.walls.append(rect)
                elif ch == "P":
                    self.player_start = pygame.Vector2(
                        world_x + TILE_SIZE / 2, world_y + TILE_SIZE / 2
                    )
                elif ch == "Z":
                    self.zero_zones.append(rect)
                elif ch == "B":
                    self.batteries.append(rect)
                elif ch in "^v<>":
                    direction = {
                        "^": GRAV_UP,
                        "v": GRAV_DOWN,
                        "<": GRAV_LEFT,
                        ">": GRAV_RIGHT,
                    }[ch]
                    self.inverters.append((rect, direction))
                elif ch == "G":
                    self.portals.append(rect)

    def is_in_zero_g(self, rect):
        for z in self.zero_zones:
            if rect.colliderect(z):
                return True
        return False

    def pickup_battery(self, rect):
        for b in self.batteries:
            if rect.colliderect(b):
                self.batteries.remove(b)
                return True
        return False

    def check_inverter(self, rect):
        for inv_rect, direction in self.inverters:
            if rect.colliderect(inv_rect):
                return direction
        return None

    def check_portal(self, rect):
        for p in self.portals:
            if rect.colliderect(p):
                return True
        return False


class Player:
    def __init__(self, position):
        self.rect = pygame.Rect(0, 0, int(TILE_SIZE * 0.6), int(TILE_SIZE * 0.9))
        self.rect.center = (position.x, position.y)

        self.vel = pygame.Vector2(0, 0)
        self.gravity_direction = GRAV_DOWN
        self.gravity_charges = 3

        self.grounded = False

    def change_gravity(self, new_direction, cost=1):
        if new_direction == self.gravity_direction:
            return
        if self.gravity_charges <= 0:
            return
        self.gravity_direction = new_direction
        self.gravity_charges = max(0, self.gravity_charges - cost)
        # немного гасим скорость при смене гравитации
        self.vel *= 0.4

    def add_charges(self, amount):
        self.gravity_charges = min(MAX_GRAVITY_CHARGES,
                                   self.gravity_charges + amount)

    def _axis_move_and_collide(self, dx, dy, walls, grav_dir):
        """Движение по осям с обработкой коллизий.
        Возвращает обновлённое значение grounded.
        """
        grounded = False

        # --- Движение по X ---
        self.rect.x += dx
        for w in walls:
            if self.rect.colliderect(w):
                if dx > 0:
                    self.rect.right = w.left
                elif dx < 0:
                    self.rect.left = w.right
                self.vel.x = 0
                # Опора по X при боковой гравитации
                if grav_dir in (GRAV_LEFT, GRAV_RIGHT):
                    if (grav_dir == GRAV_RIGHT and dx > 0) or (
                        grav_dir == GRAV_LEFT and dx < 0
                    ):
                        grounded = True

        # --- Движение по Y ---
        self.rect.y += dy
        for w in walls:
            if self.rect.colliderect(w):
                if dy > 0:
                    self.rect.bottom = w.top
                elif dy < 0:
                    self.rect.top = w.bottom
                self.vel.y = 0
                # Опора по Y при вертикальной гравитации
                if grav_dir in (GRAV_DOWN, GRAV_UP):
                    if (grav_dir == GRAV_DOWN and dy > 0) or (
                        grav_dir == GRAV_UP and dy < 0
                    ):
                        grounded = True

        return grounded

    def handle_input(self, keys, dt):
        move_dir = 0
        # Движение ТОЛЬКО на A/D
        if keys[pygame.K_a]:
            move_dir -= 1
        if keys[pygame.K_d]:
            move_dir += 1

        # Для вертикальной гравитации двигаемся по X,
        # для горизонтальной — по Y
        if self.gravity_direction in (GRAV_DOWN, GRAV_UP):
            self.vel.x = move_dir * MOVE_SPEED
        else:
            self.vel.y = move_dir * MOVE_SPEED

    def try_jump(self):
        if not self.grounded:
            return
        # Прыжок в сторону, противоположную гравитации
        if self.gravity_direction == GRAV_DOWN:
            self.vel.y = -JUMP_SPEED
        elif self.gravity_direction == GRAV_UP:
            self.vel.y = JUMP_SPEED
        elif self.gravity_direction == GRAV_LEFT:
            self.vel.x = JUMP_SPEED
        elif self.gravity_direction == GRAV_RIGHT:
            self.vel.x = -JUMP_SPEED
        self.grounded = False

    def update(self, dt, level: Level):
        # Гравитация с учётом zero-зон
        in_zero_g = level.is_in_zero_g(self.rect)
        gx, gy = grav_vector(self.gravity_direction)
        if not in_zero_g:
            self.vel.x += gx * dt
            self.vel.y += gy * dt
        else:
            # В zero-зоне можно чуть-чуть демпфировать движение, если нужно
            self.vel *= 0.99

        # Ограничим скорость, чтобы не улетать в космос
        self.vel.x = max(-1000, min(1000, self.vel.x))
        self.vel.y = max(-1000, min(1000, self.vel.y))

        dx = self.vel.x * dt
        dy = self.vel.y * dt

        self.grounded = self._axis_move_and_collide(
            dx, dy, level.walls, self.gravity_direction
        )


# -----------------------------
# Основной класс игры
# -----------------------------

class Game:
    STATE_MENU = "menu"
    STATE_TUTORIAL = "tutorial"
    STATE_LEVEL_SELECT = "level_select"
    STATE_PLAYING = "playing"
    STATE_LEVEL_COMPLETE = "level_complete"

    def __init__(self):
        pygame.init()
        pygame.mixer.init()
        pygame.display.set_caption("Gravity Not Found (Python prototype)")

        # экран и часы
        self.screen = pygame.display.set_mode((SCREEN_WIDTH, SCREEN_HEIGHT))
        self.clock = pygame.time.Clock()

        # шрифты
        self.font = pygame.font.SysFont("consolas", 22)
        self.small_font = pygame.font.SysFont("consolas", 18)
        self.big_font = pygame.font.SysFont("consolas", 40, bold=True)

        # --- Загрузка текстур ---
        # фон
        try:
            self.bg_image = pygame.image.load("assets/bg.png").convert()
            self.bg_image = pygame.transform.scale(
                self.bg_image, (SCREEN_WIDTH, SCREEN_HEIGHT)
            )
        except Exception:
            self.bg_image = None

        # текстура коробки
        try:
            box_raw = pygame.image.load("assets/box.png").convert_alpha()
            self.box_image = pygame.transform.smoothscale(
                box_raw, (TILE_SIZE, TILE_SIZE)
            )
        except Exception:
            self.box_image = None

        # текстура портала (G)
        try:
            portal_raw = pygame.image.load("assets/portal.png").convert_alpha()
            self.portal_image = pygame.transform.smoothscale(
                portal_raw, (TILE_SIZE, TILE_SIZE)
            )
        except Exception:
            self.portal_image = None

        # фоновая музыка
        try:
            pygame.mixer.music.load("assets/music.mp3")
            pygame.mixer.music.set_volume(0.5)
            pygame.mixer.music.play(-1)  # -1 = повторять бесконечно
        except Exception as e:
            print("Не удалось загрузить музыку:", e)

        # прогресс уровней
        self.level_completed = [False] * len(LEVELS)
        self._load_progress()

        # состояние игры
        self.state = Game.STATE_MENU
        self.current_level_index = 0
        self.level = None
        self.player = None

        self.message = ""
        # выбор пункта в меню: 0 - Начать, 1 - Выбор уровня, 2 - Выйти
        self.menu_selected = 0

        # выбор уровня в меню выбора уровня
        self.level_select_index = 0

    # ------------ работа с прогрессом ------------

    def _load_progress(self):
        if not os.path.exists(PROGRESS_FILE):
            return
        try:
            with open(PROGRESS_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data, list):
                # подгоняем размер под текущее количество уровней
                self.level_completed = [bool(x) for x in data]
                if len(self.level_completed) < len(LEVELS):
                    self.level_completed += [False] * (len(LEVELS) - len(self.level_completed))
                if len(self.level_completed) > len(LEVELS):
                    self.level_completed = self.level_completed[:len(LEVELS)]
        except Exception as e:
            print("Не удалось загрузить прогресс:", e)

    def _save_progress(self):
        try:
            with open(PROGRESS_FILE, "w", encoding="utf-8") as f:
                json.dump(self.level_completed, f)
        except Exception as e:
            print("Не удалось сохранить прогресс:", e)

    # ------------ служебные методы ------------

    def start_level(self, index):
        index = max(0, min(len(LEVELS) - 1, index))
        self.current_level_index = index
        self.level = Level(LEVELS[index])

        if not self.level.player_start:
            start_pos = pygame.Vector2(SCREEN_WIDTH / 2, (SCREEN_HEIGHT - HUD_HEIGHT) / 2)
        else:
            start_pos = self.level.player_start

        self.player = Player(start_pos)
        self.state = Game.STATE_PLAYING
        self.message = ""

    def restart_level(self):
        self.start_level(self.current_level_index)

    def go_to_menu(self):
        self.state = Game.STATE_MENU
        self.menu_selected = 0
        self.message = ""

    def go_to_tutorial(self):
        self.state = Game.STATE_TUTORIAL

    def go_to_level_select(self):
        self.state = Game.STATE_LEVEL_SELECT
        self.level_select_index = 0

    # ------------ обработка событий ------------

    def handle_events(self):
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                self._save_progress()
                pygame.quit()
                sys.exit()

            if event.type == pygame.KEYDOWN:
                # --- Меню ---
                if self.state == Game.STATE_MENU:
                    if event.key in (pygame.K_UP, pygame.K_w):
                        self.menu_selected = (self.menu_selected - 1) % 3
                    elif event.key in (pygame.K_DOWN, pygame.K_s):
                        self.menu_selected = (self.menu_selected + 1) % 3
                    elif event.key == pygame.K_RETURN:
                        if self.menu_selected == 0:  # Начать
                            self.go_to_tutorial()
                        elif self.menu_selected == 1:  # Выбор уровня
                            self.go_to_level_select()
                        else:  # Выйти
                            self._save_progress()
                            pygame.quit()
                            sys.exit()
                    elif event.key == pygame.K_ESCAPE:
                        self._save_progress()
                        pygame.quit()
                        sys.exit()

                # --- Туториал ---
                elif self.state == Game.STATE_TUTORIAL:
                    if event.key == pygame.K_RETURN:
                        self.start_level(0)
                    elif event.key == pygame.K_ESCAPE:
                        self.go_to_menu()

                # --- Выбор уровня ---
                elif self.state == Game.STATE_LEVEL_SELECT:
                    if event.key in (pygame.K_UP, pygame.K_w):
                        self.level_select_index = (self.level_select_index - 1) % len(LEVELS)
                    elif event.key in (pygame.K_DOWN, pygame.K_s):
                        self.level_select_index = (self.level_select_index + 1) % len(LEVELS)
                    elif event.key == pygame.K_RETURN:
                        self.start_level(self.level_select_index)
                    elif event.key == pygame.K_ESCAPE:
                        self.go_to_menu()

                # --- Игра ---
                elif self.state == Game.STATE_PLAYING:
                    if event.key == pygame.K_ESCAPE:
                        self.go_to_menu()
                    elif event.key == pygame.K_r:
                        self.restart_level()
                    elif event.key == pygame.K_SPACE:
                        self.player.try_jump()
                    elif event.key == pygame.K_DOWN:
                        self.player.change_gravity(GRAV_DOWN)
                    elif event.key == pygame.K_UP:
                        self.player.change_gravity(GRAV_UP)
                    elif event.key == pygame.K_LEFT:
                        self.player.change_gravity(GRAV_LEFT)
                    elif event.key == pygame.K_RIGHT:
                        self.player.change_gravity(GRAV_RIGHT)

                # --- Экран после уровня ---
                elif self.state == Game.STATE_LEVEL_COMPLETE:
                    if event.key == pygame.K_RETURN:
                        next_index = self.current_level_index + 1
                        if next_index >= len(LEVELS):
                            self.go_to_menu()
                        else:
                            self.start_level(next_index)
                    elif event.key == pygame.K_ESCAPE:
                        self.go_to_menu()

    # ------------ логика ------------

    def update(self, dt):
        if self.state != Game.STATE_PLAYING:
            return

        keys = pygame.key.get_pressed()
        self.player.handle_input(keys, dt)
        self.player.update(dt, self.level)

        # батареи
        if self.level.pickup_battery(self.player.rect):
            self.player.add_charges(2)
            self.message = "Собрана батарея: +2 заряда гравитации."

        # инверторы
        inv_dir = self.level.check_inverter(self.player.rect)
        if inv_dir is not None:
            self.player.gravity_direction = inv_dir
            self.message = f"Гравитация принудительно: {direction_name(inv_dir)}!"

        # портал
        in_portal = self.level.check_portal(self.player.rect)
        if in_portal and self.player.gravity_charges > 0:
            self.player.gravity_charges -= 1
            self.state = Game.STATE_LEVEL_COMPLETE
            self.message = "Уровень пройден!"

            # помечаем уровень как пройденный и сохраняем прогресс
            self.level_completed[self.current_level_index] = True
            self._save_progress()
        elif in_portal and self.player.gravity_charges <= 0:
            self.message = "Нужен хотя бы 1 заряд, чтобы войти в портал!"

    # ------------ отрисовка ------------

    def draw_menu(self):
        self.screen.fill(COLOR_BG)
        panel_rect = pygame.Rect(SCREEN_WIDTH // 2 - 220,
                                 SCREEN_HEIGHT // 2 - 160,
                                 440, 320)
        pygame.draw.rect(self.screen, COLOR_UI_BG, panel_rect, border_radius=16)
        pygame.draw.rect(self.screen, COLOR_WALL_EDGE, panel_rect, width=2, border_radius=16)

        title = self.big_font.render("Gravity Not Found", True, COLOR_TEXT)
        self.screen.blit(
            title,
            (SCREEN_WIDTH // 2 - title.get_width() // 2, panel_rect.y + 30),
        )

        buttons = ["Начать", "Выбор уровня", "Выйти"]
        for i, label in enumerate(buttons):
            btn_width = 260
            btn_height = 50
            btn_x = SCREEN_WIDTH // 2 - btn_width // 2
            btn_y = panel_rect.y + 100 + i * 65
            btn_rect = pygame.Rect(btn_x, btn_y, btn_width, btn_height)

            if i == self.menu_selected:
                pygame.draw.rect(self.screen, COLOR_WALL_EDGE, btn_rect, border_radius=12)
                inner_color = COLOR_UI_BG
            else:
                pygame.draw.rect(self.screen, COLOR_UI_BG, btn_rect, border_radius=12)
                inner_color = COLOR_UI_BG

            inner = btn_rect.inflate(-4, -4)
            pygame.draw.rect(self.screen, inner_color, inner, border_radius=10)

            txt = self.font.render(label, True, COLOR_TEXT)
            self.screen.blit(
                txt,
                (btn_rect.centerx - txt.get_width() / 2,
                 btn_rect.centery - txt.get_height() / 2),
            )

    def draw_tutorial(self):
        self.screen.fill(COLOR_BG)
        panel_rect = pygame.Rect(SCREEN_WIDTH // 2 - 320,
                                 SCREEN_HEIGHT // 2 - 200,
                                 640, 400)
        pygame.draw.rect(self.screen, COLOR_UI_BG, panel_rect, border_radius=16)
        pygame.draw.rect(self.screen, COLOR_WALL_EDGE, panel_rect, width=2, border_radius=16)

        title = self.big_font.render("Обучение", True, COLOR_TEXT)
        self.screen.blit(
            title,
            (SCREEN_WIDTH // 2 - title.get_width() // 2, panel_rect.y + 20),
        )

        lines = [
            "Игровые объекты:",
            "#  — твёрдая платформа (коробка)",
            "B  — батарея, +2 энергии гравитации",
            "Z  — зона нулевой гравитации (нет притяжения)",
            "Стрелки ^ v < > — инвертеры гравитации при касании",
            "G  — портал выхода (нужна энергия)",
            "",
            "Управление:",
            "A / D — движение",
            "Стрелки ↑ ↓ ← → — смена направления гравитации",
            "SPACE — прыжок",
            "R — перезапуск уровня",
            "ESC — меню",
            "",
            "Зелёные кружки справа сверху — энергия гравитации.",
            "Нажмите ENTER, чтобы начать игру.",
        ]

        y = panel_rect.y + 80
        for line in lines:
            txt = self.small_font.render(line, True, COLOR_TEXT)
            self.screen.blit(txt, (panel_rect.x + 20, y))
            y += 22

    def draw_level_select(self):
        self.screen.fill(COLOR_BG)
        panel_rect = pygame.Rect(SCREEN_WIDTH // 2 - 260,
                                 SCREEN_HEIGHT // 2 - 200,
                                 520, 380)
        pygame.draw.rect(self.screen, COLOR_UI_BG, panel_rect, border_radius=16)
        pygame.draw.rect(self.screen, COLOR_WALL_EDGE, panel_rect, width=2, border_radius=16)

        title = self.big_font.render("Выбор уровня", True, COLOR_TEXT)
        self.screen.blit(
            title,
            (SCREEN_WIDTH // 2 - title.get_width() // 2, panel_rect.y + 20),
        )

        info = self.small_font.render("ENTER — играть, ESC — назад", True, COLOR_TEXT)
        self.screen.blit(
            info,
            (SCREEN_WIDTH // 2 - info.get_width() // 2, panel_rect.y + 60),
        )

        y = panel_rect.y + 100
        for i in range(len(LEVELS)):
            completed = self.level_completed[i]
            status = "✓" if completed else " "
            text = f"{i+1}. Уровень {i+1}  [{status}]"
            txt = self.font.render(text, True, COLOR_TEXT)

            line_rect = pygame.Rect(panel_rect.x + 20, y - 4, panel_rect.width - 40, 32)
            if i == self.level_select_index:
                pygame.draw.rect(self.screen, COLOR_WALL_EDGE, line_rect, border_radius=8)
                inner = line_rect.inflate(-4, -4)
                pygame.draw.rect(self.screen, COLOR_UI_BG, inner, border_radius=8)

            self.screen.blit(txt, (panel_rect.x + 30, y))
            y += 40

    def draw_level(self):
        # фон
        if getattr(self, "bg_image", None):
            self.screen.blit(self.bg_image, (0, 0))
        else:
            self.screen.fill(COLOR_BG)

        # HUD
        pygame.draw.rect(self.screen, COLOR_UI_BG, (0, 0, SCREEN_WIDTH, HUD_HEIGHT))
        pygame.draw.line(self.screen, COLOR_WALL_EDGE,
                         (0, HUD_HEIGHT), (SCREEN_WIDTH, HUD_HEIGHT), 2)

        # платформы
        for r in self.level.walls:
            draw_r = r.move(0, HUD_HEIGHT)
            if getattr(self, "box_image", None):
                self.screen.blit(self.box_image, draw_r.topleft)
            else:
                pygame.draw.rect(self.screen, COLOR_WALL, draw_r, border_radius=6)
                pygame.draw.rect(self.screen, COLOR_WALL_EDGE, draw_r, width=1, border_radius=6)

        # zero-зоны
        # zero-зоны (полупрозрачные)
        for r in self.level.zero_zones:
            draw_r = r.move(0, HUD_HEIGHT)

            # создаём временную поверхность с альфой
            zero_surf = pygame.Surface(draw_r.size, pygame.SRCALPHA)

            # RGBA: последний параметр — прозрачность (0..255)
            pygame.draw.rect(
                zero_surf,
                (50, 120, 170, 120),  # тот же цвет, но с альфой 120
                zero_surf.get_rect(),
                border_radius=8
            )

            # внутренняя рамка (чуть темнее, тоже с альфой)
            inner_rect = zero_surf.get_rect().inflate(-10, -10)
            pygame.draw.rect(
                zero_surf,
                (20, 40, 70, 180),
                inner_rect,
                width=2,
                border_radius=8
            )

            # накладываем zero-зону на экран
            self.screen.blit(zero_surf, draw_r.topleft)

        # батареи
        for r in self.level.batteries:
            base = r.inflate(-12, -12).move(0, HUD_HEIGHT)
            pygame.draw.rect(self.screen, COLOR_BATTERY, base, border_radius=10)
            pygame.draw.rect(self.screen, COLOR_BATTERY_EDGE, base, width=2, border_radius=10)
            cx, cy = base.center
            pygame.draw.line(self.screen, COLOR_BATTERY_EDGE,
                             (cx - 6, cy), (cx + 6, cy), 2)
            pygame.draw.line(self.screen, COLOR_BATTERY_EDGE,
                             (cx, cy - 6), (cx, cy + 6), 2)

        # инверторы
        for r, direction in self.level.inverters:
            draw_r = r.move(0, HUD_HEIGHT)
            pygame.draw.rect(self.screen, COLOR_INVERTER, draw_r, border_radius=6)
            pygame.draw.rect(self.screen, COLOR_INVERTER_EDGE, draw_r, width=2, border_radius=6)
            arrow = {GRAV_UP: "^", GRAV_DOWN: "v", GRAV_LEFT: "<", GRAV_RIGHT: ">"}[direction]
            txt = self.font.render(arrow, True, (0, 0, 0))
            self.screen.blit(txt, (draw_r.centerx - txt.get_width() / 2,
                                   draw_r.centery - txt.get_height() / 2))

        # порталы
        for r in self.level.portals:
            draw_r = r.move(0, HUD_HEIGHT)
            if self.portal_image:
                self.screen.blit(self.portal_image, draw_r.topleft)
            else:
                pygame.draw.ellipse(self.screen, COLOR_PORTAL, draw_r)

        # игрок
        player_rect = self.player.rect.move(0, HUD_HEIGHT)
        pygame.draw.rect(self.screen, COLOR_PLAYER, player_rect, border_radius=10)
        pygame.draw.rect(self.screen, COLOR_PLAYER_EDGE, player_rect, width=2, border_radius=10)

        # HUD слева
        hud_lines = [
            f"Уровень: {self.current_level_index + 1}/{len(LEVELS)}",
            f"Гравитация: {direction_name(self.player.gravity_direction)}",
        ]
        for i, line in enumerate(hud_lines):
            txt = self.small_font.render(line, True, COLOR_TEXT)
            self.screen.blit(txt, (16, 12 + i * 20))

        # номер уровня по центру
        center_label = self.font.render(
            f"Уровень {self.current_level_index + 1}", True, COLOR_TEXT
        )
        self.screen.blit(center_label,
                         (SCREEN_WIDTH // 2 - center_label.get_width() // 2, 16))

        # энергия справа
        charges = self.player.gravity_charges
        circle_positions = []
        for i in range(charges):
            x = SCREEN_WIDTH - 20 - i * 18
            y = 18
            circle_positions.append((x, y))
            pygame.draw.circle(self.screen, COLOR_BATTERY, (x, y), 6)
            pygame.draw.circle(self.screen, COLOR_BATTERY_EDGE, (x, y), 6, 2)

        label = self.small_font.render("Энергия", True, COLOR_TEXT)
        if circle_positions:
            leftmost_x = min(pos[0] for pos in circle_positions)
            label_x = leftmost_x - label.get_width() - 10
        else:
            label_x = SCREEN_WIDTH - 20 - label.get_width()
        label_y = 18 - label.get_height() // 2
        self.screen.blit(label, (label_x, label_y))

        # сообщение снизу
        if self.message:
            msg_surface = pygame.Surface((SCREEN_WIDTH, 40), pygame.SRCALPHA)
            msg_surface.fill((0, 0, 0, 130))
            msg = self.small_font.render(self.message, True, COLOR_TEXT)
            msg_x = SCREEN_WIDTH / 2 - msg.get_width() / 2
            msg_y = 20 - msg.get_height() / 2
            msg_surface.blit(msg, (msg_x, msg_y))
            self.screen.blit(msg_surface, (0, SCREEN_HEIGHT - 40))

    def draw_level_complete(self):
        self.screen.fill(COLOR_BG)
        panel_rect = pygame.Rect(SCREEN_WIDTH // 2 - 260,
                                 SCREEN_HEIGHT // 2 - 120,
                                 520, 240)
        pygame.draw.rect(self.screen, COLOR_UI_BG, panel_rect, border_radius=16)
        pygame.draw.rect(self.screen, COLOR_WALL_EDGE, panel_rect, width=2, border_radius=16)

        msg = self.big_font.render("Уровень пройден!", True, COLOR_TEXT)
        if self.current_level_index + 1 < len(LEVELS):
            sub = self.small_font.render(
                "ENTER — следующий уровень, ESC — меню", True, COLOR_TEXT
            )
        else:
            sub = self.small_font.render(
                "Все уровни пройдены! ENTER / ESC — в меню", True, COLOR_TEXT
            )

        self.screen.blit(msg, (SCREEN_WIDTH / 2 - msg.get_width() / 2,
                               panel_rect.y + 40))
        self.screen.blit(sub, (SCREEN_WIDTH / 2 - sub.get_width() / 2,
                               panel_rect.y + 110))

    def draw(self):
        if self.state == Game.STATE_MENU:
            self.draw_menu()
        elif self.state == Game.STATE_TUTORIAL:
            self.draw_tutorial()
        elif self.state == Game.STATE_LEVEL_SELECT:
            self.draw_level_select()
        elif self.state == Game.STATE_PLAYING:
            self.draw_level()
        elif self.state == Game.STATE_LEVEL_COMPLETE:
            self.draw_level_complete()

        pygame.display.flip()

    # главный цикл
    def run(self):
        while True:
            dt = self.clock.tick(FPS) / 1000.0
            self.handle_events()
            self.update(dt)
            self.draw()


# Точка входа
if __name__ == "__main__":
    Game().run()



