"""Small, synthetic artwork-pack/1 fixtures. Never require external deliveries in CI."""
import io
import json
import struct
from zipfile import ZipFile

from django.test import SimpleTestCase
from PIL import Image

from ballots.artwork.archive import STYLES, TYPES, digest, glb, inspect, inventory, svg


def scene():
    doc = dict(asset={"version": "2.0"}, buffers=[dict(byteLength=36)],
               bufferViews=[dict(buffer=0, byteLength=36)],
               accessors=[dict(bufferView=0, componentType=5126, count=3, type="VEC3")],
               meshes=[dict(primitives=[dict(attributes=dict(POSITION=0))])],
               nodes=[dict(mesh=0)], scenes=[dict(nodes=[0])])
    raw = json.dumps(doc).encode()
    raw += b" " * (-len(raw) % 4)
    return (struct.pack("<4sIIII", b"glTF", 2, 64+len(raw), len(raw), 0x4E4F534A) +
            raw + struct.pack("<II9f", 36, 0x004E4942, 0, 0, 0, 1, 0, 0, 0, 1, 0))


def delivery(revision="R01", alter=None, prefix=""):
    out = io.BytesIO()
    files = {"licenses/test.txt": b"sample", "src/test.py": b"raise SystemExit()"}
    png = io.BytesIO()
    Image.new("RGBA", (4, 4), "#118899").save(png, "PNG")
    images = {".svg": b'<svg xmlns="http://www.w3.org/2000/svg"><rect width="4" height="4"/></svg>',
              ".glb": scene(), ".png": png.getvalue()}

    def ref(name, suffix):
        data = files[name+suffix] = images[suffix]
        return dict(file=name+suffix, mime=TYPES[suffix], sha256=digest(data), bytes=len(data))

    m = dict(schema="insiyab.artwork-pack/1", packId="discuss-"+revision, revision=revision,
             app=dict(key="discuss", catalogIdHint=1), ideas=[], styles=[], designs=[], native=[])
    for i in range(1, 6):
        m["ideas"].append(dict(id=f"i{i}", name="فكرة", description="وصف", order=i,
                               symbols=[dict(id=f"s{v}", name=f"رسم {v}", order=v+1, slot=f"{i}-{v}")
                                        for v in range(4)]))
    for key in STYLES:
        m["styles"].append(dict(id=key, palette=dict(primary=["#118899"], secondary=["#FFFFFF"])))
        for n in range(21):
            native = n == 20
            i, v = n//4+1, n % 4
            slot = f"{i}-{v}"
            base = "native/"+key if native else f"assets/{key}/{slot}"
            token = "native" if native else f"i{i}/s{v}"
            rev = "V4.1" if native else revision
            r = dict(id=f"discuss/{token}/{key}/{rev}", revision=rev, styleId=key,
                     preview=ref(base, ".png" if key == "naht" else ".svg"))
            if key == "nuqta":
                r["dark"] = ref(base.replace("nuqta", "nuqtaDark"), ".svg")
            if key == "naht":
                r.update(model=ref(base, ".glb"), view=[22, 15])
            if native:
                m["native"].append(dict(r, kind="native", name="أصل"))
            else:
                m["designs"].append(dict(r, kind="design", ideaId=f"i{i}", symbolId=f"s{v}", slot=slot))
    if alter:
        alter(m, files)
    files["manifest.json"] = json.dumps(m).encode()
    files["SHA256SUMS"] = "".join(f"{digest(d)}  {n}\n" for n, d in files.items()).encode()
    with ZipFile(out, "w") as z:
        for name, data in files.items():
            z.writestr(prefix+name, data)
    out.seek(0)
    return out


class ArchiveTests(SimpleTestCase):
    def test_inventory_is_complete_and_reports_conflicts(self):
        packs, report = inventory([delivery(), delivery(prefix="compact/"), io.BytesIO(b"bad"),
                                   delivery("R03")], {"discuss": 1, "pos": 14})
        self.assertEqual(packs["discuss"]["media"], 189)
        self.assertEqual(report["missing"], ["pos"])
        self.assertEqual(report["packs"][1]["status"], "duplicate")
        self.assertEqual(len(report["errors"]), 2)

    def test_rejects_wrong_identity_missing_files_and_unsafe_paths(self):
        for alter in (lambda m, f: m["designs"].pop(),
                      lambda m, f: m["designs"][0].update(symbolId="s2"),
                      lambda m, f: m["native"][0].update(kind="design"),
                      lambda m, f: f.update({"../x": b"x"}),
                      lambda m, f: f.update({"src/tool.exe": b"x"}),
                      lambda m, f: f.update({"native/odoo.svg": b"changed"})):
            with self.assertRaises(ValueError):
                inspect(delivery(alter=alter), {"discuss": 1})

    def test_monochrome_style_has_no_secondary_swatch(self):
        sample = delivery(alter=lambda m, f: m["styles"][0]["palette"].update(secondary=[]))
        self.assertEqual(inspect(sample, {"discuss": 1})["media"], 189)

    def test_media_is_self_contained(self):
        for child in ('<use href="https://example.org/x"/>', '<g onclick="x"/>', '<script/>'):
            with self.assertRaises(ValueError):
                svg(f'<svg xmlns="http://www.w3.org/2000/svg">{child}</svg>'.encode())
        with self.assertRaises(ValueError):
            glb(scene()[:-1])
