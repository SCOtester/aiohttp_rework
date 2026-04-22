import asyncio

import aiohttp

BASE_URL = "http://127.0.0.1:8081"


async def print_response(prefix: str, response: aiohttp.ClientResponse):
    print(prefix, response.status, response.content_type)
    print(await response.text())
    print("-" * 60)


async def main():
    async with aiohttp.ClientSession() as session:
        register_payload = {
            "username": "ivan",
            "email": "ivan@example.com",
            "password": "qwerty123",
        }

        async with session.post(f"{BASE_URL}/users", json=register_payload) as response:
            await print_response("REGISTER:", response)

        login_payload = {
            "email": "ivan@example.com",
            "password": "qwerty123",
        }

        async with session.post(f"{BASE_URL}/login", json=login_payload) as response:
            login_result = await response.json()
            print("LOGIN:", response.status, response.content_type)
            print(login_result)
            print("-" * 60)

        token = login_result["token"]
        headers = {
            "Authorization": f"Bearer {token}",
        }

        advertisement_payload = {
            "title": "Продам велосипед",
            "description": "Почти новый, использовался мало",
        }

        async with session.post(
            f"{BASE_URL}/advertisements",
            json=advertisement_payload,
            headers=headers,
        ) as response:
            advertisement_result = await response.json()
            print("CREATE ADVERTISEMENT:", response.status, response.content_type)
            print(advertisement_result)
            print("-" * 60)

        advertisement_id = advertisement_result["id"]

        async with session.get(
            f"{BASE_URL}/advertisements/{advertisement_id}",
        ) as response:
            await print_response("GET ADVERTISEMENT:", response)
        async with session.get(f"{BASE_URL}/advertisements") as response:
            await print_response("GET ALL ADVERTISEMENTS:", response)

        patch_payload = {
            "title": "Продам велосипед недорого",
            "description": "Отличное состояние",
        }

        async with session.patch(
            f"{BASE_URL}/advertisements/{advertisement_id}",
            json=patch_payload,
            headers=headers,
        ) as response:
            await print_response("PATCH ADVERTISEMENT:", response)

        async with session.delete(
            f"{BASE_URL}/advertisements/{advertisement_id}",
            headers=headers,
        ) as response:
            print("DELETE ADVERTISEMENT:", response.status, response.content_type)
            print(await response.text())
            print("-" * 60)


asyncio.run(main())
