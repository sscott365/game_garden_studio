# Resonance of the Deep

A first-playable, one-level deep-sea salvage game for Godot 4.4+.

## Goal

Pilot the submersible through the trench, activate sonar to reveal the route, attach the salvage cargo with **E**, and carry it to the surface extraction zone before the battery reaches zero.

## Run

From the repository root:

```bash
mkdir -p ~/.local/share/game-garden
GODOT=/path/to/godot
"$GODOT" --path projects/resonance-of-the-deep
```

Or open `projects/resonance-of-the-deep/project.godot` in Godot and press F6.

## Controls

- **WASD / arrow keys / left stick:** move
- **Space / gamepad South:** sonar ping
- **E / gamepad West:** attach or detach salvage
- **Enter / UI Accept:** restart after victory or battery depletion

## Implemented first-playable scope

- Smooth keyboard and gamepad movement
- Expanding sonar pulse
- Battery drain from movement and sonar
- Trench boundaries
- Two thermal vent hazards
- One salvage object with attach/detach winch behavior
- Extraction victory condition
- Battery-depletion game-over condition

## Test coverage

The following behavior is implemented as testable helpers:

- `consume_battery(current, thrust_seconds, sonar_used)` clamps battery between 0 and 100
- `point_inside_rect(point, rect)` checks extraction-zone membership
- `point_in_trench(point)` prevents traversal outside the canyon boundaries

This project does not yet include a GUT dependency or a Godot test runner. Automated tests should be added before release. A manual test pass is still required:

1. Move the submersible with keyboard and gamepad controls.
2. Confirm sonar pulses visibly expand and reduce battery.
3. Verify the submersible cannot leave the trench.
4. Approach the cargo and press E to attach it.
5. Avoid the two thermal vents and carry the cargo to the green extraction zone.
6. Confirm victory; separately confirm battery depletion produces game over.

No existing project files were modified for this standalone game.
