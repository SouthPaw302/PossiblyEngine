extends RefCounted
# Shared with native cinematic capture; no science or state mutation.
static func configure(env: Environment, light: DirectionalLight3D, profile: String) -> void:
	env.background_mode = Environment.BG_COLOR
	env.background_color = Color("#050a16") if profile == "stellar" else Color("#091526")
	env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	env.ambient_light_color = Color("#bccde6")
	env.ambient_light_energy = 0.55 if profile == "molecular" else 0.75
	light.light_energy = 1.35 if profile == "molecular" else 1.1
	light.light_color = Color("#fff2d9") if profile == "terrestrial" else Color("#e1edff")
	light.rotation_degrees = Vector3(-55,-25,0)
	# Earth visualization only; a stylized depth cue, not measured weather.
	env.fog_enabled = profile == "terrestrial"
	env.fog_light_color = Color("#8295a4")
	env.fog_density = 0.004

static func marker(parent: Node3D, point: Dictionary) -> Node3D:
	var p: Array = point["xyz"]
	var style: Dictionary = point.get("style",{})
	var selected: bool = point["selected"]
	var node = MeshInstance3D.new()
	var mesh = SphereMesh.new()
	mesh.radius = 0.75 if selected else float(style.get("radius",0.15))
	mesh.height = mesh.radius * 2.0
	mesh.radial_segments = 16
	mesh.rings = 8
	node.mesh = mesh
	var material = StandardMaterial3D.new()
	material.albedo_color = Color("#ffd27d" if selected else str(style.get("color","#9dcfff")))
	if selected:
		# Selection is an overlay, not an assertion of physical size or visibility.
		material.no_depth_test = true
		material.render_priority = 10
	if selected or not bool(style.get("lit",false)):
		material.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	else:
		material.roughness = 0.7
	node.material_override = material
	parent.add_child(node)
	node.position = Vector3(float(p[0]),float(p[2]),-float(p[1]))
	return node

static func terrain(parent: Node3D, data: Dictionary) -> MeshInstance3D:
	var vertices: Array = data["vertices"]
	var width: int = int(data["width"])
	var height: int = int(data["height"])
	var tool = SurfaceTool.new()
	tool.begin(Mesh.PRIMITIVE_TRIANGLES)
	for y in range(height-1):
		for x in range(width-1):
			for k in [y*width+x,(y+1)*width+x,y*width+x+1,y*width+x+1,(y+1)*width+x,(y+1)*width+x+1]:
				var p: Array = vertices[k]
				var v := Vector3(float(p[0]),float(p[2]),-float(p[1]))
				var shade := clampf((v.y+4.0)/8.0,0.0,1.0)
				tool.set_color(Color("#395a46").lerp(Color("#e2cfad"),shade))
				tool.set_uv(Vector2((v.x+16.0)/32.0,(v.z+16.0)/32.0))
				tool.add_vertex(v)
	tool.generate_normals()
	var node = MeshInstance3D.new()
	node.mesh = tool.commit()
	var mat = StandardMaterial3D.new()
	mat.vertex_color_use_as_albedo = true
	mat.cull_mode = BaseMaterial3D.CULL_DISABLED
	mat.roughness = 0.94
	# Fine procedural texture; no imagery/land-cover claim or extra elevation.
	var image = Image.create(64,64,false,Image.FORMAT_RGB8)
	for y in range(64):
		for x in range(64):
			var value := 0.86+0.14*absf(sin(float(x*73+y*113))*cos(float(x*19-y*37)))
			image.set_pixel(x,y,Color(value,value,value))
	mat.albedo_texture = ImageTexture.create_from_image(image)
	mat.uv1_scale = Vector3(8,8,1)
	node.material_override = mat
	parent.add_child(node)
	return node
