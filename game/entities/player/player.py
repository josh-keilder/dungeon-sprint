import pygame

from engine.core import debug
from engine.core.timer import advance_timer, is_running, new_timer
from engine.gameplay.health import new_health, set_max_health
from engine.gameplay.inventory import new_inventory
from engine.gameplay.stats import compute_stats
from engine.graphics.animation import advance_animation, new_animation, set_animation
from engine.graphics.blink import is_blink_hidden
from engine.graphics.camera import world_to_screen
from engine.graphics.masks import draw_hitbox
from engine.physics.movement import move_and_collide, move_knockback, steer
from game.data.palette import GREEN
from game.rules.consumables import use_small_health_potion
from game.rules.momentum import top_speed, update_momentum
from game.rules.roll import (
    advance_roll,
    is_rolling,
    roll_speed,
    try_start_roll,
)


class Player:
    def __init__(self, player_data, animations, center=(0, 0)):
        # Values from the player data (PLAYER_DATA)
        self.base_stats = dict(player_data["base_stats"])
        self.invulnerability_duration = player_data["invulnerability_duration"]
        self.blink_interval = player_data["blink_interval"]
        self.knockback_speed = player_data["knockback_speed"]
        self.knockback_decay_rate = player_data["knockback_decay_rate"]
        self.hurt_duration = player_data["hurt_duration"]
        self.states = player_data["states"]
        self.momentum_rules = player_data["momentum"]
        inventory_slot_count = player_data["inventory_slot_count"]
        equipment_slot_names = player_data["equipment_slot_names"]

        # Facing and movement
        self.facing = "down"
        self.state = "idle"
        self.velocity = pygame.Vector2()
        self.speed = 0.0  # pixels per second, measured each frame
        self.knockback_velocity = pygame.Vector2()
        self.momentum = 0.0  # 0 to 1, see game/rules/momentum.py
        self.reversing = False  # steering against the motion, last frame

        # What the player asked for this frame, set by the run from input
        self.intent = {"move": pygame.Vector2(), "roll": False, "heal": False}

        # Roll, and the hit and heal timers
        self.roll = {
            "direction": pygame.Vector2(),
            "active_timer": new_timer(),
            "cooldown_timer": new_timer(),
            "launch_speed": 0.0,
            "exit_speed": 0.0,
        }
        self.invulnerability = new_timer()
        self.heal_cooldown = new_timer()
        self.hurt = new_timer()

        # Animation and sprite
        self.animation = new_animation(animations, "player_idle_down")
        self.image = animations["player_idle_down"][0]
        self.rect = self.image.get_frect()
        self.rect.center = center
        self.alpha = 255  # lowered by the run during the death fade

        # Health, inventory, and stats
        self.health = new_health(self.base_stats["health"])
        self.inventory = new_inventory(inventory_slot_count, equipment_slot_names)
        self.stats = compute_stats(
            self.base_stats, self.inventory["equipment"].values()
        )

    def update(self, dt, walls, events):
        # Where the player starts this frame, to measure the speed afterwards
        start_pos = pygame.Vector2(self.rect.center)

        self.stats = compute_stats(
            self.base_stats, self.inventory["equipment"].values()
        )
        if self.health["maximum"] != self.stats["health"]:
            set_max_health(self.health, self.stats["health"])

        # One state per frame decides what the player may do
        self.state = self.pick_state()
        rules = self.states[self.state]
        move_direction = self.intent["move"]

        if rules["can_turn"] and move_direction.length_squared() > 0:
            self.update_facing(move_direction)

        if rules["can_roll"] and self.intent["roll"]:
            if self.try_roll(move_direction):
                self.state = "roll"
                rules = self.states[self.state]

        if rules["can_heal"] and self.intent["heal"]:
            healed = use_small_health_potion(
                self.health, self.inventory, self.heal_cooldown
            )
            if healed:
                events.append({"name": "healed"})

        # A roll moves the player by itself; otherwise steer (or brake, if not allowed)
        if self.state != "roll":
            steering = move_direction if rules["can_steer"] else pygame.Vector2()
            self.update_movement(dt, walls, steering)
        self.update_roll(dt, walls)
        self.update_knockback(dt, walls)

        # Speed = how far the player actually moved this frame, after walls
        distance_moved = pygame.Vector2(self.rect.center).distance_to(start_pos)
        self.speed = distance_moved / dt
        update_momentum(self, dt)

        advance_timer(self.invulnerability, dt)
        advance_timer(self.heal_cooldown, dt)
        advance_timer(self.hurt, dt)

        self.update_animation()
        self.image = advance_animation(self.animation, dt)

    def draw(self, screen, camera):
        blink_hidden = is_blink_hidden(self.invulnerability, self.blink_interval)

        if not blink_hidden:
            image_to_draw = self.image
            if self.alpha < 255:
                image_to_draw = self.image.copy()
                image_to_draw.set_alpha(self.alpha)

            screen.blit(image_to_draw, world_to_screen(camera, self.rect.topleft))

        if debug.show_hitboxes:
            draw_hitbox(screen, self.image, self.rect, camera, GREEN)

    def lose_momentum(self, amount):
        # A loss mid-roll also lowers the speed the roll ends at
        self.momentum = max(0.0, self.momentum - amount)
        if is_rolling(self.roll):
            self.roll["exit_speed"] = top_speed(self.stats, self.momentum)

    def pick_state(self):
        # The highest-priority state that applies this frame
        if is_running(self.hurt):
            return "hurt"
        if is_rolling(self.roll):
            return "roll"
        if self.intent["move"].length_squared() > 0:
            return "walk"
        return "idle"

    def update_facing(self, move_direction):
        if move_direction.y < 0:
            self.facing = "up"
        elif move_direction.y > 0:
            self.facing = "down"
        elif move_direction.x < 0:
            self.facing = "left"
        elif move_direction.x > 0:
            self.facing = "right"

    def try_roll(self, direction):
        launch_speed = max(
            self.stats["roll_min_speed"],
            self.velocity.length() * self.stats["roll_boost"],
        )
        if not try_start_roll(self.roll, direction, launch_speed):
            return False

        # The roll spends momentum; the player leaves it at the new top speed
        self.momentum *= self.momentum_rules["roll_keep"]
        self.roll["exit_speed"] = top_speed(self.stats, self.momentum)
        return True

    def update_movement(self, dt, walls, direction):
        self.velocity = steer(
            self.velocity,
            direction,
            top_speed(self.stats, self.momentum),
            self.stats["acceleration_rate"],
            self.stats["deceleration_rate"],
            self.stats["grip"],
            dt,
        )

        hit_x, hit_y = move_and_collide(self.rect, self.velocity * dt, walls)

        if hit_x:
            self.velocity.x = 0
        if hit_y:
            self.velocity.y = 0

    def update_roll(self, dt, walls):
        if is_rolling(self.roll):
            displacement = self.roll["direction"] * roll_speed(self.roll) * dt
            hit_x, hit_y = move_and_collide(self.rect, displacement, walls)

            # Sliding along a wall: the roll keeps only the free direction
            if hit_x:
                self.roll["direction"].x = 0
            if hit_y:
                self.roll["direction"].y = 0

            advance_roll(self.roll, dt)
            if not is_rolling(self.roll):
                # Leaving the roll: walk on at the exit speed, with no stop
                self.velocity = self.roll["direction"] * self.roll["exit_speed"]
        else:
            advance_roll(self.roll, dt)

    def update_knockback(self, dt, walls):
        self.knockback_velocity = move_knockback(
            self.rect, self.knockback_velocity, self.knockback_decay_rate, walls, dt
        )

    def update_animation(self):
        action = self.states[self.state]["animation"]
        set_animation(self.animation, f"player_{action}_{self.facing}")
