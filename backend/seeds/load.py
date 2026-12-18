import argparse

from dotenv import load_dotenv

from app.catalog import Catalog
from app.database import DatabaseConfigurationError, DatabaseUnavailable, open_catalog_database


def main():
    parser = argparse.ArgumentParser(description="Verify or seed the Supabase catalog.")
    parser.add_argument("--check", action="store_true", help="Verify catalog reads without changing any data.")
    args = parser.parse_args()
    load_dotenv()
    try:
        database = open_catalog_database()
        if database is None:
            raise DatabaseConfigurationError("Set SUPABASE_URL and SUPABASE_SECRET_KEY in backend/.env.")
        if args.check:
            database.find_products(limit=1)
            database.find_recipes("cereals")
            print("Supabase catalog and recipe reads verified.")
            return

        catalog = Catalog(None, live_enabled=False)
        products = list(catalog.demo_products.values())
        database.save_products(products)
        database.save_recipes(catalog.demo_recipes)
        print(f"Seeded {len(products)} product variants and {len(catalog.demo_recipes)} recipes.")
    except (DatabaseConfigurationError, DatabaseUnavailable) as exc:
        parser.exit(status=1, message=f"{exc}\n")


if __name__ == "__main__":
    main()
