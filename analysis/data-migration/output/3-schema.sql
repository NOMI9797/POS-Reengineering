
== 3. The schema as the database holds it (sqlite3 .schema)
CREATE TABLE IF NOT EXISTS "inventory_category" (
    "code" varchar(3) NOT NULL PRIMARY KEY,
    "name" varchar(100) NOT NULL
);

CREATE TABLE IF NOT EXISTS "inventory_product" (
    "id" integer NOT NULL PRIMARY KEY AUTOINCREMENT,
    "code" varchar(12) NOT NULL UNIQUE,
    "name" varchar(100) NOT NULL,
    "description" varchar(255) NOT NULL,
    "quantity" integer unsigned NOT NULL CHECK ("quantity" >= 0),
    "price" decimal NOT NULL,
    "barcode" bigint unsigned NOT NULL UNIQUE CHECK ("barcode" >= 0),
    "threshold" integer unsigned NOT NULL CHECK ("threshold" >= 0),
    "order_quantity" integer unsigned NOT NULL CHECK ("order_quantity" >= 0),
    "category_id" varchar(3) NOT NULL REFERENCES "inventory_category" ("code") DEFERRABLE INITIALLY DEFERRED,
    CONSTRAINT "product_price_not_negative" CHECK ("price" >= '0')
);
CREATE INDEX "inventory_product_category_id_c907876e" ON "inventory_product" ("category_id");

CREATE TABLE IF NOT EXISTS "vendors_vendor" (
    "id" integer NOT NULL PRIMARY KEY AUTOINCREMENT,
    "name" varchar(100) NOT NULL UNIQUE,
    "description" varchar(255) NOT NULL
);

CREATE TABLE IF NOT EXISTS "vendors_vendorcategory" (
    "id" integer NOT NULL PRIMARY KEY AUTOINCREMENT,
    "position" integer unsigned NOT NULL CHECK ("position" >= 0),
    "category_id" varchar(3) NOT NULL REFERENCES "inventory_category" ("code") DEFERRABLE INITIALLY DEFERRED,
    "vendor_id" bigint NOT NULL REFERENCES "vendors_vendor" ("id") DEFERRABLE INITIALLY DEFERRED,
    CONSTRAINT "vendor_category_unique" UNIQUE ("vendor_id", "category_id")
);
CREATE INDEX "vendors_vendorcategory_category_id_8d43c789" ON "vendors_vendorcategory" ("category_id");
CREATE INDEX "vendors_vendorcategory_vendor_id_2aeb5ac8" ON "vendors_vendorcategory" ("vendor_id");

CREATE TABLE IF NOT EXISTS "members_member" (
    "id" integer NOT NULL PRIMARY KEY AUTOINCREMENT,
    "member_id" varchar(20) NOT NULL UNIQUE,
    "name" varchar(100) NOT NULL,
    "loyalty_points" integer unsigned NOT NULL CHECK ("loyalty_points" >= 0),
    "has_purchased" bool NOT NULL
);

CREATE TABLE IF NOT EXISTS "discounts_discount" (
    "code" varchar(30) NOT NULL PRIMARY KEY,
    "description" varchar(255) NOT NULL,
    "start_date" date NULL,
    "period_days" integer unsigned NULL CHECK ("period_days" >= 0),
    "percent" decimal NOT NULL,
    "applies_to" varchar(6) NOT NULL,
    CONSTRAINT "discount_percent_between_0_and_100" CHECK (("percent" >= '0' AND "percent" <= '100')),
    CONSTRAINT "discount_applies_to_valid" CHECK ("applies_to" IN ('MEMBER', 'ALL'))
);

CREATE TABLE IF NOT EXISTS "sales_sale" (
    "id" integer NOT NULL PRIMARY KEY AUTOINCREMENT,
    "date" date NOT NULL,
    "discount_percent" decimal NULL,
    "discount_amount" decimal NULL,
    "points_redeemed" integer unsigned NULL CHECK ("points_redeemed" >= 0),
    "points_earned" integer unsigned NULL CHECK ("points_earned" >= 0),
    "amount_paid" decimal NULL,
    "discount_code" varchar(30) NULL REFERENCES "discounts_discount" ("code") DEFERRABLE INITIALLY DEFERRED,
    "member_id" bigint NULL REFERENCES "members_member" ("id") DEFERRABLE INITIALLY DEFERRED,
    CONSTRAINT "sale_discount_amount_not_negative" CHECK (("discount_amount" IS NULL OR "discount_amount" >= '0')),
    CONSTRAINT "sale_amount_paid_not_negative" CHECK (("amount_paid" IS NULL OR "amount_paid" >= '0'))
);
CREATE INDEX "sales_sale_discount_code_febe0f1c" ON "sales_sale" ("discount_code");
CREATE INDEX "sales_sale_member_id_45d73221" ON "sales_sale" ("member_id");

CREATE TABLE IF NOT EXISTS "sales_saleline" (
    "id" integer NOT NULL PRIMARY KEY AUTOINCREMENT,
    "quantity" integer unsigned NOT NULL CHECK ("quantity" >= 0),
    "unit_price" decimal NOT NULL,
    "product_id" bigint NOT NULL REFERENCES "inventory_product" ("id") DEFERRABLE INITIALLY DEFERRED,
    "sale_id" bigint NOT NULL REFERENCES "sales_sale" ("id") DEFERRABLE INITIALLY DEFERRED,
    CONSTRAINT "sale_line_one_row_per_product" UNIQUE ("sale_id", "product_id"),
    CONSTRAINT "sale_line_quantity_positive" CHECK ("quantity" > 0),
    CONSTRAINT "sale_line_unit_price_not_negative" CHECK ("unit_price" >= '0')
);
CREATE INDEX "sales_saleline_product_id_f74a6d5d" ON "sales_saleline" ("product_id");
CREATE INDEX "sales_saleline_sale_id_8f707bda" ON "sales_saleline" ("sale_id");

