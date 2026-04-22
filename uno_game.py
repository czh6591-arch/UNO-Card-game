import pygame
import random
import sys
import os

os.chdir(os.path.dirname(os.path.abspath(__file__)))

pygame.init()

SCREEN_WIDTH = 1400
SCREEN_HEIGHT = 900
FPS = 60

WHITE = (255, 255, 255)
BLACK = (0, 0, 0)
GRAY = (128, 128, 128)
DARK_GRAY = (64, 64, 64)
LIGHT_GRAY = (200, 200, 200)

COLORS = {
    'yellow': (255, 215, 0),
    'blue': (65, 105, 225),
    'purple': (138, 43, 226),
    'green': (34, 139, 34)
}

COLOR_NAMES = {
    'yellow': '黄色',
    'blue': '蓝色',
    'purple': '紫色',
    'green': '绿色'
}

CARD_WIDTH = 70
CARD_HEIGHT = 100
CARD_MARGIN = 5

PLAYER_NAMES = ['玩家1', '玩家2', '玩家3']

class Card:
    def __init__(self, color, card_type, value=None, is_wild=False):
        self.color = color
        self.card_type = card_type
        self.value = value
        self.is_wild = is_wild
        self.bomb_timer = None
        
    def get_display_text(self):
        if self.card_type == 'number':
            return str(self.value)
        elif self.card_type == 'bomb':
            return '炸弹'
        elif self.card_type == 'shovel':
            return '铲子'
        elif self.card_type == 'skip':
            return '跳过'
        elif self.card_type == 'forbid':
            return '禁止'
        return ''
    
    def can_play(self, top_card, current_shovel_count=0, is_forbidden=False):
        if current_shovel_count > 0:
            return self.card_type in ['shovel', 'skip']
        
        if is_forbidden:
            return self.card_type == 'skip'
        
        if self.is_wild:
            return True
        
        if self.color == top_card.color:
            return True
        
        if self.card_type == 'number' and top_card.card_type == 'number':
            if self.value == top_card.value:
                return True
        
        return False
    
    def __repr__(self):
        return f"Card({self.color}, {self.card_type}, {self.value}, wild={self.is_wild})"

class Player:
    def __init__(self, name, position):
        self.name = name
        self.position = position
        self.hand = []
        self.had_one_card = False
        
    def has_one_card(self):
        return len(self.hand) == 1
    
    def check_one_card_warning(self):
        current_one = self.has_one_card()
        if current_one and not self.had_one_card:
            self.had_one_card = True
            return True
        elif not current_one:
            self.had_one_card = False
        return False

class UnoGame:
    def __init__(self, player_count=2):
        self.player_count = player_count
        self.screen = pygame.display.set_mode((SCREEN_WIDTH, SCREEN_HEIGHT))
        pygame.display.set_caption('仿UNO卡牌游戏')
        self.clock = pygame.time.Clock()
        self.font = pygame.font.SysFont('simhei', 24)
        self.large_font = pygame.font.SysFont('simhei', 48)
        self.warning_font = pygame.font.SysFont('simhei', 36, bold=True)
        
        self.reset_game()
        
    def reset_game(self):
        self.deck = self.create_deck()
        random.shuffle(self.deck)
        
        self.players = []
        positions = ['bottom', 'left', 'right']
        for i in range(self.player_count):
            self.players.append(Player(PLAYER_NAMES[i], positions[i]))
        
        for player in self.players:
            for _ in range(7):
                if self.deck:
                    player.hand.append(self.deck.pop())
        
        self.discard_pile = []
        while True:
            card = self.deck.pop()
            self.discard_pile.append(card)
            if card.card_type == 'number':
                break
        
        self.current_player_index = 0
        self.direction = 1
        self.game_over = False
        self.winner = []
        self.warnings = []
        self.shovel_count = 0
        self.forbid_target = None
        self.message = None
        self.message_timer = 0
        self.selected_card = None
        self.bombs = []
        self.game_started = False
        self.waiting_for_color = False
        self.wild_card_to_play = None
        
    def create_deck(self):
        deck = []
        
        for color in COLORS:
            deck.append(Card(color, 'number', 0))
            
        for color in COLORS:
            for num in range(1, 10):
                deck.append(Card(color, 'number', num))
                deck.append(Card(color, 'number', num))
        
        for color in COLORS:
            deck.append(Card(color, 'forbid'))
        
        for _ in range(2):
            deck.append(Card('wild', 'bomb', is_wild=True))
            deck.append(Card('wild', 'shovel', is_wild=True))
            deck.append(Card('wild', 'skip', is_wild=True))
        
        return deck
    
    def show_message(self, text, duration=120):
        self.message = text
        self.message_timer = duration
    
    def add_warning(self, text):
        if text not in self.warnings:
            self.warnings.append(text)
            self.show_message(text, 180)
    
    def remove_warning(self, text):
        if text in self.warnings:
            self.warnings.remove(text)
    
    def get_next_player(self, steps=1):
        return (self.current_player_index + steps * self.direction) % self.player_count
    
    def advance_turn(self, steps=1):
        self.current_player_index = self.get_next_player(steps)
    
    def draw_card(self, player, count=1):
        drawn = []
        for _ in range(count):
            if self.deck:
                card = self.deck.pop()
                player.hand.append(card)
                drawn.append(card)
        return drawn
    
    def check_bombs(self):
        to_remove = []
        for bomb in self.bombs:
            bomb['timer'] -= 1
            if bomb['timer'] <= 0:
                target_player = self.players[bomb['player_index']]
                if bomb['card'] in target_player.hand:
                    self.show_message("炸弹爆炸了！", 180)
                    self.draw_card(target_player, 4)
                    to_remove.append(bomb)
                    
                    for w in self.warnings[:]:
                        if f"{target_player.name}仅剩余一张牌了！" in w:
                            self.remove_warning(w)
        
        for b in to_remove:
            try:
                self.players[b['player_index']].hand.remove(b['card'])
            except:
                pass
            self.bombs.remove(b)
    
    def can_play_any_card(self, player):
        for card in player.hand:
            if card.can_play(self.discard_pile[-1], self.shovel_count, 
                            self.forbid_target == self.players.index(player)):
                return True
        return False
    
    def play_card(self, player, card):
        if card.is_wild and card.card_type not in ['skip']:
            if card.card_type != 'shovel' or self.shovel_count == 0:
                self.waiting_for_color = True
                self.wild_card_to_play = card
                return False
        
        return self.execute_play_card(player, card)
    
    def execute_play_card(self, player, card, chosen_color=None):
        if card.is_wild and chosen_color:
            card.color = chosen_color
        
        player.hand.remove(card)
        self.discard_pile.append(card)
        
        warning_text = f"{player.name}仅剩余一张牌了！"
        if player.has_one_card():
            if player.check_one_card_warning():
                self.add_warning(warning_text)
        else:
            self.remove_warning(warning_text)
        
        if not player.hand:
            self.game_over = True
            self.winner = [player.name]
            return True
        
        if card.card_type == 'bomb':
            timer = random.randint(1, 5)
            self.bombs.append({
                'card': card,
                'player_index': self.get_next_player(),
                'timer': timer
            })
            self.players[self.get_next_player()].hand.append(card)
            
        elif card.card_type == 'shovel':
            self.shovel_count += 2
            
        elif card.card_type == 'skip':
            if self.shovel_count > 0:
                next_player = self.players[self.get_next_player()]
                self.draw_card(next_player, self.shovel_count)
                self.shovel_count = 0
                self.advance_turn(2)
                return True
            elif self.forbid_target is not None:
                original_target = self.forbid_target
                self.forbid_target = self.get_next_player(2)
                if self.forbid_target == original_target:
                    self.advance_turn(1)
                else:
                    self.advance_turn(1)
                return True
            else:
                self.advance_turn(2)
                return True
                
        elif card.card_type == 'forbid':
            self.forbid_target = self.get_next_player()
        
        self.advance_turn(1)
        return True
    
    def handle_forced_draw(self):
        current_player = self.players[self.current_player_index]
        
        if self.forbid_target == self.current_player_index:
            skip_card = None
            for card in current_player.hand:
                if card.card_type == 'skip':
                    skip_card = card
                    break
            
            if skip_card:
                return False
            
            self.forbid_target = None
            self.show_message(f"{current_player.name}被禁止！", 90)
            self.advance_turn(1)
            return True
            
        elif self.shovel_count > 0:
            shovel_card = None
            skip_card = None
            for card in current_player.hand:
                if card.card_type == 'shovel':
                    shovel_card = card
                elif card.card_type == 'skip':
                    skip_card = card
            
            if shovel_card or skip_card:
                return False
            
            self.draw_card(current_player, self.shovel_count)
            self.show_message(f"{current_player.name}摸了{self.shovel_count}张牌！", 90)
            self.shovel_count = 0
            
            warning_text = f"{current_player.name}仅剩余一张牌了！"
            if not current_player.has_one_card():
                self.remove_warning(warning_text)
            
            self.advance_turn(1)
            return True
        
        return False
    
    def handle_draw(self):
        current_player = self.players[self.current_player_index]
        
        if self.shovel_count > 0:
            self.draw_card(current_player, self.shovel_count)
            self.show_message(f"{current_player.name}摸了{self.shovel_count}张牌！", 90)
            self.shovel_count = 0
        else:
            self.draw_card(current_player, 1)
            self.show_message(f"{current_player.name}摸了一张牌", 60)
        
        warning_text = f"{current_player.name}仅剩余一张牌了！"
        if not current_player.has_one_card():
            self.remove_warning(warning_text)
        
        self.advance_turn(1)
        self.selected_card = None
    
    def draw_card_rect(self, x, y, card, face_up=True, rotation=0):
        if not face_up:
            pygame.draw.rect(self.screen, DARK_GRAY, (x, y, CARD_WIDTH, CARD_HEIGHT), border_radius=8)
            pygame.draw.rect(self.screen, GRAY, (x+2, y+2, CARD_WIDTH-4, CARD_HEIGHT-4), border_radius=6)
            return
        
        color = COLORS.get(card.color, GRAY) if not card.is_wild else GRAY
        if card.is_wild:
            color = GRAY
        
        pygame.draw.rect(self.screen, color, (x, y, CARD_WIDTH, CARD_HEIGHT), border_radius=8)
        pygame.draw.rect(self.screen, WHITE, (x+2, y+2, CARD_WIDTH-4, CARD_HEIGHT-4), 2, border_radius=6)
        
        text = card.get_display_text()
        text_color = WHITE if card.is_wild else BLACK
        text_surface = self.font.render(text, True, text_color)
        text_rect = text_surface.get_rect(center=(x + CARD_WIDTH // 2, y + CARD_HEIGHT // 2))
        self.screen.blit(text_surface, text_rect)
        
        if card.color in COLOR_NAMES:
            color_text = COLOR_NAMES[card.color]
            color_surface = self.font.render(color_text, True, text_color)
            color_rect = color_surface.get_rect(center=(x + CARD_WIDTH // 2, y + CARD_HEIGHT - 20))
            self.screen.blit(color_surface, color_rect)
        
        if card.is_wild:
            wild_text = '万能'
            wild_surface = self.font.render(wild_text, True, WHITE)
            wild_rect = wild_surface.get_rect(center=(x + CARD_WIDTH // 2, y + 20))
            self.screen.blit(wild_surface, wild_rect)
    
    def get_player_hand_position(self, player):
        hand_count = len(player.hand)
        total_width = hand_count * (CARD_WIDTH + CARD_MARGIN) - CARD_MARGIN
        
        if player.position == 'bottom':
            start_x = (SCREEN_WIDTH - total_width) // 2
            start_y = SCREEN_HEIGHT - CARD_HEIGHT - 30
            return [(start_x + i * (CARD_WIDTH + CARD_MARGIN), start_y) for i in range(hand_count)]
        
        elif player.position == 'left':
            start_x = 30
            start_y = (SCREEN_HEIGHT - total_width) // 2
            return [(start_x, start_y + i * (CARD_WIDTH + CARD_MARGIN)) for i in range(hand_count)]
        
        elif player.position == 'right':
            start_x = SCREEN_WIDTH - CARD_HEIGHT - 30
            start_y = (SCREEN_HEIGHT - total_width) // 2
            return [(start_x, start_y + i * (CARD_WIDTH + CARD_MARGIN)) for i in range(hand_count)]
        
        return []
    
    def draw_player_hand(self, player, is_current=False):
        positions = self.get_player_hand_position(player)
        is_bottom_player = player.position == 'bottom'
        
        for i, (card, pos) in enumerate(zip(player.hand, positions)):
            x, y = pos
            
            if player.position in ['left', 'right']:
                if is_bottom_player or not is_current:
                    pygame.draw.rect(self.screen, DARK_GRAY, (x, y, CARD_HEIGHT, CARD_WIDTH), border_radius=8)
                    pygame.draw.rect(self.screen, GRAY, (x+2, y+2, CARD_HEIGHT-4, CARD_WIDTH-4), border_radius=6)
                    
                    name_text = f"{player.name} ({len(player.hand)}张)"
                    name_surface = self.font.render(name_text, True, WHITE)
                    if player.position == 'left':
                        name_rect = name_surface.get_rect(topleft=(x, y - 30))
                    else:
                        name_rect = name_surface.get_rect(topleft=(x, y - 30))
                    self.screen.blit(name_surface, name_rect)
                else:
                    card_surface = pygame.Surface((CARD_WIDTH, CARD_HEIGHT), pygame.SRCALPHA)
                    color = COLORS.get(card.color, GRAY) if not card.is_wild else GRAY
                    if card.is_wild:
                        color = GRAY
                    
                    pygame.draw.rect(card_surface, (*color, 255), (0, 0, CARD_WIDTH, CARD_HEIGHT), border_radius=8)
                    pygame.draw.rect(card_surface, (255, 255, 255, 255), (2, 2, CARD_WIDTH-4, CARD_HEIGHT-4), 2, border_radius=6)
                    
                    text = card.get_display_text()
                    text_color = (255, 255, 255) if card.is_wild else (0, 0, 0)
                    text_surface = self.font.render(text, True, text_color)
                    text_rect = text_surface.get_rect(center=(CARD_WIDTH // 2, CARD_HEIGHT // 2))
                    card_surface.blit(text_surface, text_rect)
                    
                    rotated = pygame.transform.rotate(card_surface, 90 if player.position == 'left' else -90)
                    self.screen.blit(rotated, (x, y))
                    
                    name_text = f"{player.name} ({len(player.hand)}张)"
                    name_surface = self.font.render(name_text, True, WHITE)
                    name_rect = name_surface.get_rect(topleft=(x, y - 30))
                    self.screen.blit(name_surface, name_rect)
            else:
                face_up = is_bottom_player
                self.draw_card_rect(x, y, card, face_up=face_up)
                
                if is_current and i == self.selected_card:
                    pygame.draw.rect(self.screen, (255, 215, 0), (x-3, y-3, CARD_WIDTH+6, CARD_HEIGHT+6), 3, border_radius=10)
        
        if player.position == 'bottom':
            name_text = f"{player.name} ({len(player.hand)}张)"
            name_surface = self.font.render(name_text, True, WHITE)
            name_rect = name_surface.get_rect(center=(SCREEN_WIDTH // 2, SCREEN_HEIGHT - 20))
            self.screen.blit(name_surface, name_rect)
    
    def draw_color_selector(self):
        if not self.waiting_for_color:
            return
        
        selector_x = SCREEN_WIDTH // 2 - 150
        selector_y = SCREEN_HEIGHT // 2 - 50
        
        pygame.draw.rect(self.screen, DARK_GRAY, (selector_x - 20, selector_y - 20, 340, 140), border_radius=10)
        pygame.draw.rect(self.screen, GRAY, (selector_x - 15, selector_y - 15, 330, 130), border_radius=8)
        
        title = self.font.render("请选择颜色：", True, WHITE)
        title_rect = title.get_rect(center=(SCREEN_WIDTH // 2, selector_y - 30))
        self.screen.blit(title, title_rect)
        
        self.color_buttons = []
        for i, (color_name, color_value) in enumerate(COLORS.items()):
            btn_x = selector_x + i * 80
            btn_y = selector_y
            self.color_buttons.append({
                'rect': pygame.Rect(btn_x, btn_y, 70, 70),
                'color': color_name,
                'value': color_value
            })
            pygame.draw.rect(self.screen, color_value, (btn_x, btn_y, 70, 70), border_radius=10)
            pygame.draw.rect(self.screen, WHITE, (btn_x+2, btn_y+2, 66, 66), 2, border_radius=8)
            
            text = self.font.render(COLOR_NAMES[color_name], True, BLACK)
            text_rect = text.get_rect(center=(btn_x + 35, btn_y + 35))
            self.screen.blit(text, text_rect)
    
    def handle_color_selection(self, mouse_pos):
        if not self.waiting_for_color:
            return False
        
        for btn in self.color_buttons:
            if btn['rect'].collidepoint(mouse_pos):
                player = self.players[self.current_player_index]
                self.execute_play_card(player, self.wild_card_to_play, btn['color'])
                self.waiting_for_color = False
                self.wild_card_to_play = None
                self.selected_card = None
                return True
        return False
    
    def draw_ui(self):
        self.screen.fill((30, 30, 40))
        
        deck_x = SCREEN_WIDTH // 2 - CARD_WIDTH - 30
        deck_y = SCREEN_HEIGHT // 2 - CARD_HEIGHT // 2
        
        for i in range(min(5, len(self.deck))):
            offset = i * 2
            pygame.draw.rect(self.screen, DARK_GRAY, (deck_x - offset, deck_y - offset, CARD_WIDTH, CARD_HEIGHT), border_radius=8)
            pygame.draw.rect(self.screen, GRAY, (deck_x - offset + 2, deck_y - offset + 2, CARD_WIDTH-4, CARD_HEIGHT-4), border_radius=6)
        
        deck_text = self.font.render(f"牌堆: {len(self.deck)}", True, WHITE)
        deck_text_rect = deck_text.get_rect(center=(deck_x + CARD_WIDTH // 2, deck_y - 30))
        self.screen.blit(deck_text, deck_text_rect)
        
        discard_x = SCREEN_WIDTH // 2 + 30
        discard_y = SCREEN_HEIGHT // 2 - CARD_HEIGHT // 2
        
        if self.discard_pile:
            top_card = self.discard_pile[-1]
            self.draw_card_rect(discard_x, discard_y, top_card, face_up=True)
        
        discard_text = self.font.render("弃牌堆", True, WHITE)
        discard_text_rect = discard_text.get_rect(center=(discard_x + CARD_WIDTH // 2, discard_y - 30))
        self.screen.blit(discard_text, discard_text_rect)
        
        for player in self.players:
            is_current = (self.players.index(player) == self.current_player_index)
            self.draw_player_hand(player, is_current)
        
        current_player = self.players[self.current_player_index]
        turn_text = f"当前回合: {current_player.name}"
        turn_surface = self.large_font.render(turn_text, True, (255, 215, 0))
        turn_rect = turn_surface.get_rect(center=(SCREEN_WIDTH // 2, 50))
        self.screen.blit(turn_surface, turn_rect)
        
        if self.shovel_count > 0:
            shovel_text = f"铲子数量: {self.shovel_count}"
            shovel_surface = self.font.render(shovel_text, True, (255, 100, 100))
            shovel_rect = shovel_surface.get_rect(center=(SCREEN_WIDTH // 2, 100))
            self.screen.blit(shovel_surface, shovel_rect)
        
        if self.forbid_target is not None:
            forbid_text = f"禁止目标: {self.players[self.forbid_target].name}"
            forbid_surface = self.font.render(forbid_text, True, (255, 100, 100))
            forbid_rect = forbid_surface.get_rect(center=(SCREEN_WIDTH // 2, 130))
            self.screen.blit(forbid_surface, forbid_rect)
        
        if self.warnings:
            for i, warning in enumerate(self.warnings[-3:]):
                warning_surface = self.warning_font.render(warning, True, (255, 50, 50))
                warning_rect = warning_surface.get_rect(center=(SCREEN_WIDTH // 2, 180 + i * 40))
                self.screen.blit(warning_surface, warning_rect)
        
        if self.message and self.message_timer > 0:
            msg_surface = self.large_font.render(self.message, True, (255, 255, 0))
            msg_rect = msg_surface.get_rect(center=(SCREEN_WIDTH // 2, SCREEN_HEIGHT // 2 - 100))
            
            s = pygame.Surface((msg_rect.width + 40, msg_rect.height + 20), pygame.SRCALPHA)
            s.fill((0, 0, 0, 180))
            self.screen.blit(s, (msg_rect.x - 20, msg_rect.y - 10))
            
            self.screen.blit(msg_surface, msg_rect)
            self.message_timer -= 1
            if self.message_timer <= 0:
                self.message = None
        
        button_y = SCREEN_HEIGHT - CARD_HEIGHT - 60
        button_width = 120
        button_height = 40
        
        draw_button_x = SCREEN_WIDTH // 2 - button_width - 20
        self.draw_button = pygame.Rect(draw_button_x, button_y, button_width, button_height)
        
        play_button_x = SCREEN_WIDTH // 2 + 20
        self.play_button = pygame.Rect(play_button_x, button_y, button_width, button_height)
        
        pygame.draw.rect(self.screen, (70, 130, 180), self.draw_button, border_radius=8)
        pygame.draw.rect(self.screen, WHITE, self.draw_button, 2, border_radius=8)
        draw_text = self.font.render("摸牌", True, WHITE)
        draw_text_rect = draw_text.get_rect(center=self.draw_button.center)
        self.screen.blit(draw_text, draw_text_rect)
        
        pygame.draw.rect(self.screen, (34, 139, 34), self.play_button, border_radius=8)
        pygame.draw.rect(self.screen, WHITE, self.play_button, 2, border_radius=8)
        play_text = self.font.render("出牌", True, WHITE)
        play_text_rect = play_text.get_rect(center=self.play_button.center)
        self.screen.blit(play_text, play_text_rect)
        
        self.draw_color_selector()
    
    def draw_start_screen(self):
        self.screen.fill((30, 30, 40))
        
        title = self.large_font.render("仿UNO卡牌游戏", True, (255, 215, 0))
        title_rect = title.get_rect(center=(SCREEN_WIDTH // 2, SCREEN_HEIGHT // 2 - 150))
        self.screen.blit(title, title_rect)
        
        instruction = self.font.render("请选择玩家数量：", True, WHITE)
        instruction_rect = instruction.get_rect(center=(SCREEN_WIDTH // 2, SCREEN_HEIGHT // 2 - 50))
        self.screen.blit(instruction, instruction_rect)
        
        button_width = 150
        button_height = 60
        spacing = 50
        
        total_width = button_width * 2 + spacing
        start_x = SCREEN_WIDTH // 2 - total_width // 2
        
        self.two_player_btn = pygame.Rect(start_x, SCREEN_HEIGHT // 2, button_width, button_height)
        self.three_player_btn = pygame.Rect(start_x + button_width + spacing, SCREEN_HEIGHT // 2, button_width, button_height)
        
        pygame.draw.rect(self.screen, (70, 130, 180), self.two_player_btn, border_radius=10)
        pygame.draw.rect(self.screen, WHITE, self.two_player_btn, 3, border_radius=10)
        two_text = self.large_font.render("2人", True, WHITE)
        two_rect = two_text.get_rect(center=self.two_player_btn.center)
        self.screen.blit(two_text, two_rect)
        
        pygame.draw.rect(self.screen, (70, 130, 180), self.three_player_btn, border_radius=10)
        pygame.draw.rect(self.screen, WHITE, self.three_player_btn, 3, border_radius=10)
        three_text = self.large_font.render("3人", True, WHITE)
        three_rect = three_text.get_rect(center=self.three_player_btn.center)
        self.screen.blit(three_text, three_rect)
        
        rule_text = [
            "游戏规则：",
            "1. 打出与牌顶颜色或数字相同的牌",
            "2. 万能牌可以任意时候打出",
            "3. 铲子：下家摸牌，可叠加",
            "4. 跳过：跳过本回合",
            "5. 禁止：禁止下家出牌",
            "6. 炸弹：随机回合后在持有者手中爆炸"
        ]
        for i, text in enumerate(rule_text):
            rule_surface = self.font.render(text, True, LIGHT_GRAY)
            rule_rect = rule_surface.get_rect(center=(SCREEN_WIDTH // 2, SCREEN_HEIGHT // 2 + 100 + i * 30))
            self.screen.blit(rule_surface, rule_rect)
    
    def draw_game_over_screen(self):
        self.screen.fill((30, 30, 40))
        
        if len(self.winner) == 1:
            win_text = f"{self.winner[0]} 获胜！"
        else:
            win_text = f"{' 和 '.join(self.winner)} 共同获胜！"
        
        win_surface = self.large_font.render(win_text, True, (255, 215, 0))
        win_rect = win_surface.get_rect(center=(SCREEN_WIDTH // 2, SCREEN_HEIGHT // 2 - 50))
        self.screen.blit(win_surface, win_rect)
        
        print(f"\n游戏结束！获胜者: {', '.join(self.winner)}")
        
        restart_text = self.font.render("点击任意位置退出游戏", True, WHITE)
        restart_rect = restart_text.get_rect(center=(SCREEN_WIDTH // 2, SCREEN_HEIGHT // 2 + 50))
        self.screen.blit(restart_text, restart_rect)
    
    def check_winner_by_card_count(self):
        min_cards = min(len(p.hand) for p in self.players)
        self.winner = [p.name for p in self.players if len(p.hand) == min_cards]
        self.game_over = True
    
    def handle_click(self, mouse_pos):
        if not self.game_started:
            if self.two_player_btn.collidepoint(mouse_pos):
                self.__init__(player_count=2)
                self.game_started = True
            elif self.three_player_btn.collidepoint(mouse_pos):
                self.__init__(player_count=3)
                self.game_started = True
            return
        
        if self.game_over:
            pygame.quit()
            sys.exit()
        
        if self.waiting_for_color:
            if self.handle_color_selection(mouse_pos):
                return
        
        current_player = self.players[self.current_player_index]
        
        if current_player.position == 'bottom':
            hand_positions = self.get_player_hand_position(current_player)
            for i, pos in enumerate(hand_positions):
                card_rect = pygame.Rect(pos[0], pos[1], CARD_WIDTH, CARD_HEIGHT)
                if card_rect.collidepoint(mouse_pos):
                    self.selected_card = i
                    return
        
        if self.draw_button.collidepoint(mouse_pos):
            self.handle_draw()
            return
        
        if self.play_button.collidepoint(mouse_pos):
            if self.selected_card is not None and current_player.position == 'bottom':
                card = current_player.hand[self.selected_card]
                is_forbidden = self.forbid_target == self.current_player_index
                
                if card.can_play(self.discard_pile[-1], self.shovel_count, is_forbidden):
                    if not self.play_card(current_player, card):
                        pass
                else:
                    self.show_message("无法出这张牌！", 60)
            return
    
    def handle_keyboard(self, event):
        if not self.game_started or self.game_over or self.waiting_for_color:
            return
        
        current_player = self.players[self.current_player_index]
        
        if event.key == pygame.K_LEFT:
            if self.selected_card is None:
                self.selected_card = len(current_player.hand) - 1
            else:
                self.selected_card = (self.selected_card - 1) % len(current_player.hand)
        
        elif event.key == pygame.K_RIGHT:
            if self.selected_card is None:
                self.selected_card = 0
            else:
                self.selected_card = (self.selected_card + 1) % len(current_player.hand)
        
        elif event.key == pygame.K_RETURN or event.key == pygame.K_SPACE:
            if self.selected_card is not None and current_player.position == 'bottom':
                card = current_player.hand[self.selected_card]
                is_forbidden = self.forbid_target == self.current_player_index
                
                if card.can_play(self.discard_pile[-1], self.shovel_count, is_forbidden):
                    if not self.play_card(current_player, card):
                        pass
                else:
                    self.show_message("无法出这张牌！", 60)
        
        elif event.key == pygame.K_d:
            self.handle_draw()
    
    def run(self):
        running = True
        
        while running:
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    running = False
                
                elif event.type == pygame.MOUSEBUTTONDOWN:
                    self.handle_click(event.pos)
                
                elif event.type == pygame.KEYDOWN:
                    self.handle_keyboard(event)
            
            if not self.game_started:
                self.draw_start_screen()
            
            elif self.game_over:
                self.draw_game_over_screen()
            
            else:
                if self.deck:
                    self.check_bombs()
                
                if not self.game_over:
                    if not self.deck:
                        self.check_winner_by_card_count()
                    else:
                        if self.handle_forced_draw():
                            pass
                
                self.draw_ui()
            
            pygame.display.flip()
            self.clock.tick(FPS)
        
        pygame.quit()
        sys.exit()

if __name__ == '__main__':
    game = UnoGame(player_count=2)
    game.run()
