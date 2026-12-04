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
GRID_X0,GRID_Y0=250.0,150.0
CHANNELS=64
SLOT_PITCH=19.0
TAP_COLUMNS=tuple(19*i for i in range(CHANNELS))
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

    xs=[GRID_X0+PITCH*i for i in range(NX)]
    ys=[GRID_Y0+PITCH*i for i in range(NY)]
    for x in xs: wire(M2,(x,ys[0]),(x,ys[-1]),.32)
    for y in ys: wire(M2,(xs[0],y),(xs[-1],y),.32)
    assert xs[-1]<1660 and ys[-1]<575
    ff_top=[];ff_bottom=[];drivers=[];receivers=[];read_gates=[]
    for i,col in enumerate(TAP_COLUMNS):
        tx=xs[col]
        base=tx-15
        ff_top.append(place("sg13cmos5l_dfrbp_1",base,630))
        ff_bottom.append(place("sg13cmos5l_dfrbp_1",base,70))
        daccess={"A":(3.90,1.60),"TE_B":(3.27,1.60),"Z":(.985,2.45)}
        drivers.append(place("sg13cmos5l_ebufn_2",base+14,575,daccess))
        receivers.append(place("sg13cmos5l_ebufn_2",base+14,120,daccess))
        read_gates.append(place("sg13cmos5l_or2_1",base+3.3,90,
                                {"A":(1.13,1.765),"B":(.96,2.52),"X":(2.025,2.8)}))
        # Top edge driver output meets its selected Metal2 column directly.
        dx,dy=drivers[-1]["Z"]
        assert abs(dx-tx)<.025
        wire(M2,(dx,dy),(dx,ys[-1]))
        wire(M2,(dx,ys[-1]),(tx,ys[-1]))
        # Bottom edge connects to the actual receiver input via local track.
        track([receivers[-1]["A"],(tx,ys[0])],135)
        track([ff_top[-1]["Q_N"],drivers[-1]["TE_B"]],610)
        # READ_DISABLE forces all output drivers high impedance while loading.
        track([ff_bottom[-1]["Q_N"],read_gates[-1]["A"]],82)
        track([read_gates[-1]["X"],receivers[-1]["TE_B"]],114)
    for y in (70,90,120,575,630): power_row(y)
    for i in range(CHANNELS-1):
        track([ff_top[i]["Q"],ff_top[i+1]["D"]],640)
        track([ff_bottom[i]["Q"],ff_bottom[i+1]["D"]],60)
    # Each bank has its own externally clocked one-hot scan register.
    # The same reset pin clears both banks. Address is encoded by token position.
    for name,net in [("ui_in[0]","in_clk"),("ui_in[1]","out_clk"),
                     ("ui_in[2]","in_data"),("ui_in[3]","out_data"),
                     ("ui_in[4]","drive"),("ui_in[5]","read_disable"),
                     ("rst_n","reset"),("uo_out[0]","result")]:
        port_endpoint(name,net)
    track(endpoints["in_clk"]+[p["CLK"] for p in ff_top],650)
    track(endpoints["out_clk"]+[p["CLK"] for p in ff_bottom],50)
    track(endpoints["in_data"]+[ff_top[0]["D"]],645)
    track(endpoints["out_data"]+[ff_bottom[0]["D"]],45)
    track(endpoints["drive"]+[p["A"] for p in drivers],590)
    track(endpoints["read_disable"]+[p["B"] for p in read_gates],105)
    track(endpoints["result"]+[p["Z"] for p in receivers],110)
    track(endpoints["reset"]+[p["RESET_B"] for p in ff_top],655)
    # Separate vertical segment at the external reset pin links the two buses.
    track(endpoints["reset"]+[p["RESET_B"] for p in ff_bottom],55)
    tie=place("sg13cmos5l_tielo",205,660)
    power_row(660,left=203)
    for name,(kind,_) in pins.items():
        if kind=="OUTPUT" and name!="uo_out[0]":port_endpoint(name,"unused_low")
    track(endpoints["unused_low"]+[tie["L_LO"]],685)
    # All contacts have actual placed cell instances and physical conductors.
    # This is still binary excitation/threshold readout, NOT an 8-bit ADC/DAC.
    assert len(instances)==5*CHANNELS+1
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
    print(json.dumps({"physical_standard_cells":len(instances),"mesh_nodes":NX*NY,"mesh_edges":2*NX*NY-NX-NY,"mesh_squares":(NX-1)*(NY-1),"mesh_columns":NX,"mesh_rows":NY,"pitch_um":PITCH,"tap_columns":TAP_COLUMNS,"input_channels":CHANNELS,"output_channels":CHANNELS,"external_signal_pins":43,"converter_bits":1,"status":"unverified candidate"},indent=2))
if __name__=="__main__":main()
