extends Node2D

const ARENA_MARGIN := 28.0
const TOP_MARGIN := 100.0
const BOTTOM_MARGIN := 110.0
const PLAYER_RADIUS := 16.0
const ROUND_LENGTH := 60.0
const LASER_RESOURCE_COST := 1
const LASER_SPEED := 520.0
const EXPLOSION_PARTICLE_COUNT := 18

var player_position := Vector2.ZERO
var player_rotation := 0.0
var pointer_target := Vector2.ZERO
var pointer_is_down := false
var asteroids: Array[Dictionary] = []
var lasers: Array[Dictionary] = []
var explosion_particles: Array[Dictionary] = []
var collectible_position := Vector2.ZERO
var elapsed := 0.0
var resources := 0
var ended := false
var won := false
var spawn_clock := 0.0
var random := RandomNumberGenerator.new()

var hud: Label
var message: Label
var restart_button: Button
var fire_button: Button


func _ready() -> void:
	_randomize_round()
	_build_hud()
	_spawn_collectible()
	queue_redraw()


func _build_hud() -> void:
	var layer := CanvasLayer.new()
	add_child(layer)

	hud = Label.new()
	hud.position = Vector2(26, 22)
	hud.add_theme_font_size_override("font_size", 22)
	layer.add_child(hud)

	message = Label.new()
	message.position = Vector2(30, 310)
	message.size = Vector2(420, 180)
	message.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	message.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	message.add_theme_font_size_override("font_size", 30)
	message.visible = false
	layer.add_child(message)

	restart_button = Button.new()
	restart_button.text = "Play again"
	restart_button.position = Vector2(165, 520)
	restart_button.size = Vector2(150, 48)
	restart_button.visible = false
	restart_button.pressed.connect(_restart)
	layer.add_child(restart_button)

	fire_button = Button.new()
	fire_button.text = "FIRE LASER\n1 RESOURCE"
	fire_button.position = Vector2(318, 770)
	fire_button.size = Vector2(138, 62)
	fire_button.add_theme_font_size_override("font_size", 15)
	fire_button.pressed.connect(_fire_laser)
	layer.add_child(fire_button)


func _randomize_round() -> void:
	random.randomize()
	var screen_size := get_viewport_rect().size
	player_position = Vector2(screen_size.x * 0.5, screen_size.y * 0.72)
	player_rotation = 0.0
	pointer_target = player_position


func _process(delta: float) -> void:
	if ended:
		return

	elapsed += delta
	spawn_clock += delta
	var arena := _arena_rect(get_viewport_rect().size)
	var previous_position := player_position

	if pointer_is_down:
		player_position = player_position.move_toward(pointer_target, 620.0 * delta)
	else:
		var direction := Input.get_vector("ui_left", "ui_right", "ui_up", "ui_down")
		player_position += direction * 270.0 * delta
	if player_position.distance_squared_to(previous_position) > 0.01:
		player_rotation = (player_position - previous_position).angle() + PI * 0.5

	# Wrap across the horizontal playfield edges, while keeping vertical movement bounded.
	if player_position.x < arena.position.x:
		player_position.x = arena.end.x - PLAYER_RADIUS
	elif player_position.x > arena.end.x:
		player_position.x = arena.position.x + PLAYER_RADIUS
	player_position.y = clampf(player_position.y, arena.position.y + PLAYER_RADIUS, arena.end.y - PLAYER_RADIUS)

	var spawn_interval := maxf(0.65, 2.2 - elapsed * 0.022)
	if spawn_clock >= spawn_interval:
		spawn_clock = 0.0
		_spawn_asteroid(arena)

	for asteroid in asteroids:
		asteroid.position += asteroid.velocity * delta
		asteroid.rotation += asteroid.spin * delta
		if asteroid.position.x < arena.position.x + asteroid.radius or asteroid.position.x > arena.end.x - asteroid.radius:
			asteroid.velocity.x *= -1.0
		if asteroid.position.y < arena.position.y + asteroid.radius or asteroid.position.y > arena.end.y - asteroid.radius:
			asteroid.velocity.y *= -1.0
		asteroid.position.x = clampf(asteroid.position.x, arena.position.x + asteroid.radius, arena.end.x - asteroid.radius)
		asteroid.position.y = clampf(asteroid.position.y, arena.position.y + asteroid.radius, arena.end.y - asteroid.radius)
		if player_position.distance_to(asteroid.position) < PLAYER_RADIUS + asteroid.radius * 0.72:
			_finish(false)
			return

	_update_lasers(delta, arena)
	_update_explosion_particles(delta)

	if player_position.distance_to(collectible_position) < PLAYER_RADIUS + 14.0:
		resources += 1
		_spawn_collectible()

	if elapsed >= ROUND_LENGTH:
		_finish(true)
		return

	hud.text = "RESOURCES  %d                         TIME  %02d" % [resources, ceili(ROUND_LENGTH - elapsed)]
	fire_button.disabled = resources < LASER_RESOURCE_COST
	queue_redraw()


func _unhandled_input(event: InputEvent) -> void:
	if event is InputEventScreenTouch:
		pointer_is_down = event.pressed
		if event.pressed:
			pointer_target = event.position
	elif event is InputEventScreenDrag and pointer_is_down:
		pointer_target = event.position
	elif event is InputEventMouseButton and event.button_index == MOUSE_BUTTON_LEFT:
		pointer_is_down = event.pressed
		if event.pressed:
			pointer_target = event.position
	elif event is InputEventMouseMotion and pointer_is_down:
		pointer_target = event.position
	elif event is InputEventKey and event.keycode == KEY_SPACE and event.pressed and not event.echo:
		_fire_laser()


func _fire_laser() -> void:
	if ended or resources < LASER_RESOURCE_COST:
		return
	resources -= LASER_RESOURCE_COST
	var direction := Vector2.UP.rotated(player_rotation)
	lasers.append({
		"position": player_position + direction * (PLAYER_RADIUS + 5.0),
		"velocity": direction * LASER_SPEED,
	})
	if is_instance_valid(fire_button):
		fire_button.disabled = resources < LASER_RESOURCE_COST
	queue_redraw()


func _update_lasers(delta: float, arena: Rect2) -> void:
	for laser_index in range(lasers.size() - 1, -1, -1):
		var laser: Dictionary = lasers[laser_index]
		laser.position += laser.velocity * delta
		if not arena.has_point(laser.position):
			lasers.remove_at(laser_index)
			continue
		var hit_asteroid_index := -1
		for asteroid_index in range(asteroids.size() - 1, -1, -1):
			var asteroid: Dictionary = asteroids[asteroid_index]
			if laser.position.distance_to(asteroid.position) < asteroid.radius:
				hit_asteroid_index = asteroid_index
				break
		if hit_asteroid_index >= 0:
			var asteroid_hit: Dictionary = asteroids[hit_asteroid_index]
			_spawn_explosion(asteroid_hit.position, asteroid_hit.radius)
			asteroids.remove_at(hit_asteroid_index)
			lasers.remove_at(laser_index)


func _spawn_explosion(origin: Vector2, radius: float) -> void:
	for index in range(EXPLOSION_PARTICLE_COUNT):
		var angle := TAU * float(index) / float(EXPLOSION_PARTICLE_COUNT) + random.randf_range(-0.15, 0.15)
		var direction := Vector2.RIGHT.rotated(angle)
		explosion_particles.append({
			"position": origin + direction * random.randf_range(0.0, radius * 0.25),
			"velocity": direction * random.randf_range(65.0, 210.0),
			"lifetime": random.randf_range(0.32, 0.7),
			"max_lifetime": 0.7,
			"size": random.randf_range(2.0, 5.0) * radius / 24.0,
			"color": [Color("ffdf83"), Color("ff894d"), Color("b8c2d0")][random.randi_range(0, 2)],
		})


func _update_explosion_particles(delta: float) -> void:
	for particle_index in range(explosion_particles.size() - 1, -1, -1):
		var particle: Dictionary = explosion_particles[particle_index]
		particle.position += particle.velocity * delta
		particle.velocity *= 0.94
		particle.lifetime -= delta
		if particle.lifetime <= 0.0:
			explosion_particles.remove_at(particle_index)


func _arena_rect(screen_size: Vector2) -> Rect2:
	return Rect2(ARENA_MARGIN, TOP_MARGIN, screen_size.x - ARENA_MARGIN * 2.0, screen_size.y - TOP_MARGIN - BOTTOM_MARGIN)


func _spawn_asteroid(arena: Rect2) -> void:
	var radius := random.randf_range(19.0, 29.0)
	var position := Vector2(
		random.randf_range(arena.position.x + radius, arena.end.x - radius),
		random.randf_range(arena.position.y + radius, arena.end.y - radius)
	)
	var direction := Vector2.RIGHT.rotated(random.randf_range(0.0, TAU))
	var points := PackedVector2Array()
	var point_count := random.randi_range(8, 11)
	for index in range(point_count):
		var angle := TAU * float(index) / float(point_count)
		var point_radius := radius * random.randf_range(0.72, 1.0)
		points.append(Vector2.RIGHT.rotated(angle) * point_radius)
	asteroids.append({
		"position": position,
		"velocity": direction * random.randf_range(70.0, 125.0 + elapsed),
		"radius": radius,
		"rotation": random.randf_range(0.0, TAU),
		"spin": random.randf_range(-0.9, 0.9),
		"points": points,
	})


func _spawn_collectible() -> void:
	var arena := _arena_rect(get_viewport_rect().size)
	for attempt in range(20):
		var candidate := Vector2(
			random.randf_range(arena.position.x + 20.0, arena.end.x - 20.0),
			random.randf_range(arena.position.y + 20.0, arena.end.y - 20.0)
		)
		if candidate.distance_to(player_position) > 90.0:
			collectible_position = candidate
			return
	collectible_position = arena.get_center()


func _finish(did_win: bool) -> void:
	ended = true
	won = did_win
	message.text = ("MISSION COMPLETE!" if won else "SHUTTLE LOST") + "\nResources: %d" % resources
	message.visible = true
	restart_button.visible = true
	fire_button.visible = false
	queue_redraw()


func _restart() -> void:
	elapsed = 0.0
	resources = 0
	spawn_clock = 0.0
	asteroids.clear()
	lasers.clear()
	explosion_particles.clear()
	ended = false
	won = false
	message.visible = false
	restart_button.visible = false
	fire_button.visible = true
	_randomize_round()
	_spawn_collectible()
	queue_redraw()


func _draw() -> void:
	var screen_size := get_viewport_rect().size
	var arena := _arena_rect(screen_size)
	draw_rect(Rect2(Vector2.ZERO, screen_size), Color("080d18"), true)
	for index in range(55):
		var star := Vector2(fposmod(float(index) * 97.3, screen_size.x), fposmod(float(index) * 157.1, screen_size.y))
		draw_circle(star, 1.0 if index % 4 == 0 else 0.65, Color(0.65, 0.78, 1.0, 0.35 if index % 4 == 0 else 0.2))
	draw_rect(arena, Color("111a2a"), true)
	draw_rect(arena, Color("33445c"), false, 2.0)

	# Glowing resource crystal.
	draw_circle(collectible_position, 20.0, Color(0.2, 0.85, 1.0, 0.12))
	var crystal := PackedVector2Array([
		collectible_position + Vector2(0, -14), collectible_position + Vector2(10, -5),
		collectible_position + Vector2(8, 8), collectible_position + Vector2(0, 14),
		collectible_position + Vector2(-9, 7), collectible_position + Vector2(-11, -6),
	])
	draw_colored_polygon(crystal, Color("56d9ff"))
	draw_line(collectible_position + Vector2(0, -12), collectible_position + Vector2(0, 11), Color("d6f8ff"), 2.0)

	# Irregular, rotating asteroids with shaded facets.
	for asteroid in asteroids:
		var world_points := PackedVector2Array()
		for local_point in asteroid.points:
			world_points.append(asteroid.position + local_point.rotated(asteroid.rotation))
		draw_colored_polygon(world_points, Color("777f8e"))
		world_points.append(world_points[0])
		draw_polyline(world_points, Color("bac3d1"), 2.0)
		draw_circle(asteroid.position + Vector2(-5, -4).rotated(asteroid.rotation), asteroid.radius * 0.17, Color("535b69"))
		draw_circle(asteroid.position + Vector2(6, 5).rotated(asteroid.rotation), asteroid.radius * 0.11, Color("5c6472"))

	# Expanding, fading shards and hot sparks from asteroid impacts.
	for particle in explosion_particles:
		var fade := clampf(particle.lifetime / particle.max_lifetime, 0.0, 1.0)
		var particle_color: Color = particle.color
		particle_color.a = fade
		draw_circle(particle.position, particle.size * (0.55 + fade * 0.45), particle_color)
		draw_circle(particle.position, particle.size * 1.8, Color(1.0, 0.45, 0.18, fade * 0.18))

	# Bright laser bolts.
	for laser in lasers:
		var direction: Vector2 = laser.velocity.normalized()
		draw_line(laser.position, laser.position - direction * 22.0, Color("ff3b4f"), 7.0)
		draw_line(laser.position, laser.position - direction * 22.0, Color("ffe9a8"), 2.0)

	# Player shuttle points upward when idle and turns in its direction of travel.
	var flame_length := 9.0 + absf(sin(elapsed * 18.0)) * 8.0
	var flame := PackedVector2Array([Vector2(-5, 11), Vector2(0, 11 + flame_length), Vector2(5, 11)])
	draw_colored_polygon(_transform_points(flame, player_position, player_rotation), Color("ff9b4a"))
	var wings := PackedVector2Array([Vector2(0, -19), Vector2(16, 11), Vector2(7, 8), Vector2(0, 12), Vector2(-7, 8), Vector2(-16, 11)])
	draw_colored_polygon(_transform_points(wings, player_position, player_rotation), Color("d8e6f4"))
	var body := PackedVector2Array([Vector2(0, -21), Vector2(6, 7), Vector2(4, 14), Vector2(-4, 14), Vector2(-6, 7)])
	draw_colored_polygon(_transform_points(body, player_position, player_rotation), Color("f4f7fb"))
	var cockpit := PackedVector2Array([Vector2(0, -12), Vector2(3, -5), Vector2(0, -2), Vector2(-3, -5)])
	draw_colored_polygon(_transform_points(cockpit, player_position, player_rotation), Color("37c8ed"))


func _transform_points(points: PackedVector2Array, origin: Vector2, angle: float) -> PackedVector2Array:
	var transformed := PackedVector2Array()
	for point in points:
		transformed.append(origin + point.rotated(angle))
	return transformed
