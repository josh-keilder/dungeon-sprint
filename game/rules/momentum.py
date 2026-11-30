# Momentum, 0 to 1: built by keeping pace with the top speed, lost by slowing down.
# It raises the player's top speed from max_speed toward sprint_speed.


def top_speed(stats, momentum):
    return stats["max_speed"] + momentum * (stats["sprint_speed"] - stats["max_speed"])


def update_momentum(player, dt):
    # Follows how the player actually moved this frame: keeping pace builds it, slowing
    # down (a hard turn) loses some, nearly stopping (no input, a wall) loses it fast,
    # and a reversal costs a fixed share once. A roll or a hurt holds it.
    if not player.states[player.state]["tracks_momentum"]:
        return

    rules = player.momentum_rules
    pace = player.speed / top_speed(player.stats, player.momentum)

    # Steering more than 90° away from where the player is moving: a reversal, which
    # costs reverse_cost once when it starts and holds momentum until it's over
    reversing = player.intent["move"].dot(player.velocity) < 0
    starting_reversal = reversing and not player.reversing
    player.reversing = reversing

    if starting_reversal:
        change = -rules["reverse_cost"]
    elif reversing:
        change = 0.0
    elif player.state == "walk" and pace >= rules["keep_pace"]:
        change = dt / rules["fill_time"]
    elif player.speed < rules["stopped_fraction"] * player.stats["max_speed"]:
        change = -rules["stop_drain"] * dt
    else:
        change = -rules["slow_drain"] * dt

    player.momentum = min(1.0, max(0.0, player.momentum + change))
