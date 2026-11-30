# The player's values, read once by Player.__init__ (like ENEMY_TYPES for enemies).
# Every key is required; Player reads them with player_data["..."].
PLAYER_DATA = {
    # Before equipment bonuses; compute_stats adds each equipped item's bonuses
    "base_stats": {
        "defense": 0,
        "health": 25,
        "roll_boost": 1.5,  # roll launch speed = walking speed x this
        "roll_min_speed": 120,  # pixels per second: a roll from a stop still dodges
        "max_speed": 70,  # pixels per second, walking pace before momentum
        "sprint_speed": 150,  # pixels per second at full momentum
        "acceleration_rate": 20,
        "deceleration_rate": 60,
        "grip": 50,
    },
    # Being hit
    "invulnerability_duration": 1.0,  # seconds of i-frames after a hit
    "blink_interval": 0.1,  # seconds per blink on/off while invulnerable
    "knockback_speed": 160,  # pixels per second, away from the enemy that hit
    "knockback_decay_rate": 16,  # how fast the push slows; distance = speed / decay
    "hurt_duration": 0.2,  # seconds without allowing other actions
    # Momentum, 0 to 1: built by moving at full pace, it raises the top speed
    "momentum": {
        "fill_time": 1.5,  # seconds at full pace from no momentum to full
        "keep_pace": 0.9,  # share of the top speed to keep for momentum to build
        "stopped_fraction": 0.5,  # below this share of walking speed counts as stopped
        "stop_drain": 4.0,  # lost per second while stopped: full to none in 0.25 s
        "slow_drain": 1.0,  # lost per second while slowed, like a hard turn
        "reverse_cost": 0.18,  # lost once on steering over 90° against the motion
        "roll_keep": 0.5,  # share of momentum kept when a roll starts
        "hurt_keep": 0.5,  # share of momentum kept when the player is hurt
    },
    # Inventory
    "inventory_slot_count": 20,
    # In the order the inventory screen draws them
    "equipment_slot_names": ("head", "chest", "boots", "ability"),
    # What each state allows, highest priority first; Player picks one state per frame
    "states": {
        "hurt": {
            "can_steer": False,
            "can_roll": False,
            "can_heal": False,
            "can_turn": False,
            "animation": "idle",  # no hurt art yet
            "tracks_momentum": False,
        },
        "roll": {
            "can_steer": False,
            "can_roll": False,
            "can_heal": False,
            "can_turn": False,
            "animation": "roll",
            "tracks_momentum": False,
        },
        "walk": {
            "can_steer": True,
            "can_roll": True,
            "can_heal": True,
            "can_turn": True,
            "animation": "walk",
            "tracks_momentum": True,
        },
        "idle": {
            "can_steer": True,
            "can_roll": True,
            "can_heal": True,
            "can_turn": True,
            "animation": "idle",
            "tracks_momentum": True,
        },
    },
}
