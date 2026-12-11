extends SceneTree
# Actual catalogue atlas display coordinates; only presentation is animated.
func _initialize():
	call_deferred("capture")

func capture():
	var args = OS.get_cmdline_user_args()
	if args.size() != 2:
		quit(1)
		return
	var data = JSON.parse_string(FileAccess.get_file_as_string(args[0]))
	if not data is Dictionary or data.get("schema") != "possibly.atlas-cinema.v1":
		quit(2)
		return
	var world = Node3D.new()
	root.add_child(world)
	var env = WorldEnvironment.new()
	env.environment = Environment.new()
	env.environment.background_mode = Environment.BG_COLOR
	env.environment.background_color = Color("#091526")
	world.add_child(env)
	var focus := Vector3.ZERO
	var markers: Array[Node3D] = []
	for pt in data["points"]:
		var p: Array = pt["xyz"]
		var node = MeshInstance3D.new()
		var sphere = SphereMesh.new()
		sphere.radius = 0.55 if pt["selected"] else 0.15
		sphere.height = sphere.radius * 2
		sphere.radial_segments = 12
		sphere.rings = 6
		var mat = StandardMaterial3D.new()
		mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
		mat.albedo_color = Color("#ffd27d" if pt["selected"] else "#9dcfff")
		node.mesh = sphere
		node.material_override = mat
		world.add_child(node)
		node.position = Vector3(float(p[0]),float(p[2]),-float(p[1]))
		markers.append(node)
		if pt["selected"]: focus = node.position
	# A decorative reference grid gives the camera visible spatial orientation.
	# It is not a source datum, coordinate unit, or physical structure.
	var grid = MeshInstance3D.new()
	var mesh = ImmediateMesh.new()
	var grid_material = StandardMaterial3D.new()
	grid_material.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	grid_material.albedo_color = Color("#42617a")
	mesh.surface_begin(Mesh.PRIMITIVE_LINES,grid_material)
	for i in range(-16,17,2):
		mesh.surface_add_vertex(Vector3(i,-15,-16))
		mesh.surface_add_vertex(Vector3(i,-15,16))
		mesh.surface_add_vertex(Vector3(-16,-15,i))
		mesh.surface_add_vertex(Vector3(16,-15,i))
	mesh.surface_end()
	grid.mesh = mesh
	world.add_child(grid)
	var camera = Camera3D.new()
	camera.projection = Camera3D.PROJECTION_ORTHOGONAL
	camera.size = 38
	world.add_child(camera)
	camera.current = true
	var label = Label.new()
	label.position = Vector2(12,12)
	label.text = str(data["title"]).left(75) + " | " + str(data["origin"]).to_upper() + "\nNormalized catalogue view / decorative grid + artistic score"
	label.add_theme_font_size_override("font_size",16)
	root.add_child(label)
	var frames = []
	for i in range(96):
		var t := float(i)/95.0
		var angle := 0.65+0.8*t
		var target := Vector3.ZERO.lerp(focus,0.35*t)
		camera.position = target+Vector3(45*cos(angle),32,45*sin(angle))
		camera.look_at(target)
		await process_frame
		await RenderingServer.frame_post_draw
		var image = root.get_texture().get_image()
		if image == null or image.get_width()!=640 or image.get_height()!=360 or image.save_png(args[1]+"/frame_%03d.png"%i)!=OK:
			quit(3)
			return
		var pixels = []
		for node in markers:
			var px = camera.unproject_position(node.global_position)
			pixels.append([px.x,px.y])
		frames.append({"index":i,"camera":[camera.position.x,camera.position.y,camera.position.z],"target":[target.x,target.y,target.z],"pixels":pixels})
	var file = FileAccess.open(args[1]+"/camera.json",FileAccess.WRITE)
	if file == null:
		quit(4)
		return
	file.store_string(JSON.stringify({"fps":24,"transform":"[x,z,-y]","size":38,"frames":frames}))
	file.close()
	quit(0)
