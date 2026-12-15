#!/usr/bin/env python3
"""gemini_image.py - enhance one of the site's own photos with a Gemini image model.

Edit mode only: it always starts from a real photo, never invents a product.
The API key is read from GEMINI_API_KEY (or GOOGLE_API_KEY) and is never printed.
Each call costs money: a run makes no more paid edits than the number agreed at the start.
Every result is logged to images/ai-log.json so the user can approve or reject it.

  python3 gemini_image.py list-models
  python3 gemini_image.py edit --model MODEL --input photos/shopfront.jpg --out images/enhanced/shopfront-clean.png \
      --prompt-file images/prompts/shopfront-clean.txt --must-keep "logo, signage, colours, product shapes" \
      --log site-refine/images/ai-log.json [--dry-run]

Models change often, so there is no default: run list-models and pick the current image
model that supports editing.
"""
import argparse
import base64
import datetime
import json
import mimetypes
import os
import sys
import urllib.error
import urllib.request

API = "https://generativelanguage.googleapis.com/v1beta"


def key():
    k = os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")
    if not k:
        sys.exit("No GEMINI_API_KEY set. Ask the user to set it in their shell (never paste it into chat).")
    return k


def call(url, body=None):
    req = urllib.request.Request(url, data=json.dumps(body).encode() if body else None,
                                 headers={"x-goog-api-key": key(), "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=180) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        msg = e.read().decode(errors="replace")[:400]
        sys.exit("Gemini API error %s: %s" % (e.code, msg))


def list_models(_):
    data = call(API + "/models?pageSize=200")
    for m in data.get("models", []):
        name = m["name"].split("/", 1)[1]
        if "image" in name.lower() or "imagen" in name.lower():
            print("%-45s %s" % (name, (m.get("description") or "")[:90]))


def edit(a):
    prompt = open(a.prompt_file).read().strip() if a.prompt_file else a.prompt
    if not prompt:
        sys.exit("Give --prompt or --prompt-file")
    if a.must_keep:
        prompt += ("\n\nKeep these exactly as they are in the original photo, with no changes at all: %s. "
                   "Do not add, remove or redesign any part of the product. Do not add text, logos, "
                   "people or objects that are not in the original." % a.must_keep)
    mime = mimetypes.guess_type(a.input)[0] or "image/jpeg"
    body = {"contents": [{"parts": [{"text": prompt},
                                    {"inline_data": {"mime_type": mime,
                                                     "data": base64.b64encode(open(a.input, "rb").read()).decode()}}]}],
            "generationConfig": {"responseModalities": ["TEXT", "IMAGE"]}}
    if a.dry_run:
        print("DRY RUN (no call made, no cost): model=%s input=%s (%d KB) out=%s\nPrompt:\n%s"
              % (a.model, a.input, os.path.getsize(a.input) / 1024, a.out, prompt))
        return
    data = call("%s/models/%s:generateContent" % (API, a.model), body)
    parts = (data.get("candidates") or [{}])[0].get("content", {}).get("parts", [])
    imgs = [p for p in parts if p.get("inlineData") or p.get("inline_data")]
    note = " ".join(p.get("text", "") for p in parts if p.get("text")).strip()
    if not imgs:
        sys.exit("No image came back. Model said: %s" % (note[:300] or json.dumps(data)[:300]))
    blob = imgs[0].get("inlineData") or imgs[0].get("inline_data")
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    open(a.out, "wb").write(base64.b64decode(blob["data"]))
    entry = {"time": datetime.datetime.now().isoformat(timespec="seconds"), "input": a.input, "output": a.out,
             "model": a.model, "prompt": prompt, "must_keep": a.must_keep, "model_note": note[:300],
             "status": "awaiting approval"}
    if a.log:
        log = json.load(open(a.log)) if os.path.exists(a.log) else []
        log.append(entry)
        os.makedirs(os.path.dirname(os.path.abspath(a.log)), exist_ok=True)
        json.dump(log, open(a.log, "w"), indent=1, ensure_ascii=False)
    print("Saved %s (logged for approval). Compare it side by side with %s before using it." % (a.out, a.input))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("list-models")
    e = sub.add_parser("edit")
    e.add_argument("--model", required=True)
    e.add_argument("--input", required=True)
    e.add_argument("--out", required=True)
    e.add_argument("--prompt")
    e.add_argument("--prompt-file")
    e.add_argument("--must-keep", help="comma-separated things that must not change")
    e.add_argument("--log")
    e.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    {"list-models": list_models, "edit": edit}[a.cmd](a)


if __name__ == "__main__":
    main()
