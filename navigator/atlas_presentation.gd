extends RefCounted
# Shared with native cinematic capture; no science or state mutation.
static func configure(env: Environment, light: DirectionalLight3D, profile: String) -> void:
	env.background_mode = Environment.BG_COLOR
	env.background_color = Color("#050a16") if profile == "stellar" else Color("#091526")
	env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	env.ambient_light_color = Color("#bccde6")
	env.ambient_light_energy = 0.55 if profile == "molecular" else 0.65
	light.shadow_enabled = profile == "terrestrial" or profile == "molecular"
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
	mesh.radial_segments = 32 if selected or bool(style.get("lit",false)) else 16
	mesh.rings = 16 if selected or bool(style.get("lit",false)) else 8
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
		material.roughness = 0.42
		material.metallic = 0.12
	node.material_override = material
	parent.add_child(node)
	node.position = Vector3(float(p[0]),float(p[2]),-float(p[1]))
	return node

static func terrain(parent: Node3D, data: Dictionary) -> MeshInstance3D:
	var vertices: Array = data["vertices"]
	var imagery: Dictionary = data.get("imagery",{})
	var image = Image.new()
	var real_texture := not imagery.is_empty() and image.load_png_from_buffer(Marshalls.base64_to_raw(str(imagery.get("png","")))) == OK
	var tool = SurfaceTool.new()
	tool.begin(Mesh.PRIMITIVE_TRIANGLES)
	for k in data["triangles"]:
		var p: Array = vertices[int(k)]
		var v := Vector3(float(p[0]),float(p[2]),-float(p[1]))
		var shade := clampf((v.y+4.0)/8.0,0.0,1.0)
		tool.set_color(Color.WHITE if real_texture else Color("#395a46").lerp(Color("#e2cfad"),shade))
		if real_texture and data.has("uv"):
			var uv: Array = data["uv"][int(k)]
			tool.set_uv(Vector2(float(uv[0]),float(uv[1])))
		else:
			tool.set_uv(Vector2(v.x,v.z)*0.35)
		tool.add_vertex(v)
	tool.generate_normals()
	tool.generate_tangents()
	var node = MeshInstance3D.new()
	node.mesh = tool.commit()
	var mat := terrain_material()
	if real_texture:
		mat.albedo_texture = ImageTexture.create_from_image(image)
		mat.normal_enabled = false
		mat.roughness_texture = null
		mat.uv1_scale = Vector3.ONE
	node.material_override = mat
	node.set_meta("ortho_texture",real_texture)
	parent.add_child(node)
	return node

# Angular footprints and evidence intervals, not physical edges.
static func evidence_lines(parent: Node3D, lines: Array) -> void:
	for item in lines:
		var vertices: Array = item.get("vertices",[])
		if vertices.size() < 2: continue
		var node = MeshInstance3D.new()
		var mesh = ImmediateMesh.new()
		var mat = StandardMaterial3D.new()
		mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
		mat.albedo_color = Color("#ffd27d") if item.get("selected",false) else Color("#54aeb9")
		mesh.surface_begin(Mesh.PRIMITIVE_LINE_STRIP,mat)
		for p in vertices:
			mesh.surface_add_vertex(Vector3(float(p[0]),float(p[2]),-float(p[1])))
		mesh.surface_end()
		node.mesh = mesh
		parent.add_child(node)

# Bounded batched star markers: brightness is a visual encoding, not star radius.
static func stellar_batch(parent: Node3D, points: Array) -> MultiMeshInstance3D:
	var node = MultiMeshInstance3D.new()
	var mm = MultiMesh.new()
	mm.transform_format = MultiMesh.TRANSFORM_3D
	mm.use_colors = true
	var mesh = SphereMesh.new()
	mesh.radius = 1.0
	mesh.height = 2.0
	mesh.radial_segments = 8
	mesh.rings = 4
	mm.mesh = mesh
	mm.instance_count = points.size()
	for i in range(points.size()):
		var p: Array = points[i]["xyz"]
		var style: Dictionary = points[i].get("style",{})
		var radius := clampf(float(style.get("radius",0.15))*0.42,0.035,0.13)
		var t := Transform3D(Basis.IDENTITY.scaled(Vector3.ONE*radius),Vector3(float(p[0]),float(p[2]),-float(p[1])))
		mm.set_instance_transform(i,t)
		mm.set_instance_color(i,Color(str(style.get("color","#b9dcff"))))
	node.multimesh = mm
	var mat = StandardMaterial3D.new()
	mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	mat.vertex_color_use_as_albedo = true
	node.material_override = mat
	parent.add_child(node)
	return node


# Generated PNGs are shared with WebGL. Missing optional maps do not invent data.
static func detail_map(filename: String) -> Texture2D:
	var path := "res://media/"+filename
	if ResourceLoader.exists(path):
		var tex = load(path)
		if tex is Texture2D: return tex
	var image := Image.new()
	if image.load(ProjectSettings.globalize_path(path)) == OK:
		image.generate_mipmaps()
		return ImageTexture.create_from_image(image)
	return null

static func terrain_material() -> StandardMaterial3D:
	var mat := StandardMaterial3D.new()
	mat.vertex_color_use_as_albedo = true
	mat.cull_mode = BaseMaterial3D.CULL_DISABLED
	mat.roughness = 0.9
	mat.texture_filter = BaseMaterial3D.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS_ANISOTROPIC
	mat.albedo_texture = detail_map("terrain-albedo.png")
	var normal := detail_map("terrain-normal.png")
	if normal != null:
		mat.normal_enabled = true
		mat.normal_texture = normal
		mat.normal_scale = 0.7
	var rough := detail_map("terrain-roughness.png")
	if rough != null:
		mat.roughness_texture = rough
		mat.roughness_texture_channel = BaseMaterial3D.TEXTURE_CHANNEL_RED
	return mat
