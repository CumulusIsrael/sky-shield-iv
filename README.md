# SKY SHIELD IV

An original 80s-style arcade missile-defense game, written in Python with pygame. All graphics and sound are generated in code, so there are no image or audio files.

Warheads fall toward six colony domes. You start with three missile cannons. Every kill earns score, which goes on the high-score table, and credits, which you spend. After each wave the ARMORY opens for 20 seconds. It sells:
- a laser, with an overheat limit, and its upgrades;
- a radar that fires the cannons for you, up to a second radar;
- extra ammo, faster missiles and bigger blasts;
- colony armor, colony rebuilds and radar repairs;
- Quake Charges.

A boss arrives every 5 waves, followed by a bonus stage. Later waves bring armored warheads, bombers, jammers, radar hunters, stealth warheads and cluster warheads.

## How to run

1. Install [Python 3](https://www.python.org/downloads/) (3.10 or newer). On Windows, tick **Add Python to PATH** during setup.
2. Install pygame:
   ```
   pip install pygame
   ```
3. Start the game:
   - **Windows:** double-click `Play Sky Shield IV.bat`.
   - **Any system:** `python sky_shield_4.py`

The high score and the full-screen setting are saved next to the game.

## Controls

| Action | Controls |
|---|---|
| Aim | mouse |
| Fire the nearest cannon | left click |
| Fire a chosen cannon | A, S or D |
| Laser, once bought (hold for rapid fire, watch the heat) | right button |
| Quake Charge, once bought | Q or middle click |
| Pause menu | Esc or P |
| Mute | M |
| Full screen | F11 or Alt+Enter |
| Buy in the shop | keys 1–9 or click |
| Start the next wave from the shop | Space |
| Pick a test start wave (1, 5, 10 or 15) on the title screen | W |

Test starts don't count toward the high score.

## Tuning

Every price, health value and weapon number is in the `T` table near the top of `sky_shield_4.py`.
