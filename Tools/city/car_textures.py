"""Take the pictures out of SourceAssets/cars/*.glb and name them by what they are for."""
import glob
import json
import os
import struct

HERE = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
for f in sorted(glob.glob(os.path.join(HERE, "SourceAssets", "cars", "*.glb"))):
    b = open(f, "rb").read()
    n = struct.unpack_from("<I", b, 12)[0]
    j, base = json.loads(b[20:20 + n]), 20 + n + 8
    m = j["materials"][0]
    pbr = m.get("pbrMetallicRoughness", {})
    roles = {"color": pbr.get("baseColorTexture"), "mr": pbr.get("metallicRoughnessTexture"), "normal": m.get("normalTexture")}
    out = os.path.join(os.path.dirname(f), "textures")
    os.makedirs(out, exist_ok=True)
    name, got = os.path.splitext(os.path.basename(f))[0].replace("-", "_"), []
    for role, t in roles.items():
        if t:
            im = j["images"][j["textures"][t["index"]].get("source", 0)] if "source" in j["textures"][t["index"]] else j["images"][j["textures"][t["index"]]["extensions"]["EXT_texture_webp"]["source"]]
            v = j["bufferViews"][im["bufferView"]]
            ext = {"image/jpeg": "jpg", "image/png": "png", "image/webp": "webp"}[im["mimeType"]]
            o = v.get("byteOffset", 0)
            open(os.path.join(out, "%s_%s.%s" % (name, role, ext)), "wb").write(b[base + o:base + o + v["byteLength"]])
            got.append("%s.%s" % (role, ext))
    print(name, got, {k: v for k, v in pbr.items() if "Factor" in k}, j.get("extensionsRequired"))