"""15 camera shots. Edit here to change length or order. No Blender imports (the plan job uses this)."""
import json, os, sys

FPS = 24
CHUNK = 8                      # frames per GitHub job
SHOTS = [                      # (name, seconds)
    ('01_curtain', 5.0), ('02_push_in', 3.5), ('03_low_orbit', 3.0), ('04_logo_macro', 3.0), ('05_fan', 3.0),
    ('06_exhaust', 3.0), ('07_crane_up', 3.0), ('08_top_spin', 3.0), ('09_air_filter', 3.0), ('10_back_orbit', 3.0),
    ('11_column_rise', 3.5), ('12_pull_out', 3.0), ('13_rack_focus', 3.0), ('14_wide_orbit', 3.5), ('15_hero', 4.0)]

def frames(name):
    return round(dict(SHOTS)[name] * FPS)

if __name__ == '__main__':
    jobs = [dict(shot=s, start=a, end=min(a + CHUNK, frames(s)))
            for s, _ in SHOTS for a in range(0, frames(s), CHUNK)]
    assert len(jobs) <= 256
    print('matrix=' + json.dumps({'include': jobs}))
