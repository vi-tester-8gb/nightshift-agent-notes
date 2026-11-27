"""Approach geometry we used for landing in War Thunder's offline Test Flight, as plain math.

This file sends NO input to any game. It contains:
  - choose_runway_end(): pick the runway end that needs the least turning
  - runway_frame():      along-track / cross-track position relative to the threshold
  - vector_field_course(): the commanded course of a vector-field path follower (classic UAV method)
  - glide_height():      target height on a fixed-slope glide path
and a small kinematic simulation (`python landing_math.py --demo`) that shows the field converging onto
the centreline from different starting points.

Conventions: flat 2-D map in metres, angles in degrees, heading = atan2(dy, dx) (same as the game's
map_obj.json `dx`/`dy`). A runway is two map points A and B (map_obj.json gives them as sx,sy / ex,ey).
"""
import argparse
import math


def wrap(a):
    """Wrap an angle to (-180, 180]."""
    return (a + 180.0) % 360.0 - 180.0


def choose_runway_end(pos, heading, A, B, final=5000.0, turn_cost=40.0):
    """Either end can be used. Cost of each = distance to a point `final` m out on its extended
    centreline + `turn_cost` m per degree we would have to turn to head there.
    Returns (threshold, unit landing direction)."""
    best = None
    for t, o in ((A, B), (B, A)):
        d = math.dist(t, o)
        u = ((o[0] - t[0]) / d, (o[1] - t[1]) / d)
        entry = (t[0] - u[0] * final, t[1] - u[1] * final)
        brg = math.degrees(math.atan2(entry[1] - pos[1], entry[0] - pos[0]))
        cost = math.dist(pos, entry) + turn_cost * abs(wrap(brg - heading))
        if best is None or cost < best[0]:
            best = (cost, t, u)
    return best[1], best[2]


def runway_frame(pos, threshold, u):
    """along: metres past the threshold along the landing direction (negative = still on approach).
    cross: metres to the left (+) / right (-) of the centreline."""
    rel = (pos[0] - threshold[0], pos[1] - threshold[1])
    along = rel[0] * u[0] + rel[1] * u[1]
    cross = u[0] * rel[1] - u[1] * rel[0]
    return along, cross


def vector_field_course(cross, heading_off, speed, turn_radius, along,
                        chi_max=60.0, k=500.0, damping_s=5.0):
    """Commanded course offset from the runway heading (degrees, subtract from runway heading).

    The further off the centreline, the steeper the intercept, capped at chi_max:
        chi = chi_max * 2/pi * atan((cross + lead) / k)
    lead = damping on the sideways speed + the sideways distance the final turn itself needs,
    R * (1 - cos(heading_off)); without that term steep intercepts overshot the centreline.
    Inside 4 km the field is tightened (k * 0.4) so the aircraft is on the line at the threshold.
    """
    cross_rate = speed * math.sin(math.radians(heading_off))
    near = along > -4000
    lead = (3.0 if near else damping_s) * cross_rate + math.copysign(
        turn_radius * (1 - math.cos(math.radians(heading_off))), cross_rate if cross_rate else 1.0)
    kk = 0.4 * k if near else k
    return chi_max * (2 / math.pi) * math.atan((cross + lead) / kk)


def glide_height(along, slope_deg=6.0, aim_past_threshold=250.0):
    """Height above the runway on a fixed glide path aimed `aim_past_threshold` m past the threshold.
    We used 6 degrees (steeper than an airliner's 3) to keep approaches short."""
    return max(0.0, aim_past_threshold - along) * math.tan(math.radians(slope_deg))


def demo():
    """Point-mass aircraft at constant speed with a turn-rate limit, flying the vector field."""
    A, B = (0.0, 0.0), (2500.0, 0.0)          # a 2.5 km runway pointing east
    speed = 340 / 3.6                          # ~340 km/h approach speed
    max_rate = 6.0                             # deg/s turn-rate limit
    turn_radius = speed / math.radians(max_rate)
    starts = [((-15000.0, 6000.0), -30.0), ((-9000.0, -7000.0), 90.0), ((-12000.0, 0.0), 180.0)]
    for (x, y), hdg in starts:
        thr, u = choose_runway_end((x, y), hdg, A, B)
        rwy_hdg = math.degrees(math.atan2(u[1], u[0]))
        pos, h, dt, t = [x, y], hdg, 0.5, 0.0
        turn_side = None                       # latched while turning back towards the runway
        while t < 900:
            along, cross = runway_frame(pos, thr, u)
            if along > 0:
                break
            off = wrap(h - rwy_hdg)
            if abs(off) > 120:                 # still flying away: turn towards the centreline first
                # Pick the side ONCE and keep it until we point back at the runway. Re-deciding every
                # tick made an aircraft sitting on the centreline flip left/right forever.
                if turn_side is None:
                    turn_side = 1 if cross >= 0 else -1
                desired = rwy_hdg - turn_side * 90
            else:
                turn_side = None
                desired = rwy_hdg - vector_field_course(cross, off, speed, turn_radius, along)
            h += max(-max_rate * dt, min(max_rate * dt, wrap(desired - h)))
            pos[0] += speed * dt * math.cos(math.radians(h))
            pos[1] += speed * dt * math.sin(math.radians(h))
            t += dt
        along, cross = runway_frame(pos, thr, u)
        print(f"start ({x:.0f}, {y:.0f}) hdg {hdg:.0f}: reached the threshold after {t:.0f} s, "
              f"{abs(cross):.1f} m off the centreline, heading error {wrap(h - rwy_hdg):+.1f} deg")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--demo", action="store_true", help="run the kinematic simulation")
    if ap.parse_args().demo:
        demo()
    else:
        ap.print_help()
