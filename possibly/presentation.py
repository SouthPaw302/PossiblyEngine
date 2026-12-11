"""Shared, strictly illustrative presentation policy for the atlas and cinema."""
import io,wave
import numpy as np

PROFILES=("stellar","terrestrial","molecular","laboratory")

def profile_for(key,kind):
    if key.startswith(("gaia-","hyg","exoplanets")):
        return "stellar"
    if kind=="geographic":
        return "terrestrial"
    if key.startswith(("pdb-","pubchem-")):
        return "molecular"
    return "laboratory"

def marker_style(profile,row,columns):
    # Visual symbols only. Never infer physical diameter or spectral class.
    if profile=="stellar":
        magnitude=row["values"].get("magnitude")
        if magnitude is not None and columns.get("magnitude")=="mag":
            return {"radius":float(np.clip(.22-.012*float(magnitude),.08,.32)),"color":"#b9dcff","lit":False}
        return {"radius":.15,"color":"#b9dcff","lit":False}
    if profile=="molecular":
        element=row["label"].split(" ",1)[0]
        colors={"C":"#8f99a6","H":"#e4e7ed","O":"#ed6565","N":"#668cff","S":"#e8cf6c","P":"#ed9a55"}
        return {"radius":.23,"color":colors.get(element,"#b7c5d4"),"lit":True}
    return {"radius":.15,"color":"#83b998" if profile=="terrestrial" else "#9dcfff","lit":True}

def ambience(profile,seconds=4,rate=48000):
    if profile not in PROFILES or seconds not in (4,8) or rate not in (24000,48000):
        raise ValueError("unsupported artistic soundscape")
    t=np.arange(rate*seconds,dtype=float)/rate
    envelope=np.minimum(1,np.minimum(t/.35,(seconds-t)/.45)).clip(0,1)
    # Fixed seeded audio, not a measurement or recorded environmental sound.
    rng=np.random.default_rng(407)
    if profile=="stellar":
        signal=(np.sin(2*np.pi*55*t)+.35*np.sin(2*np.pi*82.5*t)+.18*np.sin(2*np.pi*110*t))*.075
    elif profile=="terrestrial":
        # Low-pass synthetic wind texture and slow rustle; not local weather.
        noise=rng.normal(size=len(t))
        spectrum=np.fft.rfft(noise)
        freq=np.fft.rfftfreq(len(t),1/rate)
        spectrum*=np.exp(-(freq/420)**2)
        wind=np.fft.irfft(spectrum,n=len(t))
        signal=wind/max(np.std(wind),1e-12)*.035*(.65+.35*np.sin(2*np.pi*.3*t)**2)
    elif profile=="molecular":
        # Quiet laboratory-like pulses, not molecular acoustics.
        signal=.065*np.sin(2*np.pi*164.8*t)*(.25+.75*np.sin(2*np.pi*.75*t)**8)+.025*np.sin(2*np.pi*220*t)
    else:
        signal=.06*np.sin(2*np.pi*110*t)+.025*np.sin(2*np.pi*146.8*t)
    pcm=np.rint(np.clip(signal*envelope,-.7,.7)*32767).astype("<i2")
    output=io.BytesIO()
    with wave.open(output,"wb") as w:
        w.setnchannels(1);w.setsampwidth(2);w.setframerate(rate);w.writeframes(pcm.tobytes())
    return output.getvalue()
