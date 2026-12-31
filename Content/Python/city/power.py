"""Only the lights of the grid: signals and street lamps that go dark with the shared number Power. No meshes, no map."""
import unreal

R = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()) + "Content/Python/city/"
s = open(R + "street_kit.py", encoding="utf-8").read()
exec(s[:s.index("def inst(")])
s = open(R + "lamp_lights.py", encoding="utf-8").read()
s = s[:s.index("cls, made, F = ")].replace('job = json.load(open(ROOT + "Saved/city.json"))', "").replace('AREA = job["area"]', "")
exec(s)
"signals and lamps follow Power"
