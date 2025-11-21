import time
import logging
from scraper_engine import ScraperEngine

# Configure logging to print to console as well
logging.getLogger().addHandler(logging.StreamHandler())

def callback(event, data):
    if event == 'new_lead':
        print(f"NEW LEAD: {data['channel_name']} ({data['email']})")

def main():
    print("Initializing scraper...")
    scraper = ScraperEngine(callback=callback)
    
    # Add a test niche to ensure we have something to scrape
    scraper.add_niche("python programming tutorial")
    
    print("Starting scraper with 5 threads for 20 seconds...")
    scraper.start(num_threads=5)
    
    try:
        for i in range(20):
            stats = scraper.get_stats()
            print(f"Time: {i}s | Leads: {stats['total_leads']} | Checked: {stats['videos_checked']}")
            time.sleep(1)
    except KeyboardInterrupt:
        pass
    finally:
        print("Stopping scraper...")
        scraper.stop()
        print("Final Stats:", scraper.get_stats())

if __name__ == "__main__":
    main()
