extends VBoxContainer
# Standalone Godot shell. The legacy embedded navigator keeps its existing protocol.
var host: Control
var stations: OptionButton
var records: SpinBox
var info: Label
var notebook: RichTextLabel
var scan: Button
var back: Button
var next: Button
var ask: LineEdit
var guide: Button
var mode := ""
var mission_id := ""
var clue_count := 0
var candidate := 0
var mission_state: Dictionary = {}
var layers: Array = []
var busy := false
var choices: Array[String] = []
var question_history: Array = []
var initial_selection := true

func setup(h: Control) -> void:
	host = h
	add_theme_constant_override("separation", 5)
	var heading = HBoxContainer.new()
	add_child(heading)
	var brand = host.label("POSSIBLY ENGINE  /  EXPLORER", 23, host.ACCENT)
	brand.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	heading.add_child(brand)
	var legacy = host.button("Advanced web workbench")
	heading.add_child(legacy)
	legacy.pressed.connect(func(): JavaScriptBridge.get_interface("window").location.href = "/?legacy=1")
	var row = HBoxContainer.new()
	add_child(row)
	stations = OptionButton.new()
	stations.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	row.add_child(stations)
	_add("Choose an expedition or observatory station", "")
	_add("Expedition: The Lost Valley", "lost-valley")
	_add("Expedition: The Missing Star", "lost-star")
	_add("Observatory: Orbital dynamics", "orbit")
	_add("Observatory: Wave chamber", "wave")
	_add("Laboratory: Computational artifact analysis", "artifact")
	_add("Laboratory: Original possibility solver", "solver")
	stations.item_selected.connect(_choose)
	var reload = host.button("Refresh scientific data")
	row.add_child(reload)
	reload.pressed.connect(_load_catalogues)
	records = SpinBox.new()
	records.min_value = 0
	records.max_value = 0
	records.step = 1
	records.custom_minimum_size.x = 100
	row.add_child(records)
	records.hide()
	var open = host.button("Open record")
	row.add_child(open)
	open.pressed.connect(_record)
	var tools = HBoxContainer.new()
	add_child(tools)
	scan = host.button("Collect reading")
	back = host.button("Undo reading")
	next = host.button("Next possibility")
	for b in [scan, back, next]: tools.add_child(b)
	scan.pressed.connect(func(): _advance(clue_count + 1, 0))
	back.pressed.connect(func(): _advance(maxi(0, clue_count - 1), 0))
	next.pressed.connect(func(): _advance(clue_count, candidate + 1))
	var inspect = host.button("Scientific notebook")
	tools.add_child(inspect)
	inspect.pressed.connect(func(): notebook.visible = not notebook.visible)
	var center = host.button("Center camera")
	tools.add_child(center)
	center.pressed.connect(func(): host.game_focus = Vector3.ZERO; host.game_pitch = 0.6; host._camera())
	info = host.label("Choose an expedition. Empirical catalogue layers appear when verified data is provisioned.", 15, host.MUTED)
	info.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	add_child(info)
	notebook = RichTextLabel.new()
	notebook.custom_minimum_size.y = 145
	notebook.bbcode_enabled = false
	notebook.hide()
	add_child(notebook)
	var chat = HBoxContainer.new()
	add_child(chat)
	ask = LineEdit.new()
	ask.placeholder_text = "Ask the scientific guide about your expedition"
	ask.max_length = 1500
	ask.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	chat.add_child(ask)
	guide = host.button("Ask guide")
	chat.add_child(guide)
	guide.pressed.connect(_ask_guide)
	ask.text_submitted.connect(func(_s): _ask_guide())
	_controls()
	_load_catalogues.call_deferred()

func _add(title: String, key: String) -> void:
	stations.add_item(title)
	choices.append(key)

func _controls() -> void:
	var mission_active = mode == "mission" and not mission_state.is_empty()
	stations.disabled = busy
	scan.disabled = busy or not mission_active or clue_count >= int(mission_state.get("max_clues", 0)) or bool(mission_state.get("solved", false))
	back.disabled = busy or not mission_active or clue_count == 0
	next.disabled = busy or not mission_active or candidate + 1 >= int(mission_state.get("count", 0))
	guide.disabled = busy or not mission_active

func _load_catalogues() -> void:
	if busy: return
	busy = true
	_controls()
	var q: Dictionary = await host._web_api("game/missions")
	busy = false
	if q.has("error"):
		info.text = "Catalogue discovery failed: " + str(q["error"])
	else:
		layers = q.get("catalogues", [])
		for entry in layers:
			var key = "atlas:" + str(entry["key"])
			if not choices.has(key): _add(str(entry["title"]) + " (" + str(entry["rows"]) + " records)", key)
		var gaia_count := 0
		for entry in layers:
			if str(entry["key"]).begins_with("gaia-"): gaia_count += int(entry["rows"])
		info.text = "%s catalogue layers · %s Gaia records advertised." % [layers.size(),gaia_count]
	_controls()
	if initial_selection:
		initial_selection = false
		var preferred := "lost-star"
		for key in ["atlas:gaia-dr3","atlas:gaia-dr4","atlas:hyg"]:
			if choices.has(key):
				preferred = key
				break
		var index := choices.find(preferred)
		stations.select(index)
		await _choose(index)
		if preferred == "lost-star":
			info.text = "Synthetic star expedition · Gaia and HYG unavailable on this host. " + info.text
		elif preferred == "atlas:hyg":
			info.text = "Empirical HYG fallback · Gaia unavailable. " + info.text
		notebook.hide()
		JavaScriptBridge.get_interface("window").possiblyExplorerReady = JSON.stringify({"station":preferred,"mode":mode,"layers":layers.size(),"geometry_nodes":host.objects.get_child_count(),"status":info.text})

func _choose(i: int) -> void:
	if busy or host.web_busy or i <= 0: return
	var key = choices[i]
	mission_state = {}
	question_history.clear()
	records.hide()
	notebook.clear()
	if key in ["lost-valley", "lost-star"]:
		mode = "mission"
		mission_id = key
		await _advance(0, 0)
	elif key.begins_with("atlas:"):
		mode = key
		var domain_key := "catalogue-" + key.trim_prefix("atlas:")
		host.domain = domain_key if host.domain_keys.has(domain_key) else "stellar"
		for entry in layers:
			if str(entry["key"]) == key.trim_prefix("atlas:"):
				records.max_value = int(entry["rows"]) - 1
				records.value = 0
		records.show()
		await _record()
	elif key == "orbit":
		mode = key
		busy = true
		_controls()
		await host._web_orbit("0.5")
		_lab_result("Orbital dynamics · numerical two-body model")
	elif key == "wave":
		mode = key
		busy = true
		_controls()
		await host._web_wave()
		busy = false
		info.text = "Wave chamber · inspect the calculated periodic wave."
	elif key == "artifact" or key == "solver":
		mode = key
		host.wave_active = false
		host.orbit_active = false
		host.wave_playing = false
		host._set_game_mode(false)
		host._switch_domain(host.domain_keys.find("artifact" if key == "artifact" else "terrain"))
		info.text = "Scientific laboratory · use the original evidence controls."
	_controls()

func _advance(count: int, index: int) -> void:
	if busy or host.web_busy or mode != "mission": return
	busy = true
	_controls()
	var q: Dictionary = await host._web_api("game/mission", {"mission":mission_id,"count":count,"candidate":index})
	if q.has("error"):
		info.text = str(q["error"])
	else:
		var log: Array = []
		for clue in q["clues"]:
			var observation: Dictionary = clue.duplicate()
			observation.erase("label")
			log.append(observation)
		host.wave_active = false
		host.wave_playing = false
		host.orbit_active = false
		host.domain = str(q["domain"])
		host.domain_picker.select(host.domain_keys.find(host.domain))
		host.artifact_toggle.select(0)
		host.solver_content.show()
		host.artifact_panel.hide()
		host._set_game_mode(true)
		candidate = mini(index, maxi(0, int(q["count"]) - 1))
		await host._web_refresh(candidate,0,log)
		if host.packet.get("state_id") == q["state_id"]:
			mission_state = q
			clue_count = count
			info.text = "%s · %s / %s possible worlds · %s" % [q["title"],q["count"],q["initial_count"],"Discovery complete." if q["solved"] else q["brief"]]
			notebook.text = JSON.stringify(q,"  ")
		else:
			info.text = "Mission geometry failed to match its solver receipt."
	busy = false
	_controls()

func _record() -> void:
	if busy or host.web_busy or not mode.begins_with("atlas:"): return
	busy = true
	_controls()
	await host._web_atlas(mode.trim_prefix("atlas:"), int(records.value))
	_lab_result("Scientific atlas")

func _lab_result(prefix: String) -> void:
	var raw = JavaScriptBridge.get_interface("window").possiblyLabResult
	var q: Variant = JSON.parse_string(str(raw))
	if q is Dictionary and not q.has("error"):
		info.text = prefix + " · " + str(q.get("title","")) + " · " + str(q.get("rows",q.get("samples",""))) + " records / samples · " + str(q.get("origin","numerical model"))
		if q.get("selected") is Dictionary: info.text += " · Selected: " + str(q["selected"].get("label",""))
		var summary: Dictionary = q.duplicate()
		summary.erase("points")
		summary.erase("intervals")
		notebook.text = JSON.stringify(summary,"  ")
		notebook.show()
	else:
		info.text = prefix + " unavailable: " + str(q.get("error","No result") if q is Dictionary else "No result")
	busy = false
	_controls()

func _ask_guide() -> void:
	var question = ask.text.strip_edges()
	if busy or mode != "mission" or mission_state.is_empty() or question.is_empty(): return
	busy = true
	_controls()
	ask.clear()
	info.text = "Consulting the guide (configured repository runners may receive the question)."
	var q: Dictionary = await host._web_api("game/guide",{"mission":mission_id,"count":clue_count,"candidate":candidate,"question":question,"history":question_history.slice(maxi(0,question_history.size()-6)),"provider":"guide"})
	var sources: Variant = q.get("sources",[])
	if q.get("mode") == "runner":
		var request_id = str(q.get("request_id",""))
		for i in range(180):
			await get_tree().create_timer(5.0).timeout
			q = await host._web_api("game/guide/status/"+request_id)
			if q.get("mode") != "runner": break
	var answer = str(q.get("answer",q.get("error","Guide response unavailable or still running.")))
	info.text = "Guide · " + str(q.get("mode","unavailable"))
	notebook.text = question + "\n\n" + answer + "\n\nSources: " + JSON.stringify(q.get("sources",sources))
	notebook.show()
	if q.has("answer"):
		question_history.append({"role":"user","content":question})
		question_history.append({"role":"assistant","content":answer.left(1500)})
	busy = false
	_controls()
