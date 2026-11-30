import pygame

from engine.core.assets import load_image
from engine.core.timer import fraction_left
from engine.gameplay.inventory import count_item
from engine.ui.panel import make_panel
from engine.ui.text_label import TextLabel
from engine.ui.text_layout import (
    bottom_right_text_pos,
    centered_text_x,
    centered_text_y,
    snap_to_grid,
)
from engine.ui.time_format import format_run_time
from game.data.constants import (
    FONT_PATH,
    GAME_SCALE,
    PANEL_CORNER_SIZE,
    PANEL_FRAME_PATH,
    SCREEN_HEIGHT,
    SCREEN_WIDTH,
)
from game.data.palette import (
    PALETTE_AZURE,
    PALETTE_BLOOD,
    PALETTE_ICE,
    PALETTE_SHADOW,
    PALETTE_STEEL,
    PALETTE_TORCH,
    PALETTE_VOID,
)
from game.rules.momentum import top_speed

# Shared by every HUD part
HUD_FONT_SIZE = 24
HUD_MARGIN = 12

# Health panel
HEALTH_PANEL_SIZE = (312, 54)
HEALTH_BAR_OFFSET = (18, 15)
HEALTH_BAR_SIZE = (186, 24)
HEALTH_TEXT_GAP = 9
HEALTH_MAX_SEGMENTS = 5
HEALTH_SEGMENT_STEPS = (5, 10, 20, 25, 50, 100)
HEALTH_SEGMENT_GAP_WIDTH = 3

# Momentum panel
MOMENTUM_PANEL_SIZE = (36, 144)
MOMENTUM_BAR_OFFSET = (12, 12)
MOMENTUM_BAR_SIZE = (12, 120)
MOMENTUM_TEXT_GAP = 6  # between the speed and the top of the panel

# Run timer
TIMER_PANEL_SIZE = (162, 54)
TIMER_DIGITS = "0123456789"
TIMER_CHARACTERS = TIMER_DIGITS + ":."

# Floor number
FLOOR_PANEL_SIZE = (72, 54)
FLOOR_PANEL_GAP = 12

# Quick slots
QUICK_SLOT_SIZE = (72, 72)
QUICK_SLOT_GAP = 12
QUICK_SLOT_ICON_OFFSET = 12
# Inner window of the slot frame; must match the panel art's border
QUICK_SLOT_INNER_OFFSET = 9
QUICK_SLOT_INNER_SIZE = (54, 54)
COOLDOWN_SHADE_ALPHA = 160
EMPTY_ICON_ALPHA = 80
KEY_SLOT_ITEMS = ("silver_key", "gold_key")  # left to right, after the potion slot

# Interaction prompt, bottom center
PROMPT_CENTER_Y = SCREEN_HEIGHT - HUD_MARGIN - 36


# Helpers
def segment_hp_for(max_health):
    for step in HEALTH_SEGMENT_STEPS:
        if max_health / step <= HEALTH_MAX_SEGMENTS:
            return step

    return HEALTH_SEGMENT_STEPS[-1]


def slot_icons(item_image):
    # The item's icon at screen scale, and a faded copy for when the slot is empty
    icon = pygame.transform.scale_by(item_image, GAME_SCALE)
    icon_empty = icon.copy()
    icon_empty.set_alpha(EMPTY_ICON_ALPHA)
    return icon, icon_empty


class HUD:
    def __init__(self, item_database):
        frame_image = load_image(PANEL_FRAME_PATH)
        self.font = pygame.font.Font(FONT_PATH, HUD_FONT_SIZE)

        # Health panel
        self.health_panel = make_panel(
            frame_image, HEALTH_PANEL_SIZE, PANEL_CORNER_SIZE
        )
        self.health_bar_rect = pygame.Rect(
            HUD_MARGIN + HEALTH_BAR_OFFSET[0],
            HUD_MARGIN + HEALTH_BAR_OFFSET[1],
            *HEALTH_BAR_SIZE,
        )

        # Momentum panel
        self.momentum_panel = make_panel(
            frame_image, MOMENTUM_PANEL_SIZE, PANEL_CORNER_SIZE
        )
        self.momentum_panel_pos = (
            SCREEN_WIDTH - HUD_MARGIN - MOMENTUM_PANEL_SIZE[0],
            SCREEN_HEIGHT - HUD_MARGIN - MOMENTUM_PANEL_SIZE[1],
        )
        self.momentum_bar_rect = pygame.Rect(
            self.momentum_panel_pos[0] + MOMENTUM_BAR_OFFSET[0],
            self.momentum_panel_pos[1] + MOMENTUM_BAR_OFFSET[1],
            *MOMENTUM_BAR_SIZE,
        )
        self.momentum_speed_label = TextLabel(
            "", font=self.font, outline_color=PALETTE_VOID
        )

        # Run timer
        self.timer_panel = make_panel(frame_image, TIMER_PANEL_SIZE, PANEL_CORNER_SIZE)
        self.timer_panel_x = snap_to_grid((SCREEN_WIDTH - TIMER_PANEL_SIZE[0]) // 2)
        self.timer_glyphs = {
            character: self.font.render(character, False, PALETTE_STEEL)
            for character in TIMER_CHARACTERS
        }
        self.timer_digit_width = max(
            self.timer_glyphs[digit].get_width() for digit in TIMER_DIGITS
        )
        self.timer_text_y = centered_text_y(
            self.timer_glyphs["0"], HUD_MARGIN + TIMER_PANEL_SIZE[1] // 2
        )

        # Floor number
        self.floor_panel = make_panel(frame_image, FLOOR_PANEL_SIZE, PANEL_CORNER_SIZE)
        self.floor_panel_x = self.timer_panel_x + TIMER_PANEL_SIZE[0] + FLOOR_PANEL_GAP
        self.floor_label = TextLabel("", font=self.font)

        # Quick slots
        self.quick_slot_panel = make_panel(
            frame_image, QUICK_SLOT_SIZE, PANEL_CORNER_SIZE
        )
        slot_y = SCREEN_HEIGHT - HUD_MARGIN - QUICK_SLOT_SIZE[1]

        # Potion slot
        self.potion_slot_pos = (HUD_MARGIN, slot_y)
        self.potion_icon, self.potion_icon_empty = slot_icons(
            item_database["small_health_potion"].image
        )
        self.potion_count_label = TextLabel(
            "", font=self.font, outline_color=PALETTE_VOID
        )
        self.potion_hotkey_label = TextLabel(
            "Q", color=PALETTE_TORCH, font=self.font, outline_color=PALETTE_VOID
        )
        hotkey_label_bounds = self.potion_hotkey_label.text_surface.get_bounding_rect()
        self.potion_hotkey_label.pos = (
            self.potion_slot_pos[0] - hotkey_label_bounds.left,
            self.potion_slot_pos[1] - hotkey_label_bounds.top,
        )

        # Key slots, after the potion slot
        self.key_slots = []
        for index, item_id in enumerate(KEY_SLOT_ITEMS, start=1):
            icon, icon_empty = slot_icons(item_database[item_id].image)

            self.key_slots.append(
                {
                    "item_id": item_id,
                    "pos": (
                        HUD_MARGIN + index * (QUICK_SLOT_SIZE[0] + QUICK_SLOT_GAP),
                        slot_y,
                    ),
                    "icon": icon,
                    "icon_empty": icon_empty,
                    "count_label": TextLabel(
                        "",
                        font=self.font,
                        outline_color=PALETTE_VOID,
                    ),
                }
            )

        # Cooldown shade, used by the potion slot
        self.cooldown_shade = pygame.Surface(QUICK_SLOT_INNER_SIZE, pygame.SRCALPHA)
        self.cooldown_shade.fill((0, 0, 0, COOLDOWN_SHADE_ALPHA))

        # Interaction prompt
        self.prompt_label = TextLabel("", font=self.font, outline_color=PALETTE_VOID)
        self.prompt_blocked_label = TextLabel(
            "", color=PALETTE_BLOOD, font=self.font, outline_color=PALETTE_VOID
        )

    def draw(self, screen, player, run_time, floor_number, prompt):
        self.draw_health(screen, player.health)
        self.draw_momentum(screen, player)
        self.draw_timer(screen, run_time)
        self.draw_floor(screen, floor_number)
        self.draw_quick_slots(screen, player)
        self.draw_prompt(screen, prompt)

    def draw_health(self, screen, health):
        screen.blit(self.health_panel, (HUD_MARGIN, HUD_MARGIN))
        bar_rect = self.health_bar_rect

        pygame.draw.rect(screen, PALETTE_SHADOW, bar_rect)

        health_ratio = health["current"] / health["maximum"]
        fill_width = snap_to_grid(int(bar_rect.width * health_ratio))
        pygame.draw.rect(
            screen, PALETTE_BLOOD, (bar_rect.x, bar_rect.y, fill_width, bar_rect.height)
        )

        segment_hp = segment_hp_for(health["maximum"])
        for gap_hp in range(segment_hp, health["maximum"], segment_hp):
            gap_offset = snap_to_grid(int(bar_rect.width * gap_hp / health["maximum"]))

            pygame.draw.rect(
                screen,
                PALETTE_VOID,
                (
                    bar_rect.x + gap_offset,
                    bar_rect.y,
                    HEALTH_SEGMENT_GAP_WIDTH,
                    bar_rect.height,
                ),
            )

        health_text = self.font.render(
            f"{health['current']}/{health['maximum']}", False, PALETTE_STEEL
        )
        text_y = centered_text_y(health_text, bar_rect.centery)
        screen.blit(health_text, (bar_rect.right + HEALTH_TEXT_GAP, text_y))

    def draw_momentum(self, screen, player):
        # The bar fills bottom-up with momentum, brightest when full; above it, the top
        # speed that momentum gives (it drops when a roll or a hit spends momentum)
        screen.blit(self.momentum_panel, self.momentum_panel_pos)
        bar_rect = self.momentum_bar_rect
        pygame.draw.rect(screen, PALETTE_SHADOW, bar_rect)

        fill_height = snap_to_grid(int(bar_rect.height * player.momentum))
        fill_color = PALETTE_ICE if player.momentum >= 1.0 else PALETTE_AZURE
        pygame.draw.rect(
            screen,
            fill_color,
            (bar_rect.x, bar_rect.bottom - fill_height, bar_rect.width, fill_height),
        )

        speed_label = self.momentum_speed_label
        speed_label.update_text(round(top_speed(player.stats, player.momentum)))
        ink = speed_label.text_surface.get_bounding_rect()
        speed_label.pos = (
            centered_text_x(speed_label.text_surface, bar_rect.centerx),
            self.momentum_panel_pos[1] - MOMENTUM_TEXT_GAP - ink.bottom,
        )
        speed_label.draw(screen)

    def draw_timer(self, screen, run_time):
        screen.blit(self.timer_panel, (self.timer_panel_x, HUD_MARGIN))

        timer_string = format_run_time(run_time)

        total_width = sum(
            self.timer_cell_width(character) for character in timer_string
        )

        cursor_x = self.timer_panel_x + (TIMER_PANEL_SIZE[0] - total_width) // 2

        for character in timer_string:
            glyph = self.timer_glyphs[character]
            cell_width = self.timer_cell_width(character)

            glyph_x = cursor_x + (cell_width - glyph.get_width()) // 2

            screen.blit(glyph, (glyph_x, self.timer_text_y))

            cursor_x += cell_width

    def timer_cell_width(self, character):
        if character.isdigit():
            return self.timer_digit_width

        return self.timer_glyphs[character].get_width()

    def draw_floor(self, screen, floor_number):
        screen.blit(self.floor_panel, (self.floor_panel_x, HUD_MARGIN))

        self.floor_label.update_text(f"F{floor_number}")
        text_surface = self.floor_label.text_surface
        panel_center_x = self.floor_panel_x + FLOOR_PANEL_SIZE[0] // 2
        self.floor_label.pos = (
            centered_text_x(text_surface, panel_center_x),
            centered_text_y(text_surface, HUD_MARGIN + FLOOR_PANEL_SIZE[1] // 2),
        )
        self.floor_label.draw(screen)

    def draw_quick_slots(self, screen, player):
        potion_cooldown_fraction = fraction_left(player.heal_cooldown)

        potion_count = count_item(player.inventory, "small_health_potion")
        potion_icon = self.potion_icon if potion_count > 0 else self.potion_icon_empty
        self.draw_quick_slot(
            screen,
            self.potion_slot_pos,
            potion_icon,
            potion_count,
            self.potion_count_label,
            potion_cooldown_fraction,
        )
        self.potion_hotkey_label.draw(screen)

        for slot in self.key_slots:
            count = count_item(player.inventory, slot["item_id"])
            icon = slot["icon"] if count > 0 else slot["icon_empty"]
            self.draw_quick_slot(screen, slot["pos"], icon, count, slot["count_label"])

    def draw_quick_slot(
        self, screen, slot_pos, icon, count, count_label, cooldown_fraction=0.0
    ):
        icon_pos = (
            slot_pos[0] + QUICK_SLOT_ICON_OFFSET,
            slot_pos[1] + QUICK_SLOT_ICON_OFFSET,
        )
        screen.blit(self.quick_slot_panel, slot_pos)
        screen.blit(icon, icon_pos)

        if cooldown_fraction > 0:
            shade_height = snap_to_grid(
                int(self.cooldown_shade.get_height() * cooldown_fraction)
            )
            inner_pos = (
                slot_pos[0] + QUICK_SLOT_INNER_OFFSET,
                slot_pos[1] + QUICK_SLOT_INNER_OFFSET,
            )
            screen.blit(
                self.cooldown_shade,
                inner_pos,
                pygame.Rect(0, 0, self.cooldown_shade.get_width(), shade_height),
            )

        count_label.update_text(f"x{count}")

        # One art pixel inside the slot's bottom-right corner
        slot_right = slot_pos[0] + QUICK_SLOT_SIZE[0]
        slot_bottom = slot_pos[1] + QUICK_SLOT_SIZE[1]
        count_label.pos = bottom_right_text_pos(
            count_label.text_surface, slot_right - GAME_SCALE, slot_bottom - GAME_SCALE
        )

        count_label.draw(screen)

    def draw_prompt(self, screen, prompt):
        if prompt is None:
            return

        text, available = prompt
        label = self.prompt_label if available else self.prompt_blocked_label

        label.update_text(text)
        label.pos = (
            centered_text_x(label.text_surface, SCREEN_WIDTH // 2),
            centered_text_y(label.text_surface, PROMPT_CENTER_Y),
        )
        label.draw(screen)
