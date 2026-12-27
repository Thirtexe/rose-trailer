"""frames/<shot>/NNNN.png -> one clip per shot (clips/) + showroom-full.mp4 with hard cuts. No audio."""
import os, subprocess, sys
import shots

root = sys.argv[1] if len(sys.argv) > 1 else 'frames'
missing = [f'{s}/{i:04d}' for s, _ in shots.SHOTS for i in range(shots.frames(s))
           if not os.path.exists(f'{root}/{s}/{i:04d}.png')]
if missing:
    sys.exit(f'{len(missing)} frames missing (re-run the failed jobs). First: {missing[:8]}')
os.makedirs('clips', exist_ok=True)
def run(*a): subprocess.run(['ffmpeg', '-v', 'error', '-y', *a], check=True)
for s, _ in shots.SHOTS:
    run('-framerate', str(shots.FPS), '-i', f'{root}/{s}/%04d.png', '-c:v', 'libx264', '-preset', 'slow',
        '-crf', '14', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', f'clips/{s}.mp4')
with open('clips/list.txt', 'w') as f:
    f.writelines(f"file '{s}.mp4'\n" for s, _ in shots.SHOTS)
run('-f', 'concat', '-safe', '0', '-i', 'clips/list.txt', '-c', 'copy', '-movflags', '+faststart', 'showroom-full.mp4')
os.remove('clips/list.txt')
print('done')
