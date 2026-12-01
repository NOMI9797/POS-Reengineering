#!/bin/bash
# Phase 5 - Data Restructuring: runs the whole migration on a fresh database
# and checks the result with a second, independent tool (the sqlite3 shell).
#
# Tools: Django migrations and ORM, the import_legacy command, sqlite3, awk.
# Needs: the virtual environment of reengineered/ (see reengineered/README.md).
#
# Usage (from the repository root):
#   ./analysis/data-migration/run-migration.sh        all sections
#   ./analysis/data-migration/run-migration.sh 3      only section 3
# Sections: 1 create schema   2 import + validation report   3 schema in the database
#           4 independent SQL checks   5 before/after for each data smell   6 tests
# The database is a throw-away file in analysis/data-migration/output/
# (the development database reengineered/db.sqlite3 is not touched).
set -uo pipefail

HERE="$(cd "$(dirname "$0")" && pwd)"
ROOT="$(cd "$HERE/../.." && pwd)"
APP="$ROOT/reengineered"
DATA="$ROOT/legacy-pos/data-sample"
OUT="$HERE/output"
ONLY="${1:-all}"
mkdir -p "$OUT"
export POS_DB_NAME="$OUT/pos-migrated.sqlite3"
DB="$POS_DB_NAME"
PY="$APP/.venv/bin/python"
[ -x "$PY" ] || { echo "Create the virtual environment first: see reengineered/README.md"; exit 1; }
cd "$APP"

wanted() { [ "$ONLY" = "all" ] || [ "$ONLY" = "$1" ]; }
title()  { printf '\n== %s\n' "$1"; }
step()   { printf '\n-- %s\n' "$1"; }
sql()    { printf 'sqlite> %s\n' "$1"; sqlite3 -header -column "$DB" "$1"; }
need_db() { [ -s "$DB" ] || { echo "Run sections 1 and 2 first."; exit 1; }; }

# ---------------------------------------------------------------------------
if wanted 1; then {
  title "1. Create the schema on an empty database (Django migrations)"
  rm -f "$DB"
  "$PY" manage.py migrate --no-color | grep -E 'Applying (inventory|members|vendors|discounts|sales)|Operations'
  echo "database file: ${DB#$ROOT/}"
} 2>&1 | tee "$OUT/1-create-schema.txt"; fi

# ---------------------------------------------------------------------------
if wanted 2; then {
  title "2. Import the legacy files and print the validation report"
  echo "\$ python manage.py import_legacy ../legacy-pos/data-sample"
  "$PY" manage.py import_legacy "../legacy-pos/data-sample"
} 2>&1 | tee "$OUT/2-import-report.txt"; fi

# ---------------------------------------------------------------------------
if wanted 3; then { need_db
  title "3. The schema as the database holds it (sqlite3 .schema)"
  for table in inventory_category inventory_product vendors_vendor vendors_vendorcategory \
               members_member discounts_discount sales_sale sales_saleline; do
    sqlite3 "$DB" ".schema $table" | python3 -c '
import sys
for statement in sys.stdin.read().strip().splitlines():
    if not statement.startswith("CREATE TABLE"):
        print(statement); continue
    head, body = statement.split("(", 1)
    body, parts, depth, current = body.rsplit(")", 1)[0], [], 0, ""
    for ch in body:                      # split on commas that are not inside brackets
        depth += ch == "("; depth -= ch == ")"
        if ch == "," and depth == 0:
            parts.append(current.strip()); current = ""
        else:
            current += ch
    parts.append(current.strip())
    print(head.strip() + " (\n    " + ",\n    ".join(parts) + "\n);")
'; echo
  done
} 2>&1 | tee "$OUT/3-schema.sql"; fi

# ---------------------------------------------------------------------------
if wanted 4; then { need_db
  title "4. Independent checks: legacy files (awk/grep) against the database (SQL)"

  step "Row counts: lines in each file = rows in each table"
  printf '%-26s %10s %10s\n' "table" "file lines" "table rows"
  check() { printf '%-26s %10s %10s  %s\n' "$1" "$2" "$3" "$([ "$2" = "$3" ] && echo OK || echo MISMATCH)"; }
  rows() { sqlite3 "$DB" "select count(*) from $1"; }
  lines() { awk 1 "$@" | grep -c .; }
  check inventory_category     "$(lines "$DATA/Category.dat")"      "$(rows inventory_category)"
  check inventory_product      "$(lines "$DATA/Products.dat")"      "$(rows inventory_product)"
  check members_member         "$(lines "$DATA/Members.dat")"       "$(rows members_member)"
  check discounts_discount     "$(lines "$DATA/Discounts.dat")"     "$(rows discounts_discount)"
  check auth_user              "$(lines "$DATA/Storekeepers.dat")"  "$(rows auth_user)"
  check vendors_vendor         "$(awk 1 "$DATA"/Vendors*.dat | sort -u | grep -c .)" "$(rows vendors_vendor)"
  check vendors_vendorcategory "$(lines "$DATA"/Vendors*.dat)"      "$(rows vendors_vendorcategory)"
  check sales_sale             "$(cut -d, -f1 "$DATA/Transactions.dat" | sort -u | grep -c .)" "$(rows sales_sale)"
  check sales_saleline         "$(lines "$DATA/Transactions.dat")"  "$(rows sales_saleline)"

  step "Control totals: the same sums computed from the file and from the table"
  printf '%-34s %14s %14s\n' "total" "from file" "from table"
  check2() { printf '%-34s %14s %14s  %s\n' "$1" "$2" "$3" "$([ "$2" = "$3" ] && echo OK || echo MISMATCH)"; }
  check2 "units in stock"       "$(awk -F, '{q+=$4} END {print q}' "$DATA/Products.dat")" \
                                "$(sqlite3 "$DB" 'select sum(quantity) from inventory_product')"
  check2 "stock value"          "$(awk -F, '{s+=$4*$5} END {printf "%.2f", s}' "$DATA/Products.dat")" \
                                "$(sqlite3 "$DB" "select printf('%.2f', sum(quantity*price)) from inventory_product")"
  check2 "loyalty points"       "$(awk -F, '{ if ($3>0) s+=$3 } END {print s}' "$DATA/Members.dat")" \
                                "$(sqlite3 "$DB" 'select sum(loyalty_points) from members_member')"
  check2 "units sold"           "$(awk -F, '{q+=$4} END {print q}' "$DATA/Transactions.dat")" \
                                "$(sqlite3 "$DB" 'select sum(quantity) from sales_saleline')"
  check2 "sum of discount percents" "$(awk -F, '{s+=$5} END {print s}' "$DATA/Discounts.dat")" \
                                "$(sqlite3 "$DB" "select cast(sum(percent) as integer) from discounts_discount")"

  step "Referential integrity checked by the database engine"
  sql "PRAGMA foreign_key_check;"
  echo "(no rows = no broken foreign key)"
  sql "PRAGMA integrity_check;"
} 2>&1 | tee "$OUT/4-independent-checks.txt"; fi

# ---------------------------------------------------------------------------
if wanted 5; then { need_db
  title "5. Each data smell: the legacy file, then the same data in the database"

  step "DS-1 / DS-6  Transactions.dat -> sale + sale_line (member and date once; PUBLIC -> NULL)"
  sed 's/^/   file: /' "$DATA/Transactions.dat"; echo
  sql "select s.id, s.date, m.member_id as member, s.discount_code, s.amount_paid from sales_sale s left join members_member m on m.id = s.member_id order by s.id;"
  sql "select l.sale_id, p.code as product, l.quantity, l.unit_price from sales_saleline l join inventory_product p on p.id = l.product_id order by l.sale_id, l.id;"

  step "DS-3  product id prefix -> foreign key to category"
  sed -n '1,2p;5p' "$DATA/Products.dat" | sed 's/^/   file: /'
  sql "select p.code, p.category_id, c.name as category_name, p.quantity, p.price, p.barcode from inventory_product p join inventory_category c on c.code = p.category_id where p.code in ('CLO/1','CLO/2','MUG/1');"

  step "DS-4  five identical vendor files -> 4 vendors + 20 links"
  echo "   files: $(ls "$DATA" | grep -c '^Vendors') files, $(awk 1 "$DATA"/Vendors*.dat | grep -c .) lines, $(awk 1 "$DATA"/Vendors*.dat | sort -u | grep -c .) distinct"
  sql "select v.id, v.name, count(l.id) as categories_supplied from vendors_vendor v join vendors_vendorcategory l on l.vendor_id = v.id group by v.id order by v.id;"

  step "DS-5  ALWAYS / M / A / -1 -> NULL, named choice, boolean"
  sed 's/^/   file: /' "$DATA/Discounts.dat"; echo
  sql "select code, start_date, period_days, percent, applies_to from discounts_discount order by rowid;"
  grep -- ',-1$\|^Yan' "$DATA/Members.dat" | sed 's/^/   file: /'
  sql "select member_id, name, loyalty_points, has_purchased from members_member where member_id in ('F42563743156','R64565FG4');"
  echo "(R64565FG4: has_purchased = 1 because of deviation D-B1, he appears in sale 3)"

  step "DS-7  plain-text password -> salted hash"
  awk -F, '{printf "   file: %s,%s\n", $1, "<" length($2) " readable characters>"}' "$DATA/Storekeepers.dat"
  sql "select username, substr(password, 1, 34) || '...' as stored_password, length(password) as length from auth_user;"

  step "DS-8  constraints the database now enforces (each statement must fail)"
  try() { printf 'sqlite> %s\n' "$1"; sqlite3 "$DB" "PRAGMA foreign_keys=ON; $1" 2>&1 | sed 's/^/   -> /'; }
  try "update inventory_product set quantity = -1 where code = 'CLO/1';"
  try "update inventory_product set category_id = 'XXX' where code = 'CLO/1';"
  try "update inventory_product set barcode = 1235 where code = 'CLO/1';"
  try "update discounts_discount set percent = 150 where code = 'CENTENARY';"
  try "insert into sales_saleline (sale_id, product_id, quantity, unit_price) values (1, 1, 0, 1);"
  try "update sales_sale set member_id = 999 where id = 2;"
  try "delete from inventory_category where code = 'CLO';"
} 2>&1 | tee "$OUT/5-before-after.txt"; fi

# ---------------------------------------------------------------------------
if wanted 6; then {
  title "6. Automated tests of the data layer"
  echo "\$ python manage.py test"
  POS_DB_NAME="$APP/db.sqlite3" "$PY" manage.py test --no-color 2>&1 | grep -vE '^(Creating|Destroying) test database'
  echo
  echo "tests per area:"
  for area in inventory.tests.test_product_model inventory.tests.test_repositories members.tests.test_member_repository \
              discounts vendors sales legacy_import.tests.test_mappers legacy_import.tests.test_import_sample \
              legacy_import.tests.test_import_rejections; do
    n=$(POS_DB_NAME="$APP/db.sqlite3" "$PY" manage.py test "$area" --no-color 2>&1 | sed -n 's/^Ran \([0-9]*\) test.*/\1/p')
    printf '   %-48s %3s\n' "$area" "$n"
  done
} 2>&1 | tee "$OUT/6-tests.txt"; fi
