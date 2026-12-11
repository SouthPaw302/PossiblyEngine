extends VBoxContainer
# A separate local artifact workspace. No changes to solver evidence state.
var python_executable: String
var web_layers: Dictionary = {}
var web_picker_callback: JavaScriptObject
var web_busy := false
var receipt: Dictionary = {}
var image_view: TextureRect
var mode: OptionButton
var zoom: HSlider
var inspector: RichTextLabel
var coordinates: Label
var state: Label
var picker: FileDialog
var source_label: Label
var selected_points: Array[Vector2] = []
const LAYERS = ["original", "negative", "grayscale", "contrast", "gradient"]

func setup(executable: String) -> void:
	python_executable = executable
	size_flags_vertical = Control.SIZE_EXPAND_FILL
	var heading = Label.new()
	heading.text = "COMPUTATIONAL ARTIFACT ANALYSIS  /  Tilma Observatory"
	heading.add_theme_font_size_override("font_size", 22)
	add_child(heading)
	var bar = HBoxContainer.new()
	add_child(bar)
	var open_button = Button.new()
	open_button.text = "Open local artifact image"
	bar.add_child(open_button)
	picker = FileDialog.new()
	picker.file_mode = FileDialog.FILE_MODE_OPEN_FILE
	picker.access = FileDialog.ACCESS_FILESYSTEM
	picker.filters = PackedStringArray(["*.jpg,*.jpeg,*.png,*.webp,*.tif,*.tiff ; Artifact photographs"])
	add_child(picker)
	if OS.has_feature("web"):
		open_button.text = "Open browser image"
		web_picker_callback = JavaScriptBridge.create_callback(_web_file)
		JavaScriptBridge.get_interface("window").possiblyArtifactFile = web_picker_callback
		open_button.pressed.connect(_web_pick)
		var sample_button = Button.new()
		sample_button.text = "Calibration sample"
		bar.add_child(sample_button)
		sample_button.pressed.connect(web_sample)
	else:
		open_button.pressed.connect(func(): picker.popup_centered_ratio(0.8))
	picker.file_selected.connect(load_source)
	mode = OptionButton.new()
	for title in ["Original", "Negative", "Grayscale", "Contrast", "Gradient magnitude"]:
		mode.add_item(title)
	bar.add_child(mode)
	mode.item_selected.connect(func(_index): _show_layer())
	var z_label = Label.new()
	z_label.text = "Display zoom"
	bar.add_child(z_label)
	zoom = HSlider.new()
	zoom.min_value = 0.1
	zoom.max_value = 4.0
	zoom.step = 0.05
	zoom.value = 0.5
	zoom.custom_minimum_size.x = 150
	bar.add_child(zoom)
	zoom.value_changed.connect(func(_value): _resize_image())
	var clear_button = Button.new()
	clear_button.text = "Clear points"
	bar.add_child(clear_button)
	clear_button.pressed.connect(func():
		selected_points.clear()
		coordinates.text = "Click two points for distance and angle."
	)
	source_label = Label.new()
	source_label.text = "No image loaded. Select a local photograph."
	source_label.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
	add_child(source_label)
	var split = HSplitContainer.new()
	split.size_flags_vertical = Control.SIZE_EXPAND_FILL
	add_child(split)
	var scroll = ScrollContainer.new()
	scroll.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	scroll.size_flags_vertical = Control.SIZE_EXPAND_FILL
	scroll.custom_minimum_size = Vector2(400, 240)
	split.add_child(scroll)
	image_view = TextureRect.new()
	image_view.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	image_view.stretch_mode = TextureRect.STRETCH_SCALE
	image_view.size_flags_horizontal = Control.SIZE_SHRINK_BEGIN
	image_view.size_flags_vertical = Control.SIZE_SHRINK_BEGIN
	image_view.mouse_filter = Control.MOUSE_FILTER_STOP
	image_view.gui_input.connect(_image_input)
	scroll.add_child(image_view)
	inspector = RichTextLabel.new()
	inspector.custom_minimum_size.x = 340
	inspector.size_flags_vertical = Control.SIZE_EXPAND_FILL
	inspector.text = "Load the Tilma photograph or another artifact. All measurements remain in source pixels. No generative enhancement."
	split.add_child(inspector)
	coordinates = Label.new()
	coordinates.text = "Click two points for distance and angle."
	add_child(coordinates)
	state = Label.new()
	state.text = "LOCAL / NO SOURCE LOADED"
	add_child(state)

func load_source(path: String) -> void:
	var bridge = ProjectSettings.globalize_path("res://../tools/artifact_bridge.py").simplify_path()
	var output_dir = ProjectSettings.globalize_path("user://artifact-analysis")
	var output: Array = []
	var code = OS.execute(python_executable, PackedStringArray([bridge, "--source", path, "--output", output_dir]), output, true)
	var raw: String = "" if output.is_empty() else str(output[0])
	var parsed: Variant = JSON.parse_string(raw)
	if code != 0 or not parsed is Dictionary or parsed.get("schema") != "possibly.artifact-analysis.v1":
		state.text = "ANALYSIS FAILED"
		inspector.text = raw.left(1500)
		receipt = {}
		image_view.texture = null
		return
	receipt = parsed
	selected_points.clear()
	coordinates.text = "Click two points for distance and angle."
	source_label.text = path.get_file() + "  ·  " + str(receipt["width"]) + " × " + str(receipt["height"]) + " source pixels"
	state.text = "MEASURED / DESCRIPTIVE ONLY"
	var display = receipt.duplicate(true)
	display.erase("layers")
	inspector.text = JSON.stringify(display, "  ")
	mode.select(0)
	_show_layer()

func _show_layer() -> void:
	if receipt.is_empty(): return
	var img = Image.new()
	var result: int
	if OS.has_feature("web"):
		var uri = str(web_layers.get(LAYERS[mode.selected],""))
		result = img.load_png_from_buffer(Marshalls.base64_to_raw(uri.get_slice(",",1)))
	else:
		result = img.load(str(receipt["layers"][LAYERS[mode.selected]]))
	if result != OK:
		state.text = "LAYER LOAD FAILED"
		return
	image_view.texture = ImageTexture.create_from_image(img)
	_resize_image()

func _resize_image() -> void:
	if receipt.is_empty(): return
	image_view.custom_minimum_size = Vector2(float(receipt["width"]), float(receipt["height"])) * zoom.value

func _image_input(event: InputEvent) -> void:
	if receipt.is_empty(): return
	if event is InputEventMouseButton and event.pressed and event.button_index == MOUSE_BUTTON_LEFT:
		var p = event.position / image_view.size * Vector2(float(receipt["width"]), float(receipt["height"]))
		p = Vector2(clampf(p.x, 0, float(receipt["width"])-1), clampf(p.y, 0, float(receipt["height"])-1))
		if selected_points.size() == 2: selected_points.clear()
		selected_points.append(p)
		coordinates.text = "Source point: (%.2f, %.2f) px" % [p.x, p.y]
		if selected_points.size() == 2:
			var d = selected_points[1] - selected_points[0]
			coordinates.text = "A (%.2f, %.2f)  B (%.2f, %.2f)  |  Distance %.2f px  |  Angle %.2f° (x-right/y-down)" % [selected_points[0].x, selected_points[0].y, p.x, p.y, d.length(), rad_to_deg(d.angle())]

func _web_pick() -> void:
	if web_busy: return
	JavaScriptBridge.eval("""(()=>{const i=document.createElement('input');i.type='file';i.accept='image/png,image/jpeg,image/webp,image/tiff';i.onchange=()=>{const f=i.files[0];if(!f)return;if(f.size>2000000){window.possiblyArtifactFile('', '2 MB file limit');return}const r=new FileReader();r.onload=()=>window.possiblyArtifactFile(String(r.result).split(',')[1], f.name);r.readAsDataURL(f)};i.click()})()""")

func _web_file(args: Array) -> void:
	if args.size() < 2 or web_busy: return
	if str(args[0]).is_empty():
		state.text = str(args[1])
		return
	_web_analyze("artifact/analyze",Marshalls.base64_to_raw(str(args[0])),str(args[1]))

func web_sample() -> void:
	if not web_busy: _web_analyze("artifact/sample",PackedByteArray(),"Synthetic periodic calibration")

func _web_analyze(route: String, bytes: PackedByteArray, name_text: String) -> void:
	web_busy = true
	state.text = "ANALYZING"
	var http = HTTPRequest.new()
	http.timeout = 30
	add_child(http)
	var url = str(JavaScriptBridge.get_interface("window").location.origin) + "/api/" + route
	var code = http.request_raw(url,PackedStringArray(["Content-Type: application/octet-stream"]),HTTPClient.METHOD_POST if route.ends_with("analyze") else HTTPClient.METHOD_GET,bytes)
	if code != OK:
		http.queue_free()
		state.text = "HTTP ERROR"
		web_busy = false
		return
	var response: Array = await http.request_completed
	http.queue_free()
	web_busy = false
	var data: Variant = JSON.parse_string(response[3].get_string_from_utf8())
	if response[0] != HTTPRequest.RESULT_SUCCESS or response[1] != 200 or not data is Dictionary or not data.has("receipt"):
		state.text = "ANALYSIS FAILED"
		inspector.text = str(data.get("detail","Invalid response")) if data is Dictionary else "HTTP error "+str(response[1])
		return
	receipt = data["receipt"]
	web_layers = data["previews"]
	selected_points.clear()
	coordinates.text = "Click two points for approximate source-pixel distance and angle."
	source_label.text = name_text + " · " + str(receipt["width"]) + " × " + str(receipt["height"]) + " source pixels"
	state.text = "MEASURED / WEB PREVIEW"
	inspector.text = JSON.stringify(receipt,"  ")
	mode.select(0)
	_show_layer()
	JavaScriptBridge.get_interface("window").possiblyArtifactState = JSON.stringify({"width":receipt["width"],"height":receipt["height"],"layers":web_layers.size(),"peak":receipt["dominant_spectral_peak"],"texture":image_view.texture != null})
