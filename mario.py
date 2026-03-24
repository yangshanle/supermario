import pygame
import sys
import random
import json
import os
import math
from dataclasses import dataclass, field
from typing import List, Tuple, Optional
from enum import Enum, auto

# 初始化
pygame.init()

# 屏幕设置
WIDTH, HEIGHT = 1000, 600
screen = pygame.display.set_mode((WIDTH, HEIGHT))
pygame.display.set_caption("超级玛丽 - 完整版")
clock = pygame.time.Clock()

# 颜色定义
SKY_BLUE = (135, 206, 235)
GREEN = (34, 139, 34)
RED = (255, 0, 0)
DARK_RED = (139, 0, 0)
BROWN = (139, 69, 19)
DARK_BROWN = (101, 67, 33)
YELLOW = (255, 215, 0)
GOLD = (255, 185, 15)
BLACK = (0, 0, 0)
WHITE = (255, 255, 255)
SKIN = (255, 224, 185)
GRAY = (128, 128, 128)
DARK_GRAY = (64, 64, 64)
BLUE = (30, 144, 255)
ORANGE = (255, 140, 0)
PURPLE = (128, 0, 128)
BRICK_RED = (178, 34, 34)
PIPE_GREEN = (0, 168, 0)
PIPE_DARK = (0, 128, 0)

# ==================== 字体管理器 ====================
class FontManager:
    """管理字体加载，确保文字能正确显示"""

    @staticmethod
    def get_system_font():
        """获取系统可用的字体路径"""
        possible_fonts = []

        if os.name == 'nt':  # Windows
            possible_fonts = [
                'C:/Windows/Fonts/simhei.ttf',
                'C:/Windows/Fonts/simsun.ttc',
                'C:/Windows/Fonts/msyh.ttc',
                'C:/Windows/Fonts/msyhbd.ttc',
                'C:/Windows/Fonts/simkai.ttf',
            ]
        else:  # macOS / Linux
            possible_fonts = [
                '/usr/share/fonts/truetype/wqy/wqy-microhei.ttc',
                '/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc',
                '/System/Library/Fonts/PingFang.ttc',
                '/System/Library/Fonts/STHeiti Light.ttc',
                '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',
            ]

        for font_path in possible_fonts:
            if os.path.exists(font_path):
                return font_path
        return None

    @staticmethod
    def create_font(size, bold=False):
        """创建字体对象"""
        font_path = FontManager.get_system_font()

        if font_path:
            try:
                return pygame.font.Font(font_path, size)
            except:
                pass

        try:
            return pygame.font.SysFont(None, size, bold=bold)
        except:
            return pygame.font.Font(None, size)

    @staticmethod
    def render_text(text, size, color=WHITE, bold=False):
        """渲染文字"""
        font = FontManager.create_font(size, bold)
        try:
            if not isinstance(text, str):
                text = str(text)
            return font.render(text, True, color)
        except Exception as e:
            print(f"文字渲染失败: {e}")
            error_surface = pygame.Surface((100, 30))
            error_surface.fill(RED)
            return error_surface

# 游戏状态
class GameState(Enum):
    MENU = "menu"
    PLAYING = "playing"
    PAUSED = "paused"
    GAME_OVER = "game_over"
    SHOP = "shop"
    LEVEL_CLEAR = "level_clear"

# 存档文件
SAVE_FILE = "mario_save.json"

# 游戏常量
GRAVITY = 0.6
BASE_SPEED = 5
JUMP_POWER = -13
PLAYER_SIZE = (35, 50)
ENEMY_SIZE = (35, 35)
COIN_SIZE = 20
FRICTION = 0.85  # 地面摩擦力
AIR_FRICTION = 0.98  # 空中摩擦力

# ==================== 游戏对象类 ====================

@dataclass
class PlayerData:
    x: float = 100
    y: float = 300
    vel_x: float = 0
    vel_y: float = 0
    on_ground: bool = False
    facing_right: bool = True

    def reset(self, start_x=100, start_y=300):
        self.x = start_x
        self.y = start_y
        self.vel_x = 0
        self.vel_y = 0
        self.on_ground = False
        self.facing_right = True

class BlockType(Enum):
    BRICK = auto()      # 普通砖块，可以顶碎
    QUESTION = auto()   # 问号方块，有道具
    SOLID = auto()      # 实心砖块
    PIPE = auto()       # 管道
    PLATFORM = auto()   # 移动平台

@dataclass
class Block:
    x: float
    y: float
    width: float
    height: float
    block_type: BlockType
    content: str = ""  # 问号方块的内容: "coin", "mushroom", "flower", "star"
    active: bool = True
    hit_animation: int = 0

    # 移动平台专用
    move_range: float = 0
    move_speed: float = 0
    move_direction: int = 1
    start_x: float = 0

    def __post_init__(self):
        if self.block_type == BlockType.PLATFORM:
            self.start_x = self.x

    def update(self):
        if self.block_type == BlockType.PLATFORM and self.move_range > 0:
            self.x += self.move_speed * self.move_direction
            if abs(self.x - self.start_x) > self.move_range:
                self.move_direction *= -1

        if self.hit_animation > 0:
            self.hit_animation -= 1

    def hit(self):
        """被顶撞时的处理"""
        if self.block_type == BlockType.BRICK:
            self.active = False
            return "break"
        elif self.block_type == BlockType.QUESTION and self.active:
            self.hit_animation = 10
            self.active = False
            return self.content if self.content else "coin"
        return None

    def get_rect(self):
        return pygame.Rect(self.x, self.y, self.width, self.height)

@dataclass
class Item:
    x: float
    y: float
    item_type: str  # "coin", "mushroom", "flower", "star"
    vel_x: float = 0
    vel_y: float = 0
    active: bool = True
    born_timer: int = 30  # 出生动画时间

    def update(self, blocks: List[Block]):
        if self.born_timer > 0:
            self.born_timer -= 1
            self.y -= 1  # 从方块中顶出来
            return

        # 物理更新
        self.vel_y += GRAVITY
        self.x += self.vel_x
        self.y += self.vel_y

        # 地面碰撞
        for block in blocks:
            if block.active:
                block_rect = block.get_rect()
                item_rect = pygame.Rect(self.x, self.y, 30, 30)
                if item_rect.colliderect(block_rect):
                    if self.vel_y > 0 and item_rect.bottom <= block_rect.centery:
                        self.y = block_rect.top - 30
                        self.vel_y = 0
                    elif self.vel_x != 0:
                        self.vel_x *= -1

        # 出界检测
        if self.y > HEIGHT + 100:
            self.active = False

    def get_rect(self):
        size = 30 if self.item_type != "coin" else 20
        return pygame.Rect(self.x, self.y, size, size)

@dataclass
class Enemy:
    x: float
    y: float
    enemy_type: str = "goomba"  # "goomba", "turtle", "fly"
    vel_x: float = -1
    vel_y: float = 0
    active: bool = True
    on_ground: bool = False

    def update(self, blocks: List[Block]):
        # 重力
        self.vel_y += GRAVITY

        # 水平移动
        next_x = self.x + self.vel_x
        next_y = self.y + self.vel_y

        # 检测前方是否有地面
        foot_check = pygame.Rect(next_x + (10 if self.vel_x > 0 else -10), 
                                self.y + ENEMY_SIZE[1] + 5, 10, 5)
        has_ground = False

        for block in blocks:
            if block.active and foot_check.colliderect(block.get_rect()):
                has_ground = True
                break

        # 如果没有地面或者是管道边缘，转向
        wall_check = pygame.Rect(next_x, self.y, ENEMY_SIZE[0], ENEMY_SIZE[1])
        for block in blocks:
            if block.active and wall_check.colliderect(block.get_rect()):
                self.vel_x *= -1
                next_x = self.x
                break

        if not has_ground and self.on_ground:
            self.vel_x *= -1

        self.x += self.vel_x
        self.y += self.vel_y

        # 地面碰撞
        enemy_rect = self.get_rect()
        self.on_ground = False
        for block in blocks:
            if block.active:
                block_rect = block.get_rect()
                if enemy_rect.colliderect(block_rect):
                    if self.vel_y > 0 and enemy_rect.bottom <= block_rect.centery:
                        self.y = block_rect.top - ENEMY_SIZE[1]
                        self.vel_y = 0
                        self.on_ground = True

        # 出界
        if self.y > HEIGHT + 100:
            self.active = False

    def get_rect(self):
        return pygame.Rect(self.x, self.y, ENEMY_SIZE[0], ENEMY_SIZE[1])

@dataclass
class Particle:
    x: float
    y: float
    vel_x: float
    vel_y: float
    life: int
    color: Tuple[int, int, int]
    size: int = 4

    def update(self):
        self.x += self.vel_x
        self.y += self.vel_y
        self.vel_y += 0.2  # 重力
        self.life -= 1

@dataclass
class Coin:
    x: float
    y: float
    collected: bool = False
    animation_offset: float = 0

    def update(self):
        self.animation_offset += 0.1

    def get_rect(self):
        offset_y = math.sin(self.animation_offset) * 5
        return pygame.Rect(self.x - 10, self.y - 10 + offset_y, 20, 20)

class GameData:
    def __init__(self):
        self.total_coins = 0
        self.high_score = 0
        self.unlocked_skins = ["mario"]
        self.current_skin = "mario"
        self.powerups = {
            "speed_boost": 0,
            "jump_boost": 0,
            "shield": 0
        }
        self.current_level = 1
        self.load()

    def load(self):
        if os.path.exists(SAVE_FILE):
            try:
                with open(SAVE_FILE, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    self.total_coins = data.get('total_coins', 0)
                    self.high_score = data.get('high_score', 0)
                    self.unlocked_skins = data.get('unlocked_skins', ["mario"])
                    self.current_skin = data.get('current_skin', "mario")
                    self.powerups = data.get('powerups', self.powerups)
                    self.current_level = data.get('current_level', 1)
            except Exception as e:
                print(f"存档加载失败: {e}")

    def save(self):
        try:
            data = {
                'total_coins': self.total_coins,
                'high_score': self.high_score,
                'unlocked_skins': self.unlocked_skins,
                'current_skin': self.current_skin,
                'powerups': self.powerups,
                'current_level': self.current_level
            }
            with open(SAVE_FILE, 'w', encoding='utf-8') as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
        except Exception as e:
            print(f"存档保存失败: {e}")

    def add_coins(self, amount: int):
        self.total_coins += amount
        if self.total_coins > self.high_score:
            self.high_score = self.total_coins

    def can_buy(self, price: int) -> bool:
        """检查是否有足够金币购买"""
        return self.total_coins >= price

    def buy_item(self, price: int) -> bool:
        """购买物品，扣除金币"""
        if self.can_buy(price):
            self.total_coins -= price
            return True
        return False

# 皮肤系统
SKINS = {
    "mario": {"name": "马里奥", "color": RED, "price": 0, "hat_color": (220, 20, 60)},
    "luigi": {"name": "路易吉", "color": GREEN, "price": 50, "hat_color": (34, 139, 34)},
    "wario": {"name": "瓦里奥", "color": YELLOW, "price": 100, "hat_color": (255, 215, 0)},
    "waluigi": {"name": "瓦路易吉", "color": PURPLE, "price": 150, "hat_color": (128, 0, 128)},
    "fire": {"name": "火焰马里奥", "color": ORANGE, "price": 200, "hat_color": (255, 69, 0)}
}

SHOP_ITEMS = {
    "speed_boost": {"name": "速度提升", "price": 30, "desc": "移动速度+2", "effect": 2},
    "jump_boost": {"name": "跳跃提升", "price": 30, "desc": "跳跃力+3", "effect": 3},
    "shield": {"name": "护盾", "price": 50, "desc": "抵挡一次伤害", "effect": 1}
}

# ==================== 按钮类 ====================
class Button:
    def __init__(self, x, y, width, height, text, color, hover_color, 
                 text_color=WHITE, font_size=28):
        self.rect = pygame.Rect(x, y, width, height)
        self.text = text
        self.color = color
        self.hover_color = hover_color
        self.text_color = text_color
        self.font_size = font_size
        self.hovered = False
        self.custom_data = None
        self._render_text()

    def _render_text(self):
        self.text_surface = FontManager.render_text(self.text, self.font_size, self.text_color)
        self.text_rect = self.text_surface.get_rect(center=self.rect.center)

    def draw(self, surface):
        color = self.hover_color if self.hovered else self.color
        pygame.draw.rect(surface, color, self.rect, border_radius=8)
        pygame.draw.rect(surface, BLACK, self.rect, 2, border_radius=8)
        self.text_rect.center = self.rect.center
        surface.blit(self.text_surface, self.text_rect)

    def update(self, mouse_pos):
        self.hovered = self.rect.collidepoint(mouse_pos)

    def is_clicked(self, event):
        return (event.type == pygame.MOUSEBUTTONDOWN and event.button == 1 and 
                self.rect.collidepoint(event.pos))

# ==================== 关卡系统 ====================
class Level:
    """关卡管理器，生成不同的关卡布局"""

    def __init__(self, level_num=1):
        self.level_num = level_num
        self.blocks: List[Block] = []
        self.enemies: List[Enemy] = []
        self.coins: List[Coin] = []
        self.items: List[Item] = []
        self.particles: List[Particle] = []
        self.player_start = (100, 300)
        self.level_width = 3000
        self.generate_level()

    def generate_level(self):
        """根据关卡数生成不同的关卡布局"""
        if self.level_num == 1:
            self._generate_level_1()
        elif self.level_num == 2:
            self._generate_level_2()
        else:
            self._generate_random_level()

    def _generate_level_1(self):
        """第一关：教学关卡"""
        self.player_start = (100, 300)

        # 地面
        for i in range(0, self.level_width, 40):
            self.blocks.append(Block(i, HEIGHT - 40, 40, 40, BlockType.SOLID))

        # 第一个平台教学
        self.blocks.append(Block(300, HEIGHT - 150, 40, 40, BlockType.BRICK))
        self.blocks.append(Block(340, HEIGHT - 150, 40, 40, BlockType.BRICK))
        self.blocks.append(Block(380, HEIGHT - 150, 40, 40, BlockType.BRICK))

        # 问号方块教学
        self.blocks.append(Block(500, HEIGHT - 200, 40, 40, BlockType.QUESTION, "coin"))
        self.blocks.append(Block(540, HEIGHT - 200, 40, 40, BlockType.QUESTION, "mushroom"))

        # 管道障碍
        self.blocks.append(Block(700, HEIGHT - 100, 60, 60, BlockType.PIPE))
        self.blocks.append(Block(900, HEIGHT - 140, 60, 100, BlockType.PIPE))

        # 砖墙障碍
        for y in range(HEIGHT - 40, HEIGHT - 200, -40):
            self.blocks.append(Block(1100, y, 40, 40, BlockType.BRICK))

        # 移动平台
        platform = Block(1300, HEIGHT - 200, 100, 20, BlockType.PLATFORM)
        platform.move_range = 150
        platform.move_speed = 2
        self.blocks.append(platform)

        # 更多平台
        self.blocks.append(Block(1600, HEIGHT - 180, 40, 40, BlockType.QUESTION, "coin"))
        self.blocks.append(Block(1640, HEIGHT - 180, 40, 40, BlockType.BRICK))
        self.blocks.append(Block(1680, HEIGHT - 180, 40, 40, BlockType.QUESTION, "star"))

        # 终点管道
        self.blocks.append(Block(2500, HEIGHT - 120, 80, 80, BlockType.PIPE))

        # 敌人
        self.enemies.append(Enemy(600, HEIGHT - 80, "goomba"))
        self.enemies.append(Enemy(1200, HEIGHT - 80, "goomba"))
        self.enemies.append(Enemy(1500, HEIGHT - 80, "turtle"))
        self.enemies.append(Enemy(2000, HEIGHT - 80, "goomba"))

        # 金币
        for x in range(350, 400, 30):
            self.coins.append(Coin(x, HEIGHT - 220))
        self.coins.append(Coin(720, HEIGHT - 150))
        self.coins.append(Coin(940, HEIGHT - 190))
        for x in range(1400, 1600, 40):
            self.coins.append(Coin(x, HEIGHT - 250))

    def _generate_level_2(self):
        """第二关：进阶关卡"""
        self.player_start = (100, 200)

        # 地面（有缺口）
        for i in range(0, 800, 40):
            self.blocks.append(Block(i, HEIGHT - 40, 40, 40, BlockType.SOLID))
        for i in range(1000, 1800, 40):
            self.blocks.append(Block(i, HEIGHT - 40, 40, 40, BlockType.SOLID))
        for i in range(2000, self.level_width, 40):
            self.blocks.append(Block(i, HEIGHT - 40, 40, 40, BlockType.SOLID))

        # 浮空平台群
        for i in range(3):
            y = HEIGHT - 150 - i * 60
            for j in range(5):
                x = 500 + j * 200 + i * 50
                block_type = BlockType.BRICK if random.random() > 0.3 else BlockType.QUESTION
                content = random.choice(["coin", "coin", "mushroom", ""]) if block_type == BlockType.QUESTION else ""
                self.blocks.append(Block(x, y, 40, 40, block_type, content))

        # 移动平台序列
        for i in range(4):
            platform = Block(1200 + i * 200, HEIGHT - 200 - i * 50, 80, 20, BlockType.PLATFORM)
            platform.move_range = 100
            platform.move_speed = 1.5 + i * 0.5
            self.blocks.append(platform)

        # 高管道
        self.blocks.append(Block(900, HEIGHT - 180, 60, 140, BlockType.PIPE))
        self.blocks.append(Block(1600, HEIGHT - 220, 60, 180, BlockType.PIPE))

        # 敌人
        for i in range(5):
            self.enemies.append(Enemy(600 + i * 300, HEIGHT - 80, random.choice(["goomba", "turtle"])))

        # 金币
        for i in range(10):
            self.coins.append(Coin(550 + i * 100, HEIGHT - 300))

    def _generate_random_level(self):
        """随机生成关卡"""
        self.player_start = (100, 300)

        # 地面
        for i in range(0, self.level_width, 40):
            if random.random() > 0.1:  # 90%概率有地面
                self.blocks.append(Block(i, HEIGHT - 40, 40, 40, BlockType.SOLID))

        # 随机生成平台
        for _ in range(20):
            x = random.randint(200, self.level_width - 200)
            y = random.randint(HEIGHT - 300, HEIGHT - 100)
            width = random.choice([40, 80, 120])

            block_type = random.choice([BlockType.BRICK, BlockType.BRICK, BlockType.QUESTION, BlockType.PLATFORM])

            if block_type == BlockType.PLATFORM:
                platform = Block(x, y, width, 20, block_type)
                platform.move_range = random.randint(50, 150)
                platform.move_speed = random.uniform(1, 3)
                self.blocks.append(platform)
            else:
                content = ""
                if block_type == BlockType.QUESTION:
                    content = random.choice(["coin", "coin", "mushroom", "flower", "star"])
                for i in range(0, width, 40):
                    self.blocks.append(Block(x + i, y, 40, 40, block_type, content))

        # 随机管道
        for _ in range(5):
            x = random.randint(500, self.level_width - 200)
            height = random.randint(60, 150)
            self.blocks.append(Block(x, HEIGHT - height, 60, height, BlockType.PIPE))

        # 随机敌人
        for _ in range(10):
            x = random.randint(300, self.level_width - 100)
            self.enemies.append(Enemy(x, HEIGHT - 80, random.choice(["goomba", "goomba", "turtle"])))

        # 随机金币
        for _ in range(30):
            x = random.randint(200, self.level_width - 100)
            y = random.randint(HEIGHT - 300, HEIGHT - 100)
            self.coins.append(Coin(x, y))

    def update(self, camera_x):
        """更新关卡内所有对象"""
        # 更新方块
        for block in self.blocks:
            block.update()

        # 更新物品
        for item in self.items[:]:
            item.update(self.blocks)
            if not item.active:
                self.items.remove(item)

        # 更新敌人
        for enemy in self.enemies[:]:
            enemy.update(self.blocks)
            if not enemy.active:
                self.enemies.remove(enemy)

        # 更新金币
        for coin in self.coins:
            coin.update()

        # 更新粒子
        for particle in self.particles[:]:
            particle.update()
            if particle.life <= 0:
                self.particles.remove(particle)

        # 动态生成敌人
        visible_enemies = [e for e in self.enemies if 0 < e.x - camera_x < WIDTH]
        if len(visible_enemies) < 3 and random.random() < 0.01:
            spawn_x = camera_x + WIDTH + random.randint(100, 300)
            if spawn_x < self.level_width:
                self.enemies.append(Enemy(spawn_x, HEIGHT - 80, random.choice(["goomba", "turtle"])))

    def create_particles(self, x, y, color, count=5):
        """创建粒子效果"""
        for _ in range(count):
            vel_x = random.uniform(-3, 3)
            vel_y = random.uniform(-5, -2)
            self.particles.append(Particle(x, y, vel_x, vel_y, 30, color))

    def check_level_clear(self, player_x):
        """检查是否到达终点"""
        return player_x >= self.level_width - 100

# ==================== 游戏管理器 ====================
class GameManager:
    def __init__(self):
        self.game_data = GameData()
        self.player = PlayerData()
        self.level: Optional[Level] = None
        self.score = 0
        self.lives = 3
        self.game_state = GameState.MENU
        self.invincible_time = 0
        self.speed_bonus = 0
        self.jump_bonus = 0
        self.has_shield = False
        self.camera_x = 0

        # UI按钮
        self.menu_buttons = self._create_menu_buttons()
        self.pause_buttons = self._create_pause_buttons()
        self.shop_buttons = []

        # 动画
        self.cloud_offset = 0
        self.coin_animation = 0

    def _create_menu_buttons(self):
        return [
            Button(WIDTH//2 - 100, 220, 200, 50, "开始游戏", GREEN, (50, 200, 50)),
            Button(WIDTH//2 - 100, 290, 200, 50, "选择关卡", BLUE, (100, 150, 255)),
            Button(WIDTH//2 - 100, 360, 200, 50, "商店", (255, 165, 0), (255, 200, 50)),
            Button(WIDTH//2 - 100, 430, 200, 50, "退出", RED, (200, 50, 50))
        ]

    def _create_pause_buttons(self):
        return [
            Button(WIDTH//2 - 100, 220, 200, 50, "继续游戏", GREEN, (50, 200, 50)),
            Button(WIDTH//2 - 100, 290, 200, 50, "返回菜单", YELLOW, (200, 200, 50)),
            Button(WIDTH//2 - 100, 360, 200, 50, "重新开始", RED, (200, 50, 50))
        ]

    def _create_shop_buttons(self):
        buttons = []

        # 返回按钮
        buttons.append(Button(20, 20, 80, 35, "返回", GRAY, DARK_GRAY, font_size=24))

        # 分类标签
        buttons.append(Button(100, 70, 120, 30, "皮肤商店", (100, 100, 100), (100, 100, 100), 
                            WHITE, 24))
        buttons.append(Button(WIDTH - 220, 70, 120, 30, "道具商店", (100, 100, 100), (100, 100, 100), 
                            WHITE, 24))

        # 皮肤购买按钮 - 使用网格布局避免重叠
        y_offset = 120
        for i, (skin_key, skin_data) in enumerate(SKINS.items()):
            if skin_key not in self.game_data.unlocked_skins:
                can_buy = self.game_data.can_buy(skin_data['price'])
                btn = Button(50 + (i % 2) * 220, y_offset + (i // 2) * 60, 200, 45,
                            f"{skin_data['name']} - {skin_data['price']}币",
                            YELLOW if can_buy else GRAY, 
                            GOLD if can_buy else DARK_GRAY, 
                            BLACK if can_buy else WHITE, 22)
                btn.custom_data = {'type': 'skin', 'key': skin_key, 'price': skin_data['price']}
                buttons.append(btn)

        # 已解锁皮肤提示
        y_offset = 120
        for i, skin_key in enumerate(self.game_data.unlocked_skins):
            skin_data = SKINS[skin_key]
            btn = Button(50 + (i % 2) * 220, y_offset + (i // 2) * 60, 200, 45,
                        f"{skin_data['name']} - 已拥有", GREEN, GREEN, WHITE, 22)
            btn.custom_data = {'type': 'equip', 'key': skin_key}
            buttons.append(btn)

        # 道具购买按钮
        y_offset = 120
        for i, (item_key, item_data) in enumerate(SHOP_ITEMS.items()):
            count = self.game_data.powerups.get(item_key, 0)
            can_buy = self.game_data.can_buy(item_data['price'])
            btn = Button(WIDTH - 250, y_offset + i * 60, 220, 45,
                        f"{item_data['name']}({count}) - {item_data['price']}币",
                        BLUE if can_buy else GRAY, 
                        (100, 150, 255) if can_buy else DARK_GRAY, 
                        WHITE, 22)
            btn.custom_data = {'type': 'item', 'key': item_key, 'price': item_data['price']}
            buttons.append(btn)

        return buttons

    def init_game(self, level_num=None):
        """初始化游戏"""
        if level_num is None:
            level_num = self.game_data.current_level

        self.level = Level(level_num)
        self.player.reset(*self.level.player_start)
        self.score = 0
        self.lives = 3
        self.camera_x = 0
        self.invincible_time = 0

        # 应用道具效果
        self.speed_bonus = self.game_data.powerups.get("speed_boost", 0) * 2
        self.jump_bonus = self.game_data.powerups.get("jump_boost", 0) * 3
        self.has_shield = self.game_data.powerups.get("shield", 0) > 0

    def update(self):
        if self.game_state != GameState.PLAYING:
            return

        keys = pygame.key.get_pressed()
        self._update_player(keys)
        self._update_camera()
        self.level.update(self.camera_x)
        self._check_collisions()
        self._update_invincibility()

        # 检查通关
        if self.level.check_level_clear(self.player.x):
            self.game_state = GameState.LEVEL_CLEAR
            self.game_data.total_coins += self.score
            if self.score > self.game_data.high_score:
                self.game_data.high_score = self.score
            self.game_data.current_level = min(self.game_data.current_level + 1, 3)
            self.game_data.save()

        # 检查掉落
        if self.player.y > HEIGHT + 100:
            self._player_die()

    def _update_player(self, keys):
        """更新玩家物理 - 修复平地移动问题"""
        # 水平移动 - 使用加速度而不是直接设置速度
        accel = 0.5
        max_speed = BASE_SPEED + self.speed_bonus

        if keys[pygame.K_LEFT]:
            self.player.vel_x -= accel
            self.player.facing_right = False
        elif keys[pygame.K_RIGHT]:
            self.player.vel_x += accel
            self.player.facing_right = True
        else:
            # 应用摩擦力
            if self.player.on_ground:
                self.player.vel_x *= FRICTION
            else:
                self.player.vel_x *= AIR_FRICTION

        # 限制最大速度
        self.player.vel_x = max(-max_speed, min(max_speed, self.player.vel_x))

        # 跳跃 - 只有在地面时才能跳
        if keys[pygame.K_SPACE] and self.player.on_ground:
            self.player.vel_y = JUMP_POWER - self.jump_bonus
            self.player.on_ground = False

        # 应用重力
        self.player.vel_y += GRAVITY

        # 限制下落速度
        self.player.vel_y = min(self.player.vel_y, 15)

        # 更新位置
        self.player.x += self.player.vel_x
        self.player.y += self.player.vel_y

        # 边界限制
        self.player.x = max(0, min(self.player.x, self.level.level_width - PLAYER_SIZE[0]))

        # 重置地面状态
        self.player.on_ground = False

        # 碰撞检测 - 改进版本
        player_rect = pygame.Rect(self.player.x, self.player.y, PLAYER_SIZE[0], PLAYER_SIZE[1])

        for block in self.level.blocks:
            if not block.active:
                continue

            block_rect = block.get_rect()
            if player_rect.colliderect(block_rect):
                # 计算重叠区域
                overlap_left = (player_rect.right - block_rect.left)
                overlap_right = (block_rect.right - player_rect.left)
                overlap_top = (player_rect.bottom - block_rect.top)
                overlap_bottom = (block_rect.bottom - player_rect.top)

                # 找到最小的重叠方向
                min_overlap = min(overlap_left, overlap_right, overlap_top, overlap_bottom)

                if min_overlap == overlap_top and self.player.vel_y >= 0:
                    # 站在方块上
                    self.player.y = block_rect.top - PLAYER_SIZE[1]
                    self.player.vel_y = 0
                    self.player.on_ground = True

                    # 站在移动平台上
                    if block.block_type == BlockType.PLATFORM:
                        self.player.x += block.move_speed * block.move_direction

                elif min_overlap == overlap_bottom and self.player.vel_y < 0:
                    # 从下方碰撞（顶撞）
                    self.player.y = block_rect.bottom
                    self.player.vel_y = 0

                    # 触发方块效果
                    result = block.hit()
                    if result == "break":
                        self.level.create_particles(block.x + 20, block.y + 20, BRICK_RED, 8)
                    elif result in ["coin", "mushroom", "flower", "star"]:
                        self.level.items.append(Item(block.x + 5, block.y - 30, result))
                        if result == "coin":
                            self.score += 1
                            self.level.create_particles(block.x + 20, block.y - 20, GOLD, 5)

                elif min_overlap == overlap_left and self.player.vel_x > 0:
                    # 从左边碰撞
                    self.player.x = block_rect.left - PLAYER_SIZE[0]
                    self.player.vel_x = 0

                elif min_overlap == overlap_right and self.player.vel_x < 0:
                    # 从右边碰撞
                    self.player.x = block_rect.right
                    self.player.vel_x = 0

        player_rect.x = self.player.x
        player_rect.y = self.player.y

    def _update_camera(self):
        """更新相机位置"""
        target_x = self.player.x - WIDTH // 3
        self.camera_x += (target_x - self.camera_x) * 0.1
        self.camera_x = max(0, min(self.camera_x, self.level.level_width - WIDTH))

    def _check_collisions(self):
        """检查其他碰撞"""
        player_rect = pygame.Rect(self.player.x, self.player.y, PLAYER_SIZE[0], PLAYER_SIZE[1])

        # 物品收集
        for item in self.level.items[:]:
            if item.active and player_rect.colliderect(item.get_rect()):
                if item.item_type == "coin":
                    self.score += 1
                elif item.item_type == "mushroom":
                    self.lives = min(self.lives + 1, 5)
                elif item.item_type == "star":
                    self.invincible_time = 300  # 5秒无敌

                item.active = False
                self.level.create_particles(item.x + 15, item.y + 15, YELLOW, 6)

        # 金币收集
        for coin in self.level.coins[:]:
            if not coin.collected and player_rect.colliderect(coin.get_rect()):
                coin.collected = True
                self.score += 1
                self.level.create_particles(coin.x, coin.y, GOLD, 4)

        # 敌人碰撞
        if self.invincible_time <= 0:
            for enemy in self.level.enemies:
                if enemy.active and player_rect.colliderect(enemy.get_rect()):
                    # 踩踏检测
                    if self.player.vel_y > 0 and self.player.y + PLAYER_SIZE[1] < enemy.y + ENEMY_SIZE[1] // 2:
                        enemy.active = False
                        self.player.vel_y = -8  # 小跳跃
                        self.score += 2
                        self.level.create_particles(enemy.x + 17, enemy.y + 17, (255, 69, 0), 6)
                    else:
                        self._player_die()

    def _player_die(self):
        """玩家死亡处理"""
        if self.has_shield:
            self.has_shield = False
            self.game_data.powerups['shield'] -= 1
            self.invincible_time = 120
            return

        self.lives -= 1
        if self.lives > 0:
            self.player.reset(*self.level.player_start)
            self.camera_x = 0
            self.invincible_time = 120
        else:
            self.game_over()

    def _update_invincibility(self):
        if self.invincible_time > 0:
            self.invincible_time -= 1

    def game_over(self):
        self.game_state = GameState.GAME_OVER
        self.game_data.total_coins += self.score
        if self.score > self.game_data.high_score:
            self.game_data.high_score = self.score
        self.game_data.save()

    # ==================== 绘制方法 ====================

    def draw(self):
        if self.game_state == GameState.MENU:
            self._draw_menu()
        elif self.game_state == GameState.PLAYING:
            self._draw_game()
        elif self.game_state == GameState.PAUSED:
            self._draw_game()
            self._draw_pause()
        elif self.game_state == GameState.SHOP:
            self._draw_shop()
        elif self.game_state == GameState.GAME_OVER:
            self._draw_game()
            self._draw_game_over()
        elif self.game_state == GameState.LEVEL_CLEAR:
            self._draw_game()
            self._draw_level_clear()

    def _draw_background(self):
        # 天空渐变
        for y in range(HEIGHT):
            color_val = 135 - y // 10
            pygame.draw.line(screen, (color_val, 206, 235), (0, y), (WIDTH, y))

        # 云朵
        for i in range(5):
            x = (i * 300 - int(self.camera_x * 0.3)) % (WIDTH + 400) - 200
            y = 50 + i * 30
            self._draw_cloud(x, y)

        # 远景山
        for i in range(-1, 3):
            x = i * 400 - int(self.camera_x * 0.2) % 400
            self._draw_mountain(x, HEIGHT - 40)

    def _draw_cloud(self, x, y):
        pygame.draw.ellipse(screen, WHITE, (x, y, 100, 50))
        pygame.draw.ellipse(screen, WHITE, (x + 30, y - 20, 70, 50))
        pygame.draw.ellipse(screen, WHITE, (x + 50, y + 10, 80, 40))

    def _draw_mountain(self, x, base_y):
        points = [(x, base_y), (x + 100, base_y - 150), (x + 200, base_y)]
        pygame.draw.polygon(screen, (100, 180, 100), points)
        pygame.draw.polygon(screen, WHITE, [(x + 85, base_y - 120), (x + 100, base_y - 150), (x + 115, base_y - 120)])

    def _draw_block(self, block: Block):
        if not block.active:
            return

        rect = pygame.Rect(block.x - self.camera_x, block.y, block.width, block.height)

        if block.block_type == BlockType.BRICK:
            pygame.draw.rect(screen, BRICK_RED, rect)
            pygame.draw.rect(screen, DARK_RED, rect, 2)
            # 砖块纹理
            for i in range(0, int(block.width), 20):
                pygame.draw.line(screen, DARK_RED, (rect.x + i, rect.y), (rect.x + i, rect.bottom), 1)
            for i in range(0, int(block.height), 20):
                pygame.draw.line(screen, DARK_RED, (rect.x, rect.y + i), (rect.right, rect.y + i), 1)

        elif block.block_type == BlockType.QUESTION:
            if block.active:
                color = YELLOW if (pygame.time.get_ticks() // 200) % 2 == 0 else GOLD
                pygame.draw.rect(screen, color, rect)
                pygame.draw.rect(screen, (218, 165, 32), rect, 2)
                # 问号
                q_surface = FontManager.render_text("?", 24, BLACK)
                q_rect = q_surface.get_rect(center=rect.center)
                screen.blit(q_surface, q_rect)
            else:
                pygame.draw.rect(screen, (139, 69, 19), rect)
                pygame.draw.rect(screen, DARK_BROWN, rect, 2)

        elif block.block_type == BlockType.SOLID:
            pygame.draw.rect(screen, (34, 85, 51), rect)
            pygame.draw.rect(screen, (20, 60, 30), rect, 2)
            # 草地顶部
            grass_rect = pygame.Rect(rect.x, rect.y, rect.width, 10)
            pygame.draw.rect(screen, GREEN, grass_rect)

        elif block.block_type == BlockType.PIPE:
            pygame.draw.rect(screen, PIPE_GREEN, rect)
            pygame.draw.rect(screen, PIPE_DARK, rect, 3)
            # 管道高光
            pygame.draw.line(screen, (100, 255, 100), (rect.x + 5, rect.y), (rect.x + 5, rect.bottom), 2)
            # 管道口
            pygame.draw.rect(screen, PIPE_GREEN, (rect.x - 5, rect.y, rect.width + 10, 30))
            pygame.draw.rect(screen, PIPE_DARK, (rect.x - 5, rect.y, rect.width + 10, 30), 3)

        elif block.block_type == BlockType.PLATFORM:
            pygame.draw.rect(screen, (160, 82, 45), rect)
            pygame.draw.rect(screen, (101, 67, 33), rect, 2)
            # 木纹
            for i in range(5, int(block.width), 15):
                pygame.draw.line(screen, (139, 69, 19), (rect.x + i, rect.y), (rect.x + i, rect.bottom), 1)

        # 顶撞动画
        if block.hit_animation > 0:
            offset = math.sin(block.hit_animation) * 3
            pygame.draw.rect(screen, WHITE, (rect.x, rect.y + offset, rect.width, 5))

    def _draw_item(self, item: Item):
        if not item.active:
            return

        x = item.x - self.camera_x
        y = item.y

        if item.item_type == "coin":
            pygame.draw.circle(screen, YELLOW, (int(x + 15), int(y + 15)), 12)
            pygame.draw.circle(screen, GOLD, (int(x + 15), int(y + 15)), 8)
        elif item.item_type == "mushroom":
            # 蘑菇帽
            pygame.draw.ellipse(screen, RED, (x, y, 30, 20))
            pygame.draw.circle(screen, WHITE, (x + 8, y + 10), 4)
            pygame.draw.circle(screen, WHITE, (x + 22, y + 10), 4)
            # 蘑菇柄
            pygame.draw.rect(screen, SKIN, (x + 10, y + 15, 10, 15))
        elif item.item_type == "flower":
            pygame.draw.circle(screen, ORANGE, (int(x + 15), int(y + 15)), 12)
            pygame.draw.circle(screen, YELLOW, (int(x + 15), int(y + 15)), 6)
        elif item.item_type == "star":
            # 绘制五角星简化版
            points = []
            for i in range(5):
                angle = math.pi / 2 + i * 2 * math.pi / 5
                px = x + 15 + 12 * math.cos(angle)
                py = y + 15 - 12 * math.sin(angle)
                points.append((px, py))
                angle += math.pi / 5
                px = x + 15 + 6 * math.cos(angle)
                py = y + 15 - 6 * math.sin(angle)
                points.append((px, py))
            pygame.draw.polygon(screen, YELLOW, points)

    def _draw_enemy(self, enemy: Enemy):
        if not enemy.active:
            return

        x = enemy.x - self.camera_x
        y = enemy.y

        if enemy.enemy_type == "goomba":
            # 板栗仔
            pygame.draw.ellipse(screen, (139, 69, 19), (x, y, 35, 35))
            # 眉毛（凶恶表情）
            pygame.draw.line(screen, BLACK, (x + 5, y + 10), (x + 15, y + 15), 2)
            pygame.draw.line(screen, BLACK, (x + 30, y + 10), (x + 20, y + 15), 2)
            # 脚
            pygame.draw.ellipse(screen, BLACK, (x + 5, y + 30, 10, 8))
            pygame.draw.ellipse(screen, BLACK, (x + 20, y + 30, 10, 8))

        elif enemy.enemy_type == "turtle":
            # 乌龟
            pygame.draw.ellipse(screen, GREEN, (x, y + 10, 35, 25))  # 壳
            pygame.draw.ellipse(screen, SKIN, (x + 5, y, 25, 20))  # 头
            pygame.draw.rect(screen, WHITE, (x + 10, y + 5, 5, 5))  # 眼睛
            pygame.draw.rect(screen, WHITE, (x + 20, y + 5, 5, 5))

    def _draw_player(self):
        # 无敌闪烁效果
        if self.invincible_time > 0 and (self.invincible_time // 5) % 2 == 0:
            return

        x = self.player.x - self.camera_x
        y = self.player.y
        skin = SKINS.get(self.game_data.current_skin, SKINS["mario"])

        # 帽子
        pygame.draw.rect(screen, skin["hat_color"], (x, y, 35, 10))
        # 脸
        pygame.draw.rect(screen, SKIN, (x + 3, y + 10, 29, 12))
        # 眼睛
        eye_offset = 3 if self.player.facing_right else -3
        pygame.draw.circle(screen, BLACK, (int(x + 15 + eye_offset), int(y + 15)), 2)
        pygame.draw.circle(screen, BLACK, (int(x + 22 + eye_offset), int(y + 15)), 2)
        # 身体
        pygame.draw.rect(screen, skin["color"], (x, y + 22, 35, 23))
        # 背带裤细节
        pygame.draw.rect(screen, BLUE, (x + 5, y + 35, 8, 10))
        pygame.draw.rect(screen, BLUE, (x + 22, y + 35, 8, 10))
        # 腿
        pygame.draw.rect(screen, BLUE, (x + 5, y + 45, 10, 5))
        pygame.draw.rect(screen, BLUE, (x + 20, y + 45, 10, 5))

        # 护盾效果
        if self.has_shield:
            alpha = 100 + int(pygame.time.get_ticks() / 10) % 100
            shield_surf = pygame.Surface((60, 60), pygame.SRCALPHA)
            pygame.draw.circle(shield_surf, (100, 200, 255, alpha), (30, 30), 30, 2)
            screen.blit(shield_surf, (x - 12, y - 5))

    def _draw_particles(self):
        for p in self.level.particles:
            pygame.draw.circle(screen, p.color, (int(p.x - self.camera_x), int(p.y)), p.size)

    def _draw_coin(self, coin: Coin):
        if coin.collected:
            return

        x = coin.x - self.camera_x
        y = coin.y + math.sin(coin.animation_offset) * 5

        # 旋转效果
        width = abs(math.cos(coin.animation_offset)) * 20 + 5
        pygame.draw.ellipse(screen, YELLOW, (x - width//2, y - 10, width, 20))
        pygame.draw.ellipse(screen, GOLD, (x - width//4, y - 5, width//2, 10))

    def _draw_hud(self):
        # 分数
        score_surface = FontManager.render_text(f"金币: {self.score}", 28, YELLOW)
        screen.blit(score_surface, (20, 20))

        # 生命
        lives_surface = FontManager.render_text(f"生命: {self.lives}", 28, RED)
        screen.blit(lives_surface, (20, 50))

        # 关卡
        level_surface = FontManager.render_text(f"关卡: {self.game_data.current_level}", 28, WHITE)
        screen.blit(level_surface, (20, 80))

        # 操作提示
        hint_surface = FontManager.render_text("← → 移动 | SPACE 跳跃 | P 暂停", 22, WHITE)
        screen.blit(hint_surface, (20, HEIGHT - 30))

    def _draw_game(self):
        self._draw_background()

        # 绘制所有游戏对象
        for block in self.level.blocks:
            self._draw_block(block)

        for coin in self.level.coins:
            self._draw_coin(coin)

        for item in self.level.items:
            self._draw_item(item)

        for enemy in self.level.enemies:
            self._draw_enemy(enemy)

        self._draw_player()
        self._draw_particles()
        self._draw_hud()

    def _draw_menu(self):
        self._draw_background()

        # 标题
        title = FontManager.render_text("超级玛丽", 72, RED, bold=True)
        title_rect = title.get_rect(center=(WIDTH//2, 120))
        screen.blit(title, title_rect)

        # 副标题
        subtitle = FontManager.render_text("完整版 - 包含多关卡与机关", 32, WHITE)
        subtitle_rect = subtitle.get_rect(center=(WIDTH//2, 180))
        screen.blit(subtitle, subtitle_rect)

        # 统计信息
        info = FontManager.render_text(f"总金币: {self.game_data.total_coins}  最高分: {self.game_data.high_score}", 24, YELLOW)
        screen.blit(info, (20, 20))

        # 当前皮肤
        skin_name = SKINS[self.game_data.current_skin]['name']
        skin_text = FontManager.render_text(f"当前皮肤: {skin_name}", 24, WHITE)
        screen.blit(skin_text, (WIDTH - 250, 20))

        # 按钮
        for button in self.menu_buttons:
            button.draw(screen)

        # 装饰马里奥
        self._draw_mario_decor(WIDTH//2 - 17, 500)

    def _draw_mario_decor(self, x, y):
        """绘制装饰用小马里奥"""
        pygame.draw.rect(screen, RED, (x, y, 35, 10))
        pygame.draw.rect(screen, SKIN, (x + 3, y + 10, 29, 12))
        pygame.draw.rect(screen, RED, (x, y + 22, 35, 23))
        pygame.draw.rect(screen, BLUE, (x + 5, y + 45, 10, 5))
        pygame.draw.rect(screen, BLUE, (x + 20, y + 45, 10, 5))

    def _draw_pause(self):
        overlay = pygame.Surface((WIDTH, HEIGHT))
        overlay.fill(BLACK)
        overlay.set_alpha(180)
        screen.blit(overlay, (0, 0))

        pause_text = FontManager.render_text("游戏暂停", 64, WHITE)
        pause_rect = pause_text.get_rect(center=(WIDTH//2, 150))
        screen.blit(pause_text, pause_rect)

        score_text = FontManager.render_text(f"当前金币: {self.score}", 32, YELLOW)
        score_rect = score_text.get_rect(center=(WIDTH//2, 220))
        screen.blit(score_text, score_rect)

        for button in self.pause_buttons:
            button.draw(screen)

    def _draw_shop(self):
        screen.fill((30, 30, 50))

        # 标题
        title = FontManager.render_text("商店", 56, GOLD)
        title_rect = title.get_rect(center=(WIDTH//2, 40))
        screen.blit(title, title_rect)

        # 金币
        coin_text = FontManager.render_text(f"持有金币: {self.game_data.total_coins}", 32, YELLOW)
        coin_rect = coin_text.get_rect(center=(WIDTH//2, 90))
        screen.blit(coin_text, coin_rect)

        # 绘制按钮
        for button in self.shop_buttons:
            button.draw(screen)

        # 说明
        desc = FontManager.render_text("道具效果在下一局生效 | 点击已拥有皮肤可装备", 18, GRAY)
        desc_rect = desc.get_rect(center=(WIDTH//2, HEIGHT - 20))
        screen.blit(desc, desc_rect)

    def _draw_game_over(self):
        overlay = pygame.Surface((WIDTH, HEIGHT))
        overlay.fill(BLACK)
        overlay.set_alpha(200)
        screen.blit(overlay, (0, 0))

        over_text = FontManager.render_text("游戏结束!", 64, RED)
        over_rect = over_text.get_rect(center=(WIDTH//2, HEIGHT//2 - 80))
        screen.blit(over_text, over_rect)

        score_text = FontManager.render_text(f"获得金币: {self.score}", 40, YELLOW)
        score_rect = score_text.get_rect(center=(WIDTH//2, HEIGHT//2 - 20))
        screen.blit(score_text, score_rect)

        total_text = FontManager.render_text(f"总金币: {self.game_data.total_coins}", 32, WHITE)
        total_rect = total_text.get_rect(center=(WIDTH//2, HEIGHT//2 + 20))
        screen.blit(total_text, total_rect)

        hint = FontManager.render_text("按 R 重新开始 | 按 M 返回菜单", 28, WHITE)
        hint_rect = hint.get_rect(center=(WIDTH//2, HEIGHT//2 + 70))
        screen.blit(hint, hint_rect)

    def _draw_level_clear(self):
        overlay = pygame.Surface((WIDTH, HEIGHT))
        overlay.fill(BLACK)
        overlay.set_alpha(180)
        screen.blit(overlay, (0, 0))

        clear_text = FontManager.render_text("关卡完成!", 64, GREEN)
        clear_rect = clear_text.get_rect(center=(WIDTH//2, HEIGHT//2 - 60))
        screen.blit(clear_text, clear_rect)

        score_text = FontManager.render_text(f"本关金币: {self.score}", 36, YELLOW)
        score_rect = score_text.get_rect(center=(WIDTH//2, HEIGHT//2))
        screen.blit(score_text, score_rect)

        hint = FontManager.render_text("按 N 下一关 | 按 M 返回菜单", 28, WHITE)
        hint_rect = hint.get_rect(center=(WIDTH//2, HEIGHT//2 + 60))
        screen.blit(hint, hint_rect)

    # ==================== 事件处理 ====================

    def handle_event(self, event):
        if event.type == pygame.QUIT:
            return False

        mouse_pos = pygame.mouse.get_pos()

        if self.game_state == GameState.MENU:
            for button in self.menu_buttons:
                button.update(mouse_pos)
                if button.is_clicked(event):
                    if button.text == "开始游戏":
                        self.init_game()
                        self.game_state = GameState.PLAYING
                    elif button.text == "选择关卡":
                        self._show_level_select()
                    elif button.text == "商店":
                        self.shop_buttons = self._create_shop_buttons()
                        self.game_state = GameState.SHOP
                    elif button.text == "退出":
                        return False

        elif self.game_state == GameState.PAUSED:
            for button in self.pause_buttons:
                button.update(mouse_pos)
                if button.is_clicked(event):
                    if button.text == "继续游戏":
                        self.game_state = GameState.PLAYING
                    elif button.text == "返回菜单":
                        self.game_state = GameState.MENU
                    elif button.text == "重新开始":
                        self.init_game()
                        self.game_state = GameState.PLAYING

        elif self.game_state == GameState.SHOP:
            for button in self.shop_buttons:
                button.update(mouse_pos)
                if button.is_clicked(event):
                    if button.text == "返回":
                        self.game_state = GameState.MENU
                    elif button.custom_data:
                        data = button.custom_data
                        if data['type'] == 'skin':
                            if self.game_data.can_buy(data['price']):
                                self.game_data.total_coins -= data['price']
                                self.game_data.unlocked_skins.append(data['key'])
                                self.game_data.save()
                                self.shop_buttons = self._create_shop_buttons()
                        elif data['type'] == 'item':
                            if self.game_data.can_buy(data['price']):
                                self.game_data.total_coins -= data['price']
                                self.game_data.powerups[data['key']] += 1
                                self.game_data.save()
                                self.shop_buttons = self._create_shop_buttons()
                        elif data['type'] == 'equip':
                            self.game_data.current_skin = data['key']
                            self.game_data.save()

        elif self.game_state == GameState.GAME_OVER:
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_r:
                    self.init_game()
                    self.game_state = GameState.PLAYING
                elif event.key == pygame.K_m:
                    self.game_state = GameState.MENU

        elif self.game_state == GameState.LEVEL_CLEAR:
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_n:
                    self.init_game(self.game_data.current_level)
                    self.game_state = GameState.PLAYING
                elif event.key == pygame.K_m:
                    self.game_state = GameState.MENU

        elif self.game_state == GameState.PLAYING:
            if event.type == pygame.KEYDOWN:
                if event.key in (pygame.K_p, pygame.K_ESCAPE):
                    self.game_state = GameState.PAUSED

        return True

    def _show_level_select(self):
        """显示关卡选择（简化版直接进第一关）"""
        self.init_game(1)
        self.game_state = GameState.PLAYING

# ==================== 主程序 ====================
def main():
    game = GameManager()
    running = True

    while running:
        clock.tick(60)

        for event in pygame.event.get():
            running = game.handle_event(event)
            if not running:
                break

        game.update()

        # 更新动画
        game.cloud_offset = (game.cloud_offset + 0.5) % (WIDTH * 2)
        game.coin_animation = (game.coin_animation + 1) % 8

        game.draw()
        pygame.display.update()

    game.game_data.save()
    pygame.quit()
    sys.exit()

if __name__ == "__main__":
    main()