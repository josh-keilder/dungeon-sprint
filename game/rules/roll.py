from engine.core.timer import advance_timer, fraction_left, is_running, start_timer

# Roll timing
ROLL_DURATION = 0.4  # seconds
ROLL_RECOVERY = 0.3  # seconds after a roll ends before the next can start
ROLL_EASE_OUT_START = 0.7  # share of the roll after which it eases to the exit speed


def try_start_roll(roll, direction, launch_speed):
    if direction.length_squared() == 0:
        return False

    if not is_rolling(roll) and not is_running(roll["cooldown_timer"]):
        start_timer(roll["active_timer"], ROLL_DURATION)
        # The cooldown covers the roll plus its recovery, so rolls can't chain back to
        # back (rolling dodges every hit, so chained rolls would never be hurt)
        start_timer(roll["cooldown_timer"], ROLL_DURATION + ROLL_RECOVERY)
        roll["direction"] = direction.copy()
        roll["launch_speed"] = launch_speed

        return True
    return False


def advance_roll(roll, dt):
    advance_timer(roll["cooldown_timer"], dt)
    advance_timer(roll["active_timer"], dt)


def is_rolling(roll):
    return is_running(roll["active_timer"])


def roll_speed_multiplier(roll):
    progress = 1 - fraction_left(roll["active_timer"])

    if progress < ROLL_EASE_OUT_START:
        return 1.0
    else:
        return (1 - progress) / (1 - ROLL_EASE_OUT_START)


def roll_speed(roll):
    # Eases from the launch speed down to the exit speed over the end of the roll
    launch_speed, exit_speed = roll["launch_speed"], roll["exit_speed"]
    return exit_speed + (launch_speed - exit_speed) * roll_speed_multiplier(roll)
