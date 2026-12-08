# First Game — space-rescue prototype

Pilot a small space shuttle through a starfield, collect glowing energy crystals, and avoid rotating asteroids. The artwork is drawn directly in Godot from polygons and colors, so this prototype needs no external assets.

## Run with Godot 4.4+

From the repository root:

```bash
godot --path projects/first-game
```

Or open `projects/first-game/project.godot` in the Godot editor and press **F6/F5**.

## Controls and goal

- **Mouse or touch:** press and drag to guide the shuttle.
- **Keyboard:** arrow keys or WASD to steer.
- Collect blue energy crystals; each one adds to your resources.
- Avoid asteroids. Survive for 60 seconds to complete the mission.
- Select **Play again** to restart.

This is an early prototype for review, not a release build. Art, balancing, accessibility, automated tests, and Android export remain to be done.
