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
	mesh.radius = 0.55 if selected else float(style.get("radius",0.15))
	mesh.height = mesh.radius * 2.0
	mesh.radial_segments = 16
	mesh.rings = 8
	node.mesh = mesh
	var material = StandardMaterial3D.new()
	material.albedo_color = Color("#ffd27d" if selected else str(style.get("color","#9dcfff")))
	if selected or not bool(style.get("lit",false)):
		material.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	else:
		material.roughness = 0.7
	node.material_override = material
	parent.add_child(node)
	node.position = Vector3(float(p[0]),float(p[2]),-float(p[1]))
	return node
