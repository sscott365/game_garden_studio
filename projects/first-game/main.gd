extends Node2D

const ARENA_MARGIN := 28.0
const TOP_MARGIN := 100.0
const BOTTOM_MARGIN := 110.0
const PLAYER_RADIUS := 13.0
const ROUND_LENGTH := 60.0

var player_position := Vector2.ZERO
var pointer_target := Vector2.ZERO
var pointer_is_down := false
var hazards: Array[Dictionary] = []
var collectible_position := Vector2.ZERO
var elapsed := 0.0
var score := 0
var ended := false
var won := false
var spawn_clock := 0.0
var random := RandomNumberGenerator.new()

var hud: Label
var message: Label
var restart_button: Button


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


func _randomize_round() -> void:
	random.randomize()
	var screen_size := get_viewport_rect().size
	player_position = Vector2(screen_size.x * 0.5, screen_size.y * 0.72)
	pointer_target = player_position


func _process(delta: float) -> void:
	if ended:
		return

	elapsed += delta
	spawn_clock += delta
	var screen_size := get_viewport_rect().size
	var arena := _arena_rect(screen_size)

	if pointer_is_down:
		player_position = player_position.move_toward(pointer_target, 620.0 * delta)
	else:
		var direction := Input.get_vector("ui_left", "ui_right", "ui_up", "ui_down")
		player_position += direction * 270.0 * delta
	player_position.x = clampf(player_position.x, arena.position.x + PLAYER_RADIUS, arena.end.x - PLAYER_RADIUS)
	player_position.y = clampf(player_position.y, arena.position.y + PLAYER_RADIUS, arena.end.y - PLAYER_RADIUS)

	var spawn_interval := maxf(0.65, 2.2 - elapsed * 0.022)
	if spawn_clock >= spawn_interval:
		spawn_clock = 0.0
		_spawn_hazard(arena)

	for hazard in hazards:
		hazard.position += hazard.velocity * delta
		if hazard.position.x < arena.position.x + hazard.radius or hazard.position.x > arena.end.x - hazard.radius:
			hazard.velocity.x *= -1.0
		if hazard.position.y < arena.position.y + hazard.radius or hazard.position.y > arena.end.y - hazard.radius:
			hazard.velocity.y *= -1.0
		hazard.position.x = clampf(hazard.position.x, arena.position.x + hazard.radius, arena.end.x - hazard.radius)
		hazard.position.y = clampf(hazard.position.y, arena.position.y + hazard.radius, arena.end.y - hazard.radius)
		if player_position.distance_to(hazard.position) < PLAYER_RADIUS + hazard.radius * 0.78:
			_finish(false)
			return

	if player_position.distance_to(collectible_position) < PLAYER_RADIUS + 12.0:
		score += 1
		_spawn_collectible()

	if elapsed >= ROUND_LENGTH:
		_finish(true)
		return

	hud.text = "SCORE  %d                         TIME  %02d" % [score, ceili(ROUND_LENGTH - elapsed)]
	queue_redraw()


func _input(event: InputEvent) -> void:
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


func _arena_rect(screen_size: Vector2) -> Rect2:
	return Rect2(ARENA_MARGIN, TOP_MARGIN, screen_size.x - ARENA_MARGIN * 2.0, screen_size.y - TOP_MARGIN - BOTTOM_MARGIN)


func _spawn_hazard(arena: Rect2) -> void:
	var position := Vector2(
		random.randf_range(arena.position.x + 30.0, arena.end.x - 30.0),
		random.randf_range(arena.position.y + 30.0, arena.end.y - 30.0)
	)
	var direction := Vector2.RIGHT.rotated(random.randf_range(0.0, TAU))
	hazards.append({
		"position": position,
		"velocity": direction * random.randf_range(90.0, 155.0 + elapsed),
		"radius": random.randf_range(12.0, 18.0),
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
	message.text = ("YOU WIN!" if won else "GAME OVER") + "\nScore: %d" % score
	message.visible = true
	restart_button.visible = true
	queue_redraw()


func _restart() -> void:
	elapsed = 0.0
	score = 0
	spawn_clock = 0.0
	hazards.clear()
	ended = false
	won = false
	message.visible = false
	restart_button.visible = false
	_randomize_round()
	_spawn_collectible()
	queue_redraw()


func _draw() -> void:
	var screen_size := get_viewport_rect().size
	var arena := _arena_rect(screen_size)
	draw_rect(Rect2(Vector2.ZERO, screen_size), Color("0e1118"), true)
	draw_rect(arena, Color("151b26"), true)
	draw_rect(arena, Color("354154"), false, 2.0)

	# Collectible
	draw_circle(collectible_position, 12.0, Color("ffd84d"))
	draw_circle(collectible_position, 19.0, Color(1.0, 0.82, 0.25, 0.18))

	# Moving geometric hazards
	for hazard in hazards:
		var radius: float = hazard.radius
		draw_rect(Rect2(hazard.position - Vector2.ONE * radius, Vector2.ONE * radius * 2.0), Color("ff4fa3"), true)
		draw_circle(hazard.position, radius + 5.0, Color(1.0, 0.25, 0.58, 0.12))

	# Player orb
	draw_circle(player_position, PLAYER_RADIUS + 8.0, Color(0.1, 0.85, 1.0, 0.16))
	draw_circle(player_position, PLAYER_RADIUS, Color("55e8ff"))
