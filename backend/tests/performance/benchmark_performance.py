import asyncio
import time
import httpx

async def measure_endpoint(client: httpx.AsyncClient, name: str, url: str, headers: dict = None):
    start = time.perf_counter()
    resp = await client.get(url, headers=headers)
    elapsed = (time.perf_counter() - start) * 1000 # in ms
    return {"name": name, "status": resp.status_code, "latency_ms": round(elapsed, 2)}

async def run_benchmark():
    base_url = "http://127.0.0.1:8000"
    headers = {"Authorization": "Bearer demo_token"}
    
    print("\n=== STARTING PERFORMANCE BENCHMARK & LATENCY MEASUREMENT ===")
    async with httpx.AsyncClient(base_url=base_url, timeout=30.0) as client:
        # Measure individual endpoints latency
        endpoints = [
            ("Dashboard Overview", "/api/v1/analytics/dashboard"),
            ("Job Listings (Page 1)", "/api/v1/jobs?page=1&page_size=20"),
            ("Candidate Profile", "/api/v1/profile/me"),
            ("Recommended Matches", "/api/v1/matches"),
            ("Recruiter Directory", "/api/v1/recruiters"),
            ("Scheduler Status", "/api/v1/scheduler/status")
        ]
        
        results = []
        for name, path in endpoints:
            res = await measure_endpoint(client, name, path, headers=headers)
            results.append(res)
            print(f"[{res['status']}] {res['name']}: {res['latency_ms']} ms")
            assert res['latency_ms'] < 3000, f"{name} exceeded 3s target ({res['latency_ms']} ms)"
            
        # Concurrency Test: 20 concurrent requests
        print("\n=== CONCURRENT LOAD TEST (20 Simultaneous Requests) ===")
        start_concurrent = time.perf_counter()
        tasks = [
            client.get("/api/v1/analytics/dashboard", headers=headers)
            for _ in range(20)
        ]
        responses = await asyncio.gather(*tasks)
        total_time_ms = (time.perf_counter() - start_concurrent) * 1000
        avg_time_ms = total_time_ms / 20
        
        statuses = [r.status_code for r in responses]
        all_200 = all(s == 200 for s in statuses)
        print(f"20 Concurrent Requests Total Time: {total_time_ms:.2f} ms")
        print(f"Average Latency Per Request: {avg_time_ms:.2f} ms")
        print(f"All 200 OK: {all_200}")
        assert all_200, "All 20 concurrent requests must return 200 OK"
        print("=== PERFORMANCE BENCHMARK PASSED SUCCESSFULLY! ===\n")

if __name__ == "__main__":
    asyncio.run(run_benchmark())
