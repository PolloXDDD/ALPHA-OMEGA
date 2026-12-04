"""Physical prototype, not the final eight-bit converter design.
Uses actual SG13CMOS5L standard-cell GDS and pin coordinates from its LEF.
No DRC/LVS claim. The official TT precheck must evaluate the generated macro.
"""
import argparse, re, json
from pathlib import Path
import gdstk

TOP = "tt_um_polloxddd_alpha_omega"
W,H=1724.16,710.64
NX,NY=1200,400
PITCH=1.0
GRID_X0,GRID_Y0=350.0,50.0
TAP_ROWS=(0,133,266,399)
M1,M2,M3,M4=8,10,30,50
V1,V2,V3=19,29,49
def snap(x): return round(x/0.005)*0.005
def main():
    p=argparse.ArgumentParser()
    p.add_argument("--pdk",type=Path,required=True)
    p.add_argument("--def-file",type=Path,required=True)
    a=p.parse_args()
    root=a.pdk/"ihp-sg13cmos5l/libs.ref/sg13cmos5l_stdcell"
    lef=(root/"lef/sg13cmos5l_stdcell.lef").read_text()
    lib=gdstk.read_gds(str(root/"gds/sg13cmos5l_stdcell.gds"),unit=1e-6)
    cells={c.name:c for c in lib.cells}
    top=lib.new_cell(TOP)
    def rect(layer,x0,y0,x1,y1,dt=0):
        top.add(gdstk.rectangle((snap(min(x0,x1)),snap(min(y0,y1))),
            (snap(max(x0,x1)),snap(max(y0,y1))),layer=layer,datatype=dt))
    def wire(layer,p,q,w=.32):
        if p[0]!=q[0] and p[1]!=q[1]: raise ValueError("Non-Manhattan wire")
        h=w/2
        rect(layer,min(p[0],q[0])-h,min(p[1],q[1])-h,max(p[0],q[0])+h,max(p[1],q[1])+h)
    def via(layer,x,y,below,above,lower_pad=True,upper_pad=True):
        rect(layer,x-.095,y-.095,x+.095,y+.095)
        if lower_pad: rect(below,x-.16,y-.16,x+.16,y+.16)
        if upper_pad: rect(above,x-.16,y-.16,x+.16,y+.16)
    def pin(name,x0,y0,x1,y1):
        rect(M4,x0,y0,x1,y1);rect(M4,x0,y0,x1,y1,2)
        top.add(gdstk.Label(name,(snap((x0+x1)/2),snap((y0+y1)/2)),layer=M4,texttype=25))
    # DEF is authoritative for signal pin placement.
    template=a.def_file.read_text()
    part=template.split("PINS 43 ;",1)[1].split("END PINS",1)[0]
    pins={}
    for name,kind,x0,y0,x1,y1,x,y in re.findall(r"-\s+(\S+)\s+\+ NET \S+ \+ DIRECTION (INPUT|OUTPUT) \+ USE SIGNAL\s+\+ PORT\s+\+ LAYER Metal4 \(\s*(-?\d+)\s+(-?\d+)\s*\) \(\s*(-?\d+)\s+(-?\d+)\s*\)\s+\+ PLACED \(\s*(\d+)\s+(\d+)\s*\) N",part):
        x0,y0,x1,y1,x,y=map(int,(x0,y0,x1,y1,x,y))
        box=((x+x0)/1000,(y+y0)/1000,(x+x1)/1000,(y+y1)/1000)
        pins[name]=(kind,box);pin(name,*box)
    assert len(pins)==43, len(pins)
    rect(189,0,0,W,H,4)
    # Rails are separate vertical Metal4 stripes.
    rails={"VDPWR":(1450,680),"VGND":(1500,670)}
    for name,(x,y) in rails.items():
        box=(x-1.5,5,x+1.5,H-5)
        pins[name]=("INOUT",box);pin(name,*box)
    endpoints={}
    def ep(net,p): endpoints.setdefault(net,[]).append(p)
    def port_endpoint(name,net):
        _,(x0,y0,x1,y1)=pins[name];x=snap((x0+x1)/2);y=snap(y0+.24)
        via(V3,x,y,M3,M4,upper_pad=False)
        wire(M3,(x,y),(x,y-.6))
        via(V2,x,y-.6,M2,M3)
        ep(net,(x,snap(y-.6)))
    def macro(name,x,y,connections):
        x,y=snap(x),snap(y)
        c=cells[name];top.add(gdstk.Reference(c,(x,y)))
        block=re.search(r"^MACRO "+name+r"\s*$([\s\S]*?)^END "+name+r"\s*$",lef,re.M).group(1)
        width=float(re.search(r"SIZE ([\d.]+) BY",block).group(1))
        for pname,net in connections.items():
            b=re.search(r"^  PIN "+pname+r"\s*$([\s\S]*?)^  END "+pname+r"\s*$",block,re.M).group(1)
            boxes=[tuple(map(float,z)) for z in re.findall(r"RECT\s+([\d.\-]+)\s+([\d.\-]+)\s+([\d.\-]+)\s+([\d.\-]+)",b)]
            if pname in ("VDD","VSS"):
                yy=y+(3.78 if pname=="VDD" else 0)
                xx=x-2 if pname=="VDD" else x+width+2
                wire(M1,(x+.5 if pname=="VDD" else x+width-.5,yy),(xx,yy),.32)
                via(V1,xx,yy,M1,M2);ep(net,(xx,yy));continue
            # A legal access candidate, subject to DRC; prefer the largest
            # rectangle that can accommodate a via.
            bx=max(boxes,key=lambda z: (min(z[2]-z[0],z[3]-z[1])>=.21,(z[2]-z[0])*(z[3]-z[1])))
            xx=snap(x+(bx[0]+bx[2])/2);yy=snap(y+(bx[1]+bx[3])/2)
            # M2.b: official precheck requires 0.21 um clearance.
            # Shift access centers within their original Metal1 pin rectangles
            # to separate S0/A0 and A1/A2 vertical Metal2 tracks.
            if name == "sg13cmos5l_mux4_1":
                access_x = {"S0": .875, "A0": 1.450, "A2": 3.950}
                if pname in access_x:
                    xx = snap(x + access_x[pname])
            via(V1,xx,yy,M1,M2,lower_pad=False)
            if net.startswith("mesh_"):
                return_points[net]=(xx,yy)
            else: ep(net,(xx,yy))
    return_points={}
    # Four physical tristate drivers and four physical sense buffers.
    # All enabled drivers carry the same bit, avoiding contradictory drive.
    for i in range(4):
        macro("sg13cmos5l_ebufn_2",1560+30*i,500,
              {"A":"drive","TE_B":f"enable{i}","Z":f"mesh_r{i}","VDD":"VDPWR","VSS":"VGND"})
        macro("sg13cmos5l_buf_1",250+30*i,500,
              {"A":f"mesh_l{i}","X":f"sense{i}","VDD":"VDPWR","VSS":"VGND"})
        port_endpoint(f"ui_in[{i}]",f"enable{i}")
    macro("sg13cmos5l_mux4_1",1100,500,
          {"A0":"sense0","A1":"sense1","A2":"sense2","A3":"sense3","S0":"sel0","S1":"sel1","X":"result","VDD":"VDPWR","VSS":"VGND"})
    macro("sg13cmos5l_tielo",1200,500,{"L_LO":"unused_low","VDD":"VDPWR","VSS":"VGND"})
    for name,net in [("ui_in[4]","drive"),("ui_in[5]","sel0"),("ui_in[6]","sel1"),("uo_out[0]","result")]:port_endpoint(name,net)
    for name,(kind,_) in pins.items():
        if kind=="OUTPUT" and name!="uo_out[0]":port_endpoint(name,"unused_low")
    # Dense continuous Metal2 mesh. Keep access routes outside its x bounds.
    # Four independently selected peripheral channels contact four rows on each edge.
    xs=[GRID_X0+PITCH*i for i in range(NX)]
    ys=[GRID_Y0+PITCH*i for i in range(NY)]
    assert xs[-1]<1560 and ys[-1]<500 and xs[0]>344
    assert all(0<=i<NY for i in TAP_ROWS)
    for x in xs: wire(M2,(x,ys[0]),(x,ys[-1]),.32)
    for y in ys: wire(M2,(xs[0],y),(xs[-1],y),.32)
    for i,row in enumerate(TAP_ROWS):
        y=ys[row]
        for side,x in [("l",xs[0]),("r",xs[-1])]:
            px,py=return_points[f"mesh_{side}{i}"]
            assert (px<xs[0] if side=="l" else px>xs[-1]), (side,px)
            wire(M2,(px,py),(px,y));via(V2,px,y,M2,M3)
            wire(M3,(px,y),(x,y));via(V2,x,y,M2,M3)
    # Orthogonal routing: vertical M2 and unique horizontal M3 tracks.
    signal_nets=[n for n in endpoints if n not in rails]
    for i,net in enumerate(signal_nets):
        ps=endpoints[net];ty=540+5*i
        assert ty<665
        for x,y in ps:
            wire(M2,(x,y),(x,ty));via(V2,x,ty,M2,M3)
        wire(M3,(min(x for x,y in ps),ty),(max(x for x,y in ps),ty))
    for net,(rx,ty) in rails.items():
        ps=endpoints[net]
        for x,y in ps:
            wire(M2,(x,y),(x,ty));via(V2,x,ty,M2,M3)
        # Span every endpoint, including drivers relocated right of the power rail.
        wire(M3,(min([rx]+[x for x,y in ps]),ty),(max([rx]+[x for x,y in ps]),ty))
        via(V3,rx,ty,M3,M4,upper_pad=False)
    # Remove unrelated library cells from output, keep only referenced cells.
    output=gdstk.Library(unit=1e-6,precision=1e-9)
    output.add(top,*top.dependencies(True))
    Path("gds").mkdir(exist_ok=True);Path("lef").mkdir(exist_ok=True)
    output.write_gds("gds/"+TOP+".gds")
    out=["VERSION 5.8 ;","BUSBITCHARS \"[]\" ;","DIVIDERCHAR \"/\" ;",f"MACRO {TOP}","  CLASS BLOCK ;","  ORIGIN 0 0 ;",f"  FOREIGN {TOP} 0 0 ;",f"  SIZE {W} BY {H} ;","  SYMMETRY X Y ;"]
    for name,(kind,box) in pins.items():
        use="POWER" if name=="VDPWR" else "GROUND" if name=="VGND" else "SIGNAL"
        out += [f"  PIN {name}",f"    DIRECTION {kind} ;",f"    USE {use} ;","    PORT","      LAYER Metal4 ;","      RECT "+" ".join(f"{v:.3f}" for v in box)+" ;","    END",f"  END {name}"]
    out += [f"END {TOP}","END LIBRARY"]
    Path("lef/"+TOP+".lef").write_text("\n".join(out)+"\n")
    print(json.dumps({"physical_standard_cells":10,"mesh_nodes":NX*NY,"mesh_edges":2*NX*NY-NX-NY,"mesh_squares":(NX-1)*(NY-1),"mesh_columns":NX,"mesh_rows":NY,"pitch_um":PITCH,"tap_rows":TAP_ROWS,"input_channels":4,"output_channels":4,"external_signal_pins":43,"converter_bits":1,"status":"unverified candidate"},indent=2))
if __name__=="__main__":main()
