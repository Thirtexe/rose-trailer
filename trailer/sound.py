"""Procedural soundtrack (no samples, no licences). usage: python sound.py out.wav shot1,shot2,..."""
import sys, wave
import numpy as np
from scipy.signal import butter, sosfilt, fftconvolve
import timeline

SR = 48000
rng = np.random.default_rng(3)

def t_(d): return np.arange(int(d*SR))/SR
def noise(d): return rng.standard_normal(int(d*SR))
def lp(x, f): return sosfilt(butter(4, f, 'lowpass', fs=SR, output='sos'), x)
def hp(x, f): return sosfilt(butter(4, f, 'highpass', fs=SR, output='sos'), x)
def bp(x, a, b): return sosfilt(butter(2, [a, b], 'bandpass', fs=SR, output='sos'), x)
def norm(x): return x/(np.max(np.abs(x))+1e-9)
def fade(x, a=.05, r=.05):
    n, na, nr = len(x), int(a*SR), int(r*SR)
    e = np.ones(n); e[:na] = np.linspace(0, 1, na)[:n]; e[n-nr:] *= np.linspace(1, 0, nr)[-n:]
    return x*e
def sweep(d, f0, f1, k=1.0):                      # sine whose pitch glides f0 -> f1
    u = t_(d)/d
    return np.sin(2*np.pi*np.cumsum(f0*(f1/f0)**(u**k))/SR)

# ---------- instruments ----------
def wind(d):
    t = t_(d)
    gust = .6 + .25*np.sin(1.7*t) + .15*np.sin(.63*t+2)
    return fade(norm(bp(noise(d), 120, 900))*gust + .25*norm(bp(noise(d), 1800, 4500))*gust**3, .8, .1)

def crickets(d):
    t = t_(d); out = 0
    for f, rate, ph in ((4300, 14, 0), (3900, 11, 1.3)):
        out = out + np.sin(2*np.pi*f*t)*(np.sin(2*np.pi*rate*t+ph) > .6)*(np.sin(2*np.pi*.9*t+ph) > -.2)
    return fade(lp(out, 7000), .5, .1)

def chirp():
    parts = []
    for _ in range(int(rng.integers(2, 5))):
        f = rng.uniform(2600, 4200); d = rng.uniform(.05, .11)
        parts += [fade(sweep(d, f, f*rng.uniform(1.1, 1.5)), .01, .02), np.zeros(int(.04*SR))]
    return np.concatenate(parts)

def boom(d=4.0, f=70):
    t = t_(d)
    sub = sweep(d, f, 26, .35)*np.exp(-t*1.1)
    body = norm(lp(noise(d), 260))*np.exp(-t*2.2)
    crack = norm(hp(noise(d), 900))*np.exp(-t*22)
    return fade(np.tanh(1.8*(sub + .8*body + .35*crack)), .002, .3)

def riser(d):
    u = t_(d)/d
    x = norm(bp(noise(d), 300, 3000))*u**3 + .5*sweep(d, 60, 420, 2)*u**2
    return fade(x, .05, .01)

def roar(d):                                      # burning object in flight
    t = t_(d)
    flutter = 1 + .35*norm(lp(noise(d), 18))
    x = norm(lp(noise(d), 500))*flutter + .35*norm(bp(noise(d), 800, 2500))*flutter + .4*np.sin(2*np.pi*48*t)
    return fade(np.tanh(1.4*x), .6, .15)

def whistle(d):                                   # falling object
    u = t_(d)/d
    return fade((sweep(d, 1900, 520) + .6*norm(bp(noise(d), 700, 2200)))*(.15+u**2), .2, .02)

def debris(d):
    out = np.zeros(int(d*SR))
    for _ in range(260):
        at = rng.gamma(1.6, d/7)
        L = rng.uniform(.02, .09); i = int(at*SR); n = int(L*SR)
        if i+n >= len(out): continue
        out[i:i+n] += bp(noise(L), 200, rng.uniform(900, 4000))*np.exp(-t_(L)*60)*rng.uniform(.2, 1)*np.exp(-at*.6)
    return norm(out)

def fire(d):
    bed = norm(bp(noise(d), 80, 600))*.35
    crack = np.zeros(int(d*SR))
    for _ in range(int(d*14)):
        i = rng.integers(0, len(crack)-600); n = rng.integers(60, 500)
        crack[i:i+n] += rng.standard_normal(n)*np.exp(-np.arange(n)/(n/5))*rng.uniform(.2, 1)
    return fade(bed + .5*norm(hp(crack, 1200)), .6, .4)

def pad(d, freqs, swell=2.0):
    t = t_(d); x = 0
    for f in freqs:
        for det in (-.35, 0, .4):
            ph = 2*np.pi*(f+det)*t + rng.uniform(0, 6.28)
            x = x + np.sin(ph) + .3*np.sin(2*ph) + .12*np.sin(3*ph)
    return fade(norm(x), swell, min(swell, d/3))

def braam(d=4.5, f=55):
    t = t_(d); x = 0
    for det in (.995, 1.0, 1.006, 1.5, 2.003):
        x = x + 2*((t*f*det) % 1) - 1
    env = np.minimum(t/.08, 1)*np.exp(-t*.55)
    return fade(np.tanh(2.2*lp(norm(x), 750)*env) + .6*np.sin(2*np.pi*f/2*t)*env, .01, .8)

# ---------- arrangement ----------
def build(shots):
    start, T = {}, 0.0
    for s in shots:
        start[s] = T; T += dict(timeline.SHOTS)[s]
        if s == 'meadow': start['flash'] = T; T += timeline.FLASH
    dry, wet = np.zeros((int(T*SR), 2)), np.zeros((int(T*SR), 2))

    def add(x, at, gain=1.0, pan=0.0, rev=.15):
        i = int(at*SR); x = x[max(0, -i):]; i = max(0, i); x = x[:len(dry)-i]
        p = np.broadcast_to(np.asarray(pan, float), (len(x),)) if np.ndim(pan) == 0 else np.interp(np.linspace(0, 1, len(x)), np.linspace(0, 1, len(pan)), pan)
        st = np.stack([x*np.sqrt((1-p)/2), x*np.sqrt((1+p)/2)], 1)*gain*1.41
        dry[i:i+len(x)] += st; wet[i:i+len(x)] += st*rev

    def nature(s, birds=True):
        a, d = start[s], dict(timeline.SHOTS)[s]
        add(wind(d), a, .16, -.2); add(wind(d), a, .12, .5)
        add(crickets(d), a, .018, .4)
        if birds:
            for at in rng.uniform(.4, d-.6, int(d/1.3)):
                add(chirp(), a+at, .045, rng.uniform(-.8, .8), .5)

    if 'meadow' in start:
        a = start['meadow']; d = dict(timeline.SHOTS)['meadow']
        nature('meadow'); add(pad(d, [73.4, 110, 146.8, 174.6], 3.0), a, .10, 0, .4)
        add(riser(2.2), a+d-2.2, .30)
        add(boom(4.5, 85), start['flash'], .95, 0, .5)          # scene 2: the flash
        add(np.sin(2*np.pi*3150*t_(1.6))*np.exp(-t_(1.6)*2.5), start['flash'], .035)
    if 'space' in start:
        a = start['space']; d = dict(timeline.SHOTS)['space']
        add(pad(d, [36.7, 55, 77.8], 1.5), a, .22, 0, .3)
        add(roar(d), a, .34, np.linspace(-.3, .3, 20))
        add(riser(2.5), a+d-2.5, .25)
    if 'distant' in start:
        a = start['distant']; d = dict(timeline.SHOTS)['distant']
        nature('distant', birds=False)
        add(whistle(d + (timeline.T_HIT if 'impact' in start else 0)), a, .13, np.linspace(.7, .15, 20), .4)
    if 'impact' in start:
        a = start['impact']; d = dict(timeline.SHOTS)['impact']
        hit = a + timeline.T_HIT; sw = hit + timeline.SHOCK
        nature('impact', birds=False)
        add(boom(3.0, 60), hit, .55, .2, .6)                    # distant thud with the light
        add(boom(d-timeline.T_HIT-timeline.SHOCK+1.5, 95), sw, 1.0, 0, .4)   # shockwave arrives
        add(norm(lp(noise(2.5), 1400))*np.exp(-t_(2.5)*1.6), sw-.05, .45)
        add(debris(3.2), sw+.25, .4, 0, .25)
    if 'reveal' in start:
        a = start['reveal']; d = dict(timeline.SHOTS)['reveal']
        add(fire(d), a, .30, -.25); add(wind(d), a, .09, .3)
        add(pad(d, [55, 82.4, 110, 130.8], 3.0), a, .18, 0, .45)
        add(riser(3.0), a+d-3.0, .28)
    if 'hero' in start:
        a = start['hero']; d = dict(timeline.SHOTS)['hero']
        add(braam(5.0, 55), a, .60, 0, .5); add(boom(4.0, 75), a, .6, 0, .4)
        add(fire(d), a, .20, .25)
        add(pad(d, [55, 82.4, 138.6, 164.8, 220], 1.5), a, .22, 0, .5)
        add(braam(3.5, 41.2), a+d-3.6, .45, 0, .6)

    # shared reverb tail
    ir_t = t_(2.2)
    for c in range(2):
        ir = lp(noise(2.2), 4500)*np.exp(-ir_t*2.8); ir /= np.sqrt(np.sum(ir**2))
        dry[:, c] += .6*fftconvolve(wet[:, c], ir)[:len(dry)]
    mix = hp(dry.T, 22).T
    mix = np.tanh(mix*1.1)
    n = int(1.5*SR); mix[-n:] *= np.linspace(1, 0, n)[:, None]
    return norm(mix)*.93

if __name__ == '__main__':
    mix = build(timeline.selected(sys.argv[2] if len(sys.argv) > 2 else 'all'))
    with wave.open(sys.argv[1], 'wb') as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((mix*32767).astype('<i2').tobytes())
    print(f'audio: {len(mix)/SR:.2f}s')
