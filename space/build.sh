#!/bin/sh
# Assemble the Hugging Face Space (Gradio) from this repo into ./_space, ready to push.
set -e
cd "$(dirname "$0")/.."
rm -rf _space && mkdir -p _space/data _space/samples/voice
cp space/app.py space/telegram_bot.py space/requirements.txt _space/ && cp space/SPACE_README.md _space/README.md
cp -r haq rules.yaml _space/ && cp -r data/reference _space/data/
mkdir -p _space/eval/ombudsman && cp eval/ombudsman/awards.jsonl.gz eval/ombudsman/labels.jsonl _space/eval/ombudsman/
for c in c1_kavita c2_meena c3_suresh c4_farida c5_rohan c6_sunita c7_imran c8_lakshmi; do mkdir -p _space/samples/$c; cp -r data/cases/$c/inputs data/cases/$c/case.json _space/samples/$c/; done
cp data/voice/vn1_elevenlabs_pratima.mp3 _space/samples/voice/
mkdir -p _space/.cache/sie && cp space/sample_cache/*.json _space/.cache/sie/ 2>/dev/null || true
find _space -name __pycache__ -prune -exec rm -rf {} +
echo "Space assembled in _space/ (set SIE_API_KEY as a Space secret)"
