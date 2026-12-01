"""Phase 3 - SonarQube issues of the legacy project, grouped by rule.

Usage: sonar_issues.py <sonar url> <sonar token>
"""
import base64
import json
import sys
import urllib.parse
import urllib.request
from collections import Counter, defaultdict

SONAR, TOKEN = sys.argv[1], sys.argv[2]


def sonar(path: str) -> dict:
    request = urllib.request.Request(SONAR + path)
    request.add_header("Authorization", "Basic " + base64.b64encode(f"{TOKEN}:".encode()).decode())
    with urllib.request.urlopen(request) as response:
        return json.load(response)


issues, page = [], 1
while True:
    batch = sonar(f"/api/issues/search?components=legacy-pos&ps=500&p={page}&issueStatuses=OPEN,CONFIRMED")
    issues += batch["issues"]
    if len(issues) >= batch["total"] or not batch["issues"]:
        break
    page += 1

by_rule = defaultdict(list)
for issue in issues:
    by_rule[issue["rule"]].append(issue)

names = {}
for rule in by_rule:
    names[rule] = sonar("/api/rules/show?key=" + urllib.parse.quote(rule))["rule"]["name"]

print(f"SonarQube issues in legacy-pos: {len(issues)}")
print("by type    : " + ", ".join(f"{k} {v}" for k, v in Counter(i["type"] for i in issues).most_common()))
print("by severity: " + ", ".join(f"{k} {v}" for k, v in Counter(i["severity"] for i in issues).most_common()))
print()
print(f"{'Rule':<12}{'Count':>6}  Name / where")
for rule, found in sorted(by_rule.items(), key=lambda item: -len(item[1])):
    print(f"{rule:<12}{len(found):>6}  {names[rule]}")
    files = Counter(i["component"].split("/")[-1].replace(".java", "") for i in found)
    print(f"{'':<20}" + ", ".join(f"{name} {count}" for name, count in files.most_common(8)))

print()
print("Methods flagged as too long (S138) or too complex (S3776):")
for rule in ("java:S138", "java:S3776"):
    for issue in sorted(by_rule.get(rule, []), key=lambda i: i["component"]):
        where = issue["component"].split("/")[-1]
        print(f"   {rule}  {where}:{issue.get('line', '?')}  {issue['message']}")

print()
print("Duplicated blocks reported by SonarQube:")
seen = set()
for component in sonar("/api/measures/component_tree?component=legacy-pos&qualifiers=FIL&ps=500"
                       "&metricKeys=duplicated_blocks,duplicated_lines")["components"]:
    values = {m["metric"]: m.get("value", "0") for m in component["measures"]}
    if int(values.get("duplicated_blocks", 0)) == 0:
        continue
    detail = sonar("/api/duplications/show?key=" + urllib.parse.quote(component["key"]))
    for duplication in detail.get("duplications", []):
        blocks = []
        for block in duplication["blocks"]:
            name = detail["files"][block["_ref"]]["name"].split("/")[-1]
            blocks.append(f"{name}:{block['from']}-{block['from'] + block['size'] - 1}")
        key = tuple(sorted(blocks))
        if key not in seen:
            seen.add(key)
            print("   " + "  ==  ".join(blocks))
