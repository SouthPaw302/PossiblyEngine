extends Control
# Native presentation only. The local Python bridge owns all evidence mutations.
const BG = Color("#08121f")
const PANEL = Color("#111f30")
const LINE = Color("#263c50")
const INK = Color("#e2edf6")
const MUTED = Color("#9bb1c7")
const ACCENT = Color("#6ce0c1")
var domain: String = "terrain"
var remembered: Dictionary = {}
var domain_keys: Array[String] = ["terrain","stellar","artifact"]
const ArtifactPanel = preload("res://artifact_panel.gd")
const AtlasPresentation = preload("res://atlas_presentation.gd")
var atlas_environment: Environment
var atlas_light: DirectionalLight3D
var artifact_panel: ArtifactPanel
var solver_content: HBoxContainer
var artifact_toggle: OptionButton
var catalogue_filters: Dictionary = {}
var packet: Dictionary = {}
var db_path: String
var python: String
var status: Label
var headline: Label
var counts: Label
var caption_line: Label
var details: RichTextLabel
var evidence: RichTextLabel
var candidates: ItemList
var field_picker: OptionButton
var uncertainty_picker: OptionButton
var value_input: LineEdit
var sigma_input: LineEdit
var domain_picker: OptionButton
var history_picker: OptionButton
var undo_button: Button
var add_button: Button
var partial_button: Button
var reset_button: Button
var angle: HSlider
var zoom: HSlider
var viewport: SubViewport
var scene: Node3D
var camera: Camera3D
var objects: Node3D
var refreshing := false
var web_busy := false
var game_mode := false
var game_request_id := ""
var game_left: VBoxContainer
var game_right: VBoxContainer
var game_top: HBoxContainer
var game_sub: HBoxContainer
var game_focus := Vector3.ZERO
var game_pitch := 0.60
var explorer_deck: Control
var atlas_focus := Vector3.ZERO
var atlas_focus_valid := false
var stream_release := ""
var stream_epoch := 0
var stream_busy := false
var stream_clock := 0.0
var stream_center := Vector3(999,999,999)
var stream_node: MultiMeshInstance3D
var stream_nearest: Dictionary = {}
var stream_selected_id := ""
var camera_tween: Tween
var wave_frames: Array = []
var wave_times: Array = []
var wave_mesh: MeshInstance3D
var wave_index := 0
var wave_clock := 0.0
var wave_playing := false
var wave_active := false
var orbit_active := false
var orbit_positions: Array = []
var orbit_body: MeshInstance3D
var orbit_index := 0
var orbit_clock := 0.0
var web_logs: Dictionary = {"terrain": [], "stellar": []}
var web_callback: JavaScriptObject
var web_partial_limit := 0
var test_dir := ""
var test_errors: Array[String] = []

func _ready() -> void:
	var args = OS.get_cmdline_user_args()
	var artifact_test_source := ""
	for i in range(args.size()-1):
		if args[i] == "--artifact-test": artifact_test_source = args[i+1]
	python = OS.get_environment("POSSIBLY_PYTHON")
	if python.is_empty(): python = "python3"
	db_path = OS.get_environment("POSSIBLY_NAV_DB")
	if db_path.is_empty(): db_path = ProjectSettings.globalize_path("user://navigator.sqlite")
	for i in range(args.size()-1):
		if args[i] == "--db": db_path = args[i+1]
		if args[i] == "--self-test": test_dir = args[i+1]
	theme = Theme.new()
	theme.default_font_size = 15
	_build()
	if OS.has_feature("web"):
		var storage = JavaScriptBridge.get_interface("sessionStorage")
		if storage != null:
			var saved: Variant = JSON.parse_string(str(storage.getItem("possibly-observations-v1"))) if storage.getItem("possibly-observations-v1") != null else null
			if saved is Dictionary:
				for key in ["terrain","stellar"]:
					if saved.get(key) is Array and saved[key].size() <= 12: web_logs[key] = saved[key]
		web_callback = JavaScriptBridge.create_callback(_web_command)
		JavaScriptBridge.get_interface("window").possiblyGodotCommand = web_callback
		_web_start.call_deferred()
	else:
		_refresh()
	if not artifact_test_source.is_empty(): call_deferred("_artifact_test", artifact_test_source)
	elif not test_dir.is_empty(): call_deferred("_self_test")

func style(fill: Color, border: Color = LINE) -> StyleBoxFlat:
	var s = StyleBoxFlat.new()
	s.bg_color = fill
	s.border_color = border
	s.set_border_width_all(1)
	s.set_corner_radius_all(8)
	s.content_margin_left = 12
	s.content_margin_right = 12
	s.content_margin_top = 8
	s.content_margin_bottom = 8
	return s

func label(text: String, size: int = 15, color: Color = INK) -> Label:
	var l = Label.new()
	l.text = text
	l.add_theme_font_size_override("font_size", size)
	l.add_theme_color_override("font_color", color)
	return l

func button(text: String) -> Button:
	var b = Button.new()
	b.text = text
	b.add_theme_stylebox_override("normal", style(Color("#1b3448")))
	b.add_theme_stylebox_override("hover", style(Color("#285064"), ACCENT))
	b.add_theme_stylebox_override("pressed", style(Color("#245b59"), ACCENT))
	b.add_theme_stylebox_override("disabled", style(PANEL))
	return b

func panel(parent: Container, min_width: int = 0) -> VBoxContainer:
	var p = PanelContainer.new()
	p.custom_minimum_size.x = min_width
	p.add_theme_stylebox_override("panel", style(PANEL))
	p.size_flags_vertical = Control.SIZE_EXPAND_FILL
	parent.add_child(p)
	var v = VBoxContainer.new()
	v.add_theme_constant_override("separation", 9)
	p.add_child(v)
	return v

func rich(parent: Container, min_height: int) -> RichTextLabel:
	var r = RichTextLabel.new()
	r.bbcode_enabled = false
	r.custom_minimum_size.y = min_height
	r.size_flags_vertical = Control.SIZE_EXPAND_FILL
	r.add_theme_color_override("default_color", INK)
	r.add_theme_font_size_override("normal_font_size", 14)
	parent.add_child(r)
	return r

func _build() -> void:
	var bg = ColorRect.new()
	bg.color = BG
	bg.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	bg.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(bg)
	var margin = MarginContainer.new()
	margin.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	for k in ["margin_left","margin_top","margin_right","margin_bottom"]: margin.add_theme_constant_override(k, 14)
	add_child(margin)
	var outer = VBoxContainer.new()
	outer.add_theme_constant_override("separation", 10)
	margin.add_child(outer)
	var top = HBoxContainer.new()
	game_top = top
	outer.add_child(top)
	var brand = label("POSSIBLY / ENGINE", 24, ACCENT)
	brand.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	top.add_child(brand)
	top.add_child(label("VIRTUAL NAVIGATOR     /     " + ("WEB · HTTP" if OS.has_feature("web") else "LOCAL CPU"), 14, MUTED))
	artifact_toggle = OptionButton.new()
	artifact_toggle.add_item("Possibility spaces")
	artifact_toggle.add_item("Computational Artifact Analysis")
	top.add_child(artifact_toggle)
	artifact_toggle.item_selected.connect(_workspace_selected)
	var sub = HBoxContainer.new()
	game_sub = sub
	outer.add_child(sub)
	headline = label("Loading mathematical space", 20)
	headline.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	sub.add_child(headline)
	status = label("CONNECTING", 17, ACCENT)
	sub.add_child(status)
	counts = label("", 14, MUTED)
	outer.add_child(counts)
	var content = HBoxContainer.new()
	solver_content = content
	content.size_flags_vertical = Control.SIZE_EXPAND_FILL
	content.add_theme_constant_override("separation", 10)
	outer.add_child(content)
	var left = panel(content, 250)
	game_left = left
	left.add_child(label("01  /  CONSTRAINTS", 17, ACCENT))
	domain_picker = OptionButton.new()
	domain_picker.add_item("Procedural terrain")
	domain_picker.add_item("Synthetic stellar field")
	domain_picker.add_item("Computational Artifact Analysis")
	var directory = OS.get_environment("POSSIBLY_CATALOGUE_DIR")
	if not directory.is_empty():
		var manifest = JSON.parse_string(FileAccess.get_file_as_string(directory.path_join("manifest.json")))
		if manifest is Dictionary and manifest.get("schema") == "possibly.catalogue-manifest.v1":
			for entry in manifest["layers"]:
				domain_keys.append("catalogue-"+str(entry["key"]))
				domain_picker.add_item(str(entry["title"]))
	left.add_child(domain_picker)
	domain_picker.item_selected.connect(_switch_domain)
	left.add_child(label("Add synthetic observation", 14, MUTED))
	field_picker = OptionButton.new()
	left.add_child(field_picker)
	value_input = LineEdit.new()
	value_input.placeholder_text = "Canonical decimal value"
	left.add_child(value_input)
	uncertainty_picker = OptionButton.new()
	uncertainty_picker.add_item("Exact constraint")
	uncertainty_picker.add_item("Gaussian uncertainty")
	left.add_child(uncertainty_picker)
	sigma_input = LineEdit.new()
	sigma_input.placeholder_text = "Positive standard deviation"
	sigma_input.visible = false
	left.add_child(sigma_input)
	uncertainty_picker.item_selected.connect(func(i): sigma_input.visible = i == 1)
	add_button = button("Add evidence + solve")
	left.add_child(add_button)
	add_button.pressed.connect(_add_observation)
	partial_button = button("Test limited search")
	left.add_child(partial_button)
	partial_button.pressed.connect(func(): _refresh(0, 1))
	reset_button = button("Full search")
	left.add_child(reset_button)
	reset_button.pressed.connect(func():
		catalogue_filters.erase(domain)
		_refresh())
	left.add_child(label("Evidence / provenance", 14, MUTED))
	evidence = rich(left, 110)
	var middle = panel(content)
	middle.get_parent().size_flags_horizontal = Control.SIZE_EXPAND_FILL
	middle.add_child(label("02  /  POSSIBILITY VIEW", 17, ACCENT))
	var container = SubViewportContainer.new()
	container.stretch = true
	container.custom_minimum_size = Vector2(420, 280)
	container.size_flags_vertical = Control.SIZE_EXPAND_FILL
	middle.add_child(container)
	viewport = SubViewport.new()
	viewport.own_world_3d = true
	viewport.render_target_update_mode = SubViewport.UPDATE_ALWAYS
	container.add_child(viewport)
	scene = Node3D.new()
	viewport.add_child(scene)
	var env = WorldEnvironment.new()
	env.environment = Environment.new()
	env.environment.background_mode = Environment.BG_COLOR
	env.environment.background_color = Color("#091526")
	env.environment.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	env.environment.ambient_light_color = Color("#a3c7d8")
	env.environment.ambient_light_energy = 0.75
	scene.add_child(env)
	var sun = DirectionalLight3D.new()
	sun.rotation_degrees = Vector3(-55,-25,0)
	sun.light_energy = 1.1
	scene.add_child(sun)
	atlas_environment = env.environment
	atlas_light = sun
	objects = Node3D.new()
	scene.add_child(objects)
	camera = Camera3D.new()
	camera.projection = Camera3D.PROJECTION_ORTHOGONAL
	camera.current = true
	scene.add_child(camera)
	var controls = HBoxContainer.new()
	middle.add_child(controls)
	controls.add_child(label("Orbit",14,MUTED))
	angle = HSlider.new()
	angle.min_value = 0
	angle.max_value = 360
	angle.value = 40
	angle.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	controls.add_child(angle)
	controls.add_child(label("Zoom",14,MUTED))
	zoom = HSlider.new()
	zoom.min_value = 12
	zoom.max_value = 60
	zoom.value = 39
	zoom.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	controls.add_child(zoom)
	angle.value_changed.connect(func(_v): _camera())
	zoom.value_changed.connect(func(_v): _camera())
	caption_line = label("Illustrative geometry; not a new observation.", 13, MUTED)
	caption_line.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	middle.add_child(caption_line)
	var right = panel(content, 300)
	game_right = right
	right.add_child(label("03  /  STATE INSPECTOR", 17, ACCENT))
	candidates = ItemList.new()
	candidates.custom_minimum_size.y = 128
	candidates.size_flags_vertical = Control.SIZE_EXPAND_FILL
	right.add_child(candidates)
	candidates.item_selected.connect(func(i): 
		if not refreshing: _refresh(i, web_partial_limit if OS.has_feature("web") else 0))
	details = rich(right, 150)
	right.add_child(label("Snapshot timeline", 14, MUTED))
	history_picker = OptionButton.new()
	right.add_child(history_picker)
	history_picker.item_selected.connect(_choose_history)
	undo_button = button("Previous snapshot / undo")
	right.add_child(undo_button)
	undo_button.pressed.connect(_undo)
	artifact_panel = ArtifactPanel.new()
	outer.add_child(artifact_panel)
	artifact_panel.setup(python)
	artifact_panel.hide()
	outer.add_child(label("EVIDENCE FIRST   ·   Camera and candidate preview never rewrite a state   ·   No physical epoch propagation", 13, MUTED))
	_camera()

func _request(extra: PackedStringArray) -> Dictionary:
	var bridge = ProjectSettings.globalize_path("res://../tools/navigator_bridge.py").simplify_path()
	var args = PackedStringArray([bridge,"--db",db_path,"--domain",domain])
	args.append_array(extra)
	var output: Array = []
	var code = OS.execute(python,args,output,true)
	var raw = "" if output.is_empty() else str(output[0])
	var parser = JSON.new()
	var parsed: Variant = null
	if not raw.strip_edges().is_empty() and parser.parse(raw) == OK: parsed = parser.data
	if code != 0 or not parsed is Dictionary or parsed.get("schema") != "possibly.navigator.v1" or parsed.has("error"):
		status.text = "REQUEST ERROR"
		var message = str(parsed.get("error","Bridge did not return a valid response")) if parsed is Dictionary else "Bridge unavailable"
		details.text = message
		push_error("Navigator bridge exit "+str(code)+"; entry "+bridge+"; response "+raw.left(1200))
		return {}
	return parsed

func _refresh(candidate: int = 0, limit: int = 0) -> void:
	if domain == "artifact": return
	if OS.has_feature("web"):
		_web_refresh(candidate, limit)
		return
	var args = PackedStringArray(["--candidate",str(candidate)])
	if remembered.has(domain) and not domain.begins_with("catalogue-"): args.append_array(PackedStringArray(["--state",str(remembered[domain])]))
	if catalogue_filters.has(domain): args.append_array(PackedStringArray(catalogue_filters[domain]))
	if limit > 0: args.append_array(PackedStringArray(["--limit",str(limit)]))
	var r = _request(args)
	if not r.is_empty(): _apply(r)

func _workspace_selected(i: int) -> void:
	if i == 1:
		_switch_domain(domain_keys.find("artifact"))
	elif domain == "artifact":
		_switch_domain(0)

func _switch_domain(i: int) -> void:
	if refreshing or web_busy or i < 0 or i >= domain_keys.size(): return
	domain = domain_keys[i]
	domain_picker.select(i)
	var is_artifact = domain == "artifact"
	artifact_toggle.select(1 if is_artifact else 0)
	solver_content.visible = not is_artifact
	artifact_panel.visible = is_artifact
	if is_artifact:
		headline.text = "Computational Artifact Analysis"
		status.text = "WEB WORKSPACE" if OS.has_feature("web") else "LOCAL WORKSPACE"
		counts.text = "Tilma Observatory · source-pixel coordinates · no solver claims"
		return
	_refresh()

func _add_observation() -> void:
	if web_busy or packet.is_empty() or field_picker.selected < 0: return
	var field: Dictionary = packet["fields"][field_picker.selected]
	if domain.begins_with("catalogue-"):
		catalogue_filters[domain] = ["--filter",str(field["name"]),"eq",value_input.text.strip_edges()]
		_refresh()
		return
	var kind = "exact" if uncertainty_picker.selected == 0 else "stddev"
	if OS.has_feature("web"):
		var log: Array = web_logs[domain].duplicate(true)
		if log.size() >= 12:
			status.text = "OBSERVATION BUDGET"
			return
		log.append({"variable":str(field["name"]),"value":value_input.text.strip_edges(),"kind":kind,"sigma":sigma_input.text.strip_edges() if kind == "stddev" else null})
		_web_refresh(0, 0, log)
		return
	var args = PackedStringArray(["--state",str(packet["state_id"]),"--observe",str(field["name"]),value_input.text.strip_edges(),"--kind",kind])
	if kind == "stddev": args.append_array(PackedStringArray(["--sigma",sigma_input.text.strip_edges()]))
	var r = _request(args)
	if not r.is_empty():
		value_input.clear()
		_apply(r)

func _choose_history(i: int) -> void:
	if refreshing or web_busy or i < 0: return
	if OS.has_feature("web"):
		if not domain.begins_with("catalogue-"):
			var log: Array = web_logs[domain].slice(0, maxi(0, web_logs[domain].size()-i))
			_web_refresh(0, 0, log)
		return
	remembered[domain] = packet["history"][i]["id"]
	_refresh()

func _undo() -> void:
	if packet.get("history",[]).size() > 1: _choose_history(1)

func _apply(r: Dictionary) -> void:
	refreshing = true
	packet = r
	remembered[domain] = r["state_id"]
	headline.text = r["title"]
	var solver: Dictionary = r["solver"]
	var outcome = str(solver["status"])
	status.text = outcome.to_upper()
	var is_catalogue = r.has("catalogue")
	if is_catalogue: status.text = "CATALOGUE MATCHES"
	add_button.text = "Filter exact value" if is_catalogue else "Add evidence + solve"
	partial_button.disabled = is_catalogue
	uncertainty_picker.disabled = is_catalogue
	sigma_input.visible = not is_catalogue and uncertainty_picker.selected == 1
	reset_button.text = "Clear filter" if is_catalogue else "Full search"
	status.add_theme_color_override("font_color",Color("#ff928c") if outcome in ["inconsistent","error"] else Color("#f5c47f") if outcome in ["partial","timeout","ambiguous"] else ACCENT)
	counts.text = "%s / %s candidates visited   ·   %s admitted   ·   %s" % [solver.get("visited",0),solver.get("domain_count",0),solver.get("admitted_count",0),"complete declared search" if solver["complete"] else "INCOMPLETE / no proof"]
	var prev_field = field_picker.selected
	field_picker.clear()
	for f in r["fields"]: field_picker.add_item(str(f["label"]))
	field_picker.select(clampi(prev_field,0,field_picker.item_count-1))
	candidates.clear()
	var weights = solver.get("posterior",{})
	var ws = weights.get("weights") if weights is Dictionary else null
	if is_catalogue: counts.text = "%s matches · %s unknown · %s excluded · bounded catalogue only" % [solver.get("admitted_count",0),r["catalogue"]["unknown"],r["catalogue"]["excluded"]]
	for i in range(solver.get("candidates",[]).size()):
		var row: Dictionary = solver["candidates"][i]
		var name_text = "Seed "+str(row.get("seed")) if domain == "terrain" else "Star "+str(int(row.get("index",0))+1)
		if is_catalogue: name_text = str(r["catalogue"]["labels"][i])
		if ws is Array: name_text += "   %.3f" % float(ws[i])
		candidates.add_item(name_text)
	if r["selected_index"] != null: candidates.select(int(r["selected_index"]))
	var ev_lines: Array[String] = []
	for e in r["evidence"]:
		var v: Dictionary = e["record"]
		ev_lines.append("%s = %s %s\n%s / %s\n%s" % [v["variable"],v["value"],v["unit"],v["class"],v["origin"],JSON.stringify(v["uncertainty"])])
		for src in e["sources"]:
			ev_lines.append("Source: "+str(src["locator"])+"\n"+str(src["rights"]["attribution"])+"\nDigest: "+str(src["content_sha256"]).substr(0,16)+"…")
	evidence.text = "\n\n".join(ev_lines) if not ev_lines.is_empty() else "No observations yet.\nAll displayed candidates are synthetic possibilities."
	var summary_text = str(r["description"])+"\n\nSTATE\n"+str(r["state_id"])+"\n\nFRAME\n"+str(r["frame"]["body"]["definition"])
	summary_text += "\n\nSELECTED\n"+JSON.stringify(r["selected"],"  ")
	summary_text += "\n\nPROOF\n"+str(solver.get("proof"))+"\nCoverage: "+str(weights.get("coverage") if weights is Dictionary else null)
	summary_text += "\n\nReceipt\n"+str(r["receipt_id"])
	if is_catalogue:
		summary_text += "\n\nSelected record state\n"+str(r.get("selected_state_id"))+"\n\nSOURCE\n"+JSON.stringify(r["catalogue"]["source"],"  ")
	details.text = summary_text
	history_picker.clear()
	for i in range(r["history"].size()):
		history_picker.add_item(("Current" if i == 0 else "Previous "+str(i))+" · "+str(r["history"][i]["note"]))
	history_picker.select(0)
	undo_button.disabled = r["history"].size() < 2
	_draw_geometry()
	refreshing = false
	if OS.has_feature("web"):
		JavaScriptBridge.get_interface("window").possiblyGodotState = JSON.stringify({"domain":domain,"state_id":r["state_id"],"status":solver["status"],"candidate":r["selected_index"],"admitted":solver.get("admitted_count",0),"evidence":r["evidence"].size(),"geometry_nodes":objects.get_child_count(),"game_mode":game_mode,"game_request_id":game_request_id,"receipt_id":r["receipt_id"]})

func _material(c: Color) -> StandardMaterial3D:
	var m = StandardMaterial3D.new()
	m.albedo_color = c
	m.roughness = 0.9
	return m

func _draw_geometry() -> void:
	AtlasPresentation.configure(atlas_environment,atlas_light,"terrestrial" if game_mode and domain=="terrain" else "laboratory")
	for child in objects.get_children():
		objects.remove_child(child)
		child.queue_free()
	var g: Dictionary = packet["geometry"]
	if domain == "terrain" and g["terrain"] != null:
		var t: Dictionary = g["terrain"]
		var h: Array = t["heights"]
		var n: int = int(t["size"])
		var st = SurfaceTool.new()
		st.begin(Mesh.PRIMITIVE_TRIANGLES)
		for y in range(n-1):
			for x in range(n-1):
				for p in [Vector2i(x,y),Vector2i(x,y+1),Vector2i(x+1,y),Vector2i(x+1,y),Vector2i(x,y+1),Vector2i(x+1,y+1)]:
					var height: float = float(h[p.y][p.x])
					var color = Color("#356b7a").lerp(Color("#d8c699"),height/100.0)
					if game_mode:
						color = Color("#284d49").lerp(Color("#658d51"),clampf(height/55.0,0,1)) if height < 55 else Color("#658d51").lerp(Color("#e6d8bd"),clampf((height-55)/45.0,0,1))
					st.set_color(color)
					st.add_vertex(Vector3(p.x-(n-1)/2.0,height*0.14-6.0,-(p.y-(n-1)/2.0)))
		st.generate_normals()
		var terrain = MeshInstance3D.new()
		terrain.mesh = st.commit()
		var m = _material(Color.WHITE)
		m.vertex_color_use_as_albedo = true
		m.cull_mode = BaseMaterial3D.CULL_DISABLED
		terrain.material_override = m
		objects.add_child(terrain)
		for p in t["probes"]:
			var x = int(p[0])
			var y = int(p[1])
			_marker(Vector3(x-(n-1)/2.0,float(h[y][x])*0.14-5.4,-(y-(n-1)/2.0)),0.48,Color("#6ce0c1"))
		caption_line.text = "Seed "+str(t["seed"])+" · "+str(n)+"×"+str(n)+" height field · cyan markers are observation probes"
	elif g["kind"] == "catalogue":
		for pt in g["points"]:
			var xyz: Array = pt["xyz"]
			_marker(Vector3(float(xyz[0]),float(xyz[2]),-float(xyz[1])),0.5 if pt["selected"] else 0.15,Color("#ffd27d") if pt["selected"] else Color("#9dcfff"))
		caption_line.text = "Normalized preview of "+str(g["points"].size())+" catalogue points; no metric scale." if not g["points"].is_empty() else "Catalogue metadata only. No spatial geometry inferred."
	elif domain == "stellar":
		for star in g["stars"]:
			var c = Color("#ffd27d") if star["selected"] else Color("#9dcfff") if star["admitted"] else Color("#37475e")
			_marker(Vector3(float(star["x"]),float(star["z"]),-float(star["y"]))*2.0,0.62 if star["selected"] else 0.35,c)
		caption_line.text = "Seven authored markers · parsec-labelled synthetic coordinates · gold = preview, dim = excluded"
	else:
		caption_line.text = "No admitted candidate available. No geometry invented."
	_camera()

func _marker(p: Vector3, radius: float, c: Color) -> void:
	var node = MeshInstance3D.new()
	var mesh = SphereMesh.new()
	mesh.radius = radius
	mesh.height = radius*2.0
	mesh.radial_segments = 12
	mesh.rings = 6
	node.mesh = mesh
	var m = _material(c)
	m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	node.material_override = m
	objects.add_child(node)
	node.position = p

func _camera() -> void:
	if camera == null: return
	var theta = deg_to_rad(angle.value if angle != null else 40.0)
	if game_mode:
		camera.projection = Camera3D.PROJECTION_PERSPECTIVE
		var radius = zoom.value if zoom != null else 39.0
		camera.position = game_focus + Vector3(cos(theta)*cos(game_pitch)*radius,sin(game_pitch)*radius,sin(theta)*cos(game_pitch)*radius)
		camera.look_at(game_focus)
	else:
		camera.projection = Camera3D.PROJECTION_ORTHOGONAL
		camera.position = Vector3(cos(theta)*42.0,34.0,sin(theta)*42.0)
		camera.look_at(Vector3.ZERO)
		camera.size = zoom.value if zoom != null else 39.0

func _require(ok: bool, msg: String) -> void:
	if not ok: test_errors.append(msg)

func _capture(name: String) -> void:
	await get_tree().process_frame
	await get_tree().process_frame
	await RenderingServer.frame_post_draw
	var image = get_viewport().get_texture().get_image()
	_require(image != null and image.save_png(test_dir.path_join(name+".png")) == OK,"capture "+name)

func _self_test() -> void:
	DirAccess.make_dir_recursive_absolute(test_dir)
	_require(not packet.is_empty(),"initial bridge")
	if packet.is_empty():
		get_tree().quit(2)
		return
	var root_id = str(packet["state_id"])
	_require(packet["solver"]["status"] == "unconstrained" and candidates.item_count == 64,"terrain initial")
	await _capture("terrain")
	angle.value = 120
	zoom.value = 28
	_require(packet["state_id"] == root_id,"camera changed state")
	candidates.select(1)
	candidates.item_selected.emit(1)
	_require(packet["state_id"] == root_id and int(packet["selected_index"]) == 1,"candidate preview changed state")
	partial_button.pressed.emit()
	_require(packet["solver"]["status"] == "partial" and packet["solver"]["proof"] == null,"partial")
	reset_button.pressed.emit()
	_require(packet["solver"]["status"] == "unconstrained","full search")
	# Original Step 23 generator provides a valid exact probe in the first row.
	var expected = str(packet["solver"]["candidates"][0]["h0"])
	field_picker.select(0)
	value_input.text = expected
	add_button.pressed.emit()
	_require(packet["state_id"] != root_id and packet["evidence"].size() == 1,"observation history")
	var first_id = str(packet["state_id"])
	value_input.text = "101"
	add_button.pressed.emit()
	_require(packet["solver"]["status"] == "inconsistent" and candidates.item_count == 0 and packet["evidence"].size() == 2,"conflict retained")
	await _capture("contradiction")
	undo_button.pressed.emit()
	_require(packet["state_id"] == first_id and packet["evidence"].size() == 1,"undo")
	domain_picker.select(1)
	domain_picker.item_selected.emit(1)
	_require(packet["domain"] == "stellar" and candidates.item_count == 7,"stellar switch")
	await _capture("stellar")
	field_picker.select(0)
	value_input.text = "-4"
	add_button.pressed.emit()
	_require(packet["solver"]["status"] == "unique" and candidates.item_count == 1,"stellar unique")
	await _capture("unique")
	domain_picker.select(0)
	domain_picker.item_selected.emit(0)
	_require(packet["state_id"] == first_id,"domain remembers branch")
	if domain_keys.has("catalogue-hyg"):
		var hyg_index = domain_keys.find("catalogue-hyg")
		domain_picker.select(hyg_index)
		domain_picker.item_selected.emit(hyg_index)
		_require(packet.get("domain") == "catalogue-hyg" and candidates.item_count == 1900,"HYG catalogue integration")
		if packet.get("domain") == "catalogue-hyg":
			await _capture("hyg")
			var catalogue_state = str(packet["state_id"])
			angle.value = 90
			_require(packet["state_id"] == catalogue_state,"catalogue camera state")
		domain_picker.select(0)
		domain_picker.item_selected.emit(0)
	for gaia_key in ["catalogue-gaia-dr3","catalogue-gaia-dr4"]:
		if domain_keys.has(gaia_key):
			var gi = domain_keys.find(gaia_key)
			domain_picker.select(gi)
			domain_picker.item_selected.emit(gi)
			_require(packet.get("domain") == gaia_key and candidates.item_count > 0,"Gaia catalogue integration "+gaia_key)
			if packet.get("domain") == gaia_key:
				await _capture(gaia_key)
				var gs = str(packet["state_id"])
				angle.value = 145
				_require(packet["state_id"] == gs,"Gaia camera state")
			domain_picker.select(0)
			domain_picker.item_selected.emit(0)
	var file = FileAccess.open(test_dir.path_join("interaction.json"),FileAccess.WRITE)
	file.store_string(JSON.stringify({"status":"PASS_NATIVE_NAVIGATOR" if test_errors.is_empty() else "FAIL","errors":test_errors,"terrain_root":root_id,"terrain_child":first_id,"final_state":packet["state_id"],"screenshots":4}))
	file.close()
	print("NAVIGATOR_INTERACTION ",JSON.stringify(test_errors))
	get_tree().quit(0 if test_errors.is_empty() else 1)

func _artifact_test(path: String) -> void:
	_switch_domain(domain_keys.find("artifact"))
	_require(artifact_panel.visible and not solver_content.visible, "artifact workspace")
	artifact_panel.load_source(path)
	_require(not artifact_panel.receipt.is_empty(), "artifact receipt")
	if not artifact_panel.receipt.is_empty():
		_require(int(artifact_panel.receipt["width"]) == 128, "source dimensions")
		artifact_panel.mode.select(1)
		artifact_panel._show_layer()
		_require(artifact_panel.image_view.texture != null, "negative layer")
		artifact_panel.zoom.value = 2.0
		_require(artifact_panel.image_view.custom_minimum_size.x == 256, "display zoom")
		await get_tree().process_frame
		artifact_panel.selected_points.clear()
		var event = InputEventMouseButton.new()
		event.button_index = MOUSE_BUTTON_LEFT
		event.pressed = true
		event.position = Vector2(20,20)
		artifact_panel._image_input(event)
		event.position = Vector2(40,20)
		artifact_panel._image_input(event)
		_require(artifact_panel.selected_points.size() == 2 and artifact_panel.coordinates.text.contains("Distance"), "point measurement")
	_switch_domain(0)
	_require(solver_content.visible and not artifact_panel.visible and packet.get("domain") == "terrain", "return to terrain")
	print("ARTIFACT_NAVIGATOR_TEST ",JSON.stringify(test_errors))
	get_tree().quit(0 if test_errors.is_empty() else 1)

# Web transport: same-origin Python API, never OS.execute on this path.
func _web_api(path: String, payload: Variant = null) -> Dictionary:
	var http = HTTPRequest.new()
	http.timeout = 75 if path == "game/atlas/guide" else 30
	add_child(http)
	var url = str(JavaScriptBridge.get_interface("window").location.origin) + "/api/" + path
	var code = http.request(url, PackedStringArray(["Content-Type: application/json"]) if payload != null else PackedStringArray(), HTTPClient.METHOD_POST if payload != null else HTTPClient.METHOD_GET, JSON.stringify(payload) if payload != null else "")
	if code != OK:
		http.queue_free()
		return {"error":"HTTP request could not start"}
	var response: Array = await http.request_completed
	http.queue_free()
	var data: Variant = JSON.parse_string(response[3].get_string_from_utf8())
	if response[0] != HTTPRequest.RESULT_SUCCESS or response[1] != 200 or not data is Dictionary:
		return {"error":str(data.get("detail","API error")) if data is Dictionary else "HTTP error " + str(response[1])}
	return data

func _web_lock(active: bool) -> void:
	web_busy = active
	if OS.has_feature("web"):
		JavaScriptBridge.get_interface("window").possiblyGodotBusy = active
	domain_picker.disabled = active
	artifact_toggle.disabled = active
	add_button.disabled = active
	partial_button.disabled = active or domain.begins_with("catalogue-")
	reset_button.disabled = active
	history_picker.disabled = active
	undo_button.disabled = active or packet.get("history",[]).size() < 2
	candidates.mouse_filter = Control.MOUSE_FILTER_IGNORE if active else Control.MOUSE_FILTER_STOP

func _web_start() -> void:
	_web_lock(true)
	var health: Dictionary = await _web_api("health")
	for entry in health.get("catalogues",[]):
		var key = "catalogue-" + str(entry["key"])
		if not domain_keys.has(key):
			domain_keys.append(key)
			domain_picker.add_item(str(entry["title"]))
	_web_lock(false)
	await _web_refresh()
	# Explicit URL mode avoids ambiguous JS eval return types on exported builds.
	var query := str(JavaScriptBridge.get_interface("window").location.search)
	if not query.contains("embedded=1"):
		_install_explorer()

func _install_explorer() -> void:
	if is_instance_valid(explorer_deck): return
	explorer_deck = preload("res://explorer_deck.gd").new()
	var outer = game_top.get_parent()
	outer.add_child(explorer_deck)
	outer.move_child(explorer_deck,0)
	explorer_deck.setup(self)

func _web_refresh(candidate: int = 0, limit: int = 0, pending: Variant = null) -> void:
	if web_busy or domain == "artifact": return
	_web_lock(true)
	status.text = "COMPUTING"
	var payload: Dictionary
	var route: String
	if domain.begins_with("catalogue-"):
		route = "catalogue"
		payload = {"key":domain.trim_prefix("catalogue-"),"candidate":candidate}
		if catalogue_filters.has(domain):
			var f: PackedStringArray = catalogue_filters[domain]
			payload.merge({"column":f[1],"op":f[2],"value":f[3]})
	else:
		route = "navigate"
		payload = {"domain":domain,"candidate":candidate,"limit":limit if limit > 0 else null,"observations":web_logs[domain] if pending == null else pending,"render_extent":96 if game_mode and domain == "terrain" else 32}
	var result: Dictionary = await _web_api(route,payload)
	if result.get("schema") == "possibly.navigator.v1":
		if route == "navigate":
			web_logs[domain] = result["observation_log"]
			var storage = JavaScriptBridge.get_interface("sessionStorage")
			if storage != null: storage.setItem("possibly-observations-v1",JSON.stringify(web_logs))
		web_partial_limit = limit
		if pending != null: value_input.clear()
		_apply(result)
	else:
		status.text = "REQUEST ERROR"
		details.text = str(result.get("error","Invalid navigator packet"))
		if OS.has_feature("web"):
			JavaScriptBridge.get_interface("window").possiblyGodotError = JSON.stringify({"game_request_id":game_request_id,"error":details.text})
	_web_lock(false)

# Browser automation and host integration call the same GUI controls.
func _web_command(args: Array) -> void:
	if args.is_empty() or web_busy: return
	var command = str(args[0])
	if command == "explorer_ask" and args.size() > 1 and is_instance_valid(explorer_deck):
		explorer_deck.ask.text = str(args[1])
		explorer_deck._ask_guide()
	elif command == "explorer_record" and args.size() > 1 and is_instance_valid(explorer_deck):
		explorer_deck.records.value = int(args[1])
		explorer_deck._record()
	elif command == "explorer_nearest" and is_instance_valid(explorer_deck):
		explorer_deck._nearest_star()
	elif command == "explorer_tour" and is_instance_valid(explorer_deck):
		explorer_deck._tour()
	elif command == "orbit_lab" and args.size() > 1:
		_web_orbit(str(args[1]))
	elif command == "atlas_lab" and args.size() > 2:
		_web_atlas(str(args[1]),int(args[2]))
	elif command == "wave":
		_web_wave()
	elif command == "wave_toggle":
		wave_playing = not wave_playing
	elif command == "route" and game_mode and not wave_active:
		_web_route()
	elif command == "game_mode" and args.size() > 1:
		_set_game_mode(bool(args[1]))
	elif command == "inverse_view" and args.size() == 5:
		var inverse_log: Variant = JSON.parse_string(str(args[2]))
		if inverse_log is Array and inverse_log.size() <= 12:
			_web_inverse(str(args[1]),inverse_log,int(args[3]),str(args[4]))
	elif command == "space_view" and args.size() == 6:
		var next_domain := str(args[1])
		var log: Variant = JSON.parse_string(str(args[2]))
		if next_domain in ["terrain","stellar"] and log is Array and log.size() <= 12:
			stop_stellar_stream()
			stop_camera_tour()
			wave_active = false
			orbit_active = false
			wave_playing = false
			game_request_id = str(args[5])
			domain = next_domain
			domain_picker.select(domain_keys.find(domain))
			artifact_toggle.select(0)
			solver_content.show()
			artifact_panel.hide()
			_set_game_mode(false)
			_web_refresh(int(args[3]),int(args[4]),log)
	elif command == "mission" and args.size() > 2:
		var next_domain = str(args[1])
		var log: Variant = JSON.parse_string(str(args[2]))
		if next_domain in ["terrain","stellar"] and log is Array:
			wave_active = false
			orbit_active = false
			wave_playing = false
			game_request_id = str(args[4]) if args.size() > 4 else ""
			domain = next_domain
			domain_picker.select(domain_keys.find(domain))
			artifact_toggle.select(0)
			solver_content.show()
			artifact_panel.hide()
			_set_game_mode(true)
			_web_refresh(int(args[3]) if args.size() > 3 else 0,0,log)
	elif command == "reset":
		if not domain.begins_with("catalogue-") and domain != "artifact": _web_refresh(0,0,[])
	elif command == "camera" and args.size() > 1:
		if str(args[1]) == "orbit_left": angle.value = fposmod(angle.value-20,360)
		elif str(args[1]) == "orbit_right": angle.value = fposmod(angle.value+20,360)
		elif str(args[1]) == "closer": zoom.value -= 5
		elif str(args[1]) == "farther": zoom.value += 5
		elif str(args[1]) == "surface": game_pitch = 0.15; _camera()
		elif str(args[1]) == "overhead": game_pitch = 1.25; _camera()
		elif str(args[1]) == "center": game_focus = Vector3.ZERO; game_pitch = 0.60; _camera()
	elif command == "domain" and args.size() > 1:
		_switch_domain(domain_keys.find(str(args[1])))
	elif command == "candidate" and args.size() > 1:
		_refresh(int(args[1]),web_partial_limit)
	elif command == "partial":
		_refresh(0,1)
	elif command == "full":
		_refresh()
	elif command == "undo":
		_undo()
	elif command == "observe" and args.size() > 2:
		for i in range(packet.get("fields",[]).size()):
			if packet["fields"][i]["name"] == str(args[1]):
				field_picker.select(i)
				value_input.text = str(args[2])
				uncertainty_picker.select(0)
				_add_observation()
				break
	elif command == "artifact_sample" and domain == "artifact":
		artifact_panel.web_sample()

func _set_game_mode(active: bool) -> void:
	game_mode = active
	game_left.get_parent().visible = not active
	game_right.get_parent().visible = not active
	game_top.visible = not active
	game_sub.visible = not active
	counts.visible = not active
	game_focus = Vector3.ZERO
	_camera()

func _process(delta: float) -> void:
	if orbit_active and is_instance_valid(orbit_body) and not orbit_positions.is_empty():
		orbit_clock += delta
		if orbit_clock >= 0.045:
			orbit_clock = 0.0
			orbit_index = (orbit_index+1)%orbit_positions.size()
			var p: Array = orbit_positions[orbit_index]
			orbit_body.position = Vector3(float(p[0]),float(p[2]),-float(p[1]))*10.0
	if wave_active and wave_playing and not wave_frames.is_empty():
		wave_clock += delta
		if wave_clock >= 0.28:
			wave_clock = 0.0
			wave_index = (wave_index+1)%wave_frames.size()
			_draw_wave()
	if not game_mode or domain == "artifact" or camera == null: return
	if not stream_release.is_empty():
		stream_clock += delta
		if stream_clock >= 0.5 and not stream_busy and not web_busy and game_focus.distance_to(stream_center)>0.65:
			stream_clock = 0.0
			_refresh_stellar_stream.call_deferred()
	var forward = -camera.global_transform.basis.z
	forward.y = 0
	forward = forward.normalized()
	var right = camera.global_transform.basis.x
	right.y = 0
	right = right.normalized()
	var movement = Vector3.ZERO
	if Input.is_physical_key_pressed(KEY_W): movement += forward
	if Input.is_physical_key_pressed(KEY_S): movement -= forward
	if Input.is_physical_key_pressed(KEY_A): movement -= right
	if Input.is_physical_key_pressed(KEY_D): movement += right
	if not stream_release.is_empty():
		if Input.is_physical_key_pressed(KEY_E): movement += Vector3.UP
		if Input.is_physical_key_pressed(KEY_Q): movement += Vector3.DOWN
	if movement.length() > 0:
		game_focus += movement.normalized()*delta*12
		var bound := 28.0 if not stream_release.is_empty() else 40.0
		game_focus.y = clampf(game_focus.y,-bound,bound)
		game_focus.x = clampf(game_focus.x,-bound,bound)
		game_focus.z = clampf(game_focus.z,-bound,bound)
		_camera()

func _web_route() -> void:
	if domain != "terrain" or packet.get("selected") == null: return
	_web_lock(true)
	var result: Dictionary = await _web_api("game/route",{"seed":int(packet["selected"]["seed"])})
	_web_lock(false)
	if not result.has("points"): return
	for child in objects.get_children():
		if child.name == "SurveyRoute":
			objects.remove_child(child)
			child.queue_free()
	var route = MeshInstance3D.new()
	route.name = "SurveyRoute"
	var line = ImmediateMesh.new()
	var material = _material(Color("#ffdd78"))
	material.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	line.surface_begin(Mesh.PRIMITIVE_LINE_STRIP,material)
	for p in result["points"]:
		line.surface_add_vertex(Vector3(float(p[0]),float(p[1]),float(p[2])))
	line.surface_end()
	route.mesh = line
	objects.add_child(route)
	caption_line.text = "Optimal survey route · cost "+str(result["cost"])+" · not real travel time"
	JavaScriptBridge.get_interface("window").possiblyGameRoute = JSON.stringify(result)

func _web_wave() -> void:
	_web_lock(true)
	var result: Dictionary = await _web_api("game/wave")
	_web_lock(false)
	if not result.has("frames"): return
	wave_active = true
	wave_frames = result["frames"]
	wave_times = result["times"]
	wave_index = 0
	wave_clock = 0
	wave_playing = true
	solver_content.show()
	artifact_panel.hide()
	_set_game_mode(true)
	for child in objects.get_children():
		objects.remove_child(child)
		child.queue_free()
	wave_mesh = MeshInstance3D.new()
	var material = _material(Color.WHITE)
	material.vertex_color_use_as_albedo = true
	material.cull_mode = BaseMaterial3D.CULL_DISABLED
	wave_mesh.material_override = material
	objects.add_child(wave_mesh)
	_draw_wave()
	JavaScriptBridge.get_interface("window").possiblyGameWave = JSON.stringify({"frames":wave_frames.size(),"l2_error":result["l2_error"],"steps":result["steps"],"cfl":result["cfl"],"max_discrete_replay_error":result["max_discrete_replay_error"],"source":result["source"]})

func _draw_wave() -> void:
	var h: Array = wave_frames[wave_index]
	var n: int = h.size()
	var st = SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	for y in range(n-1):
		for x in range(n-1):
			for p in [Vector2i(x,y),Vector2i(x,y+1),Vector2i(x+1,y),Vector2i(x+1,y),Vector2i(x,y+1),Vector2i(x+1,y+1)]:
				var v: float = float(h[p.y][p.x])
				st.set_color(Color("#235b9a").lerp(Color("#e9c46a"),clampf((v+1.0)/2.0,0,1)))
				st.add_vertex(Vector3(p.x-(n-1)/2.0,v*5.0,-(p.y-(n-1)/2.0)))
	st.generate_normals()
	wave_mesh.mesh = st.commit()
	caption_line.text = "Wave chamber · normalized t = %.3f · numerical simulation" % float(wave_times[wave_index])

func _clear_lab() -> void:
	stop_stellar_stream()
	AtlasPresentation.configure(atlas_environment,atlas_light,"laboratory")
	stop_camera_tour()
	atlas_focus_valid = false
	wave_active = false
	wave_playing = false
	orbit_active = false
	solver_content.show()
	artifact_panel.hide()
	_set_game_mode(true)
	for child in objects.get_children():
		objects.remove_child(child)
		child.queue_free()

func _web_orbit(e: String) -> void:
	_web_lock(true)
	var result: Dictionary = await _web_api("game/orbit",{"eccentricity":e})
	if not result.has("positions"):
		JavaScriptBridge.get_interface("window").possiblyLabResult = JSON.stringify({"error":result.get("error","Orbit failed")})
		_web_lock(false)
		return
	_clear_lab()
	orbit_positions = result["positions"]
	orbit_index = 0
	orbit_clock = 0.0
	var trace_node = MeshInstance3D.new()
	var line = ImmediateMesh.new()
	var material = _material(Color("#72dfc5"))
	material.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	line.surface_begin(Mesh.PRIMITIVE_LINE_STRIP,material)
	for p in orbit_positions:
		line.surface_add_vertex(Vector3(float(p[0]),float(p[2]),-float(p[1]))*10.0)
	line.surface_end()
	trace_node.mesh = line
	objects.add_child(trace_node)
	_marker(Vector3.ZERO,0.9,Color("#ffd27d"))
	_marker(Vector3.ZERO,0.38,Color("#9dcfff"))
	orbit_body = objects.get_child(objects.get_child_count()-1)
	orbit_active = true
	caption_line.text = "Normalized two-body numerical orbit · display time compressed"
	JavaScriptBridge.get_interface("window").possiblyLabResult = JSON.stringify({"kind":"orbit","eccentricity":result["eccentricity"],"energy_drift":result["energy_drift"],"closure_error":result["closure_error"],"angular_momentum_drift":result["angular_momentum_drift"],"samples":orbit_positions.size(),"source":result["source"]})
	_web_lock(false)

func _web_atlas(key: String, candidate: int) -> void:
	_web_lock(true)
	var result: Dictionary = await _web_api("game/atlas",{"key":key,"candidate":candidate})
	if not result.has("points"):
		JavaScriptBridge.get_interface("window").possiblyLabResult = JSON.stringify({"error":result.get("error","Atlas failed")})
		_web_lock(false)
		return
	_clear_lab()
	var profile := str(result.get("presentation_profile","laboratory"))
	AtlasPresentation.configure(atlas_environment,atlas_light,profile)
	if result.get("surface") is Dictionary:
		AtlasPresentation.terrain(objects,result["surface"])
	AtlasPresentation.evidence_lines(objects,result.get("lines",[]))
	var tiled := key.begins_with("gaia-dr3-tile-") or key.begins_with("gaia-dr4-tile-")
	if tiled:
		stream_release = "DR3" if key.begins_with("gaia-dr3-") else "DR4"
		stream_selected_id = str(result["selected"]["id"])
	for pt in result["points"]:
		if (result.get("surface") is Dictionary or tiled) and not pt["selected"]: continue
		var marker := AtlasPresentation.marker(objects,pt)
		if pt["selected"]:
			atlas_focus = marker.position
			atlas_focus_valid = true
	caption_line.text = str(result["title"])+" · "+profile+" presentation · "+str(result.get("interpretation",""))+" · "+", ".join(PackedStringArray(result.get("display_axes",[])))
	var reconstruction = result.get("stellar_reconstruction")
	if reconstruction is Dictionary:
		var distance = reconstruction.get("distance_pc")
		var magnitude = reconstruction.get("absolute_magnitude_uncorrected")
		caption_line.text += " · distance " + ("unknown" if distance == null else "%.2f pc" % float(distance)) + " · absolute magnitude " + ("unknown" if magnitude == null else "%.2f (uncorrected)" % float(magnitude))
	if tiled:
		stream_node = AtlasPresentation.stellar_batch(objects,result["points"].filter(func(p): return not p["selected"]))
		if atlas_focus_valid: game_focus = atlas_focus; _camera()
	JavaScriptBridge.get_interface("window").possiblyLabResult = JSON.stringify(result)
	_web_lock(false)
	if tiled: _refresh_stellar_stream.call_deferred()

# Presentation-only camera motion; does not change catalogue or solver receipts.
func stop_camera_tour() -> void:
	if is_instance_valid(camera_tween): camera_tween.kill()

func focus_atlas() -> void:
	if not atlas_focus_valid: return
	stop_camera_tour()
	game_focus = atlas_focus
	zoom.value = 18
	_camera()

func start_camera_tour() -> void:
	if not game_mode: return
	stop_camera_tour()
	if atlas_focus_valid: game_focus = atlas_focus
	camera_tween = create_tween()
	camera_tween.set_parallel(true)
	# The qualified Step 13 camera arc is reused as a viewing motion, not a video render.
	var start := angle.value
	camera_tween.tween_method(func(v): angle.value = fposmod(v,360),start,start+rad_to_deg(0.8),4.0).set_trans(Tween.TRANS_SINE)
	camera_tween.tween_property(zoom,"value",22.0,4.0).set_trans(Tween.TRANS_SINE)
	camera_tween.tween_method(func(v): game_pitch = v; _camera(),game_pitch,0.45,4.0)
	_camera()

func stop_stellar_stream() -> void:
	stream_epoch += 1
	stream_release = ""
	stream_busy = false
	stream_center = Vector3(999,999,999)
	stream_nearest.clear()
	if OS.has_feature("web"): JavaScriptBridge.get_interface("window").possiblyStellarStream = ""
	if is_instance_valid(stream_node):
		stream_node.queue_free()
	stream_node = null

func _refresh_stellar_stream() -> void:
	if stream_release.is_empty() or stream_busy or web_busy: return
	stream_busy = true
	var epoch := stream_epoch
	var focus := game_focus
	var q: Dictionary = await _web_api("game/stellar/neighborhood",{"release":stream_release,"center":[focus.x/0.07,-focus.z/0.07,focus.y/0.07],"radius":120,"limit":768})
	if epoch != stream_epoch: return
	stream_busy = false
	stream_center = focus
	if not q.has("points"):
		caption_line.text = "Local stellar streaming unavailable; current verified tile retained."
		return
	if is_instance_valid(stream_node): stream_node.queue_free()
	stream_node = AtlasPresentation.stellar_batch(objects,q["points"].filter(func(p): return str(p["id"]) != stream_selected_id))
	stream_nearest = q["nearest"] if q["nearest"] is Dictionary else {}
	caption_line.text = "%s · %s / %s nearby records · %s loaded across %s tiles · 120 pc radius" % [stream_release,q["displayed"],q["matching"],q["loaded_rows"],q["tiles"]]
	JavaScriptBridge.get_interface("window").possiblyStellarStream = JSON.stringify({"loaded":q["loaded_rows"],"displayed":q["displayed"],"center_pc":q["center_pc"],"nearest":stream_nearest,"manifest_sha256":q["manifest_sha256"]})


func preview_planet_orbit(scenario: Dictionary) -> void:
	_clear_lab()
	AtlasPresentation.configure(atlas_environment,atlas_light,"stellar")
	var points: Array = scenario.get("points",[])
	var radius := float(scenario.get("radius_au",0))
	if radius <= 0 or points.is_empty(): return
	orbit_positions = []
	for p in points:
		orbit_positions.append([float(p[0])/radius,float(p[1])/radius,float(p[2])/radius])
	var trace_node := MeshInstance3D.new()
	var trace := ImmediateMesh.new()
	var mat := _material(Color("#72dfc5"))
	mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	trace.surface_begin(Mesh.PRIMITIVE_LINE_STRIP,mat)
	for p in orbit_positions:
		trace.surface_add_vertex(Vector3(float(p[0]),float(p[2]),-float(p[1]))*10.0)
	trace.surface_end()
	trace_node.mesh = trace
	objects.add_child(trace_node)
	_marker(Vector3.ZERO,0.65,Color("#ffd27d"))
	_marker(Vector3(10,0,0),0.24,Color("#9dcfff"))
	orbit_body = objects.get_child(objects.get_child_count()-1)
	orbit_index = 0
	orbit_clock = 0.0
	orbit_active = true
	caption_line.text = "Hypothetical circular orbit · not an observed planet position or ephemeris"


func _web_inverse(model: String, observations: Array, candidate: int, request_id: String = "") -> void:
	_web_lock(true)
	var result: Dictionary = await _web_api("possibility/reconstruct",{"model":model,"observations":observations,"candidate":candidate})
	if result.get("schema") != "possibly.inverse.v1":
		JavaScriptBridge.get_interface("window").possiblyInverseState = JSON.stringify({"game_request_id":request_id,"error":result.get("error","Inverse model unavailable")})
		_web_lock(false)
		return
	_clear_lab()
	domain = "stellar"
	var g: Dictionary = result["geometry"]
	if g.get("surface") is Dictionary:
		var surface: Dictionary = g["surface"]
		var st := SurfaceTool.new()
		st.begin(Mesh.PRIMITIVE_TRIANGLES)
		for i in surface["triangles"]:
			var v: Array = surface["vertices"][int(i)]
			st.add_vertex(Vector3(float(v[0]),float(v[2]),-float(v[1])))
		st.generate_normals()
		var mesh := MeshInstance3D.new()
		mesh.mesh = st.commit()
		mesh.material_override = _material(Color("#729b72"))
		objects.add_child(mesh)
	AtlasPresentation.evidence_lines(objects,g["lines"])
	for pt in g["points"]:
		AtlasPresentation.marker(objects,pt)
	caption_line.text = str(result["title"]) + " · " + str(result["solver"]["admitted_count"]) + " admitted · synthetic bounded model"
	_camera()
	JavaScriptBridge.get_interface("window").possiblyInversePacket = JSON.stringify(result)
	JavaScriptBridge.get_interface("window").possiblyInverseState = JSON.stringify({"game_request_id":request_id,"state_id":result["state_id"],"candidate":result["selected_index"],"admitted":result["solver"]["admitted_count"],"geometry_nodes":objects.get_child_count()})
	_web_lock(false)
