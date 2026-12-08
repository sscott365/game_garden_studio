# First Game — space-rescue prototype

Pilot a space shuttle through a starfield, collect glowing energy crystals, and use that energy to fire an anti-asteroid laser. Asteroids burst into glowing fragments and sparks on laser impact; a collision with the shuttle still ends the run. The artwork is drawn directly in Godot, so this prototype needs no external assets.

## Run with Godot 4.4+

From the repository root:

```bash
godot --path projects/first-game
```

Or open `projects/first-game/project.godot` in the Godot editor and press **F6/F5**.

## Controls and goal

- **Mouse or touch:** press and drag to guide the shuttle.
- **Keyboard:** arrow keys or WASD to steer; **Space** fires the laser.
- **Touch:** press the on-screen **FIRE LASER** button. Each shot costs one resource.
- Collect blue energy crystals to replenish resources.
- The shuttle wraps between the left and right edges of the playfield.
- Survive for 60 seconds to complete the mission; select **Play again** to restart.

This is an early prototype for review, not a release build. Art, balancing, accessibility, automated tests, and Android export remain to be done.
