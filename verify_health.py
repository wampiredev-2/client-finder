import time
import logging
from scraper_engine import ScraperEngine

# Configure logging to print to console as well
logging.getLogger().addHandler(logging.StreamHandler())

def callback(event, data):
    if event == 'status' and 'warning' in data:
        print(f"HEALTH CHECK PASSED: Received warning: {data['warning']}")

def main():
    print("Initializing scraper for health check test...")
    scraper = ScraperEngine(callback=callback)
    
    # Add a niche that is guaranteed to fail or block it by not adding any niches
    # If we don't add niches, the worker loop will just spin or exit, but videos_checked will be 0
    scraper.niches = [] 
    
    print("Starting scraper (expecting warning in 10s)...")
    scraper.start(num_threads=1)
    
    try:
        for i in range(15):
            print(f"Time: {i}s")
            time.sleep(1)
    except KeyboardInterrupt:
        pass
    finally:
        print("Stopping scraper...")
        scraper.stop()

if __name__ == "__main__":
    main()
