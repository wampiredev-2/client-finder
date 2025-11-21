import yt_dlp
import pandas as pd
import re
import argparse
import os
import time
import logging
import sys
import threading
import queue
import shlex
from datetime import datetime, timedelta
from concurrent.futures import ThreadPoolExecutor

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("scraper.log"),
        # logging.StreamHandler(sys.stdout) # Disable stream handler to keep CLI clean
    ]
)

class ScraperConfig:
    def __init__(self):
        self.min_subs = 500
        self.max_subs = 1000000
        self.min_views = 100
        self.days = 30
        self.interval = 3600
        self.strictness = "low"

    def set_strictness(self, level):
        self.strictness = level
        if level == "low":
            self.min_subs = 100
            self.max_subs = 5000000
            self.min_views = 0
            self.days = 90
        elif level == "medium":
            self.min_subs = 1000
            self.max_subs = 500000
            self.min_views = 500
            self.days = 30
        elif level == "high":
            self.min_subs = 10000
            self.max_subs = 200000
            self.min_views = 2000
            self.days = 14

class ContinuousClientFinder:
    def __init__(self):
        self.config = ScraperConfig()
        self.processed_videos_file = "processed_videos.txt"
        self.output_file = "leads.csv"
        self.processed_videos = self.load_processed_videos()
        self.processed_lock = threading.Lock()
        self.csv_lock = threading.Lock()
        
        self.niches = [
            "finance", "shorts editing", "business", "ai related",
            "fitness", "gaming", "tech reviews", "vlog", "crypto",
            "real estate", "marketing", "dropshipping"
        ]
        
        self.work_queue = queue.Queue()
        self.is_running = False
        self.threads = []
        self.total_leads_found = 0
        self.max_leads = 0 # 0 means infinite
        
        self.social_patterns = {
            'Instagram': r'(?:https?://)?(?:www\.)?instagram\.com/([a-zA-Z0-9_.]+)',
            'Twitter': r'(?:https?://)?(?:www\.)?(?:twitter\.com|x\.com)/([a-zA-Z0-9_]+)',
            'LinkedIn': r'(?:https?://)?(?:www\.)?linkedin\.com/in/([a-zA-Z0-9%-]+)',
            'Discord': r'(?:https?://)?(?:www\.)?discord\.(?:gg|com/invite)/([a-zA-Z0-9]+)'
        }

    def load_processed_videos(self):
        if os.path.exists(self.processed_videos_file):
            with open(self.processed_videos_file, 'r') as f:
                return set(line.strip() for line in f)
        return set()

    def mark_video_processed(self, video_id):
        with self.processed_lock:
            self.processed_videos.add(video_id)
            with open(self.processed_videos_file, 'a') as f:
                f.write(f"{video_id}\n")

    def search_videos(self, query):
        ydl_opts = {
            'quiet': True,
            'extract_flat': True,
            'force_generic_extractor': False,
            'default_search': 'ytsearch',
            'noplaylist': True,
            'extractor_args': {'youtube': {'player_client': ['default']}},
        }
        search_query = f"ytsearch20:{query}" # Increased limit for loose mode
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            try:
                info = ydl.extract_info(search_query, download=False)
                return list(info.get('entries', []))
            except Exception:
                return []

    def get_video_details(self, video_url):
        ydl_opts = {'quiet': True, 'skip_download': True}
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            try:
                return ydl.extract_info(video_url, download=False)
            except Exception:
                return None

    def process_niche(self, niche):
        logging.info(f"Processing niche: {niche}")
        videos = self.search_videos(niche)
        
        for video in videos:
            if not self.is_running: break
            
            # Check max leads limit
            if self.max_leads > 0 and self.total_leads_found >= self.max_leads:
                self.is_running = False
                print(f"\n[!] Reached target of {self.max_leads} leads. Stopping...")
                break

            video_id = video.get('id')
            if not video_id or video_id in self.processed_videos:
                continue

            url = video.get('url') or f"https://www.youtube.com/watch?v={video_id}"
            details = self.get_video_details(url)
            
            if not details:
                self.mark_video_processed(video_id)
                continue

            # Filtering
            subs = details.get('channel_follower_count')
            views = details.get('view_count')
            upload_date_str = details.get('upload_date')
            
            # Loose filtering logic
            if subs is not None and not (self.config.min_subs <= subs <= self.config.max_subs):
                self.mark_video_processed(video_id)
                continue
                
            if views is not None and views < self.config.min_views:
                self.mark_video_processed(video_id)
                continue

            # Extraction
            description = details.get('description', '')
            emails = list(set(re.findall(r'[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}', description)))
            
            if emails:
                socials = {}
                for platform, pattern in self.social_patterns.items():
                    matches = re.findall(pattern, description)
                    if matches: socials[platform] = list(set(matches))

                lead = {
                    'Niche': niche,
                    'Channel Name': details.get('uploader', 'Unknown'),
                    'Email': ", ".join(emails),
                    'Subscribers': subs,
                    'Views': views,
                    'Channel URL': details.get('channel_url'),
                    'Video URL': url,
                    'Instagram': ", ".join(socials.get('Instagram', [])),
                    'Twitter': ", ".join(socials.get('Twitter', [])),
                    'LinkedIn': ", ".join(socials.get('LinkedIn', [])),
                    'Upload Date': upload_date_str,
                    'Found At': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                }
                self.save_lead(lead)
                with self.csv_lock:
                    self.total_leads_found += 1
                print(f"\r[+] Found Lead: {lead['Channel Name']} ({lead['Email']})", end="")
                
                if self.max_leads > 0 and self.total_leads_found >= self.max_leads:
                    self.is_running = False
                    print(f"\n[!] Reached target of {self.max_leads} leads. Stopping...")
                    break
            
            self.mark_video_processed(video_id)
            time.sleep(1) # Rate limit per thread

    def save_lead(self, lead_data):
        with self.csv_lock:
            df = pd.DataFrame([lead_data])
            header = not os.path.exists(self.output_file)
            df.to_csv(self.output_file, mode='a', header=header, index=False)

    def worker(self):
        while self.is_running:
            try:
                niche = self.work_queue.get(timeout=1)
                self.process_niche(niche)
                self.work_queue.task_done()
                # Re-add to queue after delay to make it continuous
                time.sleep(self.config.interval)
                if self.is_running:
                    self.work_queue.put(niche)
            except queue.Empty:
                continue
            except Exception as e:
                logging.error(f"Worker error: {e}")

    def start(self, num_threads=3, max_leads=0):
        if self.is_running:
            print("Already running.")
            return
        
        self.is_running = True
        self.max_leads = max_leads
        self.total_leads_found = 0 # Reset counter for new session
        
        for niche in self.niches:
            self.work_queue.put(niche)
            
        for _ in range(num_threads):
            t = threading.Thread(target=self.worker)
            t.daemon = True
            t.start()
            self.threads.append(t)
        
        msg = f"Started {num_threads} scraper threads."
        if max_leads > 0:
            msg += f" Stopping after {max_leads} leads."
        print(msg)

    def stop(self):
        self.is_running = False
        print("Stopping threads... (this may take a moment)")
        for t in self.threads:
            t.join(timeout=2)
        self.threads = []
        print("Stopped.")

def cli_loop():
    finder = ContinuousClientFinder()
    print("Welcome to Client Finder CLI")
    print("Type 'help' for commands.")
    
    while True:
        try:
            user_input = input("\n> ").strip()
            if not user_input: continue
            
            parts = shlex.split(user_input)
            cmd = parts[0].lower()
            
            if cmd == "help":
                print("Commands:")
                print("  start [threads] [max_leads] - Start scraping (default 3 threads, infinite leads)")
                print("  stop                        - Stop scraping")
                print("  status                      - Show status")
                print("  add <niche>                 - Add a niche to the list")
                print("  strictness <lvl>            - Set strictness (low, medium, high)")
                print("  list                        - List current niches")
                print("  exit                        - Exit CLI")
                
            elif cmd == "start":
                threads = int(parts[1]) if len(parts) > 1 else 3
                max_leads = int(parts[2]) if len(parts) > 2 else 0
                finder.start(threads, max_leads)
                
            elif cmd == "stop":
                finder.stop()
                
            elif cmd == "status":
                status = "Running" if finder.is_running else "Stopped"
                print(f"Status: {status}")
                print(f"Leads Found Session: {finder.total_leads_found}")
                if finder.max_leads > 0:
                    print(f"Target Leads: {finder.max_leads}")
                print(f"Strictness: {finder.config.strictness}")
                print(f"Queue Size: {finder.work_queue.qsize()}")
                
            elif cmd == "add":
                if len(parts) > 1:
                    niche = " ".join(parts[1:])
                    finder.niches.append(niche)
                    if finder.is_running:
                        finder.work_queue.put(niche)
                    print(f"Added '{niche}'")
                else:
                    print("Usage: add <niche>")
                    
            elif cmd == "strictness":
                if len(parts) > 1:
                    finder.config.set_strictness(parts[1].lower())
                    print(f"Strictness set to {parts[1]}")
                else:
                    print(f"Current strictness: {finder.config.strictness}")
                    
            elif cmd == "list":
                print("Niches:", ", ".join(finder.niches))
                
            elif cmd == "exit":
                if finder.is_running:
                    finder.stop()
                break
                
            else:
                print("Unknown command.")
                
        except KeyboardInterrupt:
            if finder.is_running:
                finder.stop()
            break
        except Exception as e:
            print(f"Error: {e}")

if __name__ == "__main__":
    cli_loop()
