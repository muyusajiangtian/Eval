import asyncio
import httpx

async def test_server():
    print("=" * 60)
    print("Testing Simple Server")
    print("=" * 60)
    
    async with httpx.AsyncClient() as client:
        print("\n1. Testing /test3 (direct HTMLResponse)...")
        try:
            response = await client.get("http://localhost:8003/test3")
            print(f"   Status: {response.status_code}")
            print(f"   Response: {response.text}")
        except Exception as e:
            print(f"   Error: {e}")
        
        print("\n2. Testing /test1 (with response_class=HTMLResponse)...")
        try:
            response = await client.get("http://localhost:8003/test1")
            print(f"   Status: {response.status_code}")
            print(f"   Response: {response.text[:500]}")
        except Exception as e:
            print(f"   Error: {e}")
        
        print("\n3. Testing /test2 (without response_class)...")
        try:
            response = await client.get("http://localhost:8003/test2")
            print(f"   Status: {response.status_code}")
            print(f"   Response: {response.text[:500]}")
        except Exception as e:
            print(f"   Error: {e}")


if __name__ == "__main__":
    asyncio.run(test_server())
    print("\n" + "=" * 60)
    print("Test completed")
    print("=" * 60)
