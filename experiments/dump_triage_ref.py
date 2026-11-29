"""Dump the Python reference triage score for each competition: python3 experiments/dump_triage_ref.py kaggle.analysis.json > ref.json"""
import json
import sys

from x3dray.kaggle import triage

an = json.load(open(sys.argv[1], encoding="utf-8"))
print(json.dumps({str(r["id"]): triage.reference_score(r["triage"]) for r in an["competitions"]}))
