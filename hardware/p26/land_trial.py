"""Compare a pad-only study in a disposable KiCad tree. No fabrication output retained."""
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile
import re
import shutil
import subprocess
from check import ROOT, previous, require, pads

pads()


def modify(text, ref, edits):
    start = text.rindex('\n\t(footprint ', 0, text.index(f'(property "Reference" "{ref}"'))
    end = text.index('\n\t)', start)
    block = text[start:end]
    for pattern, replacement, count in edits:
        block, n = re.subn(pattern, replacement, block)
        require(n == count, ref + " footprint changed")
    return text[:start] + block + text[end:]


with TemporaryDirectory() as folder:
    work = Path(folder) / "study"
    shutil.copytree(ROOT / "KiCad", work)
    pcb, sch = "KidsCam.kicad_pcb", "KidsCam.kicad_sch"
    path = work / pcb
    original_text = path.read_text()
    text = modify(original_text, "U1", [
        (r'0\.7125 ', '0.74 ', 6), (r'size 0\.675 0\.35', 'size 0.67 0.3', 6),
        (r'roundrect_rratio 0\.25', 'roundrect_rratio 0.166667', 6)])
    text = modify(text, "D1", [(r'(at -?1\.7 -?)0\.9\)', r'\g<1>0.75)', 4)])
    # Two 0.18 traces + three 0.15 clearances require 0.81 in a 0.70 gap.
    # Move blue around the top; keep red between the pads. Board coordinates.
    for old, new in [("46.3 1.3","46.3 1.45"), ("47 2","47.13 0.62"),
                     ("50.3 2","51.1 0.62"), ("49 2.399999","49 2.2"),
                     ("45.3 2.399999","45.3 2.2"), ("44.8 2.899999","44.8 2.7")]:
        for endpoint in ("start", "end"):
            text = text.replace(f"({endpoint} {old})", f"({endpoint} {new})")
    # Retain a project-local study footprint to avoid modifying system libraries.
    local = work / "KC25.pretty"
    led = local / "RGB3528.kicad_mod"
    led.write_text(re.sub(r'(at -?1\.7 -?)0\.9\)', r'\g<1>0.75)', led.read_text()))
    library = Path("/usr/share/kicad/footprints/Package_TO_SOT_SMD.pretty/SOT-563.kicad_mod")
    (local / library.name).write_text(library.read_text().replace("0.7125 ", "0.74 ")
        .replace("size 0.675 0.35", "size 0.67 0.3")
        .replace("roundrect_rratio 0.25", "roundrect_rratio 0.166667"))
    for source in (work / sch, work / "KC.kicad_sym"):
        source.write_text(source.read_text().replace("Package_TO_SOT_SMD:SOT-563", "KC25:SOT-563"))
    text = text.replace("Package_TO_SOT_SMD:SOT-563", "KC25:SOT-563")
    def tracks(data):
        return [block.split('\n\t)')[0] for block in data.split('\n\t(segment')[1:]]

    changed = [a for a, b in zip(tracks(original_text), tracks(text), strict=True) if a != b]
    require(len(changed) == 7 and all('(net "/LB")' in a or '(net "/LR")' in a
                                     for a in changed), "unexpected track changes")
    path.write_text(text)

    def run(*args):
        subprocess.run(["kicad-cli", *args], cwd=work, check=True)

    run("version")
    run("sch", "erc", "--exit-code-violations", sch)
    run("pcb", "drc", "--refill-zones", "--save-board", "--schematic-parity",
        "--exit-code-violations", "-o", "result.rpt", pcb)
    print((work / "result.rpt").read_text())
    run("sch", "export", "netlist", "--format", "kicadxml", "-o", "net.xml", sch)
    run("pcb", "export", "pos", "--format", "csv", "--units", "mm", "--side", "front",
        "--smd-only", "-o", "pos.csv", pcb)
    run("sch", "export", "bom", "--fields", "Reference,Value,Footprint,LCSC",
        "--labels", "Ref,Val,Package,Code", "-o", "bom.csv", sch)
    actual = {r["Ref"]: (r["Val"], r["Package"].split(":")[-1], r["Code"])
              for r in previous.rows(work / "bom.csv") if r["Code"]}
    expected = {ref: (r["Comment"], r["Footprint"], r["JLCPCB Part #"])
                for r in previous.rows(ROOT / "review/BOM.csv") for ref in r["Designator"].split(",")}
    require(actual == expected, "study BOM")
    previous.compare_parts(work)
    run("pcb", "export", "gerbers", "--use-drill-file-origin", "--layers",
        "F.Cu,In1.Cu,In2.Cu,B.Cu,F.Mask,B.Mask,F.Paste,F.Silkscreen,B.Silkscreen,Edge.Cuts",
        "-o", "cam/", pcb)
    run("pcb", "export", "drill", "--excellon-separate-th", "--drill-origin", "plot",
        "-o", "cam/", pcb)
    with ZipFile(ROOT / "review/Gerber.zip") as original:
        delta = [name for name in original.namelist()
                 if previous.content(original.read(name)) !=
                 previous.content((work / "cam" / name).read_bytes())]
        require(set(delta) == {"KidsCam-F_Cu.gtl", "KidsCam-F_Mask.gts", "KidsCam-F_Paste.gtp"},
                "unexpected layer changes")
        print("HOLD. Study only. Changed layers:", delta)
