"""Seed registry + smoke evaluate producing spec benchmark tables."""
import json, pathlib
for f in ["cea_v22_electricity.json","arai_transport_2024.json","ifct_food_2017.json","ipcc_waste_goods.json"]:
    d=json.loads(pathlib.Path(f"backend/app/data/factors/{f}").read_text())
    print(f, "->", d.get("authority","")[:40], "n=", len(d.get("factors",[])))
print("Benchmark figures are NOT hardcoded here. Run the real suite:")
print("    python carbonq/benchmarks/run_all.py")
print("See README section 4 / MODEL_CARD.md section 4 for the measured results and")
print("the scope of the conformal coverage guarantee under participant shift.")
