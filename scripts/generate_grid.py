"""Generate a physical experimental metal mesh, NOT a finished TT macro."""
import argparse
import csv
import json
from pathlib import Path
import gdstk

NX, NY = 1500, 600
PITCH, WIDTH = 1.0, 0.30
DIE_W, DIE_H = 1724.16, 710.64
X0, Y0 = 112.58, 55.32
# SG13CMOS5L Metal2 drawing layer. Same-layer crossings are intentional.
LAYER, DATATYPE = 10, 0

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, default=Path("build/grid"))
    args = parser.parse_args()
    out = args.out
    out.mkdir(parents=True, exist_ok=True)
    lib = gdstk.Library(unit=1e-6, precision=1e-9)
    cell = lib.new_cell("ALPHA_OMEGA_GRID_CORE")
    h = WIDTH / 2
    x1, y1 = X0 + (NX - 1)*PITCH, Y0 + (NY - 1)*PITCH
    assert 0 < X0-h < x1+h < DIE_W
    assert 0 < Y0-h < y1+h < DIE_H
    for row in range(NY):
        y = Y0 + row*PITCH
        cell.add(gdstk.rectangle((X0-h,y-h),(x1+h,y+h),layer=LAYER,datatype=DATATYPE))
    for col in range(NX):
        x = X0 + col*PITCH
        cell.add(gdstk.rectangle((x-h,Y0-h),(x+h,y1+h),layer=LAYER,datatype=DATATYPE))
    target = out / "alpha_omega_grid_core.gds"
    lib.write_gds(str(target))
    reread = gdstk.read_gds(str(target)).top_level()[0]
    assert len(reread.polygons) == NX+NY
    bounds = reread.bounding_box()
    assert abs(bounds[0][0]-(X0-h)) < 1e-6
    assert abs(bounds[1][1]-(y1+h)) < 1e-6
    with (out / "edge_contacts.csv").open("w",newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["role","index","x_um","y_um","layer","datatype"])
        for i in range(NY):
            writer.writerow(["input_right",i,x1,Y0+i*PITCH,LAYER,DATATYPE])
            writer.writerow(["output_left",i,X0,Y0+i*PITCH,LAYER,DATATYPE])
    manifest = {
        "status":"experimental_core_only",
        "pdk":"ihp-sg13cmos5l","tiles":"8x4","die_um":[DIE_W,DIE_H],
        "columns":NX,"rows":NY,"pitch_um":PITCH,"width_um":WIDTH,
        "nodes":NX*NY,"edges":2*NX*NY-NX-NY,"squares":(NX-1)*(NY-1),
        "input_channels":NY,"output_channels":NY,
        "metal_layer":[LAYER,DATATYPE],"gds_polygons":NX+NY,
        "physical_mux":False,"physical_adc":False,"physical_dac":False,
        "drc_lvs_pex":"not performed","fabrication_ready":False
    }
    (out/"manifest.json").write_text(json.dumps(manifest,indent=2)+"\n")
    print(json.dumps(manifest,indent=2))

if __name__ == "__main__":
    main()
