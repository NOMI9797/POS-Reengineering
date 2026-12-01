#!/bin/bash
# Phase 3 - Reverse Engineering: regenerates every measured number and every
# piece of smell evidence used in docs/06-reverse-engineering.md from the
# unmodified legacy code and data.
#
# Tools: SonarQube (Web API), javap and jdeps (JDK), grep/awk/sort/uniq/md5,
#        and the defect probes of Phase 2.
# Needs: JDK 17+, python3, and for sections 1-2 a running SonarQube that has
#        scanned the project (./analysis/sonarqube/start-sonarqube.sh, then
#        ./analysis/sonarqube/run-sonar-scan.sh).
#
# Usage (from the repository root):
#   ./analysis/reverse-engineering/reverse-engineering.sh        all sections
#   ./analysis/reverse-engineering/reverse-engineering.sh 3      only section 3
# Sections: 1 class metrics   2 SonarQube issues   3 code smell evidence (S-01..S-14)
#           4 algorithm source   5 data smell evidence   6 defect probes
# Output: printed, and saved to analysis/reverse-engineering/output/
set -uo pipefail

HERE="$(cd "$(dirname "$0")" && pwd)"
ROOT="$(cd "$HERE/../.." && pwd)"
LEGACY="$ROOT/legacy-pos"
SRC="src/sg/edu/nus/iss/se24_2ft/unit1/ca"
DATA="$LEGACY/data-sample"
OUT="$HERE/output"
SONAR="${SONAR_HOST_URL:-http://localhost:9000}"
ONLY="${1:-all}"
mkdir -p "$OUT"
cd "$LEGACY"

wanted() { [ "$ONLY" = "all" ] || [ "$ONLY" = "$1" ]; }
title()  { printf '\n== %s\n' "$1"; }
smell()  { printf '\n-- %s\n' "$1"; }
src()    { sed "s#$SRC/##"; }          # shorten paths in grep output
count()  { wc -l | tr -d ' '; }

# Reading per-file measures needs a user token (the scan token of
# setup-sonarqube.sh may only upload analyses). It is created once with the
# admin password and kept in ~/.sonarqube-pos-read-token, outside the repository.
READ_TOKEN_FILE="$HOME/.sonarqube-pos-read-token"
token_works() {
  [ -s "$READ_TOKEN_FILE" ] && curl -s -u "$(cat "$READ_TOKEN_FILE"):" \
    "$SONAR/api/measures/component_tree?component=legacy-pos&qualifiers=FIL&ps=1&metricKeys=ncloc" | grep -q '"components"'
}
sonar_ready() {
  curl -s "$SONAR/api/system/status" | grep -q '"status":"UP"' || return 1
  token_works && return 0
  local pw="${SONAR_ADMIN_PASSWORD:-}"
  if [ -z "$pw" ]; then
    read -r -s -p "SonarQube admin password (to create a read token, asked once): " pw </dev/tty; echo >/dev/tty
  fi
  curl -s -o /dev/null -u "admin:$pw" -X POST "$SONAR/api/user_tokens/revoke" --data-urlencode name=pos-read
  curl -s -u "admin:$pw" -X POST "$SONAR/api/user_tokens/generate" \
    --data-urlencode name=pos-read --data-urlencode type=USER_TOKEN \
    | sed -n 's/.*"token":"\([^"]*\)".*/\1/p' > "$READ_TOKEN_FILE"
  chmod 600 "$READ_TOKEN_FILE"
  token_works
}

# ---------------------------------------------------------------------------
if wanted 1; then {
  title "1. Metrics per class (SonarQube + javap + jdeps)"
  if sonar_ready; then
    WORK="$(mktemp -d)"
    javac -encoding UTF-8 -nowarn -d "$WORK" $(find src -name '*.java') 2>/dev/null
    python3 "$HERE/class_metrics.py" "$WORK" "$SONAR" "$(cat "$READ_TOKEN_FILE")" "$OUT/class-metrics.csv"
    rm -rf "$WORK"
    echo
    echo "Columns: Meth = methods counted by SonarQube; +anon = the same plus the methods written inside"
    echo "anonymous inner classes (javap); Anon = anonymous inner classes; Out/In = other application"
    echo "classes this class depends on / that depend on it; GUI kit = needs javax.swing or java.awt."
    echo "CSV copy: analysis/reverse-engineering/output/class-metrics.csv"
  else
    echo "SonarQube is not running or the project is not scanned. Run:"
    echo "  ./analysis/sonarqube/start-sonarqube.sh && ./analysis/sonarqube/run-sonar-scan.sh"
  fi
} 2>&1 | tee "$OUT/1-class-metrics.txt"; fi

# ---------------------------------------------------------------------------
if wanted 2; then {
  title "2. SonarQube issues by rule (project legacy-pos, profile 'POS Inventory')"
  if sonar_ready; then
    python3 "$HERE/sonar_issues.py" "$SONAR" "$(cat "$READ_TOKEN_FILE")"
  else
    echo "SonarQube is not running or the project is not scanned (see section 1)."
  fi
} 2>&1 | tee "$OUT/2-sonar-issues.txt"; fi

# ---------------------------------------------------------------------------
if wanted 3; then {
  title "3. Code smell evidence (grep on the unmodified legacy source)"

  smell "S-01 Large class with mixed responsibilities: what each Manager does itself"
  printf '%-22s %8s %10s %11s %12s\n' "class" "file I/O" "validation" "table model" "GUI updates"
  for f in $(find src -name '*Manager.java' | sort); do
    printf '%-22s %8s %10s %11s %12s\n' "$(basename "$f" .java)" \
      "$(grep -cE 'Files\.(lines|write|list)' "$f")" "$(grep -c 'IllegalArgumentException' "$f")" \
      "$(grep -c 'new AbstractTableModel' "$f")" "$(grep -c 'fireTable' "$f")"
  done

  smell "S-02 Duplicated code: the same load()/store()/getTableModel() in several classes"
  echo "load() methods            : $(grep -rnE 'private void load\(\)' src | count)"
  grep -rnE 'private void load\(\)' src | src | sed 's/^/   /'
  echo "store() methods           : $(grep -rnE 'private void store\(\)' src | count)"
  grep -rnE 'private void store\(\)' src | src | sed 's/^/   /'
  echo "'Files.lines -> splitCsv' : $(grep -rn 'stream.map(Util::splitCsv)' src | count) copies (plus VendorManager's lineStream variant: $(grep -rn 'lineStream.map(Util::splitCsv)' src | count))"
  echo "anonymous table models    : $(grep -rn 'new AbstractTableModel' src | count)"
  grep -rn 'new AbstractTableModel' src | src | sed 's/^/   /'

  smell "S-03 Long method: longest methods (lines between the signature and the next method)"
  echo "   see section 2, rule java:S138 (methods longer than the limit) and java:S3776 (cognitive complexity)"

  smell "S-04 Duplicated business rule: the redemption cap is computed in three places"
  grep -nE 'POINT_TO_DOLLAR|redeemPoint > total|maxRedeem|memberPoint' \
    $SRC/transaction/TransactionManager.java $SRC/transaction/Transaction.java \
    $SRC/gui/checkout/ConfirmPaymentDialog.java | src | sed 's/^/   /'

  smell "S-05 Layer violation: business classes importing the GUI toolkit"
  grep -rn '^import javax.swing' src | grep -v '/gui/' | src | sed 's/^/   /'
  echo "business classes importing javax.swing: $(grep -rl '^import javax.swing' src | grep -v '/gui/' | count)"

  smell "S-06 Magic numbers and strings"
  for literal in '"ALWAYS"' '"PUBLIC"' '"MEMBER_FIRST"' '"MEMBER_SUBSEQ"' '"M"' '"A"' '"data/' '== -1' '!= -1' '> -1' '= -1;'; do
    printf '   %-18s %2s occurrence(s) in %s file(s)\n' "$literal" \
      "$(grep -rnF -- "$literal" src | count)" "$(grep -rlF -- "$literal" src | count)"
  done
  echo "   hard-coded column numbers in fireTableCellUpdated: $(grep -rnE 'fireTableCellUpdated\([a-zA-Z]+, [0-9]\)' src | count)"

  smell "S-07 Primitive obsession: money as double, structured id as String"
  echo "   'double' declarations in business classes: $(grep -rnE '\bdouble\b' src | grep -v '/gui/' | count)"
  grep -rnE '\bdouble (price|subtotal|payment|percent)' src | grep -v '/gui/' | src | sed 's/^/   /'
  echo "   product id taken apart as text:"
  grep -rn 'split("/")' src | src | sed 's/^/   /'

  smell "S-08 Dead code"
  echo "   classes never referenced from another file:"
  for f in $(find src -name '*.java'); do
    cls=$(basename "$f" .java)
    n=$( (grep -rlw "$cls" src || true) | (grep -v "/$cls.java$" || true) | count)
    [ "$n" = "0" ] && echo "      $cls"
  done
  echo "   VendorManager variable used in StoreApplication: $(grep -c 'vendorManager' $SRC/StoreApplication.java) time(s) (its creation only)"
  echo "   commented-out code lines: $(grep -rnE '^\s*//\s*(public|private|[a-zA-Z_]+\s*[=(.]|return|if|\}|//)' src | count)"
  echo "   TODO comments           : $(grep -rn 'TODO' src | count)"

  smell "S-09 Swallowed exceptions"
  echo "   printStackTrace() calls: $(grep -rn 'printStackTrace' src | count)"
  grep -rn 'printStackTrace' src | src | awk -F: '{n[$1]++} END {for (f in n) printf "      %-40s %d\n", f, n[f]}' | sort

  smell "S-10 Temporal coupling: objects that are only valid after a second call"
  echo "   requestedId / requestedCode fields and setId()/setCode() calls:"
  grep -rnE 'requested(Id|Code);|\.setId\(\);|\.setCode\(\);' src | src | sed 's/^/   /'
  echo "   'only allow before id is set' guards in Transaction: $(grep -c 'only allow before id is set' $SRC/transaction/Transaction.java)"
  grep -n 'do not setId yet' $SRC/transaction/TransactionManager.java | sed 's/^/   TransactionManager.java:/'

  smell "S-11 Inappropriate intimacy: GUI reads the manager's constants directly"
  grep -rnE 'TransactionManager\.(POINT_TO_DOLLAR|DOLLAR_TO_POINT)' src | src | sed 's/^/   /'

  smell "S-12 Copy-paste error (ConfirmPaymentDialog.java:105-118)"
  sed -n '105,118p' $SRC/gui/checkout/ConfirmPaymentDialog.java | awk '{printf "   %3d  %s\n", NR+104, $0}'

  smell "S-13 Global mutable state: one shared SimpleDateFormat"
  grep -rn 'DATE_FORMAT' src | src | sed 's/^/   /'

  smell "S-14 Error-hiding defaults: unreadable input silently becomes 0, -1 or null"
  echo "   parse...OrDefault call sites: $(grep -rnE 'Util\.parse(Int|Double|Date)OrDefault' src | count)"
  grep -rnE 'Util\.parse(Int|Double|Date)OrDefault' src | src | awk -F: '{n[$1]++} END {for (f in n) printf "      %-40s %d\n", f, n[f]}' | sort
  echo "   the three parsers that swallow the error and return the default:"
  grep -nE 'catch \((NumberFormatException|ParseException)' $SRC/util/Util.java | sed 's/^/      util\/Util.java:/'
  echo "   rows dropped inside load() without any message: $(grep -rnE '^\s{16,}if \(.*\) return;\s*$' $(find src -name '*Manager.java') | count)"
  grep -rnE '^\s{16,}if \(.*\) return;\s*$' $(find src -name '*Manager.java' | sort) | src | sed -E 's/:[[:space:]]+/: /; s/^/      /'
} 2>&1 | tee "$OUT/3-code-smells.txt"; fi

# ---------------------------------------------------------------------------
if wanted 4; then {
  title "4. Source of the three recovered algorithms (line-numbered)"
  smell "4a Best discount: DiscountManager.getMaxDiscount (57-75) and Discount.isDiscountAvailable (56-66)"
  sed -n '57,75p' $SRC/discount/DiscountManager.java | awk '{printf "   %3d  %s\n", NR+56, $0}'
  sed -n '56,66p' $SRC/discount/Discount.java | awk '{printf "   %3d  %s\n", NR+55, $0}'
  smell "4b Completing a sale: TransactionManager.addTransaction (150-208)"
  sed -n '150,208p' $SRC/transaction/TransactionManager.java | awk '{printf "   %3d  %s\n", NR+149, $0}'
  smell "4c Product id generation: ProductManager.addProduct (88-108)"
  sed -n '88,108p' $SRC/product/ProductManager.java | awk '{printf "   %3d  %s\n", NR+87, $0}'
} 2>&1 | tee "$OUT/4-algorithms.txt"; fi

# ---------------------------------------------------------------------------
if wanted 5; then {
  title "5. Data smell evidence (legacy-pos/data-sample, unmodified)"
  cd "$DATA"

  smell "DS-1 Repeated group: member id and date repeated on every line of a sale"
  echo "   Transactions.dat (id,product,member,quantity,date):"
  sed 's/^/      /' Transactions.dat; echo
  echo "   (id, member, date) combinations and how many lines repeat them:"
  cut -d, -f1,3,5 Transactions.dat | sort | uniq -c | sed 's/^/   /'

  smell "DS-2 Missing facts: a sale line has 5 columns - no price, discount, points or payment"
  echo "   columns per line in Transactions.dat: $(awk -F, '{print NF}' Transactions.dat | sort -u | tr '\n' ' ')"

  smell "DS-3 Hidden foreign key: the category lives inside the product id"
  echo "   product ids: $(cut -d, -f1 Products.dat | tr '\n' ' ')"
  echo "   products per id prefix:"; cut -d, -f1 Products.dat | cut -d/ -f1 | sort | uniq -c | sed 's/^/   /'
  echo "   prefixes not present in Category.dat: $(cut -d, -f1 Products.dat | cut -d/ -f1 | sort -u | grep -vxFf <(cut -d, -f1 Category.dat) | count)"

  smell "DS-4 Key in the file name and redundant rows: vendor files"
  echo "   checksum of each vendor file (identical checksum = identical content):"
  (md5 -r Vendors*.dat 2>/dev/null || md5sum Vendors*.dat) | sed 's/^/      /'
  echo "   vendor lines in total: $(awk 1 Vendors*.dat | grep -c .); distinct lines: $(awk 1 Vendors*.dat | sort -u | grep -c .)"
  awk 1 Vendors*.dat | sort | uniq -c | sed 's/^/   /'

  smell "DS-5 Sentinel values instead of types"
  echo "   Discounts.dat lines containing ALWAYS: $(grep -c 'ALWAYS' Discounts.dat) (the word appears $(grep -o 'ALWAYS' Discounts.dat | count) times)"
  grep -n 'ALWAYS' Discounts.dat | sed 's/^/      /'
  echo "   Discounts.dat applicable-to flags: $(cut -d, -f6 Discounts.dat | sort | uniq -c | tr -s ' ' | tr '\n' ';')"
  echo "   Members.dat rows with loyalty -1:"; grep -n -- ',-1$' Members.dat | sed 's/^/      /'

  smell "DS-6 Pseudo-member PUBLIC used as a member id"
  grep -n 'PUBLIC' Transactions.dat | sed 's/^/      /'
  echo "   'PUBLIC' rows in Members.dat: $(grep -c 'PUBLIC' Members.dat)"

  smell "DS-7 Plain-text passwords (shown masked here)"
  awk -F, '{printf "      %s,%s  (password of %d characters readable in the file)\n", $1, gensub(/./, "*", "g", $2), length($2)}' Storekeepers.dat 2>/dev/null \
    || awk -F, '{printf "      %s,********  (password of %d characters readable in the file)\n", $1, length($2)}' Storekeepers.dat

  smell "DS-8 No schema: no header, no quoting, no types, no final newline"
  for f in *.dat; do
    printf '   %-18s rows=%-3s first field of line 1=%-22s quote characters=%s final newline=%s\n' "$f" \
      "$(grep -c . "$f")" "$(head -1 "$f" | cut -d, -f1)" "$(grep -o '"' "$f" | count)" \
      "$([ "$(tail -c1 "$f" | xxd -p)" = "0a" ] && echo yes || echo no)"
  done

  smell "DS-9 Spelling errors in master data"
  for word in Stationary Sovenirs momento; do
    echo "   $word: $(grep -o "$word" *.dat | count) occurrence(s) in $(grep -l "$word" *.dat | tr '\n' ' ')"
  done

  smell "DS-10 Sample data is the only safe migration source (legacy rewrites its own files)"
  echo "   member ids on sale lines in data-sample: $(cut -d, -f3 Transactions.dat | grep -vc PUBLIC) of $(grep -c . Transactions.dat) lines"
  echo "   after one run with a new sale, probe P1 (section 6) shows them all rewritten as PUBLIC"

  smell "DS-11 Contradiction between files: 'never purchased' member who has a sale"
  for id in $(grep -- ',-1$' Members.dat | cut -d, -f2); do
    echo "   Members.dat     : $(grep ",$id," Members.dat)"
    echo "   Transactions.dat: $(grep ",$id," Transactions.dat || echo '(no sale)')"
  done

  smell "DS-12 Mixed number formats in one column"
  echo "   price column of Products.dat  : $(cut -d, -f5 Products.dat | tr '\n' ' ')"
  echo "   percent column of Discounts.dat: $(cut -d, -f5 Discounts.dat | tr '\n' ' ')"

  smell "Referential check: do the sale lines point at existing rows?"
  echo "   product ids not found in Products.dat: $(cut -d, -f2 Transactions.dat | sort -u | grep -vxFf <(cut -d, -f1 Products.dat) | count)"
  echo "   member ids not found in Members.dat  : $(cut -d, -f3 Transactions.dat | grep -v PUBLIC | sort -u | grep -vxFf <(cut -d, -f2 Members.dat) | count)"

  smell "Control totals (used to validate the migration in Phase 5)"
  awk -F, '{s+=$4*$5; q+=$4} END {printf "   Products.dat: %d rows, %d units in stock, stock value %.2f\n", NR, q, s}' Products.dat
  awk -F, '{ if ($3>0) s+=$3 } END {printf "   Members.dat : %d rows, %d loyalty points (-1 counted as 0)\n", NR, s}' Members.dat
  cd "$LEGACY"
} 2>&1 | tee "$OUT/5-data-smells.txt"; fi

# ---------------------------------------------------------------------------
if wanted 6; then {
  title "6. Defect confirmation: probes P1-P8 re-run against the legacy code"
  "$ROOT/analysis/legacy-bug-probe/run-probe.sh"
} 2>&1 | tee "$OUT/6-defect-probes.txt"; fi
