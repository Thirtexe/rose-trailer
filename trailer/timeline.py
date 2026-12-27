"""Single source of truth for shot lengths, quality presets and render chunks."""
import json, os, sys

SHOTS = [('meadow', 7.0), ('space', 7.0), ('distant', 3.0), ('impact', 6.0), ('reveal', 7.0), ('hero', 8.0)]
FLASH = 1.0          # pure white flash between meadow and space (scene 2), no rendering needed
T_HIT = 1.2          # seconds into 'impact' when the object hits the ground
SHOCK = 1.3          # seconds after the hit when the shockwave reaches the camera

QUALITY = {          #  width, samples, fps, frames per job
    'draft':   dict(W=640,  SPP=8,  FPS=8,  CHUNK=28),
    'preview': dict(W=960,  SPP=24, FPS=12, CHUNK=12),
    'final':   dict(W=1280, SPP=32, FPS=24, CHUNK=6),     # upscaled to 1080p in the edit
    'ultra':   dict(W=1920, SPP=64, FPS=24, CHUNK=4),     # native 1080p, many times slower
}

def frames(shot, fps):
    return round(dict(SHOTS)[shot] * fps)

def selected(text):
    names = [s for s, _ in SHOTS]
    pick = [s.strip() for s in (text or '').split(',') if s.strip()]
    if not pick or pick == ['all']:
        return names
    bad = [s for s in pick if s not in names]
    if bad:
        sys.exit(f'unknown shot(s): {bad}; valid: {names}')
    return [s for s in names if s in pick]

if __name__ == '__main__':          # used by the workflow "plan" job
    q = QUALITY[os.environ.get('QUALITY', 'preview')]
    jobs = []
    for s in selected(os.environ.get('SHOTS')):
        n = frames(s, q['FPS'])
        for a in range(0, n, q['CHUNK']):
            jobs.append(dict(shot=s, start=a, end=min(a + q['CHUNK'], n)))
    assert len(jobs) <= 256, 'GitHub allows at most 256 matrix jobs; raise CHUNK'
    print('matrix=' + json.dumps({'include': jobs}))
    for k in ('W', 'SPP', 'FPS'):
        print(f'{k}={q[k]}')
