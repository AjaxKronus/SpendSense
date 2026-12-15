"""Export public reference datasets only, scored by the PyTorch engine."""
import json
from pathlib import Path
from engine import RULES, sample, prepare, score, read_file

out=Path("web/public")
out.mkdir(exist_ok=True,parents=True)
(out/"rules.json").write_text(json.dumps(RULES))
for filename,raw,currency in [("household",sample(),"USD"),("retail",read_file(Path("examples/retail.csv")),"GBP")]:
    result=score(prepare(raw,currency=currency))
    result["date"]=result.date.dt.strftime("%Y-%m-%d")
    result.to_json(out/(filename+".json"),orient="records",double_precision=12)
