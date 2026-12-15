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
var atlas_state: Dictionary = {}
var selected_record := 0
var replay_id := ""
var provider_picker: OptionButton
var replay_button: Button
var replay_link := ""
var cinema_id := ""
var cinema_button: Button
var cinema_media := ""
var prev_record: Button
var next_record: Button
var open_record: Button
var ambience_button: Button
var ambience_player: AudioStreamPlayer
var ambience_epoch := 0
var domain_picker: OptionButton
var domain_names: Array[String] = ["all","space","planet","earth","life","molecule","artifact","math"]
var discovery_button: Button
var discovery_answer: LineEdit
var discovery_state: Dictionary = {}
var discovered: Dictionary = {}
var domain_lookup: Dictionary = {}
var orbit_preview_button: Button
var advanced_row: HBoxContainer
var discovery_row: HBoxContainer
var nearest_button: Button
var advanced_open := false
var reload_button: Button
var advanced_button: Button
var inverse_state: Dictionary = {}
var inverse_prev: Button
var inverse_next: Button
var inverse_pin: Button
var inverse_revisit: Button
var inverse_reference: Dictionary = {}

func setup(h: Control) -> void:
	host = h
	add_theme_constant_override("separation", 5)
	var heading = HBoxContainer.new()
	add_child(heading)
	var brand = host.label("PossiblyEngine  /  Explore", 23, host.ACCENT)
	brand.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	heading.add_child(brand)
	var legacy = host.button("Return to web explorer")
	heading.add_child(legacy)
	legacy.pressed.connect(func(): JavaScriptBridge.get_interface("window").location.href = "/?view=spaces")
	var row = HBoxContainer.new()
	add_child(row)
	domain_picker = OptionButton.new()
	for title in ["All destinations","Space","Planets","Earth","Life / deep time","Molecules","Artifacts","Mathematics"]:
		domain_picker.add_item(title)
	row.add_child(domain_picker)
	domain_picker.item_selected.connect(_filter_domain)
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
	for model in ["stellar","planet","earth","life","molecule","artifact","math"]:
		_add("Inverse reconstruction: "+model.capitalize(),"inverse:"+model)
	stations.item_selected.connect(_choose)
	reload_button = host.button("Refresh data")
	row.add_child(reload_button)
	reload_button.pressed.connect(_load_catalogues)
	records = SpinBox.new()
	records.min_value = 0
	records.max_value = 0
	records.step = 1
	records.custom_minimum_size.x = 100
	row.add_child(records)
	records.hide()
	open_record = host.button("Open record")
	row.add_child(open_record)
	open_record.pressed.connect(_record)
	prev_record = host.button("Previous object")
	next_record = host.button("Next object")
	for b in [prev_record,next_record]: row.add_child(b)
	prev_record.pressed.connect(func(): records.value = maxi(0,selected_record-1); _record())
	next_record.pressed.connect(func(): records.value = mini(int(records.max_value),selected_record+1); _record())
	var tools = HBoxContainer.new()
	add_child(tools)
	scan = host.button("Collect reading")
	back = host.button("Undo reading")
	next = host.button("Next possibility")
	for b in [scan, back, next]: tools.add_child(b)
	scan.pressed.connect(func(): _advance(clue_count + 1, 0))
	back.pressed.connect(func(): _advance(maxi(0, clue_count - 1), 0))
	next.pressed.connect(func(): _advance(clue_count, candidate + 1))
	nearest_button = host.button("Inspect nearest star")
	tools.add_child(nearest_button)
	nearest_button.pressed.connect(_nearest_star)
	inverse_prev = host.button("Previous alternative")
	inverse_next = host.button("Next alternative")
	inverse_pin = host.button("Save reference")
	inverse_revisit = host.button("Revisit reference")
	for b in [inverse_prev,inverse_next,inverse_pin,inverse_revisit]: tools.add_child(b)
	inverse_pin.pressed.connect(_inverse_pin)
	inverse_revisit.pressed.connect(_inverse_revisit)
	inverse_prev.pressed.connect(func(): _inverse_select(int(inverse_state.get("selected_index",0))-1))
	inverse_next.pressed.connect(func(): _inverse_select(int(inverse_state.get("selected_index",0))+1))
	var inspect = host.button("Scientific notebook")
	tools.add_child(inspect)
	inspect.pressed.connect(func(): notebook.visible = not notebook.visible)
	var center = host.button("Center camera")
	tools.add_child(center)
	center.pressed.connect(func(): host.stop_camera_tour(); host.game_focus = Vector3.ZERO; host.game_pitch = 0.6; host._camera())
	ambience_button = host.button("Soundscape: off")
	tools.add_child(ambience_button)
	ambience_button.pressed.connect(_toggle_ambience)
	ambience_player = AudioStreamPlayer.new()
	add_child(ambience_player)
	ambience_player.volume_db = -8.0
	advanced_button = host.button("More tools")
	tools.add_child(advanced_button)
	advanced_button.pressed.connect(func(): advanced_open = not advanced_open; _controls())
	advanced_row = HBoxContainer.new()
	add_child(advanced_row)
	for item in [["Focus object","focus"],["Turn left","left"],["Turn right","right"],["Closer","closer"],["Farther","farther"],["Cinematic tour","tour"],["Stop tour","stop"]]:
		var control = host.button(item[0])
		advanced_row.add_child(control)
		var action: String = item[1]
		control.pressed.connect(func(): _camera_action(action))
	replay_button = host.button("GodRender research replay")
	advanced_row.add_child(replay_button)
	replay_button.pressed.connect(_replay)
	cinema_button = host.button("Render this environment")
	advanced_row.add_child(cinema_button)
	cinema_button.pressed.connect(_render_environment)
	discovery_row = HBoxContainer.new()
	add_child(discovery_row)
	discovery_button = host.button("Discover measurement")
	discovery_row.add_child(discovery_button)
	discovery_button.pressed.connect(_discover)
	discovery_answer = LineEdit.new()
	discovery_answer.placeholder_text = "Reported value"
	discovery_answer.max_length = 80
	discovery_answer.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	discovery_row.add_child(discovery_answer)
	discovery_answer.text_submitted.connect(func(_s): _discover())
	orbit_preview_button = host.button("Orbit scenario")
	discovery_row.add_child(orbit_preview_button)
	orbit_preview_button.pressed.connect(_planet_scenario)
	info = host.label("Choose a destination. Explore a world, collect readings and compare the possible answers.", 16, host.INK)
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
	ask.placeholder_text = "Ask about this world, object, measurement or research source"
	ask.max_length = 1500
	ask.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	chat.add_child(ask)
	provider_picker = OptionButton.new()
	provider_picker.add_item("Guide")
	provider_picker.add_item("NeuralMesh specialists")
	chat.add_child(provider_picker)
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
	domain_picker.disabled = busy
	discovery_button.disabled = busy or not mode.begins_with("atlas:") or atlas_state.is_empty()
	discovery_answer.editable = not busy and not discovery_state.is_empty()
	orbit_preview_button.disabled = busy or not mode.begins_with("atlas:exoplanets") or atlas_state.is_empty()
	ambience_button.disabled = busy or mode.is_empty()
	scan.disabled = busy or not mission_active or clue_count >= int(mission_state.get("max_clues", 0)) or bool(mission_state.get("solved", false))
	back.disabled = busy or not mission_active or clue_count == 0
	next.disabled = busy or not mission_active or candidate + 1 >= int(mission_state.get("count", 0))
	var atlas_active := mode.begins_with("atlas:") and not atlas_state.is_empty()
	var inverse_active := mode.begins_with("inverse:") and not inverse_state.is_empty()
	scan.visible = mode == "mission"
	back.visible = mode == "mission"
	next.visible = mode == "mission"
	for b in [open_record,prev_record,next_record]: b.visible = mode.begins_with("atlas:")
	nearest_button.visible = mode.begins_with("atlas:gaia")
	inverse_prev.visible = inverse_active
	inverse_next.visible = inverse_active
	inverse_pin.visible = inverse_active
	inverse_revisit.visible = inverse_active
	inverse_pin.disabled = busy or not inverse_active or inverse_state.get("selected_id")==null
	inverse_revisit.disabled = busy or inverse_reference.is_empty() or inverse_reference.get("domain","")!=mode
	inverse_prev.disabled = busy or int(inverse_state.get("selected_index",0)) <= 0
	inverse_next.disabled = busy or int(inverse_state.get("selected_index",0))+1 >= int(inverse_state.get("solver",{}).get("admitted_count",0))
	advanced_row.visible = advanced_open
	advanced_button.text = "Fewer tools" if advanced_open else "More tools"
	reload_button.visible = advanced_open
	discovery_row.visible = atlas_active
	discovery_answer.visible = not discovery_state.is_empty()
	orbit_preview_button.visible = mode == "atlas:exoplanets"
	guide.disabled = busy or not (mission_active or atlas_active or inverse_active)
	provider_picker.disabled = busy or not (mission_active or atlas_active or inverse_active)
	if atlas_active and atlas_state.get("source",{}).get("license") != "CC0-1.0":
		provider_picker.select(0)
		provider_picker.disabled = true
	open_record.disabled = busy or not mode.begins_with("atlas:")
	prev_record.disabled = open_record.disabled or selected_record <= 0
	next_record.disabled = open_record.disabled or selected_record >= records.max_value
	replay_button.disabled = busy
	cinema_button.disabled = busy or not atlas_active or atlas_state.get("points",[]).is_empty()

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
		var destinations: Dictionary = await host._web_api("game/exploration")
		domain_lookup.clear()
		for group in destinations.get("domains",[]):
			for entry in group.get("layers",[]): domain_lookup[str(entry["key"])] = str(group["id"])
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
		if preferred == "lost-star":
			for key in choices:
				if key.begins_with("atlas:gaia-dr") and key.contains("-tile-"):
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
	_stop_ambience()
	mission_state = {}
	inverse_state.clear()
	discovery_state.clear()
	discovery_answer.clear()
	discovery_button.text = "Discover measurement"
	question_history.clear()
	records.hide()
	atlas_state.clear()
	cinema_id = ""
	cinema_media = ""
	cinema_button.text = "Render this environment"
	host.stop_camera_tour()
	host.stop_stellar_stream()
	host.atlas_focus_valid = false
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
	elif key.begins_with("inverse:"):
		mode = key
		busy = true
		_controls()
		busy = false
		await _inverse_select(0)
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
	discovery_state.clear()
	discovery_answer.clear()
	discovery_button.text = "Discover measurement"
	busy = true
	_controls()
	atlas_state.clear()
	cinema_id = ""
	cinema_media = ""
	cinema_button.text = "Render this environment"
	question_history.clear()
	await host._web_atlas(mode.trim_prefix("atlas:"), int(records.value))
	_lab_result("Scientific atlas")

func _lab_result(prefix: String) -> void:
	var raw = JavaScriptBridge.get_interface("window").possiblyLabResult
	var q: Variant = JSON.parse_string(str(raw))
	if q is Dictionary and not q.has("error"):
		info.text = prefix + " · " + str(q.get("title","")) + " · " + str(q.get("rows",q.get("samples",""))) + " records / samples · " + str(q.get("origin","numerical model"))
		if q.get("selected") is Dictionary: info.text += " · Selected: " + str(q["selected"].get("label",""))
		if mode.begins_with("atlas:"):
			atlas_state = q
			selected_record = int(q.get("selected_index",0))
			if q.get("kind") in ["table","intervals"]: notebook.show()
		if q.get("empirical_inverse") is Dictionary:
			var samples: Array = q["empirical_inverse"].get("alternatives",[])
			if samples.size() == 5:
				info.text += " · Distance estimate %.2f pc · parallax sensitivity %.2f–%.2f pc" % [float(samples[2]["distance_pc"]),float(samples[4]["distance_pc"]),float(samples[0]["distance_pc"])]
		var summary: Dictionary = q.duplicate()
		summary.erase("points")
		summary.erase("surface")
		if q.get("surface") is Dictionary:
			var terrain_summary: Dictionary = q["surface"].duplicate()
			for field in ["vertices","triangles","uv","row_indices"]: terrain_summary.erase(field)
			if terrain_summary.get("imagery") is Dictionary:
				terrain_summary["imagery"] = terrain_summary["imagery"].duplicate()
				terrain_summary["imagery"].erase("png")
				info.text += " · USGS/USDA NAIP aerial imagery"
			summary["terrain"] = terrain_summary
		summary.erase("intervals")
		notebook.text = JSON.stringify(summary,"  ")
	else:
		info.text = prefix + " unavailable: " + str(q.get("error","No result") if q is Dictionary else "No result")
	busy = false
	_controls()

func _ask_guide() -> void:
	if mode.begins_with("inverse:") and not inverse_state.is_empty():
		await _inverse_guide()
		return
	var question = ask.text.strip_edges()
	var atlas_active := mode.begins_with("atlas:") and not atlas_state.is_empty()
	if busy or question.is_empty() or (not atlas_active and (mode != "mission" or mission_state.is_empty())): return
	busy = true
	_controls()
	ask.clear()
	var q: Dictionary
	var history := question_history.slice(maxi(0,question_history.size()-6))
	if atlas_active:
		info.text = "Consulting the selected catalogue record and research evidence locally."
		if provider_picker.selected == 1:
			q = await host._web_api("game/atlas/mesh",{"key":mode.trim_prefix("atlas:"),"candidate":selected_record,"question":question})
		else:
			q = await host._web_api("game/atlas/guide",{"key":mode.trim_prefix("atlas:"),"candidate":selected_record,"question":question,"history":history})
	else:
		info.text = "Consulting the mission guide (configured runners may receive the question)."
		q = await host._web_api("game/guide",{"mission":mission_id,"count":clue_count,"candidate":candidate,"question":question,"history":history,"provider":"mesh" if provider_picker.selected == 1 else "guide"})
	var sources: Variant = q.get("sources",[])
	if q.get("mode") == "catalogue-mesh":
		var request_id = str(q.get("request_id",""))
		for i in range(180):
			await get_tree().create_timer(5.0).timeout
			q = await host._web_api("game/atlas/mesh/status/"+request_id,{"key":mode.trim_prefix("atlas:"),"candidate":selected_record})
			if q.get("mode") != "catalogue-mesh": break
	if q.get("mode") in ["runner","mesh"]:
		var request_id = str(q.get("request_id",""))
		var provider_mode = q["mode"]
		var route = "game/mesh/status/" if provider_mode == "mesh" else "game/guide/status/"
		for i in range(180):
			await get_tree().create_timer(5.0).timeout
			q = await host._web_api(route+request_id)
			if q.get("mode") != provider_mode: break
	var answer = str(q.get("answer",q.get("error","Guide response unavailable or still running.")))
	info.text = "Guide · " + str(q.get("mode","unavailable"))
	notebook.text = question + "\n\n" + answer + "\n\nSources: " + JSON.stringify(q.get("sources",sources))
	notebook.show()
	if q.has("answer"):
		question_history.append({"role":"user","content":question})
		question_history.append({"role":"assistant","content":answer.left(1500)})
	JavaScriptBridge.get_interface("window").possiblyExplorerGuide = JSON.stringify(q)
	busy = false
	_controls()

func _camera_action(action: String) -> void:
	if action == "tour":
		_tour()
		return
	host.stop_camera_tour()
	match action:
		"focus": host.focus_atlas()
		"left": host.angle.value = fposmod(host.angle.value-20,360)
		"right": host.angle.value = fposmod(host.angle.value+20,360)
		"closer": host.zoom.value -= 5
		"farther": host.zoom.value += 5

func _tour() -> void:
	if busy or not host.game_mode: return
	host.start_camera_tour()
	JavaScriptBridge.get_interface("window").possiblyExplorerTour = "started"
	info.text = "Cinematic camera tour · presentation only, scientific state unchanged."

func _replay() -> void:
	if busy: return
	if not replay_link.is_empty():
		JavaScriptBridge.get_interface("window").open(replay_link,"_blank")
		return
	busy = true
	_controls()
	var q: Dictionary
	if replay_id.is_empty():
		q = await host._web_api("game/research/run",{"job":"cinematic"})
		replay_id = str(q.get("request_id",""))
		if not replay_id.is_empty(): replay_button.text = "Check GodRender replay"
	else:
		q = await host._web_api("game/research/status/cinematic/"+replay_id)
		if q.get("status") == "completed":
			replay_link = str(q.get("url",""))
			if replay_link.begins_with("https://github.com/SouthPaw302/PossiblyEngine/actions/runs/"):
				replay_button.text = "Open GodRender run"
			else: replay_link = ""
	info.text = "GodRender fixed synthetic research replay (not this catalogue): " + str(q.get("error",q.get("status","unavailable"))) + " " + str(q.get("conclusion",""))
	notebook.text = JSON.stringify(q,"  ")
	notebook.show()
	busy = false
	_controls()

func _render_environment() -> void:
	if busy or not mode.begins_with("atlas:") or atlas_state.is_empty(): return
	if not cinema_media.is_empty():
		JavaScriptBridge.get_interface("window").open(cinema_media,"_blank")
		return
	busy = true
	_controls()
	var q: Dictionary
	if cinema_id.is_empty():
		q = await host._web_api("game/cinema",{"key":mode.trim_prefix("atlas:"),"candidate":selected_record})
		cinema_id = str(q.get("request_id",""))
		if not cinema_id.is_empty(): cinema_button.text = "Check environment render"
	else:
		q = await host._web_api("game/cinema/"+cinema_id)
		if q.get("status") == "completed" and str(q.get("media","")).begins_with("/api/game/cinema/"):
			cinema_media = str(q["media"])
			cinema_button.text = "Play verified render"
		elif q.get("status") == "failed":
			cinema_id = ""
			cinema_button.text = "Render this environment"
	info.text = "GodRender selected environment · " + str(q.get("error",q.get("status","unavailable")))
	notebook.text = JSON.stringify(q,"  ")
	notebook.show()
	busy = false
	_controls()

func _stop_ambience() -> void:
	ambience_epoch += 1
	ambience_player.stop()
	ambience_button.text = "Soundscape: off"

func _toggle_ambience() -> void:
	if ambience_player.playing or ambience_button.text == "Loading soundscape":
		_stop_ambience()
		return
	var profile := "laboratory"
	if mode.begins_with("atlas:"):
		profile = str(atlas_state.get("presentation_profile","laboratory"))
	elif mode == "mission":
		profile = "stellar" if mission_id == "lost-star" else "terrestrial"
	elif mode == "orbit":
		profile = "stellar"
	ambience_epoch += 1
	var epoch := ambience_epoch
	ambience_button.text = "Loading soundscape"
	var request = HTTPRequest.new()
	add_child(request)
	var origin := str(JavaScriptBridge.get_interface("window").location.origin)
	if request.request(origin+"/api/game/ambience/"+profile) != OK:
		request.queue_free()
		ambience_button.text = "Soundscape unavailable"
		return
	var reply: Array = await request.request_completed
	request.queue_free()
	if epoch != ambience_epoch: return
	var raw: PackedByteArray = reply[3]
	# Endpoint emits fixed standard mono PCM WAV: 44-byte header.
	if reply[0] != HTTPRequest.RESULT_SUCCESS or reply[1] != 200 or raw.size() != 384044:
		ambience_button.text = "Soundscape unavailable"
		return
	var stream = AudioStreamWAV.new()
	stream.format = AudioStreamWAV.FORMAT_16_BITS
	stream.mix_rate = 24000
	stream.stereo = false
	stream.data = raw.slice(44)
	stream.loop_mode = AudioStreamWAV.LOOP_FORWARD
	stream.loop_end = 192000
	ambience_player.stream = stream
	ambience_player.play()
	ambience_button.text = "Soundscape: on (artistic)"

func _nearest_star() -> void:
	if busy or host.web_busy or host.stream_nearest.is_empty(): return
	var target: Dictionary = host.stream_nearest.duplicate()
	var key := "atlas:" + str(target["key"])
	var i := choices.find(key)
	if i < 0: return
	if mode != key:
		stations.select(i)
		await _choose(i)
	records.value = int(target["candidate"])
	await _record()


func _filter_domain(index: int) -> void:
	if busy: return
	var group := domain_names[index]
	for i in range(choices.size()):
		var key := choices[i]
		var hide_item := false
		if key.begins_with("atlas:") and group != "all":
			hide_item = str(domain_lookup.get(key.trim_prefix("atlas:"),"")) != group
		stations.set_item_disabled(i,hide_item)
	if group != "all":
		for i in range(choices.size()):
			if choices[i].begins_with("atlas:") and not stations.is_item_disabled(i):
				stations.select(i)
				await _choose(i)
				return
		info.text = "No empirical catalogue provisioned for this destination. Existing laboratories remain available."

func _discover() -> void:
	if busy or atlas_state.is_empty() or not mode.begins_with("atlas:"): return
	busy = true
	_controls()
	var payload := {"key":mode.trim_prefix("atlas:"),"candidate":selected_record}
	if not discovery_state.is_empty():
		if discovery_answer.text.strip_edges().is_empty():
			busy = false
			_controls()
			return
		payload["challenge_id"] = discovery_state["id"]
		payload["answer"] = discovery_answer.text.strip_edges()
	var result: Dictionary = await host._web_api("game/exploration/discovery",payload)
	if result.has("question"):
		discovery_state = result
		discovery_button.text = "Check measurement"
		info.text = str(result["question"]) + " Use the scientific notebook."
		notebook.show()
	elif result.get("correct",false):
		discovered[str(result["id"])] = true
		info.text = "Discovery verified · %s distinct measurements identified this session." % discovered.size()
		discovery_state.clear()
		discovery_answer.clear()
		discovery_button.text = "Discover measurement"
	else:
		info.text = str(result.get("message",result.get("error","Discovery unavailable")))
	busy = false
	_controls()

func _planet_scenario() -> void:
	if busy or atlas_state.is_empty(): return
	var scenario: Dictionary = atlas_state.get("exploration",{}).get("detail",{}).get("orbit_scenario",{})
	if scenario.is_empty():
		info.text = "No reported positive semi-major axis. Orbit unknown."
		return
	host.preview_planet_orbit(scenario)
	info.text = "Hypothetical circular orbit · reported semi-major axis %s AU · display scaled; phase and inclination unknown." % scenario["radius_au"]

func _inverse_select(index: int, expected: Dictionary = {}) -> void:
	if busy or host.web_busy or not mode.begins_with("inverse:") or index < 0: return
	busy = true
	_controls()
	JavaScriptBridge.get_interface("window").possiblyInversePacket = ""
	var observations: Array = expected.get("observations",inverse_state.get("observation_log",[]))
	await host._web_inverse(mode.trim_prefix("inverse:"),observations,index)
	var q: Variant = JSON.parse_string(str(JavaScriptBridge.get_interface("window").possiblyInversePacket))
	if q is Dictionary and (expected.is_empty() or (q.get("state_id")==expected.get("state_id") and q.get("selected_id")==expected.get("candidate_id"))):
		inverse_state = q
		info.text = str(q["title"])+" · Alternative "+str(index+1)+" of "+str(q["solver"]["admitted_count"])+" · Edit readings in the web explorer."
		notebook.text = JSON.stringify({"selected":q["selected"],"measurement_plan":q["measurement_plan"],"limitations":q["limitations"]},"  ")
		if not inverse_reference.is_empty() and inverse_reference.get("domain")==mode:
			var reference := inverse_reference.duplicate(true)
			reference.erase("domain")
			var current := {"observations":q["observation_log"],"candidate":q["selected_index"],"state_id":q["state_id"],"candidate_id":q["selected_id"]}
			var comparison: Dictionary = await host._web_api("possibility/compare",{"model":mode.trim_prefix("inverse:"),"reference":reference,"current":current})
			if comparison.get("schema")=="possibly.comparison.v1":
				info.text += " · "+str(comparison["changes"].size())+" differences from saved reference"
				notebook.text += "\n\nREFERENCE COMPARISON\n"+JSON.stringify(comparison,"  ")
	else: info.text = "This alternative could not be displayed."
	busy = false
	_controls()


func _inverse_pin() -> void:
	if busy or inverse_state.get("selected_id")==null: return
	inverse_reference = {"domain":mode,"observations":inverse_state["observation_log"],"candidate":inverse_state["selected_index"],"state_id":inverse_state["state_id"],"candidate_id":inverse_state["selected_id"]}
	info.text = "Reference saved. Explore another alternative, then revisit this one."
	_controls()

func _inverse_revisit() -> void:
	if busy or inverse_reference.is_empty() or inverse_reference.get("domain")!=mode: return
	await _inverse_select(int(inverse_reference["candidate"]),inverse_reference)


func _inverse_guide() -> void:
	if busy or host.web_busy or inverse_state.get("selected_id")==null: return
	var question := ask.text.strip_edges()
	if question.is_empty(): question = "What should I measure next?"
	busy = true
	_controls()
	var ref := {"observations":inverse_state["observation_log"],"candidate":inverse_state["selected_index"],"state_id":inverse_state["state_id"],"candidate_id":inverse_state["selected_id"]}
	var q: Dictionary = await host._web_api("possibility/advice",{"model":mode.trim_prefix("inverse:"),"reference":ref,"question":question,"provider":"guide"})
	notebook.show()
	notebook.text = str(q.get("answer",q.get("error","Guide unavailable")))
	info.text = str(q.get("answer","Guide unavailable"))
	busy = false
	_controls()
