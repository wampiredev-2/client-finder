import time
import logging
from scraper_engine import ScraperEngine

# Configure logging to print to console
logging.getLogger().addHandler(logging.StreamHandler())

def callback(event, data):
    pass

def main():
    print("Initializing High-Performance Scraper Benchmark...")
    scraper = ScraperEngine(callback=callback)
    
    # Use a specific set of niches for consistent testing
    scraper.niches = ["video editing", "gaming", "finance", "coding"]
    
    print("Starting scraper with 3 Producers and 20 Consumers...")
    scraper.start()
    
    start_time = time.time()
    try:
        for i in range(30):
            stats = scraper.get_stats()
            elapsed = time.time() - start_time
            rate = stats['videos_checked'] / (elapsed / 60) if elapsed > 0 else 0
            
            print(f"Time: {int(elapsed)}s | Checked: {stats['videos_checked']} | Queue: {stats['queue_size']} | Rate: {int(rate)} videos/min")
            time.sleep(1)
    except KeyboardInterrupt:
        pass
    finally:
        print("Stopping scraper...")
        scraper.stop()
        stats = scraper.get_stats()
        elapsed = time.time() - start_time
        final_rate = stats['videos_checked'] / (elapsed / 60) if elapsed > 0 else 0
        print(f"FINAL STATS: Checked {stats['videos_checked']} videos in {int(elapsed)}s")
        print(f"AVERAGE SPEED: {int(final_rate)} videos/minute")

if __name__ == "__main__":
    main()
