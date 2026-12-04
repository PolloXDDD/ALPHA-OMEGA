"""Physical prototype, not the final eight-bit converter design.
Uses actual SG13CMOS5L standard-cell GDS and pin coordinates from its LEF.
No DRC/LVS claim. The official TT precheck must evaluate the generated macro.
"""
import argparse, re, json
from pathlib import Path
import gdstk

TOP = "tt_um_polloxddd_alpha_omega"
W,H=1724.16,710.64
NX,NY=1200,81
PITCH=1.0
GRID_X0,GRID_Y0=250.0,310.0
CHANNELS=1200
BANKS,SLOTS=20,60
SLOT_PITCH=20.0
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
    rails={"VDPWR":(1690,680),"VGND":(1705,670)}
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
    # Physical standard-cell bank. Long-edge access; separate scan chains.
    # Reset clears Q, so Q_N disables the active-low tristate enables.
    instances=[]
    def place(name,x,y,access=None):
        access=access or {}
        x,y=snap(x),snap(y)
        c=cells[name]
        top.add(gdstk.Reference(c,(x,y)))
        block=re.search(r"^MACRO "+name+r"\s*$([\s\S]*?)^END "+name+r"\s*$",lef,re.M).group(1)
        ports={}
        for match in re.finditer(r"^  PIN (\w+)\s*$([\s\S]*?)^  END \1\s*$",block,re.M):
            pname,b=match.groups()
            if pname in ("VDD","VSS"): continue
            boxes=[tuple(map(float,z)) for z in re.findall(r"RECT\s+([\d.\-]+)\s+([\d.\-]+)\s+([\d.\-]+)\s+([\d.\-]+)",b)]
            bx=max(boxes,key=lambda z:(min(z[2]-z[0],z[3]-z[1])>=.21,(z[2]-z[0])*(z[3]-z[1])))
            ax,ay=access.get(pname,((bx[0]+bx[2])/2,(bx[1]+bx[3])/2))
            xx,yy=snap(x+ax),snap(y+ay)
            via(V1,xx,yy,M1,M2,lower_pad=False)
            ports[pname]=(xx,yy)
        instances.append(name)
        return ports

    def track(ps,ty):
        assert ps
        for x,y in ps:
            wire(M2,(x,y),(x,ty));via(V2,x,ty,M2,M3)
        wire(M3,(min(x for x,y in ps),ty),(max(x for x,y in ps),ty))

    # Shared abutment rails on each physical cell row. Feed from both metal
    # layers using separate trunks, not one via per standard cell pin.
    def power_row(y,left=230.0):
        for net,yy,xx in [("VGND",y,1660.0),("VDPWR",y+3.78,1670.0)]:
            yy=snap(yy)
            wire(M1,(left,yy),(xx,yy),.44)
            via(V1,xx,yy,M1,M2)
            via(V2,xx,yy,M2,M3)
            rx=rails[net][0]
            wire(M3,(xx,yy),(rx,yy),.44)
            via(V3,rx,yy,M3,M4,upper_pad=False)

    # Full long-edge access: each grid column has its own driver and
    # receiver. A 20-row folded physical scan chain selects either edge.
    # M4 carries each unique mesh access; M3 supplies local row tracks;
    # M2 supplies local pin access. No geometry-only fake contacts.
    xs=[GRID_X0+PITCH*i for i in range(NX)]
    ys=[GRID_Y0+PITCH*i for i in range(NY)]
    assert CHANNELS==NX==BANKS*SLOTS
    for x in xs: wire(M2,(x,ys[0]),(x,ys[-1]),.32)
    for y in ys: wire(M2,(xs[0],y),(xs[-1],y),.32)
    trunks={"in_clk":205.0,"out_clk":209.0,"in_data":213.0,
            "out_data":217.0,"drive":221.0,"result":225.0,
            "reset":229.0}
    bus_ys={net:[] for net in trunks}
    access_manifest=[]
    def bus(net,ps,ty):
        rx=trunks[net]
        track(ps,ty)
        wire(M3,(rx,ty),(min(x for x,y in ps),ty))
        via(V3,rx,ty,M3,M4)
        bus_ys[net].append(ty)
    def mesh_access(point,tx,ty,edge):
        px,py=point
        wire(M2,(px,py),(px,ty));via(V2,px,ty,M2,M3)
        wire(M3,(px,ty),(tx,ty));via(V3,tx,ty,M3,M4)
        wire(M4,(tx,ty),(tx,edge))
        via(V3,tx,edge,M3,M4);via(V2,tx,edge,M2,M3)
        # Metal3 landing pad meets the 0.144 um^2 minimum area.
        rect(M3,tx-.20,edge-.20,tx+.20,edge+.20)
    # Make the supply extension reach cells at the left of x=250, too.
    # Power trunk geometry remains the same as the prior candidate.
    daccess={"A":(3.90,1.60),"TE_B":(3.27,1.60),"Z":(.985,2.45)}
    for side in ("input","output"):
        rows=[]
        for bank in range(BANKS):
            y=(405.0 if side=="input" else 20.0)+14.0*bank
            row=[]
            power_row(y,left=245.0)
            for slot in range(SLOTS):
                col=slot*BANKS+bank
                tx=xs[col]
                base=GRID_X0+slot*SLOT_PITCH
                ff=place("sg13cmos5l_dfrbp_1",base,y)
                buf=place("sg13cmos5l_ebufn_2",base+14.4,y,daccess)
                row.append((ff,buf))
                track([ff["Q_N"],buf["TE_B"]],y+6)
                mesh_access(buf["Z"] if side=="input" else buf["A"],
                            tx,y+10,ys[-1] if side=="input" else ys[0])
                access_manifest.append({"side":side,"column":col,"bank":bank,"slot":slot,
                    "mesh_x_um":tx,"mesh_y_um":ys[-1] if side=="input" else ys[0],
                    "cell":"sg13cmos5l_ebufn_2"})
            for slot in range(SLOTS-1):
                # NW.b: the PDK ebufn NWell ends at slot x+19.44 and
                # the next dfrbp NWell begins at x+19.76. The 0.32 um
                # same-VDD gap violates the 0.62 um minimum spacing.
                # Bridge the full shared well height with 0.14 um overlap
                # on both ends. Do not bridge between supply domains/rows.
                bx=GRID_X0+slot*SLOT_PITCH
                rect(31,bx+19.30,y+1.75,bx+19.90,y+4.17)
                track([row[slot][0]["Q"],row[slot+1][0]["D"]],y+5)
            bus("in_clk" if side=="input" else "out_clk",[ff["CLK"] for ff,b in row],y+8)
            bus("reset",[ff["RESET_B"] for ff,b in row],y+9)
            bus("drive" if side=="input" else "result",
                [b["A" if side=="input" else "Z"] for ff,b in row],y+7)
            rows.append((y,row))
        y0,row0=rows[0]
        bus("in_data" if side=="input" else "out_data",[row0[0][0]["D"]],y0+12)
        # Fold between consecutive rows using two alternating M4 trunks.
        for bank in range(BANKS-1):
            y0,row0=rows[bank];y1,row1=rows[bank+1]
            rx=1470.0+5.0*(bank%2)
            qx,qy=row0[-1][0]["Q"];dx,dy=row1[0][0]["D"]
            ta,tb=y0+11,y1+12
            track([(qx,qy)],ta);wire(M3,(qx,ta),(rx,ta));via(V3,rx,ta,M3,M4)
            track([(dx,dy)],tb);wire(M3,(dx,tb),(rx,tb));via(V3,rx,tb,M3,M4)
            wire(M4,(rx,ta),(rx,tb))
    for i,(pin_name,net) in enumerate([("ui_in[0]","in_clk"),("ui_in[1]","out_clk"),
                 ("ui_in[2]","in_data"),("ui_in[3]","out_data"),
                 ("ui_in[4]","drive"),("rst_n","reset"),("uo_out[0]","result")]):
        port_endpoint(pin_name,net)
        ty=689+2*i
        px,py=endpoints[net][0];rx=trunks[net]
        track([(px,py)],ty);wire(M3,(px,ty),(rx,ty));via(V3,rx,ty,M3,M4)
        wire(M4,(rx,min(bus_ys[net])),(rx,ty))
    tie=place("sg13cmos5l_tielo",240,657)
    # The tie cell shares the corresponding supply row extension only.
    power_row(657,left=238)
    for name,(kind,_) in pins.items():
        if kind=="OUTPUT" and name!="uo_out[0]":port_endpoint(name,"unused_low")
    track(endpoints["unused_low"]+[tie["L_LO"]],704)
    assert len(instances)==4*CHANNELS+1
    assert 2*BANKS*(SLOTS-1)==2360
    print("NW.b same-VDD well gap bridges:",2*BANKS*(SLOTS-1))
    for side in ("input","output"):
        contacts=[a["column"] for a in access_manifest if a["side"]==side]
        assert sorted(contacts)==list(range(NX)), "Missing or duplicate edge contact"
    Path("build").mkdir(exist_ok=True)
    Path("build/edge_access.json").write_text(json.dumps(access_manifest,indent=2)+"\n")
    print("Physical access records:",len(access_manifest))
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
    print(json.dumps({"physical_standard_cells":len(instances),"mesh_nodes":NX*NY,"mesh_edges":2*NX*NY-NX-NY,"mesh_squares":(NX-1)*(NY-1),"mesh_columns":NX,"mesh_rows":NY,"pitch_um":PITCH,"banks":BANKS,"slots_per_bank":SLOTS,"physical_contacts":len(access_manifest),"input_channels":CHANNELS,"output_channels":CHANNELS,"external_signal_pins":43,"converter_bits":1,"status":"unverified candidate"},indent=2))
if __name__=="__main__":main()
