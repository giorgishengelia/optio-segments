import asyncpg
import asyncio
import os
from dotenv import load_dotenv

load_dotenv()

async def init():
    conn = await asyncpg.connect(dsn=os.getenv("DATABASE_URL"))

    base_dir = os.path.dirname(os.path.abspath(__file__))
    models_path = os.path.join(base_dir, "models.sql")
    seed_path = os.path.join(base_dir, "seed.sql")

    with open(models_path, encoding="utf-8") as f:
        await conn.execute(f.read())

    count = await conn.fetchval("SELECT COUNT(*) FROM clients")
    if count == 0:
        with open(seed_path, encoding="utf-8") as f:
            await conn.execute(f.read())
        print("Database seeded successfully")
    else:
        print(f"Database already has {count} clients, skipping seed")

    await conn.close()

if __name__ == "__main__":
    asyncio.run(init())