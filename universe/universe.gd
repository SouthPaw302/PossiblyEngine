extends Node3D
const Stations = preload("res://stations.gd")
const STAR_SHADER = preload("res://stars.gdshader")
const INK = Color("#e7f1ff")
const ACCENT = Color("#9ce8e0")
var camera: Camera3D
var stars_node: MeshInstance3D
var lab_world: Node3D
var sun: MeshInstance3D
var root: Control
var hud: Label
var target_label: Label
var hint: Label
var search: LineEdit
var picker: OptionButton
var info: RichTextLabel
var stations: Stations
var overlay: PanelContainer
var rows: Array = []
var points: PackedVector3Array
var source: Dictionary = {}
var layer_id := ""
var target := -1
var speed := 1.5
var travel := false
var drag := false
var yaw := 0.0
var pitch := 0.0
var view_mode := "space"
var lab_focus := Vector3.ZERO
var orbit_radius := 32.0
var lab_angle := 0.8
var lab_motion: PackedVector3Array
var moving_body: MeshInstance3D
var clock := 0.0
var wave_frames: Array = []
var wave_mesh: MeshInstance3D
var wave_index := 0
var web_cb: JavaScriptObject
var audio: AudioStreamPlayer
var audio_on := false
var last_error := ""
var layers := {"gaia-dr3":"Gaia DR3 · nearby high-SNR","gaia-dr4":"Gaia DR4 · earlier research sample","hyg-near":"HYG · solar neighborhood","hyg-wide":"HYG · full usable catalogue"}

func _ready() -> void:
	var env := WorldEnvironment.new()
	env.environment = Environment.new()
	env.environment.background_mode = Environment.BG_COLOR
	env.environment.background_color = Color("#020610")
	env.environment.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	env.environment.ambient_light_color = Color("#b8d4f2")
	env.environment.ambient_light_energy = 0.65
	add_child(env)
	var light := DirectionalLight3D.new()
	light.rotation_degrees = Vector3(-42,-35,0)
	light.light_energy = 1.3
	add_child(light)
	camera = Camera3D.new()
	camera.near = 0.002
	camera.far = 200000.0
	camera.fov = 75
	add_child(camera)
	camera.current = true
	stars_node = MeshInstance3D.new()
	add_child(stars_node)
	lab_world = Node3D.new()
	add_child(lab_world)
	sun = sphere(self,Vector3.ZERO,0.028,Color("#ffcf86"),true)
	build_ui()
	var default_layer := "hyg-near"
	if FileAccess.file_exists("res://data/gaia-dr3.json"):
		var g: Variant = JSON.parse_string(FileAccess.get_file_as_string("res://data/gaia-dr3.json"))
		if g is Dictionary and g.get("stars",[]).size() >= 100: default_layer = "gaia-dr3"
	if not load_layer(default_layer):
		hint.text = "No catalogue data built. Open a data layer or rebuild the research package. No synthetic stars substituted."
	if OS.has_feature("web"):
		web_cb = JavaScriptBridge.create_callback(_command)
		JavaScriptBridge.get_interface("window").possiblyUniverseCommand = web_cb
	publish()

func style_box(color: Color) -> StyleBoxFlat:
	var s := StyleBoxFlat.new()
	s.bg_color = color
	s.set_corner_radius_all(12)
	s.set_content_margin_all(12)
	return s

func label(text: String, size: int = 17, tint: Color = INK) -> Label:
	var l := Label.new()
	l.text = text
	l.add_theme_font_size_override("font_size",size)
	l.add_theme_color_override("font_color",tint)
	return l

func btn(text: String, action: Callable) -> Button:
	var b := Button.new()
	b.text = text
	b.custom_minimum_size.y = 42
	b.focus_mode = Control.FOCUS_NONE
	b.add_theme_stylebox_override("normal",style_box(Color("#21344dcc")))
	b.add_theme_stylebox_override("hover",style_box(Color("#385771")))
	b.pressed.connect(action)
	return b

func build_ui() -> void:
	var canvas := CanvasLayer.new()
	add_child(canvas)
	root = Control.new()
	canvas.add_child(root)
	root.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	root.mouse_filter = Control.MOUSE_FILTER_IGNORE
	var top := PanelContainer.new()
	top.add_theme_stylebox_override("panel",style_box(Color("#102033dc")))
	root.add_child(top)
	top.set_anchors_and_offsets_preset(Control.PRESET_TOP_WIDE)
	top.offset_left = 20
	top.offset_right = -20
	top.offset_top = 16
	var stack := VBoxContainer.new()
	top.add_child(stack)
	var bar := HBoxContainer.new()
	stack.add_child(bar)
	var title := label("THE POSSIBLE UNIVERSE",22,ACCENT)
	title.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	bar.add_child(title)
	bar.add_child(btn("Ship / Space",return_space))
	bar.add_child(btn("Observatory",toggle_stations))
	bar.add_child(btn("Sound",toggle_sound))
	picker = OptionButton.new()
	bar.add_child(picker)
	for key in layers:
		if FileAccess.file_exists("res://data/"+key+".json"):
			picker.add_item(layers[key])
			picker.set_item_metadata(picker.item_count-1,key)
	picker.item_selected.connect(func(i: int): load_layer(str(picker.get_item_metadata(i))))
	var search_bar := HBoxContainer.new()
	stack.add_child(search_bar)
	search = LineEdit.new()
	search.placeholder_text = "Find a star by name or catalogue ID"
	search.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	search_bar.add_child(search)
	search.text_submitted.connect(func(t: String): find_star(t))
	search_bar.add_child(btn("Locate",func(): find_star(search.text)))
	search_bar.add_child(btn("Nearest",select_nearest))
	search_bar.add_child(btn("Fly to target",start_travel))
	search_bar.add_child(btn("Home",home))
	hud = label("Loading real stellar catalogue…",15,ACCENT)
	stack.add_child(hud)
	var bottom := PanelContainer.new()
	bottom.add_theme_stylebox_override("panel",style_box(Color("#102033dc")))
	root.add_child(bottom)
	bottom.set_anchors_and_offsets_preset(Control.PRESET_BOTTOM_WIDE)
	bottom.offset_left = 20
	bottom.offset_right = -20
	bottom.offset_bottom = -16
	bottom.offset_top = -140
	var lower := VBoxContainer.new()
	bottom.add_child(lower)
	target_label = label("Solar origin",21)
	lower.add_child(target_label)
	hint = label("WASD to fly · drag to look · Q/E vertical · wheel adjusts speed · click a star to scan · Tab opens observatory",14,ACCENT)
	hint.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	lower.add_child(hint)
	info = RichTextLabel.new()
	info.bbcode_enabled = false
	info.fit_content = true
	info.custom_minimum_size.y = 36
	info.add_theme_font_size_override("normal_font_size",14)
	lower.add_child(info)
	var cross := label("+",26,Color("#a3d8e8a0"))
	root.add_child(cross)
	cross.set_anchors_and_offsets_preset(Control.PRESET_CENTER)
	cross.position -= Vector2(8,16)
	cross.mouse_filter = Control.MOUSE_FILTER_IGNORE
	overlay = PanelContainer.new()
	overlay.add_theme_stylebox_override("panel",style_box(Color("#0d1b2bef")))
	root.add_child(overlay)
	overlay.set_anchors_and_offsets_preset(Control.PRESET_CENTER_RIGHT)
	overlay.offset_left = -475
	overlay.offset_right = -20
	overlay.offset_top = -205
	overlay.offset_bottom = 190
	stations = Stations.new()
	stations.host = self
	overlay.add_child(stations)
	overlay.hide()
	audio = AudioStreamPlayer.new()
	add_child(audio)
	var music := "res://media/ambience.ogg"
	if ResourceLoader.exists(music):
		audio.stream = load(music)
		audio.volume_db = -16

func toggle_sound() -> void:
	if audio.stream == null:
		hint.text = "Ambient media not packaged in this build."
		return
	audio_on = not audio_on
	if audio_on: audio.play()
	else: audio.stop()

func toggle_stations() -> void:
	overlay.visible = not overlay.visible
	if overlay.visible: stations.refresh_status()

func load_layer(key: String) -> bool:
	var path := "res://data/"+key+".json"
	if not FileAccess.file_exists(path): return false
	var doc: Variant = JSON.parse_string(FileAccess.get_file_as_string(path))
	if not doc is Dictionary or not doc.get("stars") is Array: return false
	rows = doc["stars"]
	source = doc["source"]
	if rows.is_empty(): return false
	layer_id = key
	points = PackedVector3Array()
	var colors := PackedColorArray()
	for r in rows:
		points.append(Vector3(float(r[2]),float(r[4]),-float(r[3])))
		var m := float(r[5]) if r[5] != null else 8.0
		var ci := float(r[6]) if r[6] != null else 0.65
		var c := Color("#afceff").lerp(Color("#ffbb7a"),clampf((ci+0.25)/2.2,0.0,1.0))
		var power := clampf((10.0-m)/12.0,0.14,1.0)
		c = c.lerp(Color("#748ba8"),(1.0-power)*0.55)
		c.a = clampf((9.0-m)/11.0,0.06,1.0)
		colors.append(c)
	var arrays := []
	arrays.resize(Mesh.ARRAY_MAX)
	arrays[Mesh.ARRAY_VERTEX] = points
	arrays[Mesh.ARRAY_COLOR] = colors
	var mesh := ArrayMesh.new()
	mesh.add_surface_from_arrays(Mesh.PRIMITIVE_POINTS,arrays)
	var mat := ShaderMaterial.new()
	mat.shader = STAR_SHADER
	mesh.surface_set_material(0,mat)
	stars_node.mesh = mesh
	for i in range(picker.item_count):
		if picker.get_item_metadata(i) == key: picker.select(i)
	return_space()
	home()
	target_label.text = str(source.get("name","Catalogue"))+" · "+str(rows.size())+" real records"
	info.text = str(source.get("credit",""))+" · "+str(source.get("license",""))+"\n"+str(source.get("limitations",""))
	publish()
	return true

func home() -> void:
	travel = false
	target = -1
	camera.position = Vector3(0,0,0.08)
	yaw = 0
	pitch = 0
	camera.rotation = Vector3.ZERO
	speed = 1.5
	if not points.is_empty():
		select_nearest()
		look_target()
	target_label.text = "Solar neighborhood · "+str(rows.size())+" catalogue stars"
	publish()

func return_space() -> void:
	view_mode = "space"
	travel = false
	stars_node.show()
	sun.show()
	lab_world.hide()
	if not points.is_empty(): home()

func select_nearest() -> void:
	if points.is_empty(): return
	var best := INF
	var idx := 0
	for i in range(points.size()):
		var d := camera.position.distance_squared_to(points[i])
		if d < best:
			best = d
			idx = i
	select_star(idx)

func select_star(i: int) -> void:
	if i < 0 or i >= rows.size(): return
	target = i
	var r: Array = rows[i]
	target_label.text = str(r[1])+"  ·  %.3f light-years from Sun" % (float(r[7])*3.26156)
	info.text = "Catalogue: "+str(source.get("name",""))+"   |   ID: "+str(r[0])+"\nCoordinates (pc): %.5f, %.5f, %.5f" % [float(r[2]),float(r[3]),float(r[4])]
	if r[5] != null: info.text += "   |   Magnitude: "+str(r[5])
	if layer_id.begins_with("gaia") and r.size() > 13:
		info.text += "   |   Distance uncertainty (linearized): %.5f pc" % float(r[13])
	publish()

func find_star(term: String) -> void:
	if view_mode != "space": return_space()
	var q := term.strip_edges().to_lower()
	if q.is_empty(): return
	var found := -1
	for i in range(rows.size()):
		if str(rows[i][0]).to_lower() == q or str(rows[i][1]).to_lower() == q:
			found = i
			break
		if found < 0 and str(rows[i][1]).to_lower().contains(q): found = i
	if found < 0:
		hint.text = "No match in this catalogue. Try HYG full catalogue for named stars."
		return
	select_star(found)
	look_target()

func look_target() -> void:
	if target < 0: return
	var p := points[target]
	if camera.position.distance_to(p) > 0.00001:
		camera.look_at(p,Vector3.UP)
		pitch = camera.rotation.x
		yaw = camera.rotation.y

func start_travel() -> void:
	if view_mode == "space" and target >= 0:
		travel = true
		look_target()

func _unhandled_input(event: InputEvent) -> void:
	if event is InputEventKey and event.pressed and not event.echo:
		if event.keycode == KEY_TAB:
			toggle_stations()
			get_viewport().set_input_as_handled()
		elif event.keycode == KEY_ESCAPE: overlay.hide()
		elif event.keycode == KEY_F and not overlay.visible: start_travel()
	if event is InputEventMouseButton:
		if event.button_index == MOUSE_BUTTON_RIGHT:
			drag = event.pressed
		elif event.pressed and event.button_index == MOUSE_BUTTON_WHEEL_UP:
			speed = minf(speed*1.5,5000.0)
			orbit_radius = maxf(2.0,orbit_radius*0.85)
		elif event.pressed and event.button_index == MOUSE_BUTTON_WHEEL_DOWN:
			speed = maxf(speed/1.5,0.03)
			orbit_radius = minf(500.0,orbit_radius*1.18)
		elif event.pressed and event.button_index == MOUSE_BUTTON_LEFT and view_mode == "space":
			pick_star(event.position)
	if event is InputEventMouseMotion and drag:
		if view_mode == "space":
			travel = false
			yaw -= event.relative.x*0.004
			pitch = clampf(pitch-event.relative.y*0.004,-1.55,1.55)
			camera.rotation = Vector3(pitch,yaw,0)
		else: lab_angle -= event.relative.x*0.007

func pick_star(screen_pos: Vector2) -> void:
	var best := 18.0
	var idx := -1
	for i in range(points.size()):
		if camera.is_position_behind(points[i]): continue
		var d := camera.unproject_position(points[i]).distance_to(screen_pos)
		if d < best:
			best = d
			idx = i
	if idx >= 0: select_star(idx)

func _process(delta: float) -> void:
	if camera == null: return
	if view_mode == "space":
		var focused := get_viewport().gui_get_focus_owner()
		if not focused is LineEdit and not focused is TextEdit:
			var movement := Vector3.ZERO
			if Input.is_physical_key_pressed(KEY_W): movement.z -= 1
			if Input.is_physical_key_pressed(KEY_S): movement.z += 1
			if Input.is_physical_key_pressed(KEY_A): movement.x -= 1
			if Input.is_physical_key_pressed(KEY_D): movement.x += 1
			if Input.is_physical_key_pressed(KEY_Q): movement.y -= 1
			if Input.is_physical_key_pressed(KEY_E): movement.y += 1
			if movement.length_squared() > 0:
				travel = false
				camera.position += camera.global_basis*movement.normalized()*speed*delta
		if travel and target >= 0:
			var v := points[target]-camera.position
			if v.length() <= 0.03: travel = false
			else:
				camera.position += v.normalized()*minf(v.length()-0.025,maxf(speed,v.length()*0.8)*delta)
				look_target()
		var remaining := "  ·  target %.2f ly" % (camera.position.distance_to(points[target])*3.26156) if target >= 0 else ""
		hud.text = str(source.get("name","No data"))+"  |  "+str(rows.size())+" records  |  %.2f pc from Sun  |  %.2f pc/s display speed" % [camera.position.length(),speed]+remaining
	else:
		camera.position = lab_focus+Vector3(cos(lab_angle)*orbit_radius,orbit_radius*0.55,sin(lab_angle)*orbit_radius)
		camera.look_at(lab_focus)
		clock += delta
		if is_instance_valid(moving_body) and not lab_motion.is_empty():
			moving_body.position = lab_motion[int(clock*22.0)%lab_motion.size()]
		if is_instance_valid(wave_mesh) and not wave_frames.is_empty():
			var next := int(clock*4.0)%wave_frames.size()
			if next != wave_index:
				wave_index = next
				wave_mesh.mesh = height_mesh(wave_frames[next],5.0,0.0,true)
	if OS.has_feature("web") and Engine.get_process_frames()%30 == 0: publish()

func sphere(parent: Node, p: Vector3, radius: float, c: Color, unlit: bool = false) -> MeshInstance3D:
	var n := MeshInstance3D.new()
	var m := SphereMesh.new()
	m.radius = radius
	m.height = radius*2
	m.radial_segments = 16
	m.rings = 8
	n.mesh = m
	var mat := StandardMaterial3D.new()
	mat.albedo_color = c
	if unlit: mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	n.material_override = mat
	parent.add_child(n)
	n.position = p
	return n

func begin_lab(name: String) -> void:
	travel = false
	view_mode = name
	stars_node.hide()
	sun.hide()
	lab_world.show()
	for child in lab_world.get_children():
		lab_world.remove_child(child)
		child.queue_free()
	lab_motion.clear()
	wave_frames.clear()
	wave_mesh = null
	moving_body = null
	clock = 0.0
	lab_focus = Vector3.ZERO
	orbit_radius = 32
	hud.text = "Observatory · "+name
	target_label.text = name
	info.text = "Mathematical model · display scale is illustrative"
	publish()

func height_mesh(h: Array, amplitude: float, offset: float, wave: bool = false) -> ArrayMesh:
	var n := h.size()
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	for y in range(n-1):
		for x in range(n-1):
			for p in [Vector2i(x,y),Vector2i(x,y+1),Vector2i(x+1,y),Vector2i(x+1,y),Vector2i(x,y+1),Vector2i(x+1,y+1)]:
				var v := float(h[p.y][p.x])
				var c := Color("#244f53").lerp(Color("#bad2a2"),clampf(v/100.0,0,1))
				if wave: c = Color("#2559a5").lerp(Color("#ffd48a"),clampf((v+1.0)/2.0,0,1))
				st.set_color(c)
				st.add_vertex(Vector3(p.x-(n-1)/2.0,v*amplitude+offset,-(p.y-(n-1)/2.0)))
	st.generate_normals()
	return st.commit()

func terrain(q: Dictionary) -> void:
	begin_lab("Terrain expedition")
	var g: Dictionary = q.get("geometry",{})
	var t: Variant = g.get("terrain")
	if t == null: return
	var h: Array = t["heights"]
	var n := MeshInstance3D.new()
	n.mesh = height_mesh(h,0.14,-6.0)
	var mat := StandardMaterial3D.new()
	mat.vertex_color_use_as_albedo = true
	mat.cull_mode = BaseMaterial3D.CULL_DISABLED
	n.material_override = mat
	lab_world.add_child(n)
	orbit_radius = 70
	for p in t["probes"]:
		var a := Vector3(float(p[0])-(h.size()-1)/2.0,float(h[int(p[1])][int(p[0])])*0.14-5.4,-(float(p[1])-(h.size()-1)/2.0))
		sphere(lab_world,a,0.5,ACCENT,true)
	info.text = "Synthetic seed "+str(t["seed"])+" · "+str(h.size())+" × "+str(h.size())+" measured grid · cyan survey probes"

func draw_line(positions: PackedVector3Array, tint: Color) -> void:
	if positions.size() < 2: return
	var node := MeshInstance3D.new()
	var mesh := ImmediateMesh.new()
	var mat := StandardMaterial3D.new()
	mat.albedo_color = tint
	mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	mesh.surface_begin(Mesh.PRIMITIVE_LINE_STRIP,mat)
	for p in positions: mesh.surface_add_vertex(p)
	mesh.surface_end()
	node.mesh = mesh
	lab_world.add_child(node)

func draw_route(q: Dictionary) -> void:
	var ps := PackedVector3Array()
	for p in q.get("points",[]): ps.append(Vector3(float(p[0]),float(p[1]),float(p[2])))
	draw_line(ps,Color("#ffd781"))
	info.text = "Optimal synthetic route · validated cost "+str(q.get("cost"))

func orbit(q: Dictionary) -> void:
	begin_lab("Orbital mechanics")
	for p in q.get("positions",[]): lab_motion.append(Vector3(float(p[0]),float(p[2]),-float(p[1]))*10.0)
	draw_line(lab_motion,ACCENT)
	sphere(lab_world,Vector3.ZERO,1.2,Color("#ffcd84"),true)
	moving_body = sphere(lab_world,Vector3.ZERO,0.45,Color("#91c8fc"),true)
	info.text = "Numerical two-body model · "+str(lab_motion.size())+" positions · normalized time and units"

func waves(q: Dictionary) -> void:
	begin_lab("Wave chamber")
	wave_frames = q.get("frames",[])
	if wave_frames.is_empty(): return
	wave_mesh = MeshInstance3D.new()
	wave_index = 0
	wave_mesh.mesh = height_mesh(wave_frames[0],5.0,0.0,true)
	var mat := StandardMaterial3D.new()
	mat.vertex_color_use_as_albedo = true
	mat.cull_mode = BaseMaterial3D.CULL_DISABLED
	wave_mesh.material_override = mat
	lab_world.add_child(wave_mesh)
	info.text = "Numerical periodic linear wave · "+str(wave_frames.size())+" calculated frames"

func atlas(q: Dictionary) -> void:
	begin_lab(str(q.get("title","Scientific atlas")))
	for pt in q.get("points",[]):
		var p: Array = pt["xyz"]
		sphere(lab_world,Vector3(float(p[0]),float(p[2]),-float(p[1])),0.5 if pt["selected"] else 0.14,Color("#ffd781") if pt["selected"] else Color("#a5cbff"),true)
	info.text = str(q.get("rows",0))+" source records · "+str(q.get("displayed",0))+" displayed. "+str(q.get("limitations",""))

func publish() -> void:
	if not OS.has_feature("web"): return
	var data := {"mode":view_mode,"layer":layer_id,"count":rows.size(),"target":str(rows[target][1]) if target>=0 and target<rows.size() else "","camera":[camera.position.x,camera.position.y,camera.position.z],"lab_nodes":lab_world.get_child_count(),"station":stations.last_station if stations else "","status":stations.last_status if stations else "","error":last_error}
	JavaScriptBridge.get_interface("window").possiblyUniverseState = JSON.stringify(data)

func _command(args: Array) -> void:
	if args.is_empty(): return
	match str(args[0]):
		"layer": load_layer(str(args[1]))
		"find": find_star(str(args[1]))
		"travel": start_travel()
		"home": home()
		"station": stations.open_station(str(args[1]))
		"run": stations.run_station()
		"show": toggle_stations()
		"space": return_space()
	publish()
