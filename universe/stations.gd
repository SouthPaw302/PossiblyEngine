extends VBoxContainer
# In-game instruments connect to the original Python API. No scientific calculations are faked.
var host: Node
var menu: OptionButton
var prompt: Label
var input: LineEdit
var run_button: Button
var output: RichTextLabel
var preview: TextureRect
var preview_next: Button
var preview_images: Array = []
var preview_index := 0
var last_station := ""
var last_status := ""
var station := "guide"
var busy := false
var mission_count := 0
var mission_candidate := 0
var mission_domain := "lost-valley"
var mission_state: Dictionary = {}
var guide_history: Array = []
var catalogues: Array = []
var upload_cb: JavaScriptObject
var native_file: FileDialog
var library: Array = []
var operations := {
	"guide":["AI companion","Ask about your current view or the research.","What am I looking at?"],
	"mesh":["NeuralMesh specialists","Distributed companion; requires existing configured service.","Explain this observation."],
	"terrain":["Terrain expedition","Collect a reading; use Next world or Undo to explore alternatives.",""],
	"stellar":["Synthetic star mystery","Identify the destination in a seven-star teaching simulation.",""],
	"route":["Survey route","Plot an independently verified optimal terrain route (seed 0–63).","37"],
	"orbit":["Orbital mechanics","Choose eccentricity: 0, 0.25, 0.5 or 0.75.","0.5"],
	"wave":["Wave chamber","Explore the numerical wave simulation.",""],
	"atlas":["Scientific atlas","Enter a catalogue key and record index, e.g. hyg 0, pdb-1crn 0, srtm 0.","hyg 0"],
	"image":["Image detective","Enter trial 0–5 and observation stage 0–3.","0 1"],
	"artifact":["Artifact analysis","Analyze the calibration image or upload an image using Open image.",""],
	"math":["Exact mathematics","Enter group and integer parameters, e.g. rational 1 2 1 3.","rational 1 2 1 3"],
	"solve":["General solver","Paste a JSON solve request from the notebook; uses existing exact solver.",""],
	"research":["Research library","Search all indexed project documentation by title or content.","Gaia"],
	"runner":["Research engines","Enter cinematic, generation, navigation, visual, catalogues, or worlds.","cinematic"],
	"workbench":["Original research workbench","Open full existing evidence, solver and artifact workbench.",""]
}

func _ready() -> void:
	custom_minimum_size = Vector2(420,390)
	add_theme_constant_override("separation",6)
	var header := HBoxContainer.new()
	add_child(header)
	var title := Label.new()
	title.text = "SHIP COMPUTER / OBSERVATORY"
	title.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	header.add_child(title)
	header.add_child(host.btn("Close",func(): host.overlay.hide()))
	menu = OptionButton.new()
	add_child(menu)
	for key in operations:
		menu.add_item(operations[key][0])
		menu.set_item_metadata(menu.item_count-1,key)
	menu.item_selected.connect(func(i: int): open_station(str(menu.get_item_metadata(i))))
	prompt = Label.new()
	prompt.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	add_child(prompt)
	input = LineEdit.new()
	input.placeholder_text = "Enter a question or command"
	add_child(input)
	input.text_submitted.connect(func(_t: String): run_station())
	var buttons := HBoxContainer.new()
	add_child(buttons)
	run_button = host.btn("Run",run_station)
	buttons.add_child(run_button)
	buttons.add_child(host.btn("Next world",next_world))
	buttons.add_child(host.btn("Undo",undo_reading))
	buttons.add_child(host.btn("Open image",choose_image))
	var detail := HBoxContainer.new()
	add_child(detail)
	detail.size_flags_vertical = Control.SIZE_EXPAND_FILL
	output = RichTextLabel.new()
	output.custom_minimum_size = Vector2(240,160)
	output.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	output.size_flags_vertical = Control.SIZE_EXPAND_FILL
	output.selection_enabled = true
	output.bbcode_enabled = false
	detail.add_child(output)
	preview = TextureRect.new()
	preview.custom_minimum_size = Vector2(128,128)
	preview.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	preview.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
	detail.add_child(preview)
	preview.hide()
	preview_next = host.btn("Next preview",next_preview)
	add_child(preview_next)
	preview_next.hide()
	var lib: Variant = JSON.parse_string(FileAccess.get_file_as_string("res://data/research-library.json"))
	if lib is Array: library = lib
	open_station("guide")
	if OS.has_feature("web"):
		upload_cb = JavaScriptBridge.create_callback(_on_upload)
		JavaScriptBridge.get_interface("window").possiblyUniverseUpload = upload_cb
	else:
		native_file = FileDialog.new()
		native_file.file_mode = FileDialog.FILE_MODE_OPEN_FILE
		native_file.access = FileDialog.ACCESS_FILESYSTEM
		native_file.filters = PackedStringArray(["*.png,*.jpg,*.jpeg,*.webp;Images"])
		native_file.file_selected.connect(func(p: String): analyze_bytes(FileAccess.get_file_as_bytes(p)))
		add_child(native_file)

func refresh_status() -> void:
	if busy: return
	var q: Dictionary = await api("game/missions")
	catalogues = q.get("catalogues",[])
	if station == "atlas":
		output.text = "Available layers:\n"
		for item in catalogues: output.text += str(item["key"])+" · "+str(item["rows"])+" records\n"

func open_station(key: String) -> void:
	if not operations.has(key) or busy: return
	station = key
	host.overlay.show()
	for i in range(menu.item_count):
		if menu.get_item_metadata(i) == key: menu.select(i)
	prompt.text = operations[key][1]
	input.text = operations[key][2]
	preview.hide()
	preview_next.hide()
	output.text = ""
	if key in ["terrain","stellar"]:
		mission_count = 0
		mission_candidate = 0
		mission_state = {}
		mission_domain = "lost-valley" if key=="terrain" else "lost-star"
		output.text = "Run to enter the expedition. Each subsequent Run records a reading. The science engine computes the remaining candidates."
	elif key == "atlas":
		refresh_status()
	elif key == "workbench":
		output.text = "The original full scientific interface is preserved. It is not the game's landing page."
	elif key == "guide":
		output.text = "The companion uses your current view as context. Model inference requires a configured runtime; offline field notes are labeled."
	last_station = key
	last_status = "ready"
	host.publish()

func api(path: String, body: Variant = null, binary: PackedByteArray = PackedByteArray()) -> Dictionary:
	var base := OS.get_environment("POSSIBLY_ENGINE_URL")
	if base.is_empty():
		base = str(JavaScriptBridge.get_interface("window").location.origin) if OS.has_feature("web") else "http://127.0.0.1:4173"
	var req := HTTPRequest.new()
	req.timeout = 65
	req.body_size_limit = 8_000_000
	add_child(req)
	var error: int
	if not binary.is_empty():
		error = req.request_raw(base+"/api/"+path,PackedStringArray(["Content-Type: application/octet-stream"]),HTTPClient.METHOD_POST,binary)
	elif body == null:
		error = req.request(base+"/api/"+path)
	else:
		error = req.request(base+"/api/"+path,PackedStringArray(["Content-Type: application/json"]),HTTPClient.METHOD_POST,JSON.stringify(body))
	if error != OK:
		req.queue_free()
		return {"error":"Engine connection failed: "+str(error)}
	var result: Array = await req.request_completed
	req.queue_free()
	var parsed: Variant = JSON.parse_string(result[3].get_string_from_utf8())
	if result[0] != HTTPRequest.RESULT_SUCCESS or result[1] != 200:
		return {"error":str(parsed.get("detail","Engine request failed (HTTP "+str(result[1])+")")) if parsed is Dictionary else "Engine unavailable (HTTP "+str(result[1])+")"}
	if not parsed is Dictionary: return {"error":"Invalid engine response"}
	return parsed

func set_busy(active: bool) -> void:
	busy = active
	run_button.disabled = active
	menu.disabled = active
	last_status = "running" if active else last_status
	host.publish()

func finish(q: Dictionary, message: String = "") -> void:
	if q.has("error"):
		last_status = "error"
		output.text = str(q["error"])
	else:
		last_status = "complete"
		output.text = message if not message.is_empty() else JSON.stringify(q,"  ")
	set_busy(false)

func run_station() -> void:
	if busy: return
	set_busy(true)
	output.text = "Computing through the scientific engine…"
	var q: Dictionary = {}
	var parts := input.text.strip_edges().split(" ",false)
	match station:
		"guide","mesh":
			var context: Dictionary = {"mode":host.view_mode,"catalogue":host.source.get("name","none"),"count":host.rows.size(),"target":host.target_label.text,"display":host.info.text.substr(0,800)}
			q = await api("universe/guide",{"question":input.text.substr(0,1500),"context":context,"history":guide_history.slice(maxi(0,guide_history.size()-6)),"provider":"mesh" if station=="mesh" else "guide"})
			var mode := str(q.get("mode",""))
			if mode in ["runner","mesh"]:
				var request := str(q.get("request_id",""))
				var path := "game/mesh/status/" if mode=="mesh" else "game/guide/status/"
				for i in range(180):
					output.text = "Computational companion is running · "+str(i*5)+" seconds elapsed"
					await get_tree().create_timer(5).timeout
					q = await api(path+request)
					if q.get("mode") != mode: break
				if q.get("mode")==mode: q={"error":"Runner did not finish within polling window"}
			if q.has("answer"):
				var answer := str(q["answer"])
				guide_history.append({"role":"user","content":input.text.substr(0,1500)})
				guide_history.append({"role":"assistant","content":answer.substr(0,1500)})
				if guide_history.size()>6: guide_history=guide_history.slice(guide_history.size()-6)
				finish(q,("AI · "+str(q.get("model","")) if q.get("mode")=="model" else "Field notes · no model runtime")+"\n\n"+answer+"\n\nSources: "+str(q.get("sources",[])))
				return
		"terrain","stellar":
			if not mission_state.is_empty() and not mission_state.get("solved",false):
				mission_count = mini(mission_count+1,3)
				mission_candidate=0
			await run_mission()
			return
		"route":
			var seed := int(input.text)
			q = await api("game/route",{"seed":seed})
			if not q.has("error"):
				var world: Dictionary = await api("navigate",{"domain":"terrain","candidate":seed,"render_extent":96})
				if not world.has("error"):
					host.terrain(world)
					host.draw_route(q)
		"orbit":
			q = await api("game/orbit",{"eccentricity":input.text.strip_edges()})
			if q.has("positions"): host.orbit(q)
			if q.has("positions"):
				finish(q,"Orbit complete. Calculated "+str(q["positions"].size())+" positions.\nEnergy drift: "+str(q["energy_drift"])+"\nClosure error: "+str(q["closure_error"])+"\nSource: "+str(q["source"]))
				return
		"wave":
			q = await api("game/wave")
			if q.has("frames"):
				host.waves(q)
				finish(q,"Numerical wave: "+str(q["steps"])+" steps.\nAnalytic L2 error: "+str(q["l2_error"])+"\nSource: "+str(q["source"]))
				return
		"atlas":
			if parts.is_empty(): q={"error":"Enter a catalogue key."}
			else:
				q=await api("game/atlas",{"key":parts[0],"candidate":int(parts[1]) if parts.size()>1 else 0})
				if q.has("points"):
					host.atlas(q)
					finish(q,str(q["title"])+"\n"+str(q["rows"])+" rows; "+str(q["displayed"])+" visualized\n"+str(q["limitations"])+"\nSelected: "+JSON.stringify(q["selected"])+"\nSource: "+JSON.stringify(q["source"]))
					return
		"image":
			q=await api("game/image-experiment",{"trial":int(parts[0]) if parts.size()>0 else 0,"stage":int(parts[1]) if parts.size()>1 else 1})
			if q.has("observation"):
				var images: Array = [q["observation"]]
				for c in q["candidates"]: images.append(c["image"])
				show_images(images)
				finish(q,str(q["admitted"])+" of "+str(q["universe"])+" possible images fit the observations.\n"+str(q["known_pixels"])+" exact pixels.\n"+str(q["receipt_id"])+"\nFirst preview: evidence. Subsequent previews: candidates.")
				return
		"artifact":
			q=await api("artifact/sample")
			artifact_result(q)
			return
		"math":
			if parts.size()<2: q={"error":"Enter a group followed by integer parameters."}
			else:
				var nums: Array = []
				for i in range(1,parts.size()): nums.append(int(parts[i]))
				q=await api("math",{"group":parts[0],"parameters":nums})
		"solve":
			var body: Variant = JSON.parse_string(input.text)
			if body is Dictionary: q=await api("solve",body)
			else: q={"error":"Enter a JSON request with records, state_id, capability and config."}
		"research":
			var term := input.text.to_lower().strip_edges()
			var result := ""
			var count := 0
			for d in library:
				if term.is_empty() or (str(d["path"])+" "+str(d["text"])).to_lower().contains(term):
					count+=1
					if count<=12: result += str(d["path"])+"\n"+str(d["text"]).substr(0,700)+"\n\n"
			finish({"matches":count},str(count)+" matching research documents\n\n"+result)
			return
		"runner":
			var job := input.text.strip_edges()
			q=await api("game/research")
			if not q.get("runner_configured",false):
				var links := ""
				for j in q.get("jobs",[]): links+=str(j["id"])+": "+str(j["url"])+"\n"
				finish({"available":q.get("jobs",[])},"Original workflow links (runner credential not configured):\n"+links)
				return
			q=await api("game/research/run",{"job":job})
			if q.has("request_id"):
				var request := str(q["request_id"])
				for i in range(180):
					await get_tree().create_timer(5).timeout
					q=await api("game/research/status/"+job+"/"+request)
					output.text=JSON.stringify(q,"  ")
					if q.has("error") or q.get("status")=="completed":break
		"workbench":
			OS.shell_open("/workbench.html" if OS.has_feature("web") else "http://127.0.0.1:4173/workbench.html")
			q={"opened":"Original workbench"}
	finish(q)

func run_mission() -> void:
	var q: Dictionary = await api("game/mission",{"mission":mission_domain,"count":mission_count,"candidate":mission_candidate})
	if q.has("error"):
		finish(q)
		return
	mission_state=q
	var logs: Array = []
	for c in q["clues"]:
		var o: Dictionary = c.duplicate()
		o.erase("label")
		logs.append(o)
	var packet: Dictionary = await api("navigate",{"domain":q["domain"],"observations":logs,"candidate":mission_candidate,"render_extent":96})
	if packet.has("error"):
		finish(packet)
		return
	if q["domain"]=="terrain":host.terrain(packet)
	else:
		host.begin_lab("Synthetic star mystery")
		for star in packet["geometry"]["stars"]:
			host.sphere(host.lab_world,Vector3(float(star["x"]),float(star["z"]),-float(star["y"]))*2.0,0.6 if star["selected"] else 0.25,Color("#ffd781") if star["selected"] else Color("#abc9f4") if star["admitted"] else Color("#465364"),true)
		host.info.text="Seven synthetic stars; not the real catalogue."
	finish(q,str(q["title"])+"\n"+str(q["count"])+" possibilities remain.\n"+("Destination confirmed.\n" if q["solved"] else "Run to collect another reading.\n")+JSON.stringify(q["clues"],"  ")+"\n"+str(q["receipt_id"]))

func next_world() -> void:
	if busy or station not in ["terrain","stellar"] or mission_state.is_empty(): return
	mission_candidate=(mission_candidate+1)%maxi(1,int(mission_state["count"]))
	set_busy(true)
	await run_mission()

func undo_reading() -> void:
	if busy or station not in ["terrain","stellar"]: return
	mission_count=maxi(0,mission_count-1)
	mission_candidate=0
	set_busy(true)
	await run_mission()

func show_images(images: Array) -> void:
	preview_images=images
	preview_index=0
	preview.show()
	preview_next.visible=images.size()>1
	display_image()

func display_image() -> void:
	if preview_images.is_empty():return
	var data := str(preview_images[preview_index])
	var marker := data.find(",")
	if marker<0:return
	var image := Image.new()
	if image.load_png_from_buffer(Marshalls.base64_to_raw(data.substr(marker+1)))==OK:preview.texture=ImageTexture.create_from_image(image)

func next_preview() -> void:
	if preview_images.is_empty():return
	preview_index=(preview_index+1)%preview_images.size()
	display_image()

func choose_image() -> void:
	if busy:return
	open_station("artifact")
	if OS.has_feature("web"):
		JavaScriptBridge.eval("(()=>{const i=document.createElement('input');i.type='file';i.accept='image/*';i.onchange=()=>{const f=i.files[0];if(!f)return;const r=new FileReader();r.onload=()=>window.possiblyUniverseUpload(r.result);r.readAsDataURL(f)};i.click()})()",true)
	else: native_file.popup_centered_ratio(0.65)

func _on_upload(args: Array) -> void:
	if args.is_empty():return
	var data := str(args[0])
	var comma := data.find(",")
	if comma>=0:analyze_bytes(Marshalls.base64_to_raw(data.substr(comma+1)))

func analyze_bytes(data: PackedByteArray) -> void:
	if busy:return
	set_busy(true)
	var q: Dictionary=await api("artifact/analyze",null,data)
	artifact_result(q)

func artifact_result(q: Dictionary) -> void:
	if q.has("previews"):
		var images: Array=[]
		for k in q["previews"]:images.append(q["previews"][k])
		show_images(images)
		finish(q,JSON.stringify(q["receipt"],"  "))
	else:finish(q)
