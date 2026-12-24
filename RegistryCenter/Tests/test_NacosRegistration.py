import asyncio

import httpx
import requests

from Nacos import NacosRegistrClient

async def find_works():
    client = NacosRegistrClient()
    await client.connect()
    instances = await client.discoverService("agent-worker")
    print(instances)
    return instances

async def main():
    instances = await find_works()
    for i in instances:
        print(f"Service instance: IP={i.ip}, Port={i.port}")

if __name__ == "__main__":
    asyncio.run(main())

    