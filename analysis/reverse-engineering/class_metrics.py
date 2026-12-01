"""Phase 3 - per-class metrics for the legacy code, taken from three tools:

  SonarQube Web API : lines, code lines, methods, cyclomatic and cognitive
                      complexity, duplicated lines, issues (per source file)
  javap (JDK)       : anonymous inner classes in the bytecode and the methods written
                      inside them (SonarQube does not count those as methods)
  jdeps (JDK)       : which classes each class depends on (fan-out / fan-in)
                      and whether it needs the GUI toolkit (javax.swing, java.awt)

Usage: class_metrics.py <compiled classes dir> <sonar url> <sonar token> <csv output file>
"""
import base64
import csv
import json
import re
import subprocess
import sys
import urllib.request
from collections import defaultdict
from pathlib import Path

CLASSES, SONAR, TOKEN, CSV_OUT = Path(sys.argv[1]), sys.argv[2], sys.argv[3], Path(sys.argv[4])
ROOT = "sg.edu.nus.iss.se24_2ft.unit1.ca."
METRICS = "lines,ncloc,functions,complexity,cognitive_complexity,duplicated_lines,violations"


def top_level(name: str) -> str:
    """ca.product.ProductManager$1 -> product.ProductManager"""
    return name.replace(ROOT, "").split("$")[0]


def sonar(path: str) -> dict:
    request = urllib.request.Request(SONAR + path)
    request.add_header("Authorization", "Basic " + base64.b64encode(f"{TOKEN}:".encode()).decode())
    with urllib.request.urlopen(request) as response:
        return json.load(response)


# --- SonarQube: one row of measures per source file ------------------------
measures = {}
tree = sonar(f"/api/measures/component_tree?component=legacy-pos&qualifiers=FIL&ps=500&metricKeys={METRICS}")
for component in tree["components"]:
    if component["path"].startswith("src/"):
        cls = component["path"].split("/unit1/ca/")[1][:-len(".java")].replace("/", ".")
        measures[cls] = {m["metric"]: int(float(m.get("value", 0))) for m in component["measures"]}

# --- javap: methods and anonymous classes in the bytecode -------------------
methods = defaultdict(int)
anonymous = defaultdict(int)
class_files = sorted(CLASSES.rglob("*.class"))
names = [str(f.relative_to(CLASSES))[:-len(".class")].replace("/", ".") for f in class_files]
listing = subprocess.run(["javap", "-p", "-cp", str(CLASSES), *names], capture_output=True, text=True).stdout
current = None
for line in listing.splitlines():
    header = re.match(r"^(?:[\w ]+ )?(?:class|interface) ([\w.$]+)", line)
    if header and not line.startswith(" "):
        current = header.group(1)
        if re.search(r"\$\d+$", current):
            anonymous[top_level(current)] += 1
    elif (current and re.search(r"\$\d+$", current) and "(" in line
          and "lambda$" not in line and "access$" not in line
          and not re.search(r"\$\d+\(", line)):          # skip the compiler-made constructor
        methods[top_level(current)] += 1                # a method written inside an anonymous class

# --- jdeps: class-to-class dependencies ---------------------------------------
fan_out = defaultdict(set)
fan_in = defaultdict(set)
gui_toolkit = set()
# -filter:none: by default jdeps hides dependencies between classes of the same package
deps = subprocess.run(["jdeps", "-verbose:class", "-filter:none", str(CLASSES)],
                      capture_output=True, text=True).stdout
for line in deps.splitlines():
    edge = re.match(r"^\s+(\S+)\s+-> (\S+)", line)
    if not edge:
        continue
    source, target = edge.groups()
    if not source.startswith(ROOT):
        continue
    source = top_level(source)
    if target.startswith(("javax.swing", "java.awt")):
        gui_toolkit.add(source)
    elif target.startswith(ROOT) and top_level(target) != source:
        fan_out[source].add(top_level(target))
        fan_in[top_level(target)].add(source)

# --- one table ------------------------------------------------------------------
rows = []
for cls, m in measures.items():
    package = cls.rsplit(".", 1)[0] if "." in cls else "(root)"
    rows.append({
        "class": cls.rsplit(".", 1)[-1],
        "package": package,
        "layer": "GUI" if package.startswith("gui") else ("start-up" if package == "(root)" else "business"),
        "lines": m.get("lines", 0),
        "code_lines": m.get("ncloc", 0),
        "methods": m.get("functions", 0),
        "methods_with_anonymous": m.get("functions", 0) + methods.get(cls, 0),
        "anonymous_classes": anonymous.get(cls, 0),
        "cyclomatic": m.get("complexity", 0),
        "cognitive": m.get("cognitive_complexity", 0),
        "fan_out": len(fan_out.get(cls, ())),
        "fan_in": len(fan_in.get(cls, ())),
        "uses_gui_toolkit": "yes" if cls in gui_toolkit else "no",
        "duplicated_lines": m.get("duplicated_lines", 0),
        "sonar_issues": m.get("violations", 0),
    })
rows.sort(key=lambda r: (-r["cognitive"], -r["code_lines"]))

with open(CSV_OUT, "w", newline="") as handle:
    writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
    writer.writeheader()
    writer.writerows(rows)

print(f"{'Class':<23}{'Layer':<9}{'Lines':>6}{'Code':>6}{'Meth':>5}{'+anon':>6}{'Anon':>5}"
      f"{'Cyclo':>6}{'Cogn':>5}{'Out':>4}{'In':>4} {'GUI kit':<8}{'Dup':>4}{'Issues':>7}")
for r in rows:
    print(f"{r['class']:<23}{r['layer']:<9}{r['lines']:>6}{r['code_lines']:>6}{r['methods']:>5}"
          f"{r['methods_with_anonymous']:>6}{r['anonymous_classes']:>5}{r['cyclomatic']:>6}{r['cognitive']:>5}"
          f"{r['fan_out']:>4}{r['fan_in']:>4} {r['uses_gui_toolkit']:<8}{r['duplicated_lines']:>4}{r['sonar_issues']:>7}")
total = lambda key: sum(r[key] for r in rows)
print(f"{'TOTAL (' + str(len(rows)) + ' classes)':<32}{total('lines'):>6}{total('code_lines'):>6}{total('methods'):>5}"
      f"{total('methods_with_anonymous'):>6}{total('anonymous_classes'):>5}{total('cyclomatic'):>6}{total('cognitive'):>5}"
      f"{'':>9}{'':<8}{total('duplicated_lines'):>4}{total('sonar_issues'):>7}")

print()
print("Business-layer classes that depend on the GUI toolkit (layer violation):")
for r in rows:
    if r["layer"] == "business" and r["uses_gui_toolkit"] == "yes":
        print(f"   {r['package']}.{r['class']}  ({r['anonymous_classes']} anonymous table model(s))")

print()
print("Five highest per measure:")
for key, label in [("cognitive", "cognitive complexity"), ("cyclomatic", "cyclomatic complexity"),
                   ("code_lines", "code lines"), ("fan_out", "fan-out"), ("sonar_issues", "SonarQube issues")]:
    best = sorted(rows, key=lambda r: -r[key])[:5]
    print(f"   {label:<22}: " + ", ".join(f"{r['class']} {r[key]}" for r in best))
