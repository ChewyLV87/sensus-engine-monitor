"""Offline one-byte samples. Usage: python decode.py AF8B 82
Reference https://github.com/Enzo-Amorim/sensus-apps/blob/main/docs/ihu32-messages.csv
No device access. Do not mix the IHU IDs with ECM diagnostic identifiers.
"""
import sys

def decode(ident, x):
    if not isinstance(x,int) or not 0 <= x <= 255:
        raise ValueError("one byte required")
    if ident in ("B094","B095","B096"):
        k={"B094":"scr_status","B095":"scr_fill_room","B096":"scr_tank_volume"}[ident]
        return {k+"_raw":x if x<=31 else None}
    if ident=="AF8B":
        return {"oil_display_candidate":min(120,x/2) if x!=255 else None}
    if ident=="AD95":
        return {"supply_raw":x if x<=250 else None}
    if ident=="5383":
        return {"selector_candidate":{0:"P/N",1:"D",2:"R",3:"P/N"}.get(x)}
    if ident=="AF8C":
        return {"fuel_timeout":x if x in (0,1) else None}
    if ident in ("AF80","AF81","AF84"):
        return {ident+"_counter":x}
    raise ValueError("unsupported message")

def delta(ident,previous,current):
    # Consecutive samples of the same counter only. Reject gaps before calling.
    if ident not in ("AF80","AF81","AF84"):
        raise ValueError("not a counter")
    for x in (previous,current):decode(ident,x)
    step=(current-previous)%256
    return {"distance_m_est":step} if ident=="AF84" else {"fuel_ml_est":step/5}

if __name__=="__main__":
    if len(sys.argv)==1:
        assert delta("AF80",254,2)=={"fuel_ml_est":0.8}
        assert delta("AF84",255,1)=={"distance_m_est":2}
        assert decode("B096",255)=={"scr_tank_volume_raw":None}
        assert decode("AF8B",130)=={"oil_display_candidate":65}
        assert decode("5383",3)=={"selector_candidate":"P/N"}
        print("OK")
    else:
        print(decode(sys.argv[1].upper(),int(sys.argv[2],16)))
