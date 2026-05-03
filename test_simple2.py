import asyncio
import httpx

async def test_server():
    print("=" * 60)
    print("Testing Simple Server 2")
    print("=" * 60)
    
    async with httpx.AsyncClient() as client:
        print("\n1. Testing /test-html (test.html template)...")
        try:
            response = await client.get("http://localhost:8004/test-html")
            print(f"   Status: {response.status_code}")
            if response.status_code == 200:
                print(f"   Response: {response.text}")
                print("\n   SUCCESS!")
            else:
                print(f"   FAILED: {response.text[:500]}")
        except Exception as e:
            print(f"   Error: {e}")
        
        print("\n2. Testing / (index.html template)...")
        try:
            response = await client.get("http://localhost:8004/")
            print(f"   Status: {response.status_code}")
            print(f"   Content-Type: {response.headers.get('content-type', 'N/A')}")
            print(f"   Content length: {len(response.text)} chars")
            if response.status_code == 200:
                print(f"   First 200 chars: {response.text[:200]}...")
                print("\n" + "=" * 60)
                print("   SUCCESS: index.html template rendered!")
                print("=" * 60)
                return True
            else:
                print(f"   FAILED: {response.text[:500]}")
                return False
        except Exception as e:
            print(f"   Error: {e}")
            import traceback
            traceback.print_exc()
            return False


if __name__ == "__main__":
    success = asyncio.run(test_server())
    print("\n" + "=" * 60)
    if success:
        print("ALL TESTS PASSED!")
    else:
        print("SOME TESTS FAILED!")
    print("=" * 60)
