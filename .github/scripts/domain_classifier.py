#!/usr/bin/env python3
"""Domain-wise HTML classifier, deduplicator, and organizer for html-2-vid."""

import argparse
import hashlib
import os
import re
import subprocess
from collections import defaultdict

VALID_FOLDERS = {
    '3D WEBSITES',
    'AI_AND_TECH',
    'EDITORIAL_AND_DESIGN',
    'FINANCE_AND_GEOPOLITICS',
    'MATH_AND_APTITUDE',
    'NATURE_AND_SCENES',
    'PSYCHOLOGY',
    'SCIENCE_AND_ENGINEERING',
    'SCIENCE_AND_PHYSICS',
    'SELF_HELP_AND_BOOKS',
    'STORIES_AND_ART',
}

SKIP_FILES = {'index.html', 'motion_graphics_guide_with_images.html'}
SKIP_DIRS = {'.git', '.github', 'assets'}
DUP_RE = re.compile(r'^(.+) \(\d+\)\.html$')

# Canonical overrides for cross-domain files and audited misplacements
EXACT_OVERRIDES = {
    'Editorial_Magazine_Cutout_Collage_—_The_Architecture_of_Human_Circadian.html': 'EDITORIAL_AND_DESIGN',
    'fantasy_vs_fulfillment_9_16_equation_explainer.html': 'SELF_HELP_AND_BOOKS',
    'the_feynman_study_loop_whiteboard_reel.html': 'SELF_HELP_AND_BOOKS',
    'the_harbor_lightkeeper_storybook_reel.html': 'STORIES_AND_ART',
    'power_grid_storage_peak_load_broadsheet_motion_reel.html': 'SCIENCE_AND_PHYSICS',
    'stylized_flat_2d_vector_ocean_sky_loop.html': 'NATURE_AND_SCENES',
    'the_silent_water_hunger_of_ai.html': 'AI_AND_TECH',
    'chrono_striker_solarpunk_sky_wardens_comic_book_motion_reel.html': 'STORIES_AND_ART',
    'html_canvas_motion_preview.html': 'AI_AND_TECH',
    'stillness_in_motion_60s_vertical_canvas_preview.html': 'NATURE_AND_SCENES',
    'starbucks_editorial_brand_storytelling_video_preview.html': 'EDITORIAL_AND_DESIGN',
    'the_squint_test_clay_mascot_motion_graphics.html': 'EDITORIAL_AND_DESIGN',
    'Vermilion Sticker Explainer — How Smart Pixels Work.html': 'AI_AND_TECH',
    'tactile_coral_paper_relief_pixel_mascot_reel (1).html': 'AI_AND_TECH',
    'tactile_coral_paper_relief_pixel_mascot_reel (2).html': 'AI_AND_TECH',
    'procrastination_motion_graphics_reel.html': 'PSYCHOLOGY',
    'why_we_procrastinate_60s_sketchnote_motion_reel.html': 'SELF_HELP_AND_BOOKS',
    'why_we_procrastinate_60s_sketchnote_motion_reel (1).html': 'SELF_HELP_AND_BOOKS',
    'momentum_transfer_stickman_shockwave_physics_reel.html': 'SCIENCE_AND_PHYSICS',
    'how_does_a_rocket_reach_space_60s_hand_drawn_canvas_explainer.html': 'SCIENCE_AND_ENGINEERING',
}

# Token/phrase rules evaluated in order with word boundaries (punctuation normalized to spaces)
DOMAIN_RULES = [
    ('3D WEBSITES', [
        'constellation', 'universe map', 'knowledge map', 'thinking map',
        'live ecosystem', 'connected live network', 'public graph simulation',
        'live channels', 'big repos', '3d neural network', 'webgl', 'three js',
        '3d website',
    ]),
    ('MATH_AND_APTITUDE', [
        'math', 'maths', 'algebra', 'trig', 'trigonometry', 'fraction',
        'fractions', 'percent', 'percentage', 'multiplication', 'division',
        'bodmas', 'profit calculation', 'ages in aptitude', 'more ages',
        'clock problem', 'clock problems', 'clock concepts', 'train problem',
        'train problems', 'relative speed', 'boats streams', 'blood relation',
        'blood relations', 'permutation', 'permutations', 'derivation',
        'derivations', 'square any', 'brain teaser', 'missing number',
        'of any number',
    ]),
    ('FINANCE_AND_GEOPOLITICS', [
        'finance', 'financial', 'sovereign debt', 'yield curve', 'recession',
        'escrow', 'smart contracts', 'chokepoint', 'chokepoints', 'hormuz',
        'maritime', 'shadow fleet', 'oil transfers', 'operation paperclip',
        'port yard', 'cold chain', 'transit grid', 'geopolitics', 'economist',
    ]),
    ('SELF_HELP_AND_BOOKS', [
        'atomic habits', 'deep work', 'hyperfocus', 'rich dad', 'pomodoro',
        'one thing', 'awaken the giant', '8 8 8', '7 habits',
        'self discipline', 'achieve success', 'study like a genius',
        'feynman study', 'metacognition', 'think you become',
        'believe everything', '21 90', 'zanshin', 'art of doing nothing',
        'fantasy vs fulfillment', 'why we procrastinate',
    ]),
    ('PSYCHOLOGY', [
        'psychology', 'cognitive', 'grief', 'pareto', 'earworm',
        'phantom vibration', 'differently in mirrors', 'time feel faster',
        'checking our phones', 'procrastination',
    ]),
    ('AI_AND_TECH', [
        'claude', 'llm', 'slm', 'gpt', 'token', 'tokenization', 'ai',
        'nvidia', 'gpu', 'cpu', 'ram', 'linux', 'json', 'markdown', 'jpeg',
        'png', 'optical fiber', 'optical fibers', 'subsea', 'smd', 'amba apb',
        'serial protocols', 'graphene', 'quantum error', 'post quantum',
        'encryption', 'zero knowledge', 'edge ai', 'sandbox', 'data center',
        'water consumption', 'water footprint', 'water hunger', 'html canvas',
        'smart pixel', 'smart pixels', 'wireless anc earbud',
        'mechanical keyboard', 'pc communicates', 'inside your computer',
        'app icon', 'spatial audio', 'spatial silicon', 'shortest path',
        'architecture interiors', 'architecture & interiors', 'token hungry',
        'rate limiting',
    ]),
    ('SCIENCE_AND_PHYSICS', [
        'physics', 'power grid', 'power grids', 'jet engine',
        'coupled mechanics', 'maxwell', 'quadcopter', 'laplace', 'fourier',
        'signal system transforms', 'transforms explainer', 'del operator',
        'gearbox', 'gravitational accretion', 'dusk telemetry', 'crispr',
        'photosynthesis', 'seed grows', 'cellular hydration',
        'medicine research', 'inductor', 'resistor', 'cyclone vacuum',
        'qr code', 'gps', 'wi fi', 'touchscreen', 'touchscreens',
        'laptop get hot', 'headphones cancel', 'noise cancellation',
        'phone rotation', 'rotating it', 'smartwatch optical',
        'light refraction', 'wet road', 'plasma lamp', 'wind turbine',
        'cold battery', 'acoustic architecture', 'force and velocity',
        'speed vs velocity',
    ]),
    ('SCIENCE_AND_ENGINEERING', [
        'antarctica', 'ocean glider', 'ocean gliders', 'cyclogenesis',
        'bioluminescence', 'bioluminescent', 'reef recovery', 'biophilic',
        'carbon capture', 'geothermal', 'lithium', 'rare minerals',
        'solid state', 'rocket', 'airplane', 'james webb', 'solar system',
        'nebula', 'orbital debris', 'space debris', 'satellite launch',
        'maglev', 'turbojet', 'momentum transfer', 'projectile kinematics',
        'subduction', 'volcanic', 'volcanoes', 'neuron', 'monarch butterfly',
        'antikythera', 'gyroscope', 'xenobot', 'xenobots', 'nutrition',
    ]),
    ('STORIES_AND_ART', [
        'storybook', 'harbor lightkeeper', 'chrono striker', 'solarpunk',
        'stick figure', 'crimson duel', 'lone wolf', 'jatayu', 'ravana',
        'highland express', 'cowboy', 'noir rainy', 'rooftop chase',
        'sharingan', 'puffball', 'blob', 'acrylic marker', 'illustrator',
        'flat vector silhouette', 'isometric pastel', 'triangular primitives',
        'soya chunks', 'paper boats',
    ]),
    ('NATURE_AND_SCENES', [
        'botanical', 'candle', 'cosmic horizon', 'emerald abyss',
        'forest cascade', 'fjarholm', 'skyline', 'powerlines', 'power lines',
        'moonlit', 'pine trail', 'midnight dotted', 'midnight fangs',
        'midnight manor', 'nocturnal forest', 'origami', 'sunset',
        'desert outpost', 'pyramids', 'ukiyo', 'velocity in the wind',
        'dolphins', 'atmospheric worlds', 'balcony silhouettes', 'rice paddy',
        'lighthouse', 'jungle', 'mountain', 'valley', 'lavender night',
        'parisian rain', 'stillness in motion', 'ocean sky loop',
    ]),
    ('EDITORIAL_AND_DESIGN', [
        'editorial', 'broadsheet', 'newsprint', 'swiss', 'bauhaus', 'monocle',
        'archive collage', 'collage', 'typography', 'typographic',
        'chartreuse', 'blueprint avatar', 'creativity', 'imperfection',
        'crossing the unknown', 'dichotomy of control', '450m painting',
        'vanishing signal', 'quiet light', 'squint test', 'starbucks',
    ]),
]


def _normalize(text):
    return re.sub(r'[^a-z0-9]+', ' ', text.lower()).strip()


def _compile_patterns():
    compiled = []
    for folder, keywords in DOMAIN_RULES:
        pats = [
            re.compile(r'(?:^| )' + re.escape(_normalize(kw)) + r'(?:$| )')
            for kw in keywords
        ]
        compiled.append((folder, pats))
    return compiled


COMPILED_RULES = _compile_patterns()


def extract_title(path):
    """Read HTML <title> text if file exists."""
    try:
        with open(path, 'r', encoding='utf-8', errors='replace') as f:
            head = f.read(8192)
        m = re.search(r'<title[^>]*>(.*?)</title>', head, re.I | re.S)
        return m.group(1).strip() if m else ''
    except OSError:
        return ''


def classify_html(filename, title='', current_folder=''):
    """Classify an HTML file into its target domain folder."""
    if filename in EXACT_OVERRIDES:
        return EXACT_OVERRIDES[filename]

    haystack = _normalize(f'{os.path.splitext(filename)[0]} {title}')
    for folder, pats in COMPILED_RULES:
        for pat in pats:
            if pat.search(haystack):
                return folder

    if current_folder in VALID_FOLDERS:
        return current_folder
    return 'EDITORIAL_AND_DESIGN'


def file_sha256(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(65536), b''):
            h.update(chunk)
    return h.hexdigest()


def git_run(args):
    subprocess.run(['git', *args], check=True)


def move_with_preview(src, dst):
    """Move an HTML file and its preview thumbnail (if present) via git mv."""
    if src == dst:
        return False
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    git_run(['mv', src, dst])
    src_prev = f'assets/previews/{src}.jpg'
    dst_prev = f'assets/previews/{dst}.jpg'
    if os.path.exists(src_prev):
        os.makedirs(os.path.dirname(dst_prev), exist_ok=True)
        git_run(['mv', src_prev, dst_prev])
    return True


def remove_with_preview(rel):
    """Remove an HTML file and its preview thumbnail (if present) via git rm."""
    git_run(['rm', rel])
    prev = f'assets/previews/{rel}.jpg'
    if os.path.exists(prev):
        git_run(['rm', prev])


def iter_folder_htmls():
    results = []
    for root, dirs, files in os.walk('.'):
        dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS)
        if root == '.':
            continue
        for fn in sorted(files):
            if fn.endswith('.html'):
                rel = os.path.relpath(os.path.join(root, fn), '.').replace('\\', '/')
                results.append(rel)
    return results


def dedupe_by_sha():
    """Remove exact byte-for-byte duplicate HTML files, keeping the cleanest canonical copy."""
    by_sha = defaultdict(list)
    for rel in iter_folder_htmls():
        by_sha[file_sha256(rel)].append(rel)

    changed = False
    for _, paths in by_sha.items():
        if len(paths) < 2:
            continue

        def score(rel):
            folder = rel.split('/')[0]
            fn = os.path.basename(rel)
            target = classify_html(fn, extract_title(rel), folder)
            in_target = 1 if folder == target else 0
            in_valid = 1 if folder in VALID_FOLDERS else 0
            not_numbered = 0 if DUP_RE.match(fn) else 1
            title_styled = 1 if (' ' in fn or fn[0].isupper()) else 0
            return (in_target, in_valid, not_numbered, title_styled, -len(rel))

        # Sort preserving ascending path order on ties so (1) beats (2)
        paths_sorted = sorted(sorted(paths), key=score, reverse=True)
        for dup in paths_sorted[1:]:
            print(f'Removing exact duplicate: {dup} (kept {paths_sorted[0]})')
            remove_with_preview(dup)
            changed = True
    return changed


def clean_orphan_previews():
    """Remove preview .jpg files whose matching .html no longer exists."""
    changed = False
    prev_root = os.path.join('assets', 'previews')
    if not os.path.isdir(prev_root):
        return False
    for root, dirs, files in os.walk(prev_root):
        dirs.sort()
        for fn in sorted(files):
            if not fn.endswith('.html.jpg'):
                continue
            prev_rel = os.path.relpath(os.path.join(root, fn), '.').replace('\\', '/')
            html_rel = prev_rel[len('assets/previews/'):-len('.jpg')]
            if not os.path.exists(html_rel):
                print(f'Removing orphan preview: {prev_rel}')
                git_run(['rm', prev_rel])
                changed = True
    return changed


def run_root_sort():
    """Sort newly uploaded root HTML files into domain folders."""
    existing_shas = {file_sha256(p) for p in iter_folder_htmls()}
    changed = False

    for fn in sorted(os.listdir('.')):
        if not fn.endswith('.html') or fn in SKIP_FILES or not os.path.isfile(fn):
            continue
        sha = file_sha256(fn)
        if sha in existing_shas:
            print(f'Removing exact-duplicate root upload: {fn}')
            git_run(['rm', fn])
            changed = True
            continue
        dest_folder = classify_html(fn, extract_title(fn))
        dest_path = f'{dest_folder}/{fn}'
        if os.path.exists(dest_path):
            # Avoid overwriting distinct content if same filename already exists
            stem, ext = os.path.splitext(fn)
            n = 1
            while os.path.exists(f'{dest_folder}/{stem} ({n}){ext}'):
                n += 1
            dest_path = f'{dest_folder}/{stem} ({n}){ext}'
        os.makedirs(dest_folder, exist_ok=True)
        git_run(['mv', fn, dest_path])
        existing_shas.add(sha)
        changed = True

    return changed


def run_organize():
    """Organize files domain-wise, merge legacy folders, dedupe exact matches, and prune orphans."""
    changed = False
    if dedupe_by_sha():
        changed = True

    for rel in list(iter_folder_htmls()):
        parts = rel.split('/')
        cur_folder = parts[0]
        fn = parts[-1]
        if fn in EXACT_OVERRIDES:
            dest_folder = EXACT_OVERRIDES[fn]
        elif cur_folder not in VALID_FOLDERS:
            dest_folder = classify_html(fn, extract_title(rel), cur_folder)
        else:
            continue

        dest_rel = f'{dest_folder}/{fn}'
        if rel != dest_rel:
            if os.path.exists(dest_rel):
                print(f'Collision removing {rel} (keeping {dest_rel})')
                remove_with_preview(rel)
            else:
                print(f'Moving {rel} -> {dest_rel}')
                move_with_preview(rel, dest_rel)
            changed = True

    if clean_orphan_previews():
        changed = True
    return changed


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--mode', choices=['root', 'organize'], required=True)
    args = parser.parse_args()

    changed = run_root_sort() if args.mode == 'root' else run_organize()
    gh_out = os.environ.get('GITHUB_OUTPUT')
    if gh_out:
        with open(gh_out, 'a', encoding='utf-8') as f:
            f.write(f'changed={"true" if changed else "false"}\n')


if __name__ == '__main__':
    main()
