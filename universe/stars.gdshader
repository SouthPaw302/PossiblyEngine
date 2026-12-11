shader_type spatial;
render_mode unshaded, cull_disabled;
void vertex(){
 POINT_SIZE = 1.5 + 7.0 * COLOR.a;
}
void fragment(){
 float r = length(POINT_COORD - vec2(0.5));
 if (r > 0.5) { discard; }
 float core = 1.0 - smoothstep(0.08,0.5,r);
 ALBEDO = COLOR.rgb * (0.35 + 0.65 * core);
}
