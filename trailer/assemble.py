"""frames/<shot>/NNNN.png + synthesized audio -> rose-engine-trailer.mp4"""
import os, subprocess, sys
import timeline

FPS = int(os.environ.get('FPS', 24))
SHOTS = timeline.selected(os.environ.get('SHOTS'))
ROOT = sys.argv[1] if len(sys.argv) > 1 else 'frames'
os.makedirs('build', exist_ok=True)

def run(*a): subprocess.run(['ffmpeg', '-v', 'error', '-y', *a], check=True)

missing = [f'{s}/{i:04d}' for s in SHOTS for i in range(timeline.frames(s, FPS))
           if not os.path.exists(f'{ROOT}/{s}/{i:04d}.png')]
if missing:
    sys.exit(f'{len(missing)} frames missing (re-run the failed jobs). First: {missing[:8]}')

first = f'{ROOT}/{SHOTS[0]}/0000.png'
W, H = map(int, subprocess.check_output(['ffprobe', '-v', 'error', '-select_streams', 'v',
    '-show_entries', 'stream=width,height', '-of', 'csv=p=0', first]).decode().strip().split(',')[:2])
ENC = ['-c:v', 'libx264', '-preset', 'slow', '-crf', '16', '-pix_fmt', 'yuv420p', '-r', str(FPS)]

UP = []
if W == 1280:                       # 'final' quality: upscale to 1080p with a light sharpen
    W, H = 1920, 1080
    UP = ['scale=1920:1080:flags=lanczos', 'unsharp=5:5:0.45']
parts = []
for s in SHOTS:
    d = timeline.frames(s, FPS)/FPS
    fx = {                       # transitions between scenes
        'meadow':  [f'fade=t=in:d=1.5', f'fade=t=out:st={d-.15}:d=0.15:color=white'],
        'space':   ['fade=t=in:d=0.7:color=white', f'fade=t=out:st={d-.25}:d=0.25'],
        'distant': ['fade=t=in:d=0.25'],
        'impact':  [f"eq=brightness='if(gte(t,{timeline.T_HIT}),0.35*exp(-7*(t-{timeline.T_HIT})),0)':eval=frame",
                    f'fade=t=out:st={d-.6}:d=0.6'],
        'reveal':  ['fade=t=in:d=1.0'],
        'hero':    [f'fade=t=out:st={d-1.3}:d=1.3'],
    }[s]
    out = f'build/{s}.mp4'
    run('-framerate', str(FPS), '-i', f'{ROOT}/{s}/%04d.png', '-vf', ','.join(UP + fx + ['format=yuv420p']), *ENC, out)
    parts.append(out)
    if s == 'meadow':
        run('-f', 'lavfi', '-i', f'color=white:s={W}x{H}:r={FPS}:d={timeline.FLASH}', *ENC, 'build/flash.mp4')
        parts.append('build/flash.mp4')

open('build/list.txt', 'w').write(''.join(f"file '{os.path.basename(p)}'\n" for p in parts))
subprocess.run([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'sound.py'),
                'build/audio.wav', ','.join(SHOTS)], check=True)
run('-f', 'concat', '-safe', '0', '-i', 'build/list.txt', '-i', 'build/audio.wav',
    '-c:v', 'copy', '-c:a', 'aac', '-b:a', '256k', '-shortest', '-movflags', '+faststart', 'rose-engine-trailer.mp4')
print('done: rose-engine-trailer.mp4')
