extends Node2D

const ARENA_MARGIN := 24.0
const TOP_MARGIN := 80.0
const BOTTOM_MARGIN := 120.0
const PARCEL_SPEED := 700.0
const GRAVITY := 900.0
const REEL_DURATION := 0.2
const ROUND_LENGTH := 60.0

enum State { IDLE, THROWING, REELING }

var courier_position := Vector2.ZERO
var courier_rotation := 0.0
var courier_state := State.IDLE

var parcel_position := Vector2.ZERO
var parcel_velocity := Vector2.ZERO
var parcel_active := false
var target_position := Vector2.ZERO
var reel_elapsed := 0.0
var reel_start_position := Vector2.ZERO

var pointer_target := Vector2.ZERO
var pointer_is_down := false
var obstacles: Array[Rect2] = []
var deliveries: Array[Dictionary] = []
var dust_particles: Array[Dictionary] = []

var elapsed := 0.0
var delivered_count := 0
var ended := false
var random := RandomNumberGenerator.new()

var hud: Label
var message: Label
var restart_button: Button


func _ready() -> void:
	_randomize_round()
	_build_hud()
	_spawn_deliveries()
	queue_redraw()


func _build_hud() -> void:
	var layer := CanvasLayer.new()
	add_child(layer)

	hud = Label.new()
	hud.position = Vector2(24, 20)
	hud.add_theme_font_size_override("font_size", 22)
	layer.add_child(hud)

	message = Label.new()
	message.position = Vector2(30, 320)
	message.size = Vector2(420, 160)
	message.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	message.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	message.add_theme_font_size_override("font_size", 28)
	message.visible = false
	layer.add_child(message)

	restart_button = Button.new()
	restart_button.text = "Play again"
	restart_button.position = Vector2(165, 510)
	restart_button.size = Vector2(150, 48)
	restart_button.visible = false
	restart_button.pressed.connect(_restart)
	layer.add_child(restart_button)


func _randomize_round() -> void:
	random.randomize()
	var screen_size := get_viewport_rect().size
	courier_position = Vector2(screen_size.x * 0.5, screen_size.y * 0.75)
	courier_rotation = 0.0
	courier_state = State.IDLE
	parcel_active = false
	obstacles.clear()

	var arena := _arena_rect(screen_size)
	# Generate some static building obstacles
	obstacles.append(Rect2(arena.position.x + 40, arena.position.y + 120, 90, 140))
	obstacles.append(Rect2(arena.end.x - 130, arena.position.y + 100, 90, 160))
	obstacles.append(Rect2(arena.position.x + 150, arena.position.y + 320, 180, 80))
	obstacles.append(Rect2(arena.position.x + 60, arena.end.y - 200, 110, 110))
	obstacles.append(Rect2(arena.end.x - 170, arena.end.y - 220, 110, 120))


func _arena_rect(screen_size: Vector2) -> Rect2:
	return Rect2(ARENA_MARGIN, TOP_MARGIN, screen_size.x - ARENA_MARGIN * 2.0, screen_size.y - TOP_MARGIN - BOTTOM_MARGIN)


func _spawn_deliveries() -> void:
	deliveries.clear()
	var arena := _arena_rect(get_viewport_rect().size)
	for index in range(4):
		var candidate := Vector2(
			random.randf_range(arena.position.x + 30.0, arena.end.x - 30.0),
			random.randf_range(arena.position.y + 30.0, arena.end.y - 30.0)
		)
		_add_delivery_target(candidate)


func _add_delivery_target(pos: Vector2) -> void:
	deliveries.append({
		"position": pos,
		"radius": 18.0,
		"active": true
	})


func _process(delta: float) -> void:
	if ended:
		return

	var screen_size := get_viewport_rect().size
	var arena := _arena_rect(screen_size)
	elapsed += delta

	var aim_vector := (pointer_target - courier_position)
	if aim_vector.length_squared() > 1.0:
		courier_rotation = aim_vector.angle()

	if courier_state == State.THROWING and parcel_active:
		parcel_velocity.y += GRAVITY * delta
		parcel_position += parcel_velocity * delta

		# Check collision with screen bounds or obstacles
		var hit := false
		var hit_pos := parcel_position

		if not arena.has_point(parcel_position):
			hit = true
			parcel_position.clamp(arena.position, arena.end)
			hit_pos = parcel_position
		else:
			for obs in obstacles:
				if obs.has_point(parcel_position):
					hit = true
					hit_pos = parcel_position
					break

		if hit:
			parcel_active = false
			courier_state = State.REELING
			reel_elapsed = 0.0
			reel_start_position = courier_position
			target_position = hit_pos
			_spawn_dust(hit_pos, 12)

	elif courier_state == State.REELING:
		reel_elapsed += delta
		var t := clampf(reel_elapsed / REEL_DURATION, 0.0, 1.0)
		# Ease out quadratic for snap/reel
		var ease_t := 1.0 - (1.0 - t) * (1.0 - t)
		courier_position = reel_start_position.lerp(target_position, ease_t)

		if t >= 1.0:
			courier_state = State.IDLE
			courier_position = target_position
			_check_delivery_catch()

	_update_dust_particles(delta)

	if elapsed >= ROUND_LENGTH:
		_finish()
		return

	hud.text = "DELIVERIES  %d                         TIME  %02d" % [delivered_count, ceili(ROUND_LENGTH - elapsed)]
	queue_redraw()


func _unhandled_input(event: InputEvent) -> void:
	if ended:
		return
	if event is InputEventMouseMotion:
		pointer_target = event.position
		pointer_is_down = true
	elif event is InputEventScreenTouch or event is InputEventScreenDrag:
		pointer_target = event.position
		pointer_is_down = true
	elif event is InputEventMouseButton and event.button_index == MOUSE_BUTTON_LEFT and event.pressed:
		pointer_target = event.position
		_throw_parcel()


func _throw_parcel() -> void:
	if courier_state != State.IDLE:
		return

	var throw_dir := Vector2.RIGHT.rotated(courier_rotation)
	parcel_position = courier_position + throw_dir * 20.0
	parcel_velocity = throw_dir * PARCEL_SPEED
	parcel_active = true
	courier_state = State.THROWING
	_spawn_dust(courier_position, 6)


func _check_delivery_catch() -> void:
	for delivery in deliveries:
		if delivery.active and courier_position.distance_to(delivery.position) < delivery.radius + 20.0:
			delivery.active = false
			delivered_count += 1
			_spawn_dust(delivery.position, 18)
			# Spawn new delivery target
			var arena := _arena_rect(get_viewport_rect().size)
			var candidate := Vector2(
				random.randf_range(arena.position.x + 30.0, arena.end.x - 30.0),
				random.randf_range(arena.position.y + 30.0, arena.end.y - 30.0)
			)
			_add_delivery_target(candidate)
			break


func _spawn_dust(pos: Vector2, count: int) -> void:
	for i in range(count):
		var angle := random.randf_range(0.0, TAU)
		var speed := random.randf_range(30.0, 120.0)
		dust_particles.append({
			"position": pos,
			"velocity": Vector2.RIGHT.rotated(angle) * speed,
			"lifetime": 0.4,
			"max_lifetime": 0.4,
			"size": random.randf_range(2.0, 5.0)
		})


func _update_dust_particles(delta: float) -> void:
	for i in range(dust_particles.size() - 1, -1, -1):
		var p := dust_particles[i]
		p.position += p.velocity * delta
		p.velocity *= 0.9
		p.lifetime -= delta
		if p.lifetime <= 0.0:
			dust_particles.remove_at(i)


func _finish() -> void:
	ended = true
	message.text = "SHIFT COMPLETE!\nPackages Delivered: %d" % delivered_count
	message.visible = true
	restart_button.visible = true
	queue_redraw()


func _restart() -> void:
	elapsed = 0.0
	delivered_count = 0
	ended = false
	message.visible = false
	restart_button.visible = false
	dust_particles.clear()
	_randomize_round()
	_spawn_deliveries()
	queue_redraw()


func _draw() -> void:
	var screen_size := get_viewport_rect().size
	var arena := _arena_rect(screen_size)
	
	# Background cityscape grid
	draw_rect(Rect2(Vector2.ZERO, screen_size), Color("0d111a"), true)
	for x in range(int(arena.position.x), int(arena.end.x), 40):
		draw_line(Vector2(x, arena.position.y), Vector2(x, arena.end.y), Color(0.14, 0.18, 0.25, 0.3), 1.0)
	for y in range(int(arena.position.y), int(arena.end.y), 40):
		draw_line(Vector2(arena.position.x, y), Vector2(arena.end.x, y), Color(0.14, 0.18, 0.25, 0.3), 1.0)

	draw_rect(arena, Color("131824"), true)
	draw_rect(arena, Color("303e54"), false, 2.0)

	# Obstacles (Buildings)
	for obs in obstacles:
		draw_rect(obs, Color("1c2331"), true)
		draw_rect(obs, Color("3a4c68"), false, 2.0)

	# Delivery drop-off zones
	for d in deliveries:
		if d.active:
			draw_circle(d.position, d.radius + 6.0, Color(1.0, 0.85, 0.2, 0.2))
			draw_circle(d.position, d.radius, Color("ffd13b"))
			draw_arc(d.position, d.radius + 3.0, 0, TAU, 16, Color("fff3a1"), 2.0)

	# Trajectory preview arc when idle
	if courier_state == State.IDLE and pointer_is_down:
		var preview_pos := courier_position
		var preview_vel := Vector2.RIGHT.rotated(courier_rotation) * PARCEL_SPEED
		var prev_pt := courier_position
		for step in range(25):
			preview_vel.y += GRAVITY * 0.03
			preview_pos += preview_vel * 0.03
			draw_line(prev_pt, preview_pos, Color(1.0, 0.9, 0.3, 0.4), 2.0)
			prev_pt = preview_pos

	# Tether rope during reeling
	if courier_state == State.REELING:
		draw_line(courier_position, target_position, Color("ffea75"), 3.0)

	# Active parcel projectile in flight
	if parcel_active:
		draw_circle(parcel_position, 10.0, Color("ff893b"))
		draw_rect(Rect2(parcel_position - Vector2(6, 6), Vector2(12, 12)), Color("ffd13b"), true)

	# Dust particles
	for p in dust_particles:
		var fade := clampf(p.lifetime / p.max_lifetime, 0.0, 1.0)
		draw_circle(p.position, p.size, Color(0.9, 0.85, 0.7, fade))

	# Courier character
	draw_circle(courier_position, 14.0, Color("3b82f6"))
	var face_dir := Vector2.RIGHT.rotated(courier_rotation)
	draw_line(courier_position, courier_position + face_dir * 18.0, Color("ffffff"), 3.0)
