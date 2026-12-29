import asyncio
from app.mis.client import MisApiClient
from app.mis.endpoints import MIS_ENDPOINTS


async def main():
    client = MisApiClient()

    stores, is_mock = await client.fetch(MIS_ENDPOINTS["stores_lookup"], {"store_query": "Broadway"})
    print(f"STORES filtered: count={len(stores)} mock={is_mock}")
    if stores:
        print("  sample Store:", stores[0].get("Store"), "| StoreUID:", stores[0].get("StoreUID"), "| RSM:", stores[0].get("RSM"))
        print("  EmaintPassword present?:", "EmaintPassword" in stores[0])

    # Second call should reuse cached token (no 'Refreshed MIS Bearer token' log line)
    users, is_mock = await client.fetch(MIS_ENDPOINTS["employees_lookup"], {"market": "Michigan"})
    print(f"USERS filtered (Michigan): count={len(users)} mock={is_mock}")
    if users:
        print("  sample User:", users[0].get("Name"), "| Role:", users[0].get("Role"), "| Store:", users[0].get("StoreName"))


if __name__ == "__main__":
    asyncio.run(main())
