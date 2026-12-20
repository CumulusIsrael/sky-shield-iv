"""
SKY SHIELD IV - an original 80s-style arcade missile-defense game.

Start with three missile cannons. Every kill earns score (for the high-score
table) and credits (to spend). Between waves the ARMORY opens for 20 seconds:
buy a laser, a radar, upgrades, colony armor, repairs and Quake Charges.
A boss arrives every 5 waves, followed by a bonus stage.

  Mouse              aim
  Left click         fire the nearest missile cannon   (A S D pick a cannon)
  Right button       laser (once bought) - hold for rapid fire, watch the heat
  Q / middle click   Quake Charge (once bought)
  Esc / P            pause menu      M  mute      F11 / Alt+Enter  full screen
  Title screen  W    choose a test start wave (1 / 5 / 10 / 15)
"""
import array
import itertools
import json
import math
import os
import random
import sys

import pygame

W, H = 480, 360
GROUND_Y = 330
DOME_X = [95, 140, 185, 295, 340, 385]
TURRET_X = [30, 240, 450]
TURRET_Y = 312
LASER_X, LASER_Y = 240, 282
LASER_SPEED = 950
LASER_COL = (255, 60, 200)
RADAR_SITES = [4, 1]              # radar 1 sits on colony 5 (right), radar 2 on colony 2 (left)
SCOPE_XS = [W - 36, W - 96]
SCOPE_Y, SCOPE_R = 66, 26
HERE = os.path.dirname(os.path.abspath(__file__))
HI_FILE = os.path.join(HERE, "highscore.txt")
SETTINGS_FILE = os.path.join(HERE, "settings.json")
UID = itertools.count(1)

# =============================================================================
# TUNING TABLE - every price, health value and weapon number lives here
# =============================================================================
T = {
    # cannons
    "ammo_base": 10, "ammo_per_level": 3,
    "missile_speed_side": 280, "missile_speed_centre": 420, "fast_missile_mult": 1.3,
    "blast_radius": 28, "big_blast_mult": 1.3,
    # laser
    "laser_gap": 0.11, "heat_per_shot": 0.08, "heat_per_shot_cooled": 0.055,
    "cool_rate": 0.35, "cool_rate_cooled": 0.45, "overheat_lock": 2.0,
    "pierce_hits": 3, "twin_spread": 0.035,
    # radar
    "radar_gap": 0.32, "radar_gap_fast": 0.24,
    "radar_aim_error": 4.0, "radar_aim_error_sharp": 1.5, "radar_alone_slowdown": 1.5,
    # damage
    "laser_damage": 1, "blast_damage": 3, "quake_damage_boss": 10,
    # quake charge
    "quake_fuse": 0.5, "quake_radius": 70, "quake_max": 3,
    # health
    "hp_armored": 3, "hp_bomber": 5, "hp_jammer": 4,
    "hp_carrier_pod": 20, "hp_platform_gen": 25, "hp_platform_core": 50,
    "hp_hive": [36, 16, 6], "boss_hp_growth": 0.4,
    # economy
    "colony_credits": 5, "perfect_credits": 10, "boss_credits": 50, "pod_credits": 12,
    "boss_score": 2000, "boss_part_score": 100, "spare_max": 3,
    "beam_first": 8.0, "beam_gap": 12.0, "beam_disrupt": 4,
    "chain_credits": 5, "chain_extra_credits": 2, "missiles_per_credit": 2,
    "shop_time": 20.0, "bonus_time": 30.0, "bonus_dome_every": 10000,
    "test_credits_per_wave": 35,
}
# what each kill is worth: (score before the multiplier, credits)
KILL_VALUE = {
    "streak": (25, 1), "dodger": (125, 3), "armored": (125, 3), "stealth": (75, 2),
    "cluster": (50, 1), "hunter": (75, 2), "saucer": (100, 4), "bomber": (100, 4),
    "jammer": (150, 4), "pod": (50, T["pod_credits"]), "cargo": (50, 2), "meteor": (25, 1),
}
PRICES = {
    "laser": [60, 40, 70, 110], "radar": [120, 60, 80, 150], "ammo": 40, "fast": 50, "big": 70,
    "armor": 60, "colony": 80, "colony_step": 40, "repair": 60, "quake": 100,
}
UNLOCK = {"laser": 1, "radar": 3, "ammo": 1, "fast": 2, "big": 3, "armor": 2, "colony": 0, "repair": 0, "quake": 5}
START_WAVES = [1, 5, 10, 15]
BOSS_BY_WAVE = {5: "carrier", 10: "platform", 0: "hive"}
BOSS_NAMES = {"carrier": "CARRIER", "platform": "ORBITAL PLATFORM", "hive": "HIVE"}

WHITE = (255, 255, 255)
BLACK = (0, 0, 0)
GOLD = (255, 215, 90)
RED = (255, 80, 80)

# sky top, sky bottom, ground, enemy trail, player trail, accent
PALETTES = [
    ((6, 8, 36), (70, 30, 100), (70, 50, 115), (255, 80, 90), (120, 220, 255), (255, 210, 90)),
    ((4, 26, 36), (20, 95, 105), (28, 72, 60), (255, 170, 40), (210, 255, 140), (255, 120, 200)),
    ((36, 4, 18), (125, 45, 45), (92, 42, 32), (200, 130, 255), (255, 240, 120), (120, 255, 220)),
    ((0, 0, 10), (12, 22, 64), (40, 42, 74), (90, 255, 160), (255, 130, 220), (255, 255, 255)),
    ((20, 10, 0), (110, 70, 20), (80, 60, 40), (120, 200, 255), (255, 110, 70), (255, 255, 160)),
]
BLAST_COLS = [(255, 255, 255), (255, 230, 90), (255, 120, 60), (255, 70, 160), (120, 220, 255), (150, 255, 150)]


def load_hi():
    try:
        with open(HI_FILE) as f:
            return int(f.read().strip() or 0)
    except (OSError, ValueError):
        return 0


def save_hi(v):
    try:
        with open(HI_FILE, "w") as f:
            f.write(str(v))
    except OSError:
        pass


def load_settings():
    try:
        with open(SETTINGS_FILE) as f:
            data = json.load(f)
            return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def save_settings(s):
    try:
        with open(SETTINGS_FILE, "w") as f:
            json.dump(s, f)
    except OSError:
        pass


def multiplier(wave):
    return min(6, (wave + 1) // 2)


def fade(col, k):
    return tuple(max(0, min(255, int(c * k))) for c in col)


# ----------------------------------------------------------------------------
# Synthesized sound
# ----------------------------------------------------------------------------
class Sound:
    def __init__(self):
        self.ok = False
        self.muted = False
        self.s = {}
        fmt = pygame.mixer.get_init()
        if not fmt or abs(fmt[1]) != 16:
            return
        self.rate, _, self.ch = fmt
        try:
            pygame.mixer.set_num_channels(16)
            self._build()
            self.ok = True
        except pygame.error:
            pass

    def _synth(self, parts, vol=0.3, wave="square", decay=False):
        out = array.array("h")
        phase = 0.0
        rel = max(1, int(self.rate * 0.005))
        total = sum(int(self.rate * p[2]) for p in parts)
        k = 0
        noise = 0.0
        for f0, f1, dur in parts:
            n = max(1, int(self.rate * dur))
            for i in range(n):
                f = f0 + (f1 - f0) * i / n
                if f <= 0:
                    s = 0.0
                else:
                    phase += f / self.rate
                    if wave == "noise":
                        if phase >= 1.0:
                            noise = random.uniform(-1, 1)
                        s = noise
                    elif wave == "square":
                        s = 1.0 if phase % 1.0 < 0.5 else -1.0
                    elif wave == "tri":
                        s = 4.0 * abs(phase % 1.0 - 0.5) - 1.0
                    else:
                        s = math.sin(2 * math.pi * phase)
                    phase %= 1.0
                    if i < rel:
                        s *= i / rel
                    elif n - i < rel:
                        s *= (n - i) / rel
                if decay:
                    s *= (1 - k / total) ** 2
                k += 1
                v = int(max(-1, min(1, s)) * vol * 32767)
                out.append(v)
                if self.ch == 2:
                    out.append(v)
        return pygame.mixer.Sound(buffer=out.tobytes())

    def _build(self):
        S = self._synth
        self.s["launch"] = S([(3000, 800, 0.18)], 0.12, "noise", decay=True)
        self.s["boom"] = S([(2200, 300, 0.7)], 0.3, "noise", decay=True)
        self.s["big"] = S([(1200, 120, 1.4)], 0.45, "noise", decay=True)
        self.s["laser"] = S([(2400, 700, 0.07)], 0.07, "square", decay=True)
        self.s["zap"] = S([(1800, 2600, 0.05), (2600, 900, 0.07)], 0.12, "square", decay=True)
        self.s["clank"] = S([(700, 300, 0.05)], 0.1, "square", decay=True)
        self.s["radar_down"] = S([(900, 300, 0.25), (0, 0, 0.05), (900, 300, 0.25), (0, 0, 0.05), (900, 200, 0.4)], 0.18, "square")
        self.s["kill"] = S([(900, 200, 0.12)], 0.12, "square", decay=True)
        self.s["empty"] = S([(140, 140, 0.08)], 0.15, "square")
        self.s["tick"] = S([(1400, 1400, 0.03)], 0.12, "square")
        self.s["dome"] = S([(1000, 1000, 0.06), (1500, 1500, 0.08)], 0.15, "square")
        self.s["siren"] = S([(500, 900, 0.35), (900, 500, 0.35)] * 2, 0.12, "tri")
        self.s["saucer"] = S([(300, 420, 0.1), (420, 300, 0.1)] * 3, 0.06, "square")
        self.s["buy"] = S([(600, 600, 0.05), (900, 900, 0.05), (1200, 1200, 0.09)], 0.14, "square")
        self.s["coin"] = S([(1000, 1000, 0.05), (1500, 1500, 0.1)], 0.12, "square")
        self.s["overheat"] = S([(500, 140, 0.4)], 0.16, "square", decay=True)
        self.s["arm"] = S([(1200, 1200, 0.04), (0, 0, 0.04)] * 3, 0.1, "square")
        self.s["quake"] = S([(260, 30, 1.6)], 0.55, "noise", decay=True)
        self.s["boss"] = S([(200, 420, 0.3), (420, 200, 0.3)] * 3, 0.15, "square")
        self.s["beam"] = S([(200, 1300, 1.3)], 0.08, "square")
        self.s["shield"] = S([(2000, 2600, 0.05)], 0.13, "tri")
        self.s["over"] = S([(440, 440, .3), (0, 0, .05), (392, 392, .3), (0, 0, .05),
                            (349, 349, .3), (0, 0, .05), (262, 262, .8)], 0.18, "tri")

    def play(self, name):
        if self.ok and not self.muted:
            self.s[name].play()

    def toggle(self):
        self.muted = not self.muted
        if self.ok and self.muted:
            pygame.mixer.stop()


# ----------------------------------------------------------------------------
# Objects
# ----------------------------------------------------------------------------
class Blast:
    GROW, HOLD, SHRINK = 0.35, 0.35, 0.4

    def __init__(self, x, y, radius=28, harmful=True, root=None, by_player=False):
        self.x, self.y = x, y
        self.max_r = radius
        self.t = 0.0
        self.harmful = harmful
        self.hit = set()               # uids already damaged by this blast
        self.root = root or self       # first blast of a chain reaction
        self.kills = 0
        self.by_player = by_player
        self.counted = False

    @property
    def done(self):
        return self.t >= self.GROW + self.HOLD + self.SHRINK

    @property
    def r(self):
        t = self.t
        if t < self.GROW:
            return self.max_r * t / self.GROW
        t -= self.GROW
        if t < self.HOLD:
            return self.max_r
        t -= self.HOLD
        return max(0.0, self.max_r * (1 - t / self.SHRINK))


class Interceptor:
    def __init__(self, sx, sy, tx, ty, speed, radius, by_player):
        self.sx, self.sy = sx, sy
        self.x, self.y = float(sx), float(sy)
        self.tx, self.ty = tx, ty
        d = math.hypot(tx - sx, ty - sy) or 1
        self.vx, self.vy = (tx - sx) / d * speed, (ty - sy) / d * speed
        self.left = d / speed
        self.radius = radius
        self.by_player = by_player


class Laser:
    def __init__(self, tx, ty, spread=0.0, hits=1):
        a = math.atan2(ty - LASER_Y, tx - LASER_X) + spread
        a = max(-math.pi + 0.08, min(-0.08, a))       # never shoot into the ground
        self.dx, self.dy = math.cos(a), math.sin(a)
        self.x = LASER_X + self.dx * 9
        self.y = LASER_Y + self.dy * 9
        self.hits = hits
        self.hit = set()
        self.counted = False
        self.dead = False


class Warhead:
    def __init__(self, x, y, target, speed, kind="streak", split_y=None, hp=1):
        self.uid = next(UID)
        self.ox, self.oy = x, y          # trail origin
        self.x, self.y = float(x), float(y)
        self.target = target             # ("dome", i) / ("turret", i)
        self.tx, self.ty = target_pos(target)
        self.speed = speed
        self.kind = kind
        self.split_y = split_y
        self.hp = self.max_hp = hp
        self.flash = 0.0
        self.bar = 0.0
        self.dead = False

    def heading(self):
        d = math.hypot(self.tx - self.x, self.ty - self.y) or 1
        return (self.tx - self.x) / d, (self.ty - self.y) / d


class Flyer:
    """Things that fly across the screen: saucer, bomber, jammer, supply pod."""
    SIZE = {"saucer": (12, 7), "bomber": (16, 6), "jammer": (13, 8), "pod": (8, 9)}

    def __init__(self, kind, speed, hp, y):
        self.uid = next(UID)
        self.kind = kind
        self.dir = random.choice((-1, 1))
        self.x = -24.0 if self.dir > 0 else W + 24.0
        self.y = y
        self.speed = speed
        self.hp = self.max_hp = hp
        self.drop = random.uniform(0.8, 1.8)
        self.t = 0.0
        self.flash = 0.0
        self.bar = 0.0
        self.dead = False


class Chaff:
    """Radar decoy dropped by a jammer - it puts a fake blip on the radar."""
    kind = "chaff"

    def __init__(self, x, y):
        self.uid = next(UID)
        self.x, self.y = x, y
        self.vy = 12.0
        self.life = 7.0
        self.dead = False


class BonusItem:
    def __init__(self, kind, x, y, vx, vy):
        self.uid = next(UID)
        self.kind = kind                 # "cargo" or "meteor"
        self.x, self.y = x, y
        self.vx, self.vy = vx, vy
        self.hp = self.max_hp = 1
        self.flash = self.bar = 0.0
        self.dead = False


class Part:
    """A boss weak point (or, for the hive, one swarm)."""

    def __init__(self, role, ox, oy, r, hp):
        self.uid = next(UID)
        self.role = role
        self.ox, self.oy = ox, oy
        self.r = r
        self.hp = self.max_hp = hp
        self.x = self.y = 0.0
        self.alive = True
        self.flash = 0.0
        self.gen = 0
        self.vx = self.vy = 0.0
        self.drop = random.uniform(1.5, 3.0)


class Boss:
    def __init__(self, kind, scale):
        self.kind = kind
        self.scale = scale
        self.x, self.y = W / 2, 118.0
        self.dir = random.choice((-1, 1))
        self.t = 0.0
        self.parts = []
        self.launch = 3.0
        self.drop = 2.0
        self.beam_state = None
        self.beam_t = 0.0
        self.beam_dmg = 0
        self.beam_cd = T["beam_first"]
        self.beam_target = None
        if kind == "carrier":
            for ox, oy in ((-32, 6), (0, 9), (32, 6)):
                self.parts.append(Part("pod", ox, oy, 7, round(T["hp_carrier_pod"] * scale)))
        elif kind == "platform":
            for ox in (-42, 42):
                self.parts.append(Part("gen", ox, 4, 7, round(T["hp_platform_gen"] * scale)))
            self.parts.append(Part("core", 0, 2, 10, round(T["hp_platform_core"] * scale)))
        else:
            p = Part("blob", 0, 0, 14, round(T["hp_hive"][0] * scale))
            p.x, p.y = W / 2, 125.0
            p.vx, p.vy = random.choice((-1, 1)) * 35, 12
            self.parts.append(p)
        self.place()
        self.max_hp = self.total_hp()

    def potential(self, gen):
        hp = round(T["hp_hive"][gen] * self.scale)
        return hp + (2 * self.potential(gen + 1) if gen < 2 else 0)

    def total_hp(self):
        tot = 0
        for p in self.parts:
            if p.alive:
                tot += max(0, p.hp)
                if p.role == "blob" and p.gen < 2:
                    tot += 2 * self.potential(p.gen + 1)
        return tot

    def place(self):
        for p in self.parts:
            if p.role != "blob":
                p.x, p.y = self.x + p.ox, self.y + p.oy

    def core(self):
        for p in self.parts:
            if p.role == "core":
                return p
        return None

    @property
    def shielded(self):
        return self.kind == "platform" and any(p.alive and p.role == "gen" for p in self.parts)

    @property
    def dead(self):
        return not any(p.alive for p in self.parts)


def target_pos(target):
    kind, i = target
    if kind == "dome":
        return DOME_X[i], GROUND_Y - 6
    return TURRET_X[i], TURRET_Y + 2


# ----------------------------------------------------------------------------
# Game
# ----------------------------------------------------------------------------
class Game:
    def __init__(self):
        self.settings = load_settings()
        self.screen = self.make_screen()
        pygame.display.set_caption("SKY SHIELD IV")
        self.clock = pygame.time.Clock()
        names = "consolas,couriernew,monospace"
        self.font = pygame.font.SysFont(names, 12, bold=True)
        self.font_mid = pygame.font.SysFont(names, 18, bold=True)
        self.font_big = pygame.font.SysFont(names, 46, bold=True)
        self.sfx = Sound()
        self.hi = load_hi()
        self.t = 0.0
        self.state = "title"
        self.paused = False
        self.start_choice = 0
        self.test_run = False
        self.stars = [(random.randrange(W), random.randrange(GROUND_Y - 60), random.random() * 6)
                      for _ in range(70)]
        self.hills = self.make_hills()
        self.sky_cache = {}
        self.wave = 1
        self.score = 0
        self.credits = 0
        self.wave_credits = 0
        self.popups = []
        self.msg = None
        self.debris = []
        self.shake = 0.0
        self.sweep = 0.0
        self.shop_msg = ""
        self.shop_hover = -1
        self.new_run_state()
        self.reset_world()

    # ----- display ----------------------------------------------------------
    def make_screen(self):
        flags = pygame.SCALED | (pygame.FULLSCREEN if self.settings.get("fullscreen") else 0)
        for kw in ({"vsync": 1}, {}):
            try:
                return pygame.display.set_mode((W, H), flags, **kw)
            except pygame.error:
                pass
        return pygame.display.set_mode((W, H))

    def toggle_fullscreen(self):
        try:
            pygame.display.toggle_fullscreen()
        except pygame.error:
            return
        self.settings["fullscreen"] = not self.settings.get("fullscreen", False)
        save_settings(self.settings)

    def make_hills(self):
        pts = [(0, H)]
        for x in range(0, W + 1, 8):
            y = GROUND_Y + 4 * math.sin(x * 0.05) + 3 * math.sin(x * 0.13 + 1)
            for tx in TURRET_X:
                if abs(x - tx) < 26:
                    y = min(y, TURRET_Y + 8 + (abs(x - tx) / 26) ** 2 * 14)
            pts.append((x, y))
        pts.append((W, H))
        return pts

    def sky(self, pal):
        if pal not in self.sky_cache:
            s = pygame.Surface((W, H))
            top, bot = PALETTES[pal][0], PALETTES[pal][1]
            for y in range(H):
                k = min(1.0, y / GROUND_Y)
                c = [int(top[i] + (bot[i] - top[i]) * k) for i in range(3)]
                pygame.draw.line(s, c, (0, y), (W, y))
            self.sky_cache[pal] = s
        return self.sky_cache[pal]

    # ----- run state --------------------------------------------------------
    def new_run_state(self):
        self.spare = 0
        self.next_bonus = T["bonus_dome_every"]
        self.laser_level = 0          # 0 none, 1 laser, 2 cooling, 3 piercing, 4 twin
        self.radar_level = 0          # 0 none, 1 radar, 2 fast lock, 3 sharp aim, 4 second radar
        self.ammo_level = 0
        self.fast_missiles = False
        self.big_blast = False
        self.quake_charges = 0
        self.colonies_bought = 0
        self.radar_ok = [False, False]
        self.armor = [False] * 6
        self.domes = [True] * 6
        self.retry = False
        self.lost_this_wave = False
        self.stats = {"shots": 0, "hits": 0, "best_chain": 0, "bosses": 0}

    def reset_world(self):
        self.turret_alive = [True] * 3
        self.ammo = [self.max_ammo] * 3
        self.warheads = []
        self.interceptors = []
        self.blasts = []
        self.flyers = []
        self.chaff = []
        self.bonus_items = []
        self.quakes = []
        self.lasers = []
        self.spawn_queue = []
        self.boss = None
        self.boss_kind = None
        self.boss_beaten = False
        self.failed = False
        self.laser_cd = 0.0
        self.laser_glow = 0.0
        self.laser_heat = 0.0
        self.laser_lock = 0.0
        self.locks = {}
        self.radar_cds = [1.0, 1.0]
        self.pod_timer = None
        self.clank_t = 0.0

    @property
    def max_ammo(self):
        return T["ammo_base"] + T["ammo_per_level"] * self.ammo_level

    @property
    def radars_owned(self):
        return 0 if self.radar_level == 0 else (2 if self.radar_level >= 4 else 1)

    def radar_working(self, k):
        return k < self.radars_owned and self.radar_ok[k] and self.domes[RADAR_SITES[k]]

    @property
    def any_radar(self):
        return any(self.radar_working(k) for k in range(2))

    @property
    def colony_price(self):
        return PRICES["colony"] + PRICES["colony_step"] * self.colonies_bought

    @property
    def hp_bonus(self):
        return 0 if self.wave <= 15 else (self.wave - 16) // 5 + 1

    @property
    def blast_radius(self):
        return T["blast_radius"] * (T["big_blast_mult"] if self.big_blast else 1)

    def missile_speed(self, ti):
        s = T["missile_speed_centre"] if ti == 1 else T["missile_speed_side"]
        return s * (T["fast_missile_mult"] if self.fast_missiles else 1)

    # ----- flow -------------------------------------------------------------
    def new_game(self, start=1):
        self.score = 0
        self.credits = 0
        self.wave_credits = 0
        self.new_run_state()
        self.test_run = start > 1
        self.popups = []
        self.msg = None
        if start > 1:
            self.wave = start - 1
            self.reset_world()
            self.credits = T["test_credits_per_wave"] * (start - 1)
            self.open_shop("TEST RUN - STARTS AT WAVE %d" % start)
        else:
            self.wave = 1
            self.start_wave()

    def start_wave(self):
        order = [RADAR_SITES[k] for k in range(self.radars_owned)]
        order += [i for i in range(6) if i not in order]
        for i in order:
            if not self.domes[i] and self.spare > 0:
                self.domes[i] = True
                self.spare -= 1
        self.reset_world()
        self.lost_this_wave = False
        self.wave_credits = 0
        w = self.wave
        self.boss_kind = BOSS_BY_WAVE[w % 15] if w % 5 == 0 else None
        n = min(30, 10 + 2 * w)
        if self.boss_kind:
            n //= 2
        self.enemy_speed = min(95, 24 + 6 * w)
        self.split_chance = 0 if w < 2 else min(0.4, 0.07 * w)
        q = ["streak"] * n + ["saucer"] * min(4, w // 2)
        if w >= 3:
            q += ["armored"] * min(6, w - 2)
        if w >= 4:
            q += ["bomber"] * min(3, 1 + (w - 4) // 3)
        if w >= 6:
            q += ["dodger"] * min(5, w - 5)
        if w >= 7:
            q += ["jammer"] * min(2, 1 + (w - 7) // 4)
        if w >= 8:
            q += ["hunter"] * min(4, 1 + (w - 8) // 2)
        if w >= 11:
            q += ["stealth"] * min(5, w - 10)
        if w >= 12:
            q += ["cluster"] * min(4, 1 + (w - 12) // 2)
        random.shuffle(q)
        q.sort(key=lambda k: k != "streak")      # open with a volley of plain warheads
        self.spawn_queue = q[:4] + random.sample(q[4:], len(q) - 4)
        self.spawn_timer = 0.5
        self.pod_timer = random.uniform(6, 16) if w >= 2 and random.random() < 0.35 else None
        self.state = "intro"
        self.timer = 2.5
        self.sfx.play("siren")

    def begin_play(self):
        self.state = "play"
        if self.boss_kind:
            scale = 1 + T["boss_hp_growth"] * ((self.wave - 1) // 15)
            self.boss = Boss(self.boss_kind, scale)
            self.msg = ("WARNING - " + BOSS_NAMES[self.boss_kind], RED, 3.0)
            self.sfx.play("boss")

    def open_shop(self, msg=""):
        self.state = "shop"
        self.timer = T["shop_time"]
        self.shop_msg = msg
        self.shop_hover = -1
        self.flyers, self.chaff, self.bonus_items, self.warheads = [], [], [], []

    def leave_shop(self):
        if not any(self.domes) and self.spare == 0:
            self.game_over()
            return
        if self.retry:
            self.retry = False
        else:
            self.wave += 1
        self.start_wave()

    def add_score(self, n):
        self.score += n
        while self.score >= self.next_bonus:
            self.next_bonus += T["bonus_dome_every"]
            if self.spare < T["spare_max"]:
                self.spare += 1
                self.sfx.play("dome")
        if not self.test_run:
            self.hi = max(self.hi, self.score)

    def add_credits(self, n):
        self.credits += n
        self.wave_credits += n

    def reward(self, kind):
        s, c = KILL_VALUE.get(kind, (0, 0))
        self.add_score(s * multiplier(self.wave))
        self.add_credits(c)

    def popup(self, x, y, text, col=GOLD):
        self.popups.append([x, y, text, col, 1.3])

    def begin_tally(self):
        self.state = "tally"
        self.flyers, self.chaff = [], []
        self.tally_steps = []
        for ti in range(3):
            for _ in range(self.ammo[ti] if self.turret_alive[ti] else 0):
                self.tally_steps.append(("ammo", ti))
        for di in range(6):
            if self.domes[di]:
                self.tally_steps.append(("dome", di))
        if not self.lost_this_wave and not self.failed and any(self.domes):
            self.tally_steps.append(("perfect", 0))
        self.tally_ammo = 0
        self.tally_domes = 0
        self.tally_perfect = False
        self.tally_timer = 0.6
        self.tally_done_wait = 1.8

    def update_tally(self, dt):
        mult = multiplier(self.wave)
        if self.tally_steps:
            self.tally_timer -= dt
            if self.tally_timer <= 0:
                kind, i = self.tally_steps.pop(0)
                if kind == "ammo":
                    self.ammo[i] -= 1
                    self.tally_ammo += 1
                    self.add_score(5 * mult)
                    if self.tally_ammo % T["missiles_per_credit"] == 0:
                        self.add_credits(1)
                    self.tally_timer = 0.05
                    self.sfx.play("tick")
                elif kind == "dome":
                    self.tally_domes += 1
                    self.add_score(100 * mult)
                    self.add_credits(T["colony_credits"])
                    self.tally_timer = 0.3
                    self.sfx.play("dome")
                else:
                    self.tally_perfect = True
                    self.add_credits(T["perfect_credits"])
                    self.tally_timer = 0.5
                    self.sfx.play("coin")
            return
        self.tally_done_wait -= dt
        if self.tally_done_wait > 0:
            return
        if self.boss_beaten and not self.failed:
            self.start_bonus()
            return
        if not any(self.domes) and self.spare == 0:
            if self.credits < self.colony_price:
                self.game_over()
                return
            self.open_shop("LAST CHANCE - REBUILD A COLONY")
            return
        self.open_shop()

    def fail_wave(self):
        self.failed = True
        self.retry = self.boss is not None
        self.msg = ("ALL COLONIES LOST", RED, 4.0)
        self.warheads, self.flyers, self.chaff = [], [], []
        self.interceptors, self.lasers, self.quakes = [], [], []
        self.spawn_queue = []
        self.boss = None
        self.sfx.play("big")
        if self.spare == 0 and self.credits < self.colony_price:
            self.game_over()
            return
        self.begin_tally()

    def game_over(self):
        self.state = "gameover"
        self.timer = 8.0
        self.paused = False
        if not self.test_run:
            save_hi(self.hi)
        self.explode(W // 2, GROUND_Y - 120, 160, harmful=False)
        self.sfx.play("big")
        self.sfx.play("over")

    def back_to_title(self):
        if not self.test_run:
            save_hi(self.hi)
        pygame.mixer.stop()
        self.paused = False
        self.state = "title"

    def start_bonus(self):
        self.bonus_kind = "supply" if (self.wave // 5) % 2 == 1 else "meteor"
        self.reset_world()
        self.wave_credits = 0
        self.bonus_count = 0
        self.meteor_chain = 0
        self.last_meteor = -9.0
        self.bonus_spawn = 0.3
        self.state = "bonus_intro"
        self.timer = 2.5
        self.sfx.play("siren")

    # ----- actions ----------------------------------------------------------
    def fire(self, ti, tx, ty, by_player=True):
        if self.state not in ("play", "bonus"):
            return False
        if not self.turret_alive[ti] or self.ammo[ti] <= 0:
            if by_player:
                self.sfx.play("empty")
            return False
        ty = min(ty, TURRET_Y - 18)
        if self.state == "play":
            self.ammo[ti] -= 1
        self.interceptors.append(Interceptor(TURRET_X[ti], TURRET_Y - 8, tx, ty,
                                             self.missile_speed(ti), self.blast_radius, by_player))
        if by_player:
            self.stats["shots"] += 1
        self.sfx.play("launch")
        return True

    def fire_nearest(self, tx, ty):
        options = [i for i in range(3) if self.turret_alive[i] and self.ammo[i] > 0]
        if not options:
            self.sfx.play("empty")
            return False
        return self.fire(min(options, key=lambda i: abs(TURRET_X[i] - tx)), tx, ty)

    def fire_laser(self, tx, ty):
        if (self.state not in ("play", "bonus") or self.laser_level == 0
                or self.laser_cd > 0 or self.laser_lock > 0):
            return False
        spreads = [0.0] if self.laser_level < 4 else [-T["twin_spread"], T["twin_spread"]]
        hits = T["pierce_hits"] if self.laser_level >= 3 else 1
        for s in spreads:
            self.lasers.append(Laser(tx, ty, s, hits))
        self.stats["shots"] += len(spreads)
        self.laser_cd = T["laser_gap"]
        self.laser_glow = 0.12
        self.laser_heat += T["heat_per_shot_cooled"] if self.laser_level >= 2 else T["heat_per_shot"]
        if self.laser_heat >= 1.0:
            self.laser_heat = 1.0
            self.laser_lock = T["overheat_lock"]
            self.popup(LASER_X, LASER_Y - 20, "OVERHEAT", RED)
            self.sfx.play("overheat")
        self.sfx.play("laser")
        return True

    def quake(self, tx, ty):
        if self.state not in ("play", "bonus") or self.quake_charges <= 0:
            return False
        self.quake_charges -= 1
        self.quakes.append({"x": tx, "y": min(ty, GROUND_Y - 40), "fuse": T["quake_fuse"], "age": 0.0})
        self.sfx.play("arm")
        return True

    def pick_target(self):
        alive = [("dome", i) for i in range(6) if self.domes[i]]
        if alive and random.random() < 0.7:
            return random.choice(alive)
        if random.random() < 0.6:
            return ("turret", random.randrange(3))
        return ("dome", random.randrange(6))

    def spawn(self, kind):
        sp = self.enemy_speed
        w = self.wave
        hb = self.hp_bonus
        if kind == "saucer":
            self.flyers.append(Flyer("saucer", 40 + 3 * w, 1, random.uniform(110, 190)))
            self.sfx.play("saucer")
        elif kind == "bomber":
            self.flyers.append(Flyer("bomber", min(90, 34 + 2 * w), T["hp_bomber"] + hb, random.uniform(195, 225)))
            self.sfx.play("saucer")
        elif kind == "jammer":
            self.flyers.append(Flyer("jammer", min(80, 30 + 2 * w), T["hp_jammer"] + hb, random.uniform(55, 95)))
        elif kind == "dodger":
            self.warheads.append(Warhead(random.uniform(40, W - 40), -5, self.pick_target(), sp * 1.1, "dodger"))
        elif kind == "armored":
            self.warheads.append(Warhead(random.uniform(20, W - 20), -5, self.pick_target(), sp * 0.8,
                                         "armored", hp=T["hp_armored"] + hb))
        elif kind == "stealth":
            self.warheads.append(Warhead(random.uniform(20, W - 20), -5, self.pick_target(), sp, "stealth"))
        elif kind == "cluster":
            self.warheads.append(Warhead(random.uniform(40, W - 40), -5, self.pick_target(), sp * 0.9,
                                         "cluster", split_y=random.uniform(150, 200)))
        elif kind == "hunter":
            sites = [RADAR_SITES[k] for k in range(2) if self.radar_working(k)]
            target = ("dome", random.choice(sites)) if sites else self.pick_target()
            self.warheads.append(Warhead(random.uniform(20, W - 20), -5, target, min(150, sp * 1.6), "hunter"))
        else:
            split = random.uniform(90, 200) if random.random() < self.split_chance else None
            self.warheads.append(Warhead(random.uniform(10, W - 10), -5, self.pick_target(), sp, "streak", split))

    def explode(self, x, y, radius=28, harmful=True, root=None, by_player=False):
        self.blasts.append(Blast(x, y, radius, harmful, root, by_player))
        for _ in range(8):
            a = random.uniform(0, math.tau)
            v = random.uniform(30, 90)
            self.debris.append([x, y, math.cos(a) * v, math.sin(a) * v, 0.6])

    def spark(self, x, y):
        for _ in range(5):
            a = random.uniform(0, math.tau)
            v = random.uniform(30, 80)
            self.debris.append([x, y, math.cos(a) * v, math.sin(a) * v, 0.3])
        if self.t - self.clank_t > 0.08:
            self.clank_t = self.t
            self.sfx.play("clank")

    def zap(self, x, y):
        for _ in range(10):
            a = random.uniform(0, math.tau)
            v = random.uniform(40, 120)
            self.debris.append([x, y, math.cos(a) * v, math.sin(a) * v, 0.45])
        self.sfx.play("zap")

    # ----- damage -----------------------------------------------------------
    def blast_damage(self, o, harmful, pad=0.0):
        dmg, src = 0, None
        for b in harmful:
            if o.uid in b.hit:
                continue
            if math.hypot(o.x - b.x, o.y - b.y) < b.r + pad:
                b.hit.add(o.uid)
                dmg += T["blast_damage"]
                src = b
        return dmg, src

    def count_kill(self, root):
        root.kills += 1
        if root.by_player and not root.counted:
            root.counted = True
            self.stats["hits"] += 1
        k = root.kills
        self.stats["best_chain"] = max(self.stats["best_chain"], k)
        if k >= 3:
            gain = T["chain_credits"] if k == 3 else T["chain_extra_credits"]
            self.add_credits(gain)
            self.popup(root.x, root.y - 30, "CHAIN x%d +$%d" % (k, gain), (150, 255, 180))

    def hurt(self, o, dmg, src=None, by_laser=False):
        if o.dead:
            return False
        o.hp -= dmg
        o.flash = 0.08
        o.bar = 1.5
        if o.hp > 0:
            self.spark(o.x, o.y)
            return False
        o.dead = True
        self.reward(o.kind)
        if by_laser:
            self.zap(o.x, o.y)
        else:
            self.explode(o.x, o.y, 32 if isinstance(o, Flyer) else 28, True, src.root if src else None)
            self.sfx.play("kill")
        if src is not None:
            self.count_kill(src.root)
        if o.kind in ("pod", "cargo"):
            self.popup(o.x, o.y - 12, "+$%d" % KILL_VALUE[o.kind][1])
            self.sfx.play("coin")
        if o.kind in ("cargo", "meteor"):
            self.bonus_count += 1
        if o.kind == "meteor":
            self.meteor_chain = self.meteor_chain + 1 if self.t - self.last_meteor < 0.8 else 1
            self.last_meteor = self.t
            if self.meteor_chain % 5 == 0:
                self.add_credits(3)
                self.popup(o.x, o.y - 12, "STREAK x%d +$3" % self.meteor_chain, (150, 255, 180))
        return True

    def damage_part(self, p, dmg, by_laser=False):
        b = self.boss
        if b is None or not p.alive:
            return
        if p.role == "core" and b.shielded:
            p.flash = 0.05
            if self.t - self.clank_t > 0.15:
                self.clank_t = self.t
                self.sfx.play("shield")
            return
        p.hp -= dmg
        p.flash = 0.08
        if b.beam_state == "charge":
            b.beam_dmg += dmg
        if p.hp > 0:
            if by_laser:
                self.spark(p.x, p.y)
            return
        p.alive = False
        self.explode(p.x, p.y, 24, harmful=False)
        self.add_score(T["boss_part_score"] * multiplier(self.wave))
        self.sfx.play("boom")
        if p.role == "blob" and p.gen < 2:
            g = p.gen + 1
            for s in (-1, 1):
                c = Part("blob", 0, 0, (14, 10, 7)[g], round(T["hp_hive"][g] * b.scale))
                c.gen = g
                c.x, c.y = p.x + s * 10, p.y
                c.vx, c.vy = s * random.uniform(40, 70), random.uniform(-30, 30)
                c.drop = random.uniform(1.0, 2.0)
                b.parts.append(c)
        if p.role == "gen" and not b.shielded:
            self.msg = ("SHIELD DOWN - HIT THE CORE", (120, 255, 200), 3.0)
        if b.dead:
            self.boss_defeated()

    def boss_defeated(self):
        b = self.boss
        self.boss = None
        self.boss_beaten = True
        self.stats["bosses"] += 1
        self.add_score(T["boss_score"] * multiplier(self.wave))
        self.add_credits(T["boss_credits"])
        bonus = ""
        if self.quake_charges < T["quake_max"]:
            self.quake_charges += 1
            bonus = " + QUAKE"
        for _ in range(5):
            self.explode(b.x + random.uniform(-45, 45), b.y + random.uniform(-12, 12), random.uniform(20, 36), harmful=False)
        self.shake = 0.8
        self.sfx.play("big")
        self.msg = ("%s DESTROYED  +$%d%s" % (BOSS_NAMES[b.kind], T["boss_credits"], bonus), GOLD, 4.0)

    # ----- update -----------------------------------------------------------
    def update(self, dt):
        self.t += dt
        self.shake = max(0.0, self.shake - dt)
        for d in self.debris:
            d[0] += d[2] * dt
            d[1] += d[3] * dt
            d[3] += 120 * dt
            d[4] -= dt
        self.debris = [d for d in self.debris if d[4] > 0]
        self.sweep = (self.sweep + dt * 3.2) % math.tau
        for p in self.popups:
            p[1] -= 18 * dt
            p[4] -= dt
        self.popups = [p for p in self.popups if p[4] > 0]
        if self.msg:
            self.msg = (self.msg[0], self.msg[1], self.msg[2] - dt)
            if self.msg[2] <= 0:
                self.msg = None
        if self.paused or self.state == "title":
            return
        if self.state == "intro":
            self.timer -= dt
            if self.timer <= 0:
                self.begin_play()
        elif self.state == "play":
            self.update_play(dt)
        elif self.state == "tally":
            self.update_blasts(dt)
            self.update_tally(dt)
        elif self.state == "shop":
            self.timer -= dt
            if self.timer <= 0:
                self.leave_shop()
        elif self.state == "bonus_intro":
            self.timer -= dt
            if self.timer <= 0:
                self.state = "bonus"
                self.timer = T["bonus_time"]
        elif self.state == "bonus":
            self.update_bonus(dt)
        elif self.state == "bonus_tally":
            self.timer -= dt
            if self.timer <= 0:
                self.open_shop()
        elif self.state == "gameover":
            self.update_blasts(dt)
            self.timer -= dt
            if self.timer <= 0:
                self.back_to_title()

    def update_blasts(self, dt):
        for b in self.blasts:
            b.t += dt
        self.blasts = [b for b in self.blasts if not b.done]

    def update_weapons(self, dt):
        self.laser_cd = max(0.0, self.laser_cd - dt)
        self.laser_glow = max(0.0, self.laser_glow - dt)
        self.laser_lock = max(0.0, self.laser_lock - dt)
        cool = T["cool_rate_cooled"] if self.laser_level >= 2 else T["cool_rate"]
        self.laser_heat = max(0.0, self.laser_heat - cool * dt)
        if not self.paused and pygame.mouse.get_pressed()[2]:
            self.fire_laser(*pygame.mouse.get_pos())
        self.update_lasers(dt)
        for m in self.interceptors[:]:
            step = min(dt, m.left)
            m.x += m.vx * step
            m.y += m.vy * step
            m.left -= dt
            if m.left <= 0:
                self.interceptors.remove(m)
                self.explode(m.tx, m.ty, m.radius, True, None, m.by_player)
                self.sfx.play("boom")
        self.update_quakes(dt)
        self.update_blasts(dt)
        return [b for b in self.blasts if b.harmful and b.r > 1]

    def update_play(self, dt):
        if self.spawn_queue:
            self.spawn_timer -= dt
            if self.spawn_timer <= 0:
                for _ in range(random.randint(1, min(4, 1 + self.wave // 2))):
                    if self.spawn_queue:
                        self.spawn(self.spawn_queue.pop(0))
                self.spawn_timer = max(1.0, 3.2 - 0.15 * self.wave) * random.uniform(0.7, 1.3)
        if self.pod_timer is not None:
            self.pod_timer -= dt
            if self.pod_timer <= 0:
                self.pod_timer = None
                self.flyers.append(Flyer("pod", 32, 1, random.uniform(85, 110)))
                self.msg = ("SUPPLY POD - SHOOT IT FOR CREDITS", GOLD, 2.5)

        harmful = self.update_weapons(dt)
        self.update_radar(dt)
        self.update_flyers(dt, harmful)
        self.update_chaff(dt, harmful)
        self.update_boss(dt, harmful)
        self.update_warheads(dt, harmful)

        if not any(self.domes):
            self.fail_wave()
            return
        if (not self.spawn_queue and not self.warheads and self.boss is None
                and not any(f.kind != "pod" for f in self.flyers)
                and not self.interceptors and not self.blasts and not self.lasers and not self.quakes):
            self.begin_tally()

    def update_warheads(self, dt, harmful):
        new = []
        for wh in self.warheads:
            if wh.dead:
                continue
            wh.flash = max(0.0, wh.flash - dt)
            wh.bar = max(0.0, wh.bar - dt)
            speed = wh.speed
            hx, hy = wh.heading()
            if wh.kind == "dodger":
                for b in harmful:
                    dx, dy = wh.x - b.x, wh.y - b.y
                    dist = math.hypot(dx, dy)
                    if b.r + 30 > dist > 0:
                        wh.x += (1 if dx >= 0 else -1) * speed * 1.4 * dt
                        break
                wh.x = max(5, min(W - 5, wh.x))
            wh.x += hx * speed * dt
            wh.y += hy * speed * dt

            if wh.split_y and wh.y >= wh.split_y:
                wh.split_y = None
                if wh.kind == "cluster":
                    wh.dead = True
                    for _ in range(5):
                        new.append(Warhead(wh.x, wh.y, self.pick_target(), wh.speed * 1.1))
                    for _ in range(12):
                        a = random.uniform(0, math.tau)
                        self.debris.append([wh.x, wh.y, math.cos(a) * 60, math.sin(a) * 60, 0.4])
                    continue
                for _ in range(random.randint(1, 2)):
                    new.append(Warhead(wh.x, wh.y, self.pick_target(), wh.speed))

            dmg, src = self.blast_damage(wh, harmful)
            if dmg and self.hurt(wh, dmg, src):
                continue
            if math.hypot(wh.tx - wh.x, wh.ty - wh.y) < max(3, speed * dt):
                wh.dead = True
                self.impact(wh.target)
        self.warheads = [w for w in self.warheads if not w.dead] + new

    def update_flyers(self, dt, harmful):
        for f in self.flyers:
            f.t += dt
            f.x += f.dir * f.speed * dt
            f.flash = max(0.0, f.flash - dt)
            f.bar = max(0.0, f.bar - dt)
            on_screen = 20 < f.x < W - 20
            if f.kind != "pod":
                f.drop -= dt
            if f.drop <= 0 and on_screen:
                if f.kind == "saucer":
                    f.drop = random.uniform(1.2, 2.5)
                    self.warheads.append(Warhead(f.x, f.y + 4, self.pick_target(), self.enemy_speed))
                elif f.kind == "bomber":
                    f.drop = random.uniform(0.9, 1.6)
                    self.warheads.append(Warhead(f.x, f.y + 4, self.pick_target(), self.enemy_speed * 1.2))
                elif f.kind == "jammer":
                    f.drop = random.uniform(2.0, 3.0)
                    self.chaff.append(Chaff(f.x, f.y + 6))
            if f.x < -40 or f.x > W + 40:
                f.dead = True
                continue
            dmg, src = self.blast_damage(f, harmful, 6)
            if dmg:
                self.hurt(f, dmg, src)
        self.flyers = [f for f in self.flyers if not f.dead]

    def update_chaff(self, dt, harmful):
        for c in self.chaff:
            c.y += c.vy * dt
            c.x += math.sin(self.t * 2 + c.uid) * 6 * dt
            c.life -= dt
            if c.life <= 0 or any(math.hypot(c.x - b.x, c.y - b.y) < b.r + 4 for b in harmful):
                c.dead = True
        self.chaff = [c for c in self.chaff if not c.dead]

    def update_boss(self, dt, harmful):
        b = self.boss
        if b is None:
            return
        b.t += dt
        if b.kind in ("carrier", "platform"):
            speed, edge = (22, 70) if b.kind == "carrier" else (15, 100)
            b.x += b.dir * speed * dt
            if b.x < edge or b.x > W - edge:
                b.dir = -b.dir
                b.x = max(edge, min(W - edge, b.x))
            b.place()
        alive = [p for p in b.parts if p.alive]

        if b.kind == "carrier":
            b.launch -= dt
            if b.launch <= 0:
                b.launch = 7.0
                f = Flyer("saucer", 40 + 3 * self.wave, 1, random.uniform(145, 190))
                f.x = b.x
                self.flyers.append(f)
                self.sfx.play("saucer")
            b.drop -= dt
            if b.drop <= 0 and alive:
                b.drop = 2.2 * random.uniform(0.8, 1.2)
                p = random.choice(alive)
                self.warheads.append(Warhead(p.x, p.y + 6, self.pick_target(), self.enemy_speed))
        elif b.kind == "platform":
            b.drop -= dt
            if b.drop <= 0 and alive:
                b.drop = 2.4 * random.uniform(0.8, 1.2)
                p = random.choice(alive)
                self.warheads.append(Warhead(p.x, p.y + 6, self.pick_target(), self.enemy_speed))
            if b.beam_state is None:
                b.beam_cd -= dt
                standing = [i for i in range(6) if self.domes[i]]
                if b.beam_cd <= 0 and standing:
                    b.beam_state, b.beam_t, b.beam_dmg = "charge", 1.4, 0
                    b.beam_target = random.choice(standing)
                    self.sfx.play("beam")
            elif b.beam_state == "charge":
                b.beam_t -= dt
                if b.beam_dmg >= T["beam_disrupt"]:
                    b.beam_state, b.beam_cd = None, T["beam_gap"]
                    self.popup(b.x, b.y + 20, "BEAM DISRUPTED", (120, 255, 200))
                elif b.beam_t <= 0:
                    b.beam_state, b.beam_t = "fire", 0.3
                    self.shake = 0.3
                    self.impact(("dome", b.beam_target))
            elif b.beam_state == "fire":
                b.beam_t -= dt
                if b.beam_t <= 0:
                    b.beam_state, b.beam_cd = None, T["beam_gap"]
        else:
            for p in alive:
                p.x += p.vx * dt
                p.y += p.vy * dt
                if p.x < 20 or p.x > W - 20:
                    p.vx = -p.vx
                    p.x = max(20, min(W - 20, p.x))
                if p.y < 90 or p.y > 175:
                    p.vy = -p.vy
                    p.y = max(90, min(175, p.y))
                if random.random() < dt * 0.6:
                    p.vx = random.choice((-1, 1)) * random.uniform(25, 65)
                    p.vy = random.uniform(-25, 25)
                p.drop -= dt
                if p.drop <= 0:
                    p.drop = (3.0, 2.6, 2.2)[p.gen] * random.uniform(0.8, 1.2)
                    self.warheads.append(Warhead(p.x, p.y + p.r, self.pick_target(), self.enemy_speed))

        for p in list(b.parts):
            if not p.alive:
                continue
            p.flash = max(0.0, p.flash - dt)
            dmg, _ = self.blast_damage(p, harmful, p.r * 0.6)
            if dmg:
                self.damage_part(p, dmg)
            if self.boss is None:
                return

    def update_quakes(self, dt):
        for q in self.quakes:
            if q["fuse"] > 0:
                q["fuse"] -= dt
                if q["fuse"] <= 0:
                    self.detonate_quake(q)
            else:
                q["age"] += dt
        self.quakes = [q for q in self.quakes if q["age"] < 0.7]

    def detonate_quake(self, q):
        x, y, R = q["x"], q["y"], T["quake_radius"]
        self.shake = 0.6
        self.sfx.play("quake")
        for o in self.warheads + self.flyers + self.bonus_items:
            if not o.dead and math.hypot(o.x - x, o.y - y) < R:
                self.hurt(o, 999)
        self.chaff = [c for c in self.chaff if math.hypot(c.x - x, c.y - y) >= R]
        if self.boss:
            for p in list(self.boss.parts):
                if self.boss is None:
                    break
                if p.alive and math.hypot(p.x - x, p.y - y) < R + p.r:
                    self.damage_part(p, T["quake_damage_boss"])

    def laser_target(self, b):
        for wh in self.warheads:
            if not wh.dead and wh.uid not in b.hit and abs(wh.x - b.x) < 6 and abs(wh.y - b.y) < 6:
                return wh
        for f in self.flyers:
            sw, sh = Flyer.SIZE[f.kind]
            if not f.dead and f.uid not in b.hit and abs(f.x - b.x) < sw and abs(f.y - b.y) < sh:
                return f
        for it in self.bonus_items:
            if not it.dead and it.uid not in b.hit and abs(it.x - b.x) < 7 and abs(it.y - b.y) < 7:
                return it
        if self.boss:
            for p in self.boss.parts:
                if p.alive and p.uid not in b.hit and math.hypot(p.x - b.x, p.y - b.y) < p.r + 2:
                    return p
        return None

    def update_lasers(self, dt):
        dist = LASER_SPEED * dt
        steps = max(1, int(dist / 6))
        for b in self.lasers:
            for _ in range(steps):
                b.x += b.dx * dist / steps
                b.y += b.dy * dist / steps
                if b.x < -10 or b.x > W + 10 or b.y < -10:
                    b.dead = True
                    break
                target = self.laser_target(b)
                if target is None:
                    continue
                b.hit.add(target.uid)
                if not b.counted:
                    b.counted = True
                    self.stats["hits"] += 1
                if isinstance(target, Part):
                    blocked = target.role == "core" and self.boss.shielded
                    self.damage_part(target, T["laser_damage"], by_laser=True)
                    if blocked:
                        b.hits = 0
                else:
                    self.hurt(target, T["laser_damage"], by_laser=True)
                b.hits -= 1
                if b.hits <= 0:
                    b.dead = True
                    break
        self.lasers = [b for b in self.lasers if not b.dead]
        self.warheads = [w for w in self.warheads if not w.dead]
        self.flyers = [f for f in self.flyers if not f.dead]
        self.bonus_items = [i for i in self.bonus_items if not i.dead]

    def update_bonus(self, dt):
        self.timer -= dt
        if self.timer > 0:
            self.bonus_spawn -= dt
            if self.bonus_spawn <= 0:
                if self.bonus_kind == "supply":
                    self.bonus_items.append(BonusItem("cargo", random.uniform(25, W - 25), -8,
                                                      0.0, random.uniform(30, 50)))
                    self.bonus_spawn = random.uniform(0.6, 1.1)
                else:
                    self.bonus_items.append(BonusItem("meteor", random.uniform(-30, W + 30), -6,
                                                      random.uniform(-70, 70), random.uniform(90, 140)))
                    self.bonus_spawn = random.uniform(0.28, 0.5)
        harmful = self.update_weapons(dt)
        for it in self.bonus_items:
            it.y += it.vy * dt
            it.x += it.vx * dt
            if it.kind == "cargo":
                it.x += math.sin(self.t * 2 + it.uid) * 12 * dt
            if it.y > GROUND_Y - 4 or it.x < -50 or it.x > W + 50:
                it.dead = True
                continue
            dmg, src = self.blast_damage(it, harmful, 3)
            if dmg:
                self.hurt(it, dmg, src)
        self.bonus_items = [i for i in self.bonus_items if not i.dead]
        if self.timer <= 0 and not self.interceptors and not self.lasers and not self.quakes:
            self.bonus_items = []
            self.state = "bonus_tally"
            self.timer = 3.0
            self.sfx.play("dome")

    # ----- radar ------------------------------------------------------------
    @staticmethod
    def velocity(o):
        if isinstance(o, Flyer):
            return o.dir * o.speed, 0.0
        if isinstance(o, Chaff):
            return 0.0, o.vy
        hx, hy = o.heading()
        return hx * o.speed, hy * o.speed

    @staticmethod
    def intercept_time(px, py, vx, vy, sx, sy, u):
        """Time for a missile of speed u from (sx,sy) to meet a target at (px,py) moving (vx,vy)."""
        dx, dy = px - sx, py - sy
        a = vx * vx + vy * vy - u * u
        b = 2 * (dx * vx + dy * vy)
        c = dx * dx + dy * dy
        if abs(a) < 1e-9:
            return -c / b if b < 0 else None
        disc = b * b - 4 * a * c
        if disc < 0:
            return None
        r = math.sqrt(disc)
        ts = [t for t in ((-b - r) / (2 * a), (-b + r) / (2 * a)) if t > 0]
        return min(ts) if ts else None

    def radar_threats(self):
        out = [w for w in self.warheads if w.kind != "stealth" and not w.dead]
        out += [f for f in self.flyers if f.kind != "pod" and not f.dead]
        out += self.chaff
        return out

    def update_radar(self, dt):
        for k in list(self.locks):
            self.locks[k] -= dt
            if self.locks[k] <= 0:
                del self.locks[k]
        working = [k for k in range(2) if self.radar_working(k)]
        if not working:
            return
        gap = T["radar_gap_fast"] if self.radar_level >= 2 else T["radar_gap"]
        err = T["radar_aim_error_sharp"] if self.radar_level >= 3 else T["radar_aim_error"]
        both = len(working) == 2
        for k in working:
            self.radar_cds[k] -= dt
            if self.radar_cds[k] > 0:
                continue
            if both:
                zone, turrets, g = ((W / 2 - 30, W), (1, 2), gap) if k == 0 else ((0, W / 2 + 30), (0, 1), gap)
            else:
                zone, turrets = (0, W), (0, 1, 2)
                g = gap * (T["radar_alone_slowdown"] if self.radars_owned == 2 else 1)
            if self.radar_shot(zone, turrets, err):
                self.radar_cds[k] = g

    def radar_shot(self, zone, turrets, err):
        threats = []
        for o in self.radar_threats():
            if o.uid in self.locks or not zone[0] <= o.x <= zone[1]:
                continue
            if isinstance(o, Flyer):
                if 15 < o.x < W - 15:
                    threats.append(o)
            elif 25 < o.y < TURRET_Y - 45:
                threats.append(o)
        threats.sort(key=lambda o: -o.y)            # closest to the ground first
        for o in threats:
            vx, vy = self.velocity(o)
            best = None
            for ti in turrets:
                if not self.turret_alive[ti] or self.ammo[ti] <= 0:
                    continue
                sx, sy = TURRET_X[ti], TURRET_Y - 8
                t = self.intercept_time(o.x, o.y, vx, vy, sx, sy, self.missile_speed(ti))
                if t is None:
                    continue
                lead = t + 0.15                       # the blast needs a moment to grow
                px, py = o.x + vx * lead, o.y + vy * lead
                if not (5 < px < W - 5 and 10 < py < TURRET_Y - 30):
                    continue
                if best is None or t < best[0]:
                    best = (t, ti, px, py)
            if best is None:
                continue
            t, ti, px, py = best
            covered = any(math.hypot(px - b.x, py - b.y) < b.max_r * 0.7 for b in self.blasts if b.harmful) or \
                any(math.hypot(px - m.tx, py - m.ty) < 22 for m in self.interceptors)
            if covered and getattr(o, "hp", 1) <= T["blast_damage"]:
                self.locks[o.uid] = 0.6
                continue
            self.fire(ti, px + random.gauss(0, err), py + random.gauss(0, err), by_player=False)
            self.locks[o.uid] = t + 1.0
            return True
        return False

    def impact(self, target):
        kind, i = target
        x, y = target_pos(target)
        self.shake = 0.35
        if kind == "dome":
            if self.domes[i] and self.armor[i]:
                self.armor[i] = False
                self.explode(x, y - 8, 16, harmful=False)
                self.popup(x, y - 26, "ARMOR HIT", (120, 220, 255))
                self.sfx.play("shield")
                return
            self.explode(x, y, 22, harmful=False)
            self.sfx.play("big")
            if self.domes[i]:
                self.lost_this_wave = True
                for k, site in enumerate(RADAR_SITES):
                    if site == i and k < self.radars_owned and self.radar_ok[k]:
                        self.radar_ok[k] = False
                        name = "RADAR" if self.radars_owned == 1 else ("RIGHT RADAR" if k == 0 else "LEFT RADAR")
                        self.msg = (name + " DESTROYED", RED, 4.0)
                        self.locks = {}
                        self.sfx.play("radar_down")
            self.domes[i] = False
        else:
            self.explode(x, y, 22, harmful=False)
            self.sfx.play("big")
            self.turret_alive[i] = False
            self.ammo[i] = 0

    # ----- armory -----------------------------------------------------------
    def shop_items(self):
        after = self.wave
        items = []

        def add(iid, name, desc, price, unlock, lvl=0, mx=0, maxed=False, need=None, max_note="MAX"):
            if after < unlock:
                status, note = "locked", "AFTER WAVE %d" % unlock
            elif maxed:
                status, note = "max", max_note
            elif need:
                status, note = "none", need
            else:
                status, note = "buy", ""
            items.append({"id": iid, "name": name, "desc": desc, "price": price, "status": status,
                          "note": note, "lvl": lvl, "max": mx})

        L = self.laser_level
        li = min(L, 3)
        add("laser", ["LASER CANNON", "LASER COOLING", "PIERCING BEAM", "TWIN BEAM"][li],
            ["RIGHT BUTTON, OVERHEATS", "LESS HEAT, COOLS FASTER", "HITS 3 TARGETS IN A ROW", "TWO BEAMS PER SHOT"][li],
            PRICES["laser"][li], UNLOCK["laser"], L, 4, maxed=L >= 4)
        R = self.radar_level
        ri = min(R, 3)
        add("radar", ["RADAR", "FAST LOCK-ON", "SHARP AIM", "SECOND RADAR"][ri],
            ["FIRES YOUR CANNONS", "FIRES MORE OFTEN", "FEWER MISSES", "LEFT COLONY, SPLITS SKY"][ri],
            PRICES["radar"][ri], UNLOCK["radar"], R, 4, maxed=R >= 4)
        add("ammo", "EXTRA AMMO", "+%d MISSILES PER CANNON" % T["ammo_per_level"], PRICES["ammo"], UNLOCK["ammo"],
            self.ammo_level, 3, maxed=self.ammo_level >= 3)
        add("fast", "FAST MISSILES", "MISSILES FLY 30% FASTER", PRICES["fast"], UNLOCK["fast"],
            int(self.fast_missiles), 1, maxed=self.fast_missiles)
        add("big", "BIG BLAST", "30% WIDER EXPLOSIONS", PRICES["big"], UNLOCK["big"],
            int(self.big_blast), 1, maxed=self.big_blast)
        open_dome = any(self.domes[i] and not self.armor[i] for i in range(6))
        add("armor", "COLONY ARMOR", "SHIELD TAKES ONE HIT", PRICES["armor"], UNLOCK["armor"],
            need=None if open_dome else "ALL ARMORED")
        add("colony", "REBUILD COLONY", "RADAR COLONIES FIRST", self.colony_price, UNLOCK["colony"],
            need=None if not all(self.domes) else "ALL STANDING")
        broken = [k for k in range(self.radars_owned) if not self.radar_ok[k]]
        fixable = [k for k in broken if self.domes[RADAR_SITES[k]]]
        need = None if fixable else ("REBUILD COLONY" if broken else ("RADAR OK" if self.radars_owned else "NO RADAR"))
        add("repair", "REPAIR RADAR", "BRINGS A RADAR BACK", PRICES["repair"], UNLOCK["repair"], need=need)
        add("quake", "QUAKE CHARGE", "Q KEY, CLEARS AN AREA", PRICES["quake"], UNLOCK["quake"],
            self.quake_charges, T["quake_max"], maxed=self.quake_charges >= T["quake_max"], max_note="FULL")
        return items

    def buy(self, i):
        items = self.shop_items()
        if not 0 <= i < len(items):
            return False
        it = items[i]
        if it["status"] != "buy":
            self.sfx.play("empty")
            self.shop_msg = it["name"] + " - " + it["note"]
            return False
        if self.credits < it["price"]:
            self.sfx.play("empty")
            self.shop_msg = "NOT ENOUGH CREDITS"
            return False
        self.credits -= it["price"]
        iid = it["id"]
        order = [RADAR_SITES[k] for k in range(self.radars_owned)]
        order += [d for d in range(6) if d not in order]
        if iid == "laser":
            self.laser_level += 1
        elif iid == "radar":
            self.radar_level += 1
            if self.radar_level == 1:
                self.radar_ok[0] = True
            elif self.radar_level == 4:
                self.radar_ok[1] = True
        elif iid == "ammo":
            self.ammo_level += 1
            self.ammo = [self.max_ammo] * 3
        elif iid == "fast":
            self.fast_missiles = True
        elif iid == "big":
            self.big_blast = True
        elif iid == "armor":
            for d in order:
                if self.domes[d] and not self.armor[d]:
                    self.armor[d] = True
                    break
        elif iid == "colony":
            for d in order:
                if not self.domes[d]:
                    self.domes[d] = True
                    break
            self.colonies_bought += 1
        elif iid == "repair":
            for k in range(self.radars_owned):
                if not self.radar_ok[k] and self.domes[RADAR_SITES[k]]:
                    self.radar_ok[k] = True
                    break
        elif iid == "quake":
            self.quake_charges += 1
        self.sfx.play("buy")
        self.shop_msg = "BOUGHT " + it["name"]
        return True

    def shop_row_at(self, pos):
        x, y = pos
        if not 36 <= x <= W - 36:
            return -1
        for i in range(len(self.shop_items())):
            ry = 84 + i * 22
            if ry - 5 <= y < ry + 17:
                return i
        return -1

    # ----- input ------------------------------------------------------------
    def handle(self, ev):
        if ev.type == pygame.QUIT:
            self.quit()
        if ev.type == pygame.KEYDOWN:
            k = ev.key
            if k == pygame.K_F11 or (k in (pygame.K_RETURN, pygame.K_KP_ENTER) and ev.mod & pygame.KMOD_ALT):
                self.toggle_fullscreen()
                return
            if k == pygame.K_m:
                self.sfx.toggle()
                return
            if self.state == "title":
                if k in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE):
                    self.new_game(START_WAVES[self.start_choice])
                elif k == pygame.K_w:
                    self.start_choice = (self.start_choice + 1) % len(START_WAVES)
                elif k == pygame.K_ESCAPE:
                    self.quit()
                return
            if self.paused:
                if k in (pygame.K_ESCAPE, pygame.K_p):
                    self.paused = False
                elif k == pygame.K_x:
                    self.back_to_title()
                return
            if self.state == "gameover":
                if self.timer < 6.5 and k in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE, pygame.K_ESCAPE):
                    self.back_to_title()
                return
            if k in (pygame.K_ESCAPE, pygame.K_p):
                self.paused = True
                return
            if self.state == "shop":
                if pygame.K_1 <= k <= pygame.K_9:
                    self.buy(k - pygame.K_1)
                elif pygame.K_KP1 <= k <= pygame.K_KP9:
                    self.buy(k - pygame.K_KP1)
                elif k in (pygame.K_SPACE, pygame.K_RETURN, pygame.K_KP_ENTER):
                    self.leave_shop()
                return
            if self.state in ("play", "bonus"):
                mx, my = pygame.mouse.get_pos()
                if k in (pygame.K_a, pygame.K_s, pygame.K_d):
                    self.fire({pygame.K_a: 0, pygame.K_s: 1, pygame.K_d: 2}[k], mx, my)
                elif k == pygame.K_q:
                    self.quake(mx, my)
        elif ev.type == pygame.MOUSEBUTTONDOWN:
            if self.paused:
                return
            if self.state == "title":
                if ev.button == 1:
                    self.new_game(START_WAVES[self.start_choice])
                return
            if self.state == "shop":
                if ev.button == 1:
                    row = self.shop_row_at(ev.pos)
                    if row >= 0:
                        self.buy(row)
                return
            if self.state == "gameover":
                if ev.button == 1 and self.timer < 6.5:
                    self.back_to_title()
                return
            if self.state in ("play", "bonus"):
                if ev.button == 1:
                    self.fire_nearest(*ev.pos)
                elif ev.button == 3:
                    self.fire_laser(*ev.pos)
                elif ev.button == 2:
                    self.quake(*ev.pos)
        elif ev.type == pygame.MOUSEMOTION and self.state == "shop":
            self.shop_hover = self.shop_row_at(ev.pos)

    def quit(self):
        if not self.test_run:
            save_hi(self.hi)
        pygame.quit()
        sys.exit()

    # ----- drawing ----------------------------------------------------------
    def text(self, s, x, y, color, font=None, center=False, right=False):
        img = (font or self.font).render(s, False, color)
        r = img.get_rect()
        if center:
            r.midtop = (x, y)
        elif right:
            r.topright = (x, y)
        else:
            r.topleft = (x, y)
        self.view.blit(img, r)

    def shade(self, alpha=180):
        s = pygame.Surface((W, H), pygame.SRCALPHA)
        s.fill((0, 0, 12, alpha))
        self.view.blit(s, (0, 0))

    def draw(self):
        self.view = pygame.Surface((W, H))
        v = self.view
        pal_i = (self.wave - 1) // 2 % len(PALETTES) if self.state != "title" else int(self.t / 4) % len(PALETTES)
        pal = PALETTES[pal_i]
        if self.state == "gameover" and self.timer > 7.2 and int(self.t * 20) % 2 == 0:
            v.fill(WHITE)
        else:
            v.blit(self.sky(pal_i), (0, 0))
        for x, y, ph in self.stars:
            b = int(120 + 100 * math.sin(self.t * 2 + ph))
            v.set_at((x, y), (b, b, b))

        if self.state == "title":
            self.draw_ground(pal, title=True)
            self.draw_title(pal)
        else:
            self.draw_world(pal)
            self.draw_hud(pal)
            if self.state == "shop":
                self.draw_shop(pal)
        if self.paused:
            self.draw_pause()

        ox = oy = 0
        if self.shake > 0:
            ox, oy = random.randint(-3, 3), random.randint(-2, 2)
        self.screen.fill(BLACK)
        self.screen.blit(v, (ox, oy))

    def draw_ground(self, pal, title=False):
        v = self.view
        g = pal[2]
        pygame.draw.polygon(v, g, self.hills)
        pygame.draw.lines(v, [min(255, c + 60) for c in g], False, self.hills[1:-1], 2)
        for i, x in enumerate(DOME_X):
            alive = True if title else self.domes[i]
            self.draw_dome(x, alive, pal)
            if alive and not title and self.armor[i]:
                col = (120, 220, 255) if int(self.t * 2 + i) % 3 else (200, 245, 255)
                pygame.draw.circle(v, col, (x, GROUND_Y - 4), 15, 1, draw_top_left=True, draw_top_right=True)
        if title:
            return
        for k, site in enumerate(RADAR_SITES):
            if k >= self.radars_owned or not self.domes[site]:
                continue
            if self.radar_ok[k]:
                self.draw_radar_dish(DOME_X[site])
            else:
                x, y = DOME_X[site], GROUND_Y - 15
                pygame.draw.line(v, (110, 100, 100), (x, y), (x + 3, y - 6), 2)
                if int(self.t * 6) % 3 == 0:
                    v.set_at((x + 3, y - 7), (255, 160, 60))

    def draw_radar_dish(self, x):
        v = self.view
        y = GROUND_Y - 15
        pygame.draw.line(v, (170, 170, 190), (x, y), (x, y - 7), 2)
        c = math.cos(self.sweep)
        w = max(1, int(abs(c) * 8))
        face = (220, 230, 240) if c > 0 else (140, 150, 165)
        pygame.draw.ellipse(v, face, (x - w, y - 12, 2 * w + 1, 6))
        pygame.draw.line(v, (120, 130, 140), (x, y - 9), (x + int(c * 5), y - 13), 1)
        if int(self.t * 3) % 2 == 0:
            pygame.draw.rect(v, (255, 60, 60), (x - 1, y - 16, 2, 2))
        for k in range(2):
            r = int((self.t * 26 + k * 18) % 36) + 6
            col = (60, 220, 140) if r < 26 else (30, 110, 70)
            pygame.draw.arc(v, col, (x - r, y - 9 - r, 2 * r, 2 * r), math.pi * 0.25, math.pi * 0.75, 1)

    def draw_dome(self, x, alive, pal):
        v = self.view
        y = GROUND_Y
        if alive:
            pygame.draw.rect(v, (150, 150, 170), (x - 14, y - 4, 29, 6))
            pygame.draw.circle(v, (90, 200, 230), (x, y - 4), 11, draw_top_left=True, draw_top_right=True)
            pygame.draw.circle(v, (200, 245, 255), (x, y - 4), 11, 1, draw_top_left=True, draw_top_right=True)
            for wx, wy in ((-5, -7), (0, -10), (5, -7), (-2, -4), (3, -4)):
                on = int(self.t * 1.5 + x + wx) % 5 != 0
                v.set_at((x + wx, y + wy), pal[5] if on else (40, 60, 80))
                v.set_at((x + wx + 1, y + wy), pal[5] if on else (40, 60, 80))
        else:
            pygame.draw.polygon(v, (60, 50, 50), [(x - 13, y + 2), (x - 9, y - 4), (x - 4, y - 1),
                                                  (x + 1, y - 6), (x + 6, y - 2), (x + 11, y - 4), (x + 13, y + 2)])
            if int(self.t * 3 + x) % 4 == 0:
                v.set_at((x + random.randint(-6, 6), y - random.randint(4, 9)), (255, 140, 40))

    def draw_laser_tower(self, pal):
        v = self.view
        x, y = LASER_X, LASER_Y
        pygame.draw.polygon(v, (110, 110, 130), [(x - 2, y + 4), (x + 2, y + 4), (x + 6, TURRET_Y + 2), (x - 6, TURRET_Y + 2)])
        for yy in range(y + 9, TURRET_Y, 6):
            pygame.draw.line(v, (70, 70, 90), (x - 3, yy), (x + 3, yy + 4))
        mx, my = pygame.mouse.get_pos()
        a = max(-math.pi + 0.08, min(-0.08, math.atan2(my - y, mx - x)))
        pygame.draw.line(v, (200, 200, 220), (x, y), (x + math.cos(a) * 9, y + math.sin(a) * 9), 3)
        glow = LASER_COL if self.laser_glow > 0 else (150, 40, 120)
        if self.laser_lock > 0:
            glow = RED if int(self.t * 8) % 2 else (90, 20, 20)
        pygame.draw.circle(v, (170, 170, 190), (x, y), 5)
        pygame.draw.circle(v, glow, (x, y), 3)
        if self.laser_glow > 0:
            pygame.draw.circle(v, LASER_COL, (int(x + math.cos(a) * 10), int(y + math.sin(a) * 10)), 3)
        # heat bar
        x0, y0, w0 = 205, 350, 70
        pygame.draw.rect(v, (25, 25, 35), (x0 - 1, y0 - 1, w0 + 2, 6))
        k = self.laser_heat
        col = (90, 230, 120) if k < 0.6 else (255, 210, 80) if k < 0.85 else RED
        if self.laser_lock > 0:
            col = RED if int(self.t * 8) % 2 else (120, 30, 30)
        pygame.draw.rect(v, col, (x0, y0, int(w0 * k), 4))
        self.text("HEAT", x0 - 4, y0 - 5, (200, 200, 220), right=True)
        if self.laser_lock > 0:
            self.text("OVERHEAT", x0 + w0 + 4, y0 - 5, RED)

    def draw_turret(self, i, pal):
        v = self.view
        x, y = TURRET_X[i], TURRET_Y
        alive = self.turret_alive[i]
        base = (170, 170, 190) if alive else (70, 60, 60)
        pygame.draw.rect(v, base, (x - 9, y - 2, 19, 8), border_radius=2)
        if alive:
            mx, my = pygame.mouse.get_pos()
            a = math.atan2(my - (y - 4), mx - x)
            a = max(-math.pi + 0.2, min(-0.2, a))
            pygame.draw.line(v, pal[4], (x, y - 3), (x + math.cos(a) * 10, y - 3 + math.sin(a) * 10), 3)
            pygame.draw.circle(v, base, (x, y - 2), 5)
        if self.state in ("bonus", "bonus_intro", "bonus_tally"):
            if alive:
                self.text("INF", x, y + 9, pal[4], center=True)
            return
        n = self.ammo[i]
        for k in range(n):
            pygame.draw.rect(v, pal[4], (x - 13 + (k % 5) * 6, y + 9 + (k // 5) * 5, 3, 3))
        if self.state == "play":
            if not alive:
                self.text("DOWN", x, y + 10, RED, center=True)
            elif n == 0:
                self.text("OUT", x, y + 10, RED, center=True)

    def draw_warhead(self, wh, pal):
        v = self.view
        x, y = int(wh.x), int(wh.y)
        blink = int(self.t * 12) % 2
        if wh.kind == "stealth":
            if (int(self.t * 10) + wh.uid) % 6 == 0:
                pygame.draw.rect(v, (150, 150, 175), (x - 1, y - 1, 3, 3))
            return
        col = {"streak": pal[3], "dodger": pal[5], "armored": (230, 230, 240),
               "cluster": (255, 160, 60), "hunter": (255, 110, 40)}[wh.kind]
        pygame.draw.line(v, [c // 2 for c in col], (wh.ox, wh.oy), (wh.x, wh.y), 1)
        if wh.kind == "dodger":
            pts = [(x, y - 4), (x + 4, y), (x, y + 4), (x - 4, y)]
            pygame.draw.polygon(v, WHITE if int(self.t * 10) % 2 else col, pts)
        elif wh.kind == "armored":
            ratio = wh.hp / wh.max_hp
            body = (240, 240, 250) if ratio > 0.67 else (255, 215, 80) if ratio > 0.34 else (255, 70, 70)
            pygame.draw.rect(v, WHITE if wh.flash > 0 else body, (x - 2, y - 2, 5, 5))
            pygame.draw.rect(v, (90, 90, 110), (x - 2, y - 2, 5, 5), 1)
            n = max(0, wh.hp)
            sx = x - (n * 3 - 1) // 2
            for k in range(n):
                pygame.draw.rect(v, body, (sx + k * 3, y - 7, 2, 2))
        elif wh.kind == "cluster":
            pygame.draw.circle(v, WHITE if blink else col, (x, y), 3)
        elif wh.kind == "hunter":
            hx, hy = wh.heading()
            pts = [(x + hx * 6, y + hy * 6), (x - hx * 3 - hy * 3, y - hy * 3 + hx * 3), (x - hx * 3 + hy * 3, y - hy * 3 - hx * 3)]
            pygame.draw.polygon(v, WHITE if blink else col, pts)
        else:
            pygame.draw.rect(v, WHITE if blink else col, (x - 1, y - 1, 3, 3))

    def draw_bar(self, x, y, hp, mx, t):
        k = min(1.0, t / 0.5)
        if k <= 0 or hp >= mx:
            return
        ratio = max(0.0, hp / mx)
        col = (90, 230, 120) if ratio > 0.5 else (255, 210, 80) if ratio > 0.25 else RED
        pygame.draw.rect(self.view, fade((30, 30, 40), k), (x - 11, y, 22, 3))
        pygame.draw.rect(self.view, fade(col, k), (x - 10, y + 1, int(20 * ratio), 1))

    def draw_flyer(self, f):
        v = self.view
        x, y = int(f.x), int(f.y)
        hit = f.flash > 0
        if f.kind == "saucer":
            pygame.draw.ellipse(v, WHITE if hit else (180, 190, 210), (x - 11, y - 3, 23, 7))
            pygame.draw.ellipse(v, (120, 255, 200), (x - 5, y - 7, 11, 8))
            for k, lx in enumerate((-7, 0, 7)):
                on = (int(f.t * 8) + k) % 3 == 0
                v.set_at((x + lx, y + 1), (255, 80, 80) if on else (90, 30, 30))
        elif f.kind == "bomber":
            body = WHITE if hit else (125, 130, 150)
            pygame.draw.ellipse(v, body, (x - 15, y - 3, 31, 7))
            pygame.draw.polygon(v, (85, 90, 110), [(x - 3, y - 1), (x + 4, y - 1), (x - f.dir * 4, y - 9), (x - f.dir * 9, y - 9)])
            pygame.draw.polygon(v, (85, 90, 110), [(x - 3, y + 1), (x + 4, y + 1), (x - f.dir * 4, y + 9), (x - f.dir * 9, y + 9)])
            if int(f.t * 4) % 2 == 0:
                v.set_at((x + f.dir * 14, y), (255, 80, 80))
            self.draw_bar(x, y - 14, f.hp, f.max_hp, f.bar)
        elif f.kind == "jammer":
            body = WHITE if hit else (160, 100, 210)
            pygame.draw.ellipse(v, body, (x - 12, y - 3, 25, 7))
            pygame.draw.line(v, (200, 200, 220), (x, y - 3), (x, y - 9))
            pygame.draw.circle(v, (255, 120, 255) if int(f.t * 6) % 2 else (120, 60, 140), (x, y - 10), 2)
            for k in range(3):
                a = self.t * 5 + k * 2.1
                v.set_at((int(x + math.cos(a) * 9), int(y + math.sin(a) * 4)), (230, 230, 255))
            self.draw_bar(x, y - 16, f.hp, f.max_hp, f.bar)
        else:
            self.draw_crate(x, y, hit)

    def draw_crate(self, x, y, hit=False):
        v = self.view
        pygame.draw.arc(v, (235, 235, 245), (x - 8, y - 17, 16, 12), 0, math.pi, 2)
        pygame.draw.line(v, (200, 200, 210), (x - 7, y - 11), (x - 3, y - 4))
        pygame.draw.line(v, (200, 200, 210), (x + 7, y - 11), (x + 3, y - 4))
        pygame.draw.rect(v, WHITE if hit else (230, 185, 60), (x - 4, y - 4, 9, 8))
        pygame.draw.line(v, (140, 100, 30), (x - 4, y), (x + 4, y))

    def draw_boss(self):
        v = self.view
        b = self.boss
        if b.kind == "carrier":
            x, y = int(b.x), int(b.y)
            pygame.draw.ellipse(v, (90, 80, 120), (x - 48, y - 11, 97, 22))
            pygame.draw.ellipse(v, (150, 140, 190), (x - 48, y - 11, 97, 22), 1)
            pygame.draw.rect(v, (120, 110, 160), (x - 14, y - 16, 29, 7))
            for k in range(-36, 40, 12):
                on = (int(self.t * 6) + k) % 3 == 0
                v.set_at((x + k, y - 3), GOLD if on else (80, 70, 50))
        elif b.kind == "platform":
            x, y = int(b.x), int(b.y)
            pygame.draw.rect(v, (110, 110, 130), (x - 56, y - 2, 113, 6))
            for sx in (-1, 1):
                pygame.draw.rect(v, (50, 70, 140), (x + sx * 70 - 12, y - 7, 24, 16))
                pygame.draw.rect(v, (120, 150, 220), (x + sx * 70 - 12, y - 7, 24, 16), 1)
            if b.shielded:
                c = b.core()
                r = 15 + int(math.sin(self.t * 6) * 1.5)
                pygame.draw.circle(v, (120, 220, 255), (int(c.x), int(c.y)), r, 1)
            if b.beam_state:
                c = b.core()
                tx, ty = DOME_X[b.beam_target], GROUND_Y - 8
                if b.beam_state == "charge":
                    if int(self.t * 14) % 2 == 0:
                        pygame.draw.line(v, (255, 90, 90), (c.x, c.y), (tx, ty), 1)
                    gr = int(3 + (1.4 - b.beam_t) * 5)
                    pygame.draw.circle(v, (255, 120, 255), (int(c.x), int(c.y)), gr, 1)
                else:
                    pygame.draw.line(v, (255, 120, 255), (c.x, c.y), (tx, ty), 6)
                    pygame.draw.line(v, WHITE, (c.x, c.y), (tx, ty), 2)
        for p in b.parts:
            x, y = int(p.x), int(p.y)
            if not p.alive:
                if p.role != "blob":
                    pygame.draw.circle(v, (50, 40, 40), (x, y), p.r - 2)
                continue
            if p.role == "blob":
                pr = p.r + int(math.sin(self.t * 5 + p.uid) * 1.5)
                pygame.draw.circle(v, WHITE if p.flash > 0 else (120, 200, 60), (x, y), pr)
                pygame.draw.circle(v, (220, 255, 120), (x, y), pr, 1)
                for k in range(3):
                    a = self.t * 3 + k * 2.1 + p.uid
                    pygame.draw.rect(v, (40, 80, 20), (int(x + math.cos(a) * pr * 0.5), int(y + math.sin(a) * pr * 0.5), 2, 2))
            else:
                col = {"pod": (255, 90, 90), "gen": (90, 230, 255), "core": (255, 90, 230)}[p.role]
                pygame.draw.circle(v, WHITE if p.flash > 0 else col, (x, y), p.r)
                pygame.draw.circle(v, (40, 30, 50), (x, y), p.r, 1)
                ratio = max(0.0, p.hp / p.max_hp)
                pygame.draw.rect(v, (30, 30, 40), (x - 8, y + p.r + 3, 16, 3))
                pygame.draw.rect(v, (255, 210, 80), (x - 7, y + p.r + 4, int(14 * ratio), 1))

    def draw_world(self, pal):
        v = self.view
        for wh in self.warheads:
            self.draw_warhead(wh, pal)
        for c in self.chaff:
            for k in range(5):
                px = c.x + math.sin(self.t * 7 + k * 1.3 + c.uid) * 4
                py = c.y + math.cos(self.t * 5 + k) * 3
                g = 160 + int(90 * math.sin(self.t * 12 + k))
                v.set_at((int(px) % W, max(0, min(H - 1, int(py)))), (g, g, min(255, g + 30)))
        for m in self.interceptors:
            pygame.draw.line(v, pal[4], (m.sx, m.sy), (m.x, m.y), 1)
            pygame.draw.rect(v, WHITE, (int(m.x) - 1, int(m.y) - 1, 2, 2))
            tx, ty = int(m.tx), int(m.ty)
            pygame.draw.line(v, pal[4], (tx - 3, ty - 3), (tx + 3, ty + 3))
            pygame.draw.line(v, pal[4], (tx - 3, ty + 3), (tx + 3, ty - 3))
        for f in self.flyers:
            self.draw_flyer(f)
        for it in self.bonus_items:
            if it.kind == "cargo":
                self.draw_crate(int(it.x), int(it.y))
            else:
                pygame.draw.line(v, (255, 150, 60), (it.x - it.vx * 0.07, it.y - it.vy * 0.07), (it.x, it.y), 2)
                pygame.draw.circle(v, (170, 160, 150), (int(it.x), int(it.y)), 3)
        if self.boss:
            self.draw_boss()
        for k, b in enumerate(self.blasts):
            r = int(b.r)
            if r > 0:
                col = BLAST_COLS[(int(self.t * 30) + k) % len(BLAST_COLS)]
                if not b.harmful:
                    col = (255, 140 + (int(self.t * 40) % 2) * 80, 40)
                pygame.draw.circle(v, col, (int(b.x), int(b.y)), r)
        for q in self.quakes:
            x, y = int(q["x"]), int(q["y"])
            if q["fuse"] > 0:
                r = 4 + int(q["fuse"] / T["quake_fuse"] * 20)
                pygame.draw.circle(v, (255, 220, 120), (x, y), r, 1)
                pygame.draw.circle(v, RED if int(self.t * 16) % 2 else WHITE, (x, y), 3)
            else:
                k = min(1.0, q["age"] / 0.35)
                r = int(T["quake_radius"] * k)
                f = max(0.2, 1 - q["age"] / 0.7)
                if r > 2:
                    pygame.draw.circle(v, fade((255, 240, 200), f), (x, y), r, 3)
                    pygame.draw.circle(v, fade((255, 150, 60), f), (x, y), max(1, r - 8), 1)
        for d in self.debris:
            v.set_at((int(d[0]) % W, max(0, min(H - 1, int(d[1])))), pal[5])

        self.draw_ground(pal)
        if self.laser_level:
            self.draw_laser_tower(pal)
        for i in range(3):
            self.draw_turret(i, pal)
        for b in self.lasers:
            tail = (b.x - b.dx * 12, b.y - b.dy * 12)
            pygame.draw.line(v, (120, 20, 90), tail, (b.x, b.y), 3)
            pygame.draw.line(v, LASER_COL, tail, (b.x, b.y), 1)
            pygame.draw.rect(v, WHITE, (int(b.x), int(b.y), 2, 2))

        if self.state in ("play", "intro", "tally", "bonus", "bonus_intro", "bonus_tally") and not self.paused:
            mx, my = pygame.mouse.get_pos()
            pygame.draw.line(v, WHITE, (mx - 7, my), (mx - 3, my))
            pygame.draw.line(v, WHITE, (mx + 3, my), (mx + 7, my))
            pygame.draw.line(v, WHITE, (mx, my - 7), (mx, my - 3))
            pygame.draw.line(v, WHITE, (mx, my + 3), (mx, my + 7))
            v.set_at((mx, my), pal[3])

    def draw_hud(self, pal):
        v = self.view
        self.text("%d" % self.score, 10, 6, WHITE, self.font_mid)
        self.text("$ %d" % self.credits, 10, 26, GOLD)
        self.text("TEST RUN" if self.test_run else "HI %d" % self.hi, W // 2, 8, (200, 200, 220), center=True)
        self.text("WAVE %d" % self.wave, W - 10, 6, pal[5], right=True)
        self.text("x%d" % multiplier(self.wave), W - 10, 20, pal[5], right=True)
        for k in range(min(self.spare, 6)):
            pygame.draw.circle(v, (90, 200, 230), (14 + k * 12, 48), 4, draw_top_left=True, draw_top_right=True)
        for k in range(self.quake_charges):
            x, y = 14 + k * 12, 58
            pygame.draw.polygon(v, (255, 170, 60), [(x, y - 4), (x + 4, y), (x, y + 4), (x - 4, y)])
        if self.quake_charges:
            self.text("Q", 14 + self.quake_charges * 12, 52, (255, 170, 60))
        for k in range(self.radars_owned):
            self.draw_scope(k)
        if self.any_radar and self.state == "play":
            for o in self.radar_threats():
                if o.uid in self.locks:
                    x, y, r = int(o.x), int(o.y), 6
                    for sx in (-1, 1):
                        for sy in (-1, 1):
                            cx, cy2 = x + sx * r, y + sy * r
                            pygame.draw.line(v, (90, 255, 150), (cx, cy2), (cx - sx * 3, cy2))
                            pygame.draw.line(v, (90, 255, 150), (cx, cy2), (cx, cy2 - sy * 3))
        if self.boss:
            b = self.boss
            name = BOSS_NAMES[b.kind] + ("  - SHIELDED" if b.shielded else "")
            self.text(name, W // 2, 22, (255, 130, 130), center=True)
            x0 = W // 2 - 100
            pygame.draw.rect(v, (30, 25, 35), (x0 - 1, 36, 202, 6))
            ratio = max(0.0, b.total_hp() / b.max_hp)
            pygame.draw.rect(v, (255, 70, 90), (x0, 37, int(200 * ratio), 4))
        for p in self.popups:
            if p[4] > 0.3 or int(self.t * 10) % 2:
                self.text(p[2], int(p[0]), int(p[1]), p[3], center=True)
        if self.msg and self.state not in ("shop", "gameover") and int(self.t * 4) % 4 != 0:
            self.text(self.msg[0], W // 2, 64, self.msg[1], self.font_mid, center=True)

        cy = 120
        st = self.state
        if st == "intro":
            self.text("WAVE %d" % self.wave, W // 2, cy, WHITE, self.font_big, center=True)
            self.text("%d x POINTS" % multiplier(self.wave), W // 2, cy + 52, pal[5], self.font_mid, center=True)
            if int(self.t * 3) % 2 == 0:
                line = "BOSS WAVE - " + BOSS_NAMES[self.boss_kind] if self.boss_kind else "DEFEND THE COLONIES"
                self.text(line, W // 2, cy + 78, RED if self.boss_kind else pal[3], center=True)
        elif st == "tally":
            mult = multiplier(self.wave)
            self.text(("WAVE %d LOST" if self.failed else "WAVE %d CLEAR") % self.wave, W // 2, cy, WHITE, self.font_mid, center=True)
            self.text("AMMO BONUS   %3d x %d" % (self.tally_ammo, 5 * mult), W // 2, cy + 30, pal[4], center=True)
            self.text("COLONIES     %3d x %d" % (self.tally_domes, 100 * mult), W // 2, cy + 46, pal[4], center=True)
            if self.tally_perfect:
                self.text("PERFECT WAVE  +$%d" % T["perfect_credits"], W // 2, cy + 62, (150, 255, 180), center=True)
            self.text("CREDITS EARNED  +$%d" % self.wave_credits, W // 2, cy + 82, GOLD, center=True)
        elif st == "bonus_intro":
            self.text("BONUS STAGE", W // 2, cy, GOLD, self.font_big, center=True)
            line = "SUPPLY DROP - SHOOT THE CARGO" if self.bonus_kind == "supply" else "METEOR SHOWER - CHAIN YOUR HITS"
            self.text(line, W // 2, cy + 56, WHITE, self.font_mid, center=True)
            self.text("NO DANGER - UNLIMITED MISSILES", W // 2, cy + 82, pal[4], center=True)
        elif st == "bonus":
            self.text("BONUS  %d" % max(0, math.ceil(self.timer)), W // 2, 22, GOLD, self.font_mid, center=True)
            self.text("HITS %d   +$%d" % (self.bonus_count, self.wave_credits), W // 2, 42, WHITE, center=True)
        elif st == "bonus_tally":
            self.text("BONUS COMPLETE", W // 2, cy, GOLD, self.font_mid, center=True)
            self.text("HITS  %d" % self.bonus_count, W // 2, cy + 32, WHITE, center=True)
            self.text("CREDITS  +$%d" % self.wave_credits, W // 2, cy + 50, GOLD, center=True)
        elif st == "gameover" and self.timer < 7.2:
            self.text("COLONIES LOST", W // 2, cy - 20, RED, self.font_big, center=True)
            self.text("FINAL SCORE %d" % self.score, W // 2, cy + 34, WHITE, self.font_mid, center=True)
            s = self.stats
            acc = 100 * s["hits"] / s["shots"] if s["shots"] else 0
            self.text("WAVE %d    ACCURACY %d%%" % (self.wave, acc), W // 2, cy + 62, pal[4], center=True)
            self.text("BEST CHAIN %d    BOSSES %d" % (s["best_chain"], s["bosses"]), W // 2, cy + 78, pal[4], center=True)
            if self.timer < 6.5 and int(self.t * 2) % 2 == 0:
                self.text("CLICK TO CONTINUE", W // 2, cy + 104, WHITE, center=True)

    def draw_scope(self, k):
        v = self.view
        cx, cy, r = SCOPE_XS[k], SCOPE_Y, SCOPE_R
        working = self.radar_working(k)
        pygame.draw.circle(v, (0, 28, 12), (cx, cy), r)
        pygame.draw.circle(v, (40, 120, 70), (cx, cy), r, 1)
        label = "RADAR" if self.radars_owned == 1 else ("R-RADAR" if k == 0 else "L-RADAR")
        self.text(label, cx, cy + r + 2, (90, 200, 130) if working else RED, center=True)
        if not working:
            for _ in range(40):
                a = random.uniform(0, math.tau)
                d = random.uniform(0, r - 2)
                g = random.randint(40, 150)
                v.set_at((int(cx + math.cos(a) * d), int(cy + math.sin(a) * d)), (g, g, g))
            if int(self.t * 3) % 2 == 0:
                self.text("OFF", cx, cy - 6, RED, center=True)
            return
        pygame.draw.circle(v, (20, 80, 45), (cx, cy), r // 2, 1)
        pygame.draw.line(v, (20, 80, 45), (cx - r, cy), (cx + r, cy))
        pygame.draw.line(v, (20, 80, 45), (cx, cy - r), (cx, cy + r))
        ex, ey = cx + math.cos(self.sweep) * (r - 1), cy + math.sin(self.sweep) * (r - 1)
        pygame.draw.line(v, (90, 255, 150), (cx, cy), (ex, ey))
        for o in self.radar_threats():
            bx = (o.x - W / 2) / W * 2 * (r - 3)
            by = (o.y - GROUND_Y / 2) / GROUND_Y * 2 * (r - 3)
            d = math.hypot(bx, by)
            if d > r - 3:
                bx, by = bx / d * (r - 3), by / d * (r - 3)
            ang = math.atan2(by, bx) % math.tau
            age = (self.sweep - ang) % math.tau
            g = max(70, int(255 - age * 60))
            danger = isinstance(o, Flyer) or getattr(o, "kind", "") in ("dodger", "armored", "hunter", "cluster")
            col = (g, g // 3, g // 3) if danger else (g // 3, g, g // 2)
            pygame.draw.rect(v, col, (int(cx + bx) - 1, int(cy + by) - 1, 2, 2))

    def draw_shop(self, pal):
        v = self.view
        self.shade(190)
        pygame.draw.rect(v, (10, 10, 30), (30, 36, W - 60, 288))
        pygame.draw.rect(v, (100, 100, 160), (30, 36, W - 60, 288), 1)
        self.text("ARMORY", W // 2, 42, pal[5], self.font_mid, center=True)
        self.text("$ %d" % self.credits, W - 40, 42, GOLD, self.font_mid, right=True)
        self.text("NEXT WAVE IN %d" % max(0, math.ceil(self.timer)), 40, 46, (200, 200, 220))
        info = "COLONIES %d/6   SPARE %d   %d MISSILES PER CANNON" % (sum(self.domes), self.spare, self.max_ammo)
        self.text(info, W // 2, 64, (150, 150, 180), center=True)
        for i, it in enumerate(self.shop_items()):
            y = 84 + i * 22
            if i == self.shop_hover:
                pygame.draw.rect(v, (35, 35, 70), (36, y - 5, W - 72, 21))
            st = it["status"]
            can = st == "buy" and self.credits >= it["price"]
            name_col = WHITE if can else (200, 200, 215) if st == "buy" else (110, 110, 130)
            self.text(str(i + 1), 44, y, pal[5] if st == "buy" else (110, 110, 130))
            self.text(it["name"], 60, y, name_col)
            self.text(it["desc"], 178, y, (120, 120, 150) if st != "buy" else (150, 160, 190))
            if it["max"] and st != "locked":
                for k in range(it["max"]):
                    col = (120, 220, 255) if k < it["lvl"] else (50, 50, 70)
                    pygame.draw.rect(v, col, (352 + k * 7, y + 3, 5, 6))
            if st == "buy":
                self.text("$%d" % it["price"], W - 42, y, GOLD if can else (130, 110, 60), right=True)
            else:
                self.text(it["note"], W - 42, y, (110, 110, 130) if st != "max" else (120, 220, 255), right=True)
        self.text("1-9 OR CLICK TO BUY        SPACE  START WAVE", W // 2, 288, (180, 180, 210), center=True)
        if self.shop_msg:
            col = RED if self.shop_msg.startswith(("NOT", "LAST")) else (150, 255, 180)
            self.text(self.shop_msg, W // 2, 304, col, center=True)

    def draw_pause(self):
        self.shade(170)
        self.text("PAUSED", W // 2, 110, WHITE, self.font_big, center=True)
        self.text("P / ESC   RESUME", W // 2, 170, (210, 210, 230), self.font_mid, center=True)
        self.text("X   QUIT TO TITLE", W // 2, 194, (210, 210, 230), self.font_mid, center=True)
        self.text("F11 / ALT+ENTER  FULL SCREEN     M  MUTE", W // 2, 230, (150, 150, 180), center=True)

    def draw_title(self, pal):
        self.text("HIGH SCORE %d" % self.hi, W // 2, 8, WHITE, center=True)
        col = pygame.Color(0)
        col.hsva = ((self.t * 50) % 360, 70, 100, 100)
        self.text("SKY SHIELD IV", W // 2 + 3, 37, (30, 0, 50), self.font_big, center=True)
        self.text("SKY SHIELD IV", W // 2, 34, col, self.font_big, center=True)
        self.text("EARN CREDITS - BUILD YOUR DEFENCES", W // 2, 86, (200, 200, 220), center=True)
        lines = [
            ("LEFT CLICK", "FIRE NEAREST CANNON  (A S D)"),
            ("RIGHT HOLD", "LASER - BUY IT IN THE ARMORY"),
            ("Q / MIDDLE", "QUAKE CHARGE"),
            ("ARMORY", "SHOP FOR 20 SECONDS AFTER EACH WAVE"),
            ("EVERY 5", "A BOSS, THEN A BONUS STAGE"),
            ("ESC  M  F11", "PAUSE / MUTE / FULL SCREEN"),
        ]
        for i, (k, d) in enumerate(lines):
            self.text(k, 140, 110 + i * 16, pal[5], right=True)
            self.text(d, 152, 110 + i * 16, (210, 210, 230))
        sw = START_WAVES[self.start_choice]
        self.text("W  START WAVE: %d%s" % (sw, "  (TEST RUN, NO HIGH SCORE)" if sw > 1 else ""),
                  W // 2, 212, (255, 170, 120) if sw > 1 else (150, 150, 180), center=True)
        if int(self.t * 2) % 2 == 0:
            self.text("CLICK OR PRESS ENTER", W // 2, 236, WHITE, self.font_mid, center=True)
        k = (self.t * 0.4) % 1.0
        sx, sy, ex, ey = 60, 0, 330, GROUND_Y - 6
        x, y = sx + (ex - sx) * k, sy + (ey - sy) * k
        pygame.draw.line(self.view, [c // 2 for c in pal[3]], (sx, sy), (x, y))
        pygame.draw.rect(self.view, WHITE, (int(x) - 1, int(y) - 1, 3, 3))

    # ----- main loop --------------------------------------------------------
    def run(self):
        while True:
            dt = min(self.clock.tick(60) / 1000.0, 0.05)
            for ev in pygame.event.get():
                self.handle(ev)
            pygame.mouse.set_visible(self.state in ("title", "shop", "gameover") or self.paused)
            self.update(dt)
            self.draw()
            pygame.display.flip()


def main():
    os.environ.setdefault("SDL_RENDER_SCALE_QUALITY", "nearest")    # keep pixels sharp when scaled
    pygame.mixer.pre_init(22050, -16, 1, 512)
    pygame.init()
    Game().run()


if __name__ == "__main__":
    main()
