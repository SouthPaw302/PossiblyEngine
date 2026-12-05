extends SceneTree
# Synthetic state visualizer only. GodRender owns the cinematic processing.
func _initialize():
 call_deferred("capture")
func v(p):
 return Vector3(p[0], p[2], -p[1])
func marker(parent, p, color, radius):
 var node = MeshInstance3D.new()
 var sphere = SphereMesh.new()
 sphere.radius = radius
 sphere.height = radius * 2
 var mat = StandardMaterial3D.new()
 mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
 mat.albedo_color = Color(color)
 sphere.material = mat
 node.mesh = sphere
 parent.add_child(node)
 node.position = v(p)
 return node
func capture():
 var args = OS.get_cmdline_user_args()
 if args.size() != 2:
  quit(1)
  return
 var s = JSON.parse_string(FileAccess.get_file_as_string(args[0]))
 if not s is Dictionary or s.get("schema") != "possibly.state.v0" or s.get("frame") != "synthetic-cartesian" or s.get("units") != "arbitrary":
  quit(2)
  return
 if s["evidence"]["class"] != "synthetic_observation" or s["inference"]["class"] != "derived_estimate":
  quit(2)
  return
 var world = Node3D.new()
 root.add_child(world)
 var env = WorldEnvironment.new()
 env.environment = Environment.new()
 env.environment.background_mode = Environment.BG_COLOR
 env.environment.background_color = Color("#081324")
 world.add_child(env)
 var sensors = []
 for p in s["evidence"]["centers"]:
  sensors.append(marker(world,p,"#65b5ff",0.18))
 var estimate = marker(world,s["inference"]["map"],"#ffcc33",0.26)
 var camera = Camera3D.new()
 camera.projection = Camera3D.PROJECTION_ORTHOGONAL
 camera.size = 9
 world.add_child(camera)
 camera.current = true
 var label = Label.new()
 label.position = Vector2(12,12)
 label.text = "SYNTHETIC | Cartesian / arbitrary units\nBlue: synthetic observation centers | Gold: derived estimate"
 root.add_child(label)
 var target = Vector3(1,1,-1)
 var frames = []
 for i in range(48):
  var angle = 0.65 + 0.8 * i / 47.0
  camera.position = target + Vector3(12*cos(angle),9,12*sin(angle))
  camera.look_at(target)
  await process_frame
  await RenderingServer.frame_post_draw
  var img = root.get_texture().get_image()
  if img == null or img.get_width() != 640 or img.get_height() != 360 or img.save_png(args[1]+"/frame_%03d.png" % i) != OK:
   quit(3)
   return
  var pixels = []
  for n in sensors + [estimate]:
   var px = camera.unproject_position(n.global_position)
   pixels.append([px.x,px.y])
  frames.append({"index":i,"camera":[camera.position.x,camera.position.y,camera.position.z],"pixels":pixels})
 var file = FileAccess.open(args[1]+"/camera.json",FileAccess.WRITE)
 if file == null:
  quit(4)
  return
 file.store_string(JSON.stringify({"frame":"Godot right-handed Y-up","transform":"[x,z,-y]","target":[1,1,-1],"ortho_vertical_size":9,"fps":24,"frames":frames}))
 file.close()
 quit(0)
