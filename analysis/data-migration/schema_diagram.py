"""Draws the ER diagram of the new database from the Django models themselves,
so the diagram in the report cannot drift away from the real schema.

Usage (from reengineered/, virtual environment active):
    python ../analysis/data-migration/schema_diagram.py > ../analysis/data-migration/output/schema.mmd
Output: Mermaid erDiagram text (renders on GitHub, in VS Code and at mermaid.live).
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path.cwd()))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "pos.settings")

import django  # noqa: E402

django.setup()

from django.apps import apps  # noqa: E402
from django.db import models  # noqa: E402

POS_APPS = ["inventory", "vendors", "members", "discounts", "sales"]
TYPES = {
    "CharField": "varchar", "DateField": "date", "DecimalField": "decimal", "BooleanField": "boolean",
    "PositiveIntegerField": "integer", "PositiveBigIntegerField": "bigint",
    "BigAutoField": "bigint", "AutoField": "integer", "ForeignKey": "fk",
}

tables, links = [], []
for label in POS_APPS:
    for model in apps.get_app_config(label).get_models():
        table = model._meta.db_table
        unique_fk_sets = [set(c.fields) for c in model._meta.constraints
                          if isinstance(c, models.UniqueConstraint)]
        lines = []
        for field in model._meta.concrete_fields:
            kind = TYPES.get(type(field).__name__, type(field).__name__)
            marks = []
            if field.primary_key:
                marks.append("PK")
            if field.is_relation:
                marks.append("FK")
                target = field.related_model._meta
                kind = TYPES.get(type(target.pk).__name__, "varchar")
                one_to_one = any({field.name} == s for s in unique_fk_sets)
                links.append((target.db_table, table, field.column, field.null, one_to_one))
            elif field.unique and not field.primary_key:
                marks.append("UK")
            note = '"NULL allowed"' if field.null else ""
            lines.append("        " + " ".join(part for part in (kind, field.column, ",".join(marks), note) if part))
        tables.append((table, lines))

print("erDiagram")
for table, lines in tables:
    print(f"    {table} {{")
    print("\n".join(lines))
    print("    }")
for parent, child, column, nullable, _ in links:
    left = "|o" if nullable else "||"        # optional or mandatory parent
    print(f'    {parent} {left}--o{{ {child} : "{column}"')
