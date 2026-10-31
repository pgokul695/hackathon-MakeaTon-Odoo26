"""
Benchmark script for Phase 2 Catalog performance sanity.
Seeds 5,000 products and 20,000 variants (4 variants per product) if not already present.
Measures:
1. Keyset pagination query latency (first page and subsequent page with cursor).
2. Trigram search (q='Analytics' or similar pattern) latency.
3. Captures EXPLAIN ANALYZE for the main queries showing index usage.
Cleans up benchmark-seeded records if desired, or marks them.
"""

import time
import uuid
from decimal import Decimal
from sqlalchemy import text
from app.db.session import SessionLocal, engine
from app.models.product import Product, ProductVariant, ProductType

BENCHMARK_SKU_PREFIX = "BENCH-"
TOTAL_PRODUCTS = 5000
VARIANTS_PER_PRODUCT = 4


def seed_benchmark_data(session):
    existing_count = session.execute(
        text("SELECT COUNT(*) FROM products WHERE sku LIKE :prefix"),
        {"prefix": f"{BENCHMARK_SKU_PREFIX}%"},
    ).scalar()

    if existing_count >= TOTAL_PRODUCTS:
        print(f"Benchmark data already present ({existing_count} products).")
        return

    print(f"Seeding {TOTAL_PRODUCTS} products and {TOTAL_PRODUCTS * VARIANTS_PER_PRODUCT} variants...")
    start_time = time.time()

    # Bulk insert products in chunks
    products_to_insert = []
    variants_to_insert = []
    
    types = [ProductType.SOFTWARE, ProductType.ADD_ON, ProductType.SERVICE, ProductType.GOODS]

    for i in range(TOTAL_PRODUCTS):
        prod_id = uuid.uuid4()
        sku = f"{BENCHMARK_SKU_PREFIX}{i:05d}"
        p_type = types[i % 4].value
        name = f"Enterprise Cloud Module {i} Alpha" if i % 10 == 0 else f"Standard Catalog Item {i}"
        sales_price = Decimal(f"{100 + (i % 500)}.00")
        cost_price = Decimal(f"{50 + (i % 200)}.00")
        
        products_to_insert.append({
            "id": prod_id,
            "name": name,
            "sku": sku,
            "type": p_type,
            "sales_price": sales_price,
            "cost_price": cost_price,
            "is_active": True,
        })

        for v in range(VARIANTS_PER_PRODUCT):
            variants_to_insert.append({
                "id": uuid.uuid4(),
                "product_id": prod_id,
                "attribute": "Tier" if v % 2 == 0 else "Region",
                "value": f"Tier-{v}" if v % 2 == 0 else f"Region-{v}",
                "extra_price": Decimal(f"{v * 50}.00"),
                "is_active": True,
            })

    # Raw bulk insert for speed
    session.execute(
        text("""
        INSERT INTO products (id, name, sku, type, sales_price, cost_price, is_active, created_at, updated_at)
        VALUES (:id, :name, :sku, :type, :sales_price, :cost_price, :is_active, NOW(), NOW())
        """),
        products_to_insert,
    )
    session.execute(
        text("""
        INSERT INTO product_variants (id, product_id, attribute, value, extra_price, is_active, created_at, updated_at)
        VALUES (:id, :product_id, :attribute, :value, :extra_price, :is_active, NOW(), NOW())
        """),
        variants_to_insert,
    )
    session.commit()
    print(f"Seeded {TOTAL_PRODUCTS} products & {len(variants_to_insert)} variants in {time.time() - start_time:.2f}s.")


def run_benchmark(session):
    print("\n--- Running Performance Sanity Checks (<300ms SLA) ---")
    
    # 1. Main List Query (First Page)
    start = time.perf_counter()
    res1 = session.execute(
        text("""
        SELECT p.id, p.name, p.sales_price, p.is_active, p.created_at
        FROM products p
        WHERE p.is_active = true
        ORDER BY p.created_at DESC, p.id DESC
        LIMIT 26
        """)
    ).fetchall()
    duration1 = (time.perf_counter() - start) * 1000
    print(f"1. Keyset Page 1 (limit 25): {duration1:.2f} ms ({len(res1)} rows fetched)")
    assert duration1 < 300, f"Page 1 took {duration1}ms > 300ms SLA"

    last_row = res1[24]
    last_created_at = last_row.created_at
    last_id = last_row.id

    # 2. Keyset Page 2 with Cursor
    start = time.perf_counter()
    res2 = session.execute(
        text("""
        SELECT p.id, p.name, p.sales_price, p.is_active, p.created_at
        FROM products p
        WHERE p.is_active = true
          AND (p.created_at < :sort_val OR (p.created_at = :sort_val AND p.id < :id_val))
        ORDER BY p.created_at DESC, p.id DESC
        LIMIT 26
        """),
        {"sort_val": last_created_at, "id_val": last_id},
    ).fetchall()
    duration2 = (time.perf_counter() - start) * 1000
    print(f"2. Keyset Page 2 with Cursor: {duration2:.2f} ms ({len(res2)} rows fetched)")
    assert duration2 < 300, f"Page 2 took {duration2}ms > 300ms SLA"

    # 3. Trigram Search Query with pg_trgm GIN index
    start = time.perf_counter()
    res3 = session.execute(
        text("""
        SELECT p.id, p.name, p.sku
        FROM products p
        WHERE p.name ILIKE :q
        ORDER BY p.created_at DESC, p.id DESC
        LIMIT 26
        """),
        {"q": "%Cloud Module%"},
    ).fetchall()
    duration3 = (time.perf_counter() - start) * 1000
    print(f"3. Search query ILIKE '%Cloud Module%': {duration3:.2f} ms ({len(res3)} rows fetched)")
    assert duration3 < 300, f"Search took {duration3}ms > 300ms SLA"

    # 4. EXPLAIN ANALYZE for query documentation
    print("\n--- EXPLAIN ANALYZE: Keyset List Query ---")
    explain_list = session.execute(
        text("""
        EXPLAIN ANALYZE
        SELECT p.id, p.name, p.sales_price, p.is_active, p.created_at
        FROM products p
        WHERE p.is_active = true
          AND (p.created_at < :sort_val OR (p.created_at = :sort_val AND p.id < :id_val))
        ORDER BY p.created_at DESC, p.id DESC
        LIMIT 26
        """),
        {"sort_val": last_created_at, "id_val": last_id},
    ).fetchall()
    for row in explain_list:
        print("  ", row[0])

    print("\n--- EXPLAIN ANALYZE: Trigram Search Query ---")
    explain_search = session.execute(
        text("""
        EXPLAIN ANALYZE
        SELECT p.id, p.name, p.sku
        FROM products p
        WHERE p.name ILIKE '%Cloud Module%'
        ORDER BY p.created_at DESC, p.id DESC
        LIMIT 26
        """)
    ).fetchall()
    for row in explain_search:
        print("  ", row[0])

    print("\n[SUCCESS] All queries executed well under 300ms SLA!")


def cleanup_benchmark_data(session):
    print("Cleaning up benchmark data...")
    session.execute(
        text("""
        DELETE FROM product_variants WHERE product_id IN (
            SELECT id FROM products WHERE sku LIKE :prefix
        )
        """),
        {"prefix": f"{BENCHMARK_SKU_PREFIX}%"},
    )
    session.execute(
        text("DELETE FROM products WHERE sku LIKE :prefix"),
        {"prefix": f"{BENCHMARK_SKU_PREFIX}%"},
    )
    session.commit()
    print("Benchmark data cleaned up.")


if __name__ == "__main__":
    import sys
    with SessionLocal() as session:
        if "--cleanup" in sys.argv:
            cleanup_benchmark_data(session)
        else:
            seed_benchmark_data(session)
            run_benchmark(session)
