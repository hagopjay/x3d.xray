"""x3dray kaggle lane: evidence-linked intelligence about Kaggle competitions, with an X3D value map.

Same rules as the git lane: unknown is not zero, every number comes from code, every claim says who is speaking
(`data` counted by code, `lore` practitioner knowledge not measured here, `tool` the tool's own description), and a grade
is a robustness check over declared variations, never a probability.

Stages: ingest -> analyze -> build (scene + page). Input: the kaggle-solutions listing (CSV or YAML-free CSV export).
"""

LANE_VERSION = "0.2.0"
