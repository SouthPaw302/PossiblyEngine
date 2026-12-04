extends SceneTree
func _initialize():
 call_deferred("render_catalogue")
func render_catalogue():
 var args = OS.get_cmdline_user_args()
 if args.size() != 2:
  quit(1)
  return
 var s = JSON.parse_string(FileAccess.get_file_as_string(args[0]))
 if not s is Dictionary or s.get("schema") != "possibly.catalogue.v0" or s.get("domain") != "stellar":
  quit(2)
  return
 var scene = Node3D.new()
 root.add_child(scene)
 var env = WorldEnvironment.new()
 env.environment = Environment.new()
 env.environment.background_mode = Environment.BG_COLOR
 env.environment.background_color = Color("#081324")
 scene.add_child(env)
 var camera = Camera3D.new()
 camera.projection = Camera3D.PROJECTION_ORTHOGONAL
 camera.size = 52
 scene.add_child(camera)
 camera.position = Vector3(35,25,45)
 camera.look_at(Vector3.ZERO)
 camera.current = true
 var mesh = SphereMesh.new()
 mesh.radius = 0.12
 mesh.height = 0.24
 mesh.radial_segments = 8
 mesh.rings = 4
 var material = StandardMaterial3D.new()
 material.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
 material.albedo_color = Color("#b8dfff")
 mesh.material = material
 var points = MultiMesh.new()
 points.transform_format = MultiMesh.TRANSFORM_3D
 points.mesh = mesh
 points.instance_count = s["stars"].size()
 for i in range(points.instance_count):
  var p = s["stars"][i]["xyz_pc"]
  points.set_instance_transform(i,Transform3D(Basis.IDENTITY,Vector3(p[0],p[2],-p[1])))
 var cloud = MultiMeshInstance3D.new()
 cloud.multimesh = points
 scene.add_child(cloud)
 var sun = MeshInstance3D.new()
 var sphere = SphereMesh.new()
 sphere.radius = 0.35
 sphere.height = 0.7
 var gold = StandardMaterial3D.new()
 gold.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
 gold.albedo_color = Color("#ffce71")
 sphere.material = gold
 sun.mesh = sphere
 scene.add_child(sun)
 var label = Label.new()
 label.text = "POSSIBLYENGINE | HYG v4.1 | <=20 pc | J2000\n"+str(points.instance_count)+" catalogue records | markers illustrative\nHYG: David Nash / Astronomy Nexus, CC BY-SA 4.0"
 label.position = Vector2(18,18)
 root.add_child(label)
 await process_frame
 await process_frame
 await RenderingServer.frame_post_draw
 var img = root.get_texture().get_image()
 if img == null or img.save_png(args[1]) != OK:
  quit(3)
  return
 print("Native catalogue render: ",points.instance_count," stellar records")
 quit(0)
