extends Node2D

const MAX_BATTERY: float = 100.0
const THRUST_DRAIN: float = 3.0
const SONAR_DRAIN: float = 12.0
const SONAR_COOLDOWN: float = 1.5
const SONAR_DURATION: float = 1.25
const SUB_SPEED: float = 105.0

var sub_position := Vector2(240.0, 720.0)
var salvage_position := Vector2(210.0, 620.0)
var salvage_attached := false
var battery := MAX_BATTERY
var sonar_radius := 0.0
var sonar_active := false
var sonar_elapsed := 0.0
var sonar_cooldown := 0.0
var elapsed := 0.0
var state := "playing"
var vent_contacts: Array[bool] = [false, false]

var left_wall: PackedVector2Array = PackedVector2Array([
	Vector2(80, 820), Vector2(72, 700), Vector2(95, 610),
	Vector2(55, 500), Vector2(82, 390), Vector2(58, 270),
	Vector2(92, 150), Vector2(70, 50)
])
var right_wall: PackedVector2Array = PackedVector2Array([
	Vector2(400, 820), Vector2(408, 700), Vector2(380, 610),
	Vector2(425, 500), Vector2(398, 390), Vector2(420, 270),
	Vector2(388, 150), Vector2(410, 50)
])
var vents := [Vector2(335, 520), Vector2(135, 330)]
var extraction := Rect2(170.0, 65.0, 140.0, 90.0)

var battery_bar: ProgressBar
var status_label: Label
var instructions_label: Label
var title_label: Label
var end_label: Label


func _ready() -> void:
	build_ui()


func build_ui() -> void:
	var canvas := CanvasLayer.new()
	add_child(canvas)

	title_label = Label.new()
	title_label.text = "RESONANCE OF THE DEEP"
	title_label.position = Vector2(18, 10)
	title_label.add_theme_font_size_override("font_size", 16)
	title_label.modulate = Color(0.55, 0.95, 1.0)
	canvas.add_child(title_label)

	battery_bar = ProgressBar.new()
	battery_bar.position = Vector2(18, 38)
	battery_bar.size = Vector2(160, 18)
	battery_bar.min_value = 0.0
	battery_bar.max_value = MAX_BATTERY
	battery_bar.value = battery
	battery_bar.show_percentage = true
	canvas.add_child(battery_bar)

	status_label = Label.new()
	status_label.position = Vector2(18, 62)
	status_label.add_theme_font_size_override("font_size", 14)
	canvas.add_child(status_label)

	instructions_label = Label.new()
	instructions_label.position = Vector2(18, 814)
	instructions_label.size = Vector2(444, 28)
	instructions_label.text = "WASD move  •  Space sonar  •  E attach/detach"
	instructions_label.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	instructions_label.add_theme_font_size_override("font_size", 12)
	canvas.add_child(instructions_label)

	end_label = Label.new()
	end_label.position = Vector2(60, 340)
	end_label.size = Vector2(360, 120)
	end_label.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	end_label.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	end_label.add_theme_font_size_override("font_size", 20)
	end_label.visible = false
	canvas.add_child(end_label)


func _process(delta: float) -> void:
	elapsed += delta
	sonar_cooldown = maxf(0.0, sonar_cooldown - delta)

	if state != "playing":
		update_end_label()
		if Input.is_action_just_pressed("ui_accept"):
			get_tree().reload_current_scene()
		queue_redraw()
		return

	var movement := Vector2(
		Input.get_axis("move_left", "move_right"),
		Input.get_axis("move_up", "move_down")
	)
	if movement.length() > 1.0:
		movement = movement.normalized()

	var previous := sub_position
	if movement != Vector2.ZERO:
		sub_position += movement * SUB_SPEED * delta
		battery = clampf(battery - THRUST_DRAIN * delta, 0.0, MAX_BATTERY)
		if not point_in_trench(sub_position):
			sub_position = previous

	if Input.is_action_just_pressed("sonar_ping") and sonar_cooldown <= 0.0:
		sonar_active = true
		sonar_elapsed = 0.0
		sonar_radius = 0.0
		sonar_cooldown = SONAR_COOLDOWN
		battery = clampf(battery - SONAR_DRAIN, 0.0, MAX_BATTERY)

	if sonar_active:
		sonar_elapsed += delta
		sonar_radius = lerpf(0.0, 260.0, minf(sonar_elapsed / SONAR_DURATION, 1.0))
		if sonar_elapsed >= SONAR_DURATION:
			sonar_active = false
			sonar_radius = 0.0

	if Input.is_action_just_pressed("winch_interact"):
		if salvage_attached:
			salvage_attached = false
		elif sub_position.distance_to(salvage_position) <= 48.0:
			salvage_attached = true

	if salvage_attached:
		salvage_position = salvage_position.move_toward(sub_position, SUB_SPEED * delta * 1.1)
		var cargo_offset := (sub_position - salvage_position).normalized() * 22.0
		salvage_position = sub_position - cargo_offset

	var near_vent := false
	for i in range(vents.size()):
		vent_contacts[i] = sub_position.distance_to(vents[i]) < 38.0
		if vent_contacts[i]:
			near_vent = true
			battery = clampf(battery - 9.0 * delta, 0.0, MAX_BATTERY)

	if battery <= 0.0:
		battery = 0.0
		state = "game_over"
	elif salvage_attached and extraction.has_point(sub_position):
		state = "victory"

	battery_bar.value = battery

	var extra := ""
	if salvage_attached:
		extra += "  •  Cargo attached"
	elif sub_position.distance_to(salvage_position) <= 48.0:
		extra += "  •  E to attach salvage"

	if near_vent:
		extra += "  •  WARNING: vent draining battery!"

	status_label.text = "Battery: %d%%" % int(battery) + extra
	update_end_label()
	queue_redraw()


func update_end_label() -> void:
	if state == "victory":
		end_label.text = "SALVAGE COMPLETE\nExtraction successful!\nPress Enter to dive again"
		end_label.add_theme_color_override("font_color", Color(0.55, 1.0, 0.85))
	elif state == "game_over":
		end_label.text = "BATTERY DEPLETED\nMission failed\nPress Enter to try again"
		end_label.add_theme_color_override("font_color", Color(1.0, 0.48, 0.35))
	else:
		end_label.visible = false
		return

	end_label.visible = true


func point_in_trench(point: Vector2) -> bool:
	if point.x < 62.0 or point.x > 418.0 or point.y < 45.0 or point.y > 810.0:
		return false
	var left_center := interpolate_wall(left_wall, point.y)
	var right_center := interpolate_wall(right_wall, point.y)
	return point.x >= left_center.x + 18.0 and point.x <= right_center.x - 18.0


func interpolate_wall(wall: PackedVector2Array, y: float) -> Vector2:
	for i in range(wall.size() - 1):
		var a: Vector2 = wall[i]
		var b: Vector2 = wall[i + 1]
		if (y >= a.y and y <= b.y) or (y >= b.y and y <= a.y):
			var t := 0.0 if absf(b.y - a.y) < 0.001 else (y - a.y) / (b.y - a.y)
			return a.lerp(b, t)
	return wall[0]


static func consume_battery(current: float, thrust_seconds: float = 0.0, sonar_used: bool = false) -> float:
	var value := current - THRUST_DRAIN * thrust_seconds
	if sonar_used:
		value -= SONAR_DRAIN
	return clampf(value, 0.0, MAX_BATTERY)


static func point_inside_rect(point: Vector2, rect: Rect2) -> bool:
	return rect.has_point(point)


func _draw() -> void:
	draw_rect(Rect2(Vector2.ZERO, Vector2(480, 854)), Color(0.008, 0.018, 0.045))

	# Trench walls
	draw_polyline(left_wall, Color(0.12, 0.34, 0.39, 0.72), 16.0)
	draw_polyline(right_wall, Color(0.12, 0.34, 0.39, 0.72), 16.0)
	draw_polyline(left_wall, Color(0.22, 0.72, 0.78, 0.38), 2.0)
	draw_polyline(right_wall, Color(0.22, 0.72, 0.78, 0.38), 2.0)

	# Extraction zone
	draw_rect(extraction, Color(0.10, 0.46, 0.44, 0.30))
	draw_rect(extraction, Color(0.32, 0.95, 0.82, 0.75), false, 2.0)

	# Thermal vents
	for vent in vents:
		draw_circle(vent, 28.0, Color(0.44, 0.12, 0.10, 0.65))
		draw_circle(vent, 12.0, Color(1.0, 0.32, 0.12, 0.85))
		for j in range(3):
			var flame_y: float = float(vent.y) - 30.0 - fmod(elapsed * 18.0 + float(j) * 11.0, 25.0)
			draw_circle(Vector2(vent.x + (j - 1) * 8.0, flame_y), 4.0, Color(1.0, 0.55, 0.15, 0.7))

	# Salvage cargo
	var cargo_alpha := 0.62
	if sonar_active and sub_position.distance_to(salvage_position) < sonar_radius:
		cargo_alpha = 1.0
	draw_rect(Rect2(salvage_position - Vector2(18, 12), Vector2(36, 24)), Color(0.55, 0.75, 0.72, cargo_alpha))
	draw_rect(Rect2(salvage_position - Vector2(12, 8), Vector2(24, 16)), Color(0.12, 0.23, 0.28, cargo_alpha), false, 2.0)
	if salvage_attached:
		draw_line(sub_position, salvage_position, Color(0.48, 0.92, 1.0, 0.9), 3.0)

	# Sonar pulse
	if sonar_active:
		var pulse_alpha := 1.0 - (sonar_elapsed / SONAR_DURATION)
		draw_arc(sub_position, sonar_radius, 0.0, TAU, 96, Color(0.35, 0.90, 1.0, pulse_alpha), 3.0)

	# Submersible
	draw_arc(sub_position, 21.0, 0.0, TAU, 24, Color(0.12, 0.68, 0.78, 0.9), 3.0)
	draw_circle(sub_position, 16.0, Color(0.12, 0.28, 0.35, 1.0))
	draw_rect(Rect2(sub_position - Vector2(6, 5), Vector2(12, 10)), Color(0.55, 0.95, 1.0, 0.95))
	draw_circle(sub_position + Vector2(0, -18), 5.0, Color(0.65, 0.95, 1.0, 0.95))

	if state != "playing":
		var panel := Rect2(40, 310, 400, 180)
		draw_rect(panel, Color(0.018, 0.035, 0.06, 0.94))
		draw_rect(panel, Color(0.30, 0.80, 0.86, 0.8), false, 2.0)