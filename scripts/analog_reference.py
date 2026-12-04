"""Behavioral mixed-signal reference; not transistor layout or PEX."""
import argparse, json, subprocess, re
from pathlib import Path

def write_model(path, nx, ny, a, b, code):
    assert nx>=2 and ny>=2 and 0<=a<ny and 0<=b<ny and 0<=code<256
    # Hypothetical design parameters, not extracted PDK values.
    r, c, ron, roff, vref, load = 1.0, 1e-15, 10.0, 1e12, 1.0, 1000.0
    def n(x,y): return f"n{x}_{y}"
    with path.open("w") as f:
        f.write("ALPHA OMEGA behavioral reference\n")
        f.write(f"Vdac dac 0 {vref*code/255}\n")
        f.write("Vhigh hi 0 1\nVlow lo 0 0\n")
        f.write(f".model mux SW(Ron={ron} Roff={roff} Vt=0.5 Vh=0)\n")
        for y in range(ny):
            f.write(f"Sin{y} dac {n(nx-1,y)} {'hi' if y==a else 'lo'} 0 mux\n")
            f.write(f"Sout{y} {n(0,y)} sense {'hi' if y==b else 'lo'} 0 mux\n")
            for x in range(nx):
                if x+1<nx: f.write(f"Rh{x}_{y} {n(x,y)} {n(x+1,y)} {r}\n")
                if y+1<ny: f.write(f"Rv{x}_{y} {n(x,y)} {n(x,y+1)} {r}\n")
                f.write(f"C{x}_{y} {n(x,y)} 0 {c}\n")
        f.write(f"Rload sense 0 {load}\n")
        f.write(".control\nop\nprint v(sense)\nquit\n.endc\n.end\n")
    return {"nx":nx,"ny":ny,"right":a,"left":b,"dac_code":code,"vref":vref,
            "assumed_edge_ohms":r,"assumed_node_farad":c,"switch_ron":ron,
            "switch_roff":roff,"load_ohms":load,"physical_pex":False}

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("--nx",type=int,default=16)
    p.add_argument("--ny",type=int,default=16)
    p.add_argument("--run",action="store_true")
    a=p.parse_args()
    a.out.mkdir(parents=True,exist_ok=True)
    cases=[]
    for code in [0,64,128,255]:
        for left in [0,a.ny-1]:
            base=a.out/f"case_{code}_{left}"
            sp=base.with_suffix(".cir")
            case=write_model(sp,a.nx,a.ny,0,left,code)
            if a.run:
                run=subprocess.run(["ngspice","-b",str(sp)],capture_output=True,text=True,check=True)
                log=run.stdout+"\n"+run.stderr
                base.with_suffix(".log").write_text(log)
                match=re.search(r"v\(sense\)\s*=\s*([-+\d.eE]+)",log)
                if not match: raise RuntimeError("Missing simulation voltage")
                value=float(match[1])
                assert -1e-8<=value<=case["vref"]*code/255+1e-8
                if code: assert value>0
                case["sense_volts"]=value
                case["ideal_adc_code"]=max(0,min(255,round(value/case["vref"]*255)))
            cases.append(case)
    (a.out/"reference_results.json").write_text(json.dumps(cases,indent=2)+"\n")
if __name__=="__main__": main()
