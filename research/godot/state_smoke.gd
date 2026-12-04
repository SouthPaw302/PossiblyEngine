extends SceneTree
func _initialize():
 var args = OS.get_cmdline_user_args()
 if args.size() != 1:
  quit(1)
  return
 var parsed = JSON.parse_string(FileAccess.get_file_as_string(args[0]))
 if not parsed is Dictionary or parsed.get("schema") != "possibly.state.v0":
  quit(2)
  return
 var xyz = parsed["inference"]["map"]
 var v = Vector3(xyz[0], xyz[1], xyz[2])
 var marker = Node3D.new()
 root.add_child(marker)
 marker.position = v
 if marker.position.distance_to(Vector3(2,-1,3)) > 0.2:
  quit(3)
  return
 print("Godot native state consumer OK: ", marker.position)
 quit(0)
