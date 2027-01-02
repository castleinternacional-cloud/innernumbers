# Inner Numbers: video system

English channel "Inner Numbers — your body, counted". Owner: Mathias.

## How to rebuild in a new session
1. Download `innernumbers_system.tar.gz` from the Drive folder "Inner Numbers" and extract it.
2. `pip install --break-system-packages kokoro-onnx soundfile`
3. Voice model (free, local) from GitHub:
   - https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/kokoro-v1.0.onnx  -> models/
   - https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/voices-v1.0.bin   -> models/
4. Render: `python3 engine/render.py episodes/epXXX.json out/epXXX` (add `--format long` for 16:9).
   Roughly 2 min per Short on 2 CPUs.

## Episode format (episodes/epXXX.json)
- `say`: one sentence of narration per scene. Write numbers as words for the voice.
- `visual.type`: `number` (value + label) | `heart` | `layers` (list of 4 layer names, cut from outside to inside) | `flow` (value + label, stream of particles) | `end`.
- `palette`: aurora | ember | lime | ice | blood. Change the palette, the scene order and the hook every episode, so videos don't look mass-produced.
- Every number needs a reliable source in `description` (Cleveland Clinic, NIH/PMC, AHA, peer-reviewed). No cures, no medical advice.

## Weekly routine
- Write 7 new episodes, render them, upload them to Drive, import them into vidIQ (Drive link shared with "anyone with the link"), draft 1 post a day at 12:00 America/Bogota to YouTube (public) + the Facebook Page, and show them to Mathias. Publish only after he approves.
- Sunday: one long 16:9 video (8–10 min) that expands that week's topics, with affiliate links in the description.

## Topics already used
ep001 heartbeats · ep002 blinking · ep003 breathing · ep004 red blood cells · ep005 skin · ep006 bones · ep007 brain
W48 (episodes_v2): bacteria (10:1 myth) · dna (2 m per cell) · eyecolor (rods vs cones) · vessels (60,000 miles) · hair (100 a day) · sevenyears (7-year myth) · nerves (signal speed)
W49 (episodes_v2): forgetting (Ebbinghaus curve) · nails (fingers vs toes) · sneeze (100 mph myth) · taste (tongue map myth) · blindspot (optic disc) · capillary (RBC tight fit) · taller (spinal discs, morning height)
W50 (episodes_v2): temperature (98.6°F myth) · kidneys (180 L filtered a day) · stapes (smallest bone) · gut (not a tennis court) · liver (regrowth) · enamel (hardest, can't heal) · eyegrowth (eyes do grow)
W51 (episodes_v2): neck (7 neck bones, same as a giraffe) · lungs (left lung smaller, cardiac notch) · tongue (strongest-muscle myth, masseter) · heartcells (1%/yr heart cell renewal) · blueblood (veins look blue, blood is red) · longcell (1 m neuron) · brainpain (brain has no pain receptors)
W52 (episodes_v2): heartleft (heart in the middle, not left) · alveoli (480 million air sacs) · fingerprints (identical twins, different prints) · gutneurons (100M+ nerve cells in the gut) · eyeflip (retina image upside down) · earcells (hair cells never grow back, cochlea) · dnadiff (99.6%, not 99.9%; video file media/w52_dna.mp4)
W53 (episodes_v2): residual (1.2 L left after full exhale) · heartsound (lub-dub = valves) · cornea (no blood vessels) · leftbrain (left/right-brain myth) · housedust (not mostly skin, >60% outdoors) · nodna (84% of cells = RBCs, no nucleus) · dnadamage (~20,000 DNA lesions/cell/day)
W1 2027 (episodes_v2): photon (eye detects 1 photon, 51.6%) · fingers (0 muscles in fingers, tendons) · glow (body emits light 1000x too weak) · pacemaker (SA node, not the brain) · gutlining (new gut lining every 5 days) · exhale (16% O2 out vs 4% CO2) · mtdna (37 genes, only from mom)
Inner Factory (films/): mucus · red cell 120 days · knuckles · sweat · bones alarm
Organs in engine/organs.py: heart, eye, lungs, rbc, skin, bone, brain, bacteria, dna, neuron, tongue, spine, kidney, stapes, gut, liver, tooth, lungs_lr (anatomical: smaller left lung with cardiac notch + heart), cochlea (snail spiral, hair-cell row on the cut), hand (finger bones + tendons, muscles in the forearm)
Counter scenes accept `"decimals": 1` to show values like 3.5 mm, `"prefix": "30–"` to show ranges like 30–40 m², and `"from": 99.9` to count from a start value (e.g. down from 99.9% to 99.6%) instead of from 0.

## Publishing (since 15 Nov 2026)
- Videos go to branch `media` (`media/w{N}_{topic}.mp4`); Buffer downloads them from raw.githubusercontent.com at publish time — never delete that branch.
- `publish/schedule.json` on `main` = the week to publish: `{"week": "...", "posts": [{"ep","dueAt" (UTC, 17:00Z = 12:00 Bogota),"video","title","text","text_youtube","text_tiktok","text_instagram"}]}`.
- n8n workflow "Inner Numbers – Publicar semana en Buffer" (n8n-n8n.ml7ihy.easypanel.host, active) runs every Sunday 18:00 Bogota: reads schedule.json, skips past dates, creates one Buffer post per channel (YouTube, TikTok, Instagram — Buffer free plan, 3 channels, 10 queued per channel). Anti-duplicate guard (since 2026-11-19): node "Buffer: ya programados" lists existing Buffer posts (dueAt from 2 days ago) and "Preparar posts" skips any channel+dueAt that already exists; if that read fails the run stops instead of creating. Running it twice is now safe. The Buffer API key lives only in the n8n credential "Header Auth account" (value "Bearer <key>").
- Only update schedule.json after Mathias approves the week's videos.

## Camera moves (opt-in, per scene)
In any `episodes_v2/*.json` scene, add to `visual`:
- `"camera": "pull_back" | "push_in" | "crane_up"` — camera move during that scene only.
Scenes without these fields render exactly as before. Use them only at key moments (hook, big reveal). Full demo: `engine/camera_demo.py`.
