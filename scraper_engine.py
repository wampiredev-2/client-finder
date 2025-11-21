import yt_dlp
import re
import time
import logging
import threading
import queue
import json
import os
from datetime import datetime, timedelta
from database import Database

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[logging.FileHandler("scraper.log")]
)

class ScraperEngine:
    def __init__(self, callback=None):
        self.db = Database()
        self.callback = callback
        self.is_running = False
        self.should_be_running = False
        self.threads = []
        self.video_queue = queue.Queue(maxsize=1000)  # Buffer for video IDs
        self.start_time = None
        
        # Default configuration
        self.config = {
            'min_subs': 0,       # Relaxed from 100
            'max_subs': 10000000, # Relaxed from 5M
            'min_views': 0,
            'max_results_per_niche': 50,
            'auto_stop_leads': 0,
            'auto_stop_hours': 0,
            'skip_duplicates': True,
            'strictness': 'low',
            'num_producer_threads': 4,   # Increased
            'num_consumer_threads': 20   # Processing threads
        }
        
        self.query_modifiers = [
            "", "2024", "2025", "tutorial", "guide", "how to", "tips", 
            "strategy", "review", "best", "new", "updated", "full course",
            "for beginners", "advanced", "blueprint", "roadmap",
            # Client Intent Modifiers
            "hiring editor", "looking for video editor", "business email", 
            "contact me", "work with me", "hiring thumbnail designer",
            "looking for editor", "hiring video editor", "editor wanted",
            "send your portfolio", "dm for work", "email in bio",
            "business inquiries", "collaboration", "sponsor"
        ]
        
        self.niches = [
            # Business & Finance
            "finance tips", "stock market analysis", "crypto investing", "personal finance", 
            "passive income", "dividend investing", "day trading", "forex trading",
            "real estate investing", "rental property", "house flipping", "commercial real estate",
            "wealth building", "retirement planning", "financial freedom", "budgeting tips",
            
            # Online Business
            "dropshipping", "shopify store", "amazon FBA", "ecommerce business",
            "affiliate marketing", "email marketing", "digital products", "online course creation",
            "print on demand", "etsy shop", "ebay flipping", "facebook ads",
            "google ads", "tiktok shop", "instagram marketing", "content creation",
            
            # AI & Tech
            "ai automation tools", "chatgpt tutorials", "ai art", "midjourney tips",
            "ai voice over", "ai video editing", "machine learning", "coding tutorials",
            "web development", "app development", "saas business", "no code tools",
            "notion templates", "productivity apps", "tech reviews", "gaming setup",
            
            # YouTube & Social Media
            "youtube shorts strategy", "faceless youtube", "youtube automation", "shorts editing",
            "tiktok growth", "instagram reels", "video editing tutorial", "thumbnail design",
            "youtube seo", "content strategy", "viral videos", "youtube monetization",
            "influencer marketing", "personal branding", "social media management",
            
            # Health & Fitness
            "fitness transformation", "gym workout", "home workout", "weight loss",
            "muscle building", "bodybuilding", "nutrition tips", "meal prep",
            "keto diet", "intermittent fasting", "health optimization", "biohacking",
            "running tips", "yoga practice", "calisthenics", "crossfit",
            
            # Self Improvement
            "productivity hacks", "time management", "morning routine", "habits",
            "mindset coaching", "motivation", "discipline", "goal setting",
            "meditation", "mental health", "stoicism", "self help",
            "reading recommendations", "journaling", "focus techniques",
            
            # Lifestyle
            "minimalism", "organization tips", "cleaning hacks", "home decor",
            "interior design", "cooking recipes", "meal planning", "vegan recipes",
            "travel vlog", "budget travel", "van life", "rv living",
            "sustainable living", "zero waste", "frugal living", "simple living",
            
            # Dating & Relationships
            "dating advice", "relationship tips", "attraction", "confidence",
            "communication skills", "marriage advice", "breakup recovery",
            
            # Creative & Hobbies
            "photography tips", "photoshop tutorial", "graphic design", "logo design",
            "music production", "beat making", "guitar lessons", "piano tutorial",
            "art tutorial", "drawing tips", "digital art", "animation",
            "writing tips", "storytelling", "screenwriting", "book reviews",
            
            # Gaming
            "gaming tips", "game reviews", "esports", "streaming setup",
            "minecraft tutorial", "fortnite tips", "roblox", "gaming montage",
            
            # Education
            "math tutorial", "science experiments", "language learning", "exam tips",
            "study methods", "memory techniques", "speed reading",
            
            # Misc High-Value
            "luxury lifestyle", "car reviews", "watch collection", "fashion haul",
            "sneaker collection", "NFT tutorial", "web3", "metaverse",
            "career advice", "job interview tips", "resume writing", "freelancing",
            "side hustle", "gig economy", "remote work", "work from home"
        ]
        
        self.stats = {
            'total_leads': 0,
            'videos_checked': 0,
            'errors': 0,
            'duplicates_skipped': 0,
            'queue_size': 0
        }
        self.stats_lock = threading.Lock()
        
        self.load_config()
    
    def load_config(self):
        """Load configuration from file."""
        if os.path.exists('scraper_config.json'):
            try:
                with open('scraper_config.json', 'r') as f:
                    saved_config = json.load(f)
                    self.config.update(saved_config.get('config', {}))
                    self.niches = saved_config.get('niches', self.niches)
            except Exception as e:
                logging.error(f"Failed to load config: {e}")
    
    def save_config(self):
        """Save configuration to file."""
        try:
            with open('scraper_config.json', 'w') as f:
                json.dump({
                    'config': self.config,
                    'niches': self.niches
                }, f, indent=2)
        except Exception as e:
            logging.error(f"Failed to save config: {e}")
    
    def update_config(self, new_config):
        """Update configuration."""
        self.config.update(new_config)
        self.save_config()
        self._emit_update('config_updated', self.config)
    
    def add_niche(self, niche):
        """Add a new niche."""
        if niche not in self.niches:
            self.niches.append(niche)
            self.save_config()
            # No need to put in work_queue, producers pick randomly from self.niches
            return True
        return False
    
    def remove_niche(self, niche):
        """Remove a niche."""
        if niche in self.niches:
            self.niches.remove(niche)
            self.save_config()
            return True
        return False
    
    def _emit_update(self, event, data):
        """Emit update via callback."""
        if self.callback:
            self.callback(event, data)
    
    def _check_auto_stop(self):
        """Check if auto-stop conditions are met."""
        # Check lead count
        if self.config['auto_stop_leads'] > 0:
            if self.stats['total_leads'] >= self.config['auto_stop_leads']:
                logging.info(f"Auto-stop: Reached {self.config['auto_stop_leads']} leads")
                return True
        
        # Check time limit
        if self.config['auto_stop_hours'] > 0 and self.start_time:
            elapsed_hours = (datetime.now() - self.start_time).total_seconds() / 3600
            if elapsed_hours >= self.config['auto_stop_hours']:
                logging.info(f"Auto-stop: Reached {self.config['auto_stop_hours']} hours")
                return True
        
        return False
    
    def search_videos(self, query, max_results=50, search_type='ytsearch'):
        """Search YouTube with better error handling and variable search types."""
        ydl_opts = {
            'quiet': True,
            'extract_flat': True,
            'no_warnings': True,
            'default_search': search_type,
            'noplaylist': True,
        }
        
        search_query = f"{search_type}{max_results}:{query}"
        
        for attempt in range(3):
            try:
                with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                    info = ydl.extract_info(search_query, download=False)
                    return list(info.get('entries', []))
            except Exception as e:
                logging.error(f"Search attempt {attempt + 1} failed for {query} ({search_type}): {e}")
                time.sleep(2 ** attempt)
        
        return []
    
    def get_video_details(self, video_url):
        """Get video details with retry logic."""
        ydl_opts = {
            'quiet': True,
            'skip_download': True,
            'no_warnings': True
        }
        
        for attempt in range(2):
            try:
                with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                    return ydl.extract_info(video_url, download=False)
            except Exception as e:
                logging.error(f"Failed to get video details (attempt {attempt + 1}): {e}")
                time.sleep(1)
        
        return None
    
    def extract_emails(self, text):
        """Extract emails with improved regex."""
        if not text:
            return []
        
        # Replace common obfuscations
        text = text.replace(' [at] ', '@').replace(' (at) ', '@').replace('[at]', '@').replace('(at)', '@')
        text = text.replace(' [dot] ', '.').replace(' (dot) ', '.').replace('[dot]', '.').replace('(dot)', '.')
        
        # Standard regex
        pattern = r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b'
        emails = re.findall(pattern, text)
        
        # Filter out common false positives
        bad_domains = ['example.com', 'test.com', 'domain.com', 'email.com']
        filtered = []
        for e in emails:
            e_lower = e.lower()
            if not any(bad in e_lower for bad in bad_domains):
                # Basic validity check
                if len(e) > 5 and '.' in e.split('@')[1]:
                    filtered.append(e)
                    
        return list(set(filtered))
    
    def extract_socials(self, text):
        """Extract social media links."""
        if not text:
            return {}
        
        patterns = {
            'instagram': r'(?:https?://)?(?:www\.)?instagram\.com/([a-zA-Z0-9_.]+)',
            'twitter': r'(?:https?://)?(?:www\.)?(?:twitter\.com|x\.com)/([a-zA-Z0-9_]+)',
            'linkedin': r'(?:https?://)?(?:www\.)?linkedin\.com/in/([a-zA-Z0-9%-]+)'
        }
        
        result = {}
        for platform, pattern in patterns.items():
            matches = re.findall(pattern, text)
            if matches:
                result[platform] = ", ".join(set(matches))
        
        return result
    
    def producer_worker(self):
        """Producer thread: Finds videos and puts them in the queue."""
        import random
        while self.should_be_running:
            try:
                if self._check_auto_stop():
                    self.stop()
                    break
                
                # Throttle if queue is full
                if self.video_queue.full():
                    time.sleep(1)
                    continue
                
                if not self.niches:
                    time.sleep(1)
                    continue
                    
                niche = random.choice(self.niches)
                modifier = random.choice(self.query_modifiers)
                search_type = random.choice(['ytsearch', 'ytsearchdate'])
                
                full_query = f"{niche} {modifier}".strip()
                logging.info(f"Producer: Searching '{full_query}' ({search_type})")
                
                videos = self.search_videos(full_query, self.config['max_results_per_niche'], search_type)
                
                if not videos:
                    continue
                    
                count = 0
                for video in videos:
                    if not self.should_be_running:
                        break
                        
                    video_id = video.get('id')
                    if not video_id or self.db.is_video_processed(video_id):
                        continue
                    
                    # Add to queue
                    try:
                        self.video_queue.put({'id': video_id, 'niche': niche}, timeout=1)
                        count += 1
                    except queue.Full:
                        break
                
                with self.stats_lock:
                    self.stats['queue_size'] = self.video_queue.qsize()
                    
                logging.info(f"Producer: Added {count} videos to queue")
                time.sleep(2) # Small delay between searches
            except Exception as e:
                logging.error(f"Producer thread error: {e}")
                time.sleep(5)
            
    def consumer_worker(self):
        """Consumer thread: Processes videos from the queue."""
        while self.should_be_running:
            try:
                try:
                    item = self.video_queue.get(timeout=1)
                    video_id = item['id']
                    niche = item['niche']
                except queue.Empty:
                    continue
                    
                if self._check_auto_stop():
                    self.video_queue.task_done()
                    continue
                
                with self.stats_lock:
                    self.stats['videos_checked'] += 1
                    self.stats['queue_size'] = self.video_queue.qsize()
                
                url = f"https://www.youtube.com/watch?v={video_id}"
                details = self.get_video_details(url)
                
                if not details:
                    self.db.mark_video_processed(video_id)
                    with self.stats_lock:
                        self.stats['errors'] += 1
                    self.video_queue.task_done()
                    continue
                
                # Filter by subscribers
                subs = details.get('channel_follower_count')
                if subs and not (self.config['min_subs'] <= subs <= self.config['max_subs']):
                    self.db.mark_video_processed(video_id)
                    self.video_queue.task_done()
                    continue
                
                # Extract data
                description = details.get('description', '')
                emails = self.extract_emails(description)
                
                if emails:
                    # Check for duplicates
                    if self.config['skip_duplicates']:
                        emails = [e for e in emails if not self.db.is_duplicate_email(e)]
                        if not emails:
                            with self.stats_lock:
                                self.stats['duplicates_skipped'] += 1
                            self.db.mark_video_processed(video_id)
                            self.video_queue.task_done()
                            continue
                    
                    socials = self.extract_socials(description)
                    
                    lead_data = {
                        'niche': niche,
                        'channel_name': details.get('uploader', 'Unknown'),
                        'email': ", ".join(emails),
                        'subscribers': subs,
                        'views': details.get('view_count'),
                        'channel_url': details.get('channel_url'),
                        'video_url': url,
                        'instagram': socials.get('instagram', ''),
                        'twitter': socials.get('twitter', ''),
                        'linkedin': socials.get('linkedin', ''),
                        'upload_date': details.get('upload_date')
                    }
                    
                    self.db.add_lead(lead_data)
                    
                    with self.stats_lock:
                        self.stats['total_leads'] += 1
                    
                    self._emit_update('new_lead', lead_data)
                    logging.info(f"Found lead: {lead_data['channel_name']}")
                
                self.db.mark_video_processed(video_id)
                self.video_queue.task_done()
            except Exception as e:
                logging.error(f"Consumer thread error: {e}")
                time.sleep(1)
    
    def _monitor_health(self):
        """Monitor scraper health and auto-restart if needed."""
        logging.info("Health monitor started")
        while self.should_be_running:
            time.sleep(10)
            
            if not self.should_be_running:
                break
                
            # Check if scraper stopped unexpectedly
            if not self.is_running:
                logging.warning("Scraper stopped unexpectedly (is_running=False). Restarting...")
                self.start()
                return
            
            # Check if threads are alive
            dead_threads = [t for t in self.threads if not t.is_alive()]
            if len(dead_threads) > len(self.threads) / 2:  # If more than half are dead
                logging.warning(f"Many threads died ({len(dead_threads)}/{len(self.threads)}). Restarting...")
                self.stop()
                self.start()
                return

            # Check for stuck queue (warning only)
            with self.stats_lock:
                checked = self.stats['videos_checked']
                q_size = self.stats['queue_size']
            
            # If we have been running for a while (e.g., > 30s) and checked 0 videos
            if self.start_time and (datetime.now() - self.start_time).total_seconds() > 30:
                if checked == 0 and q_size == 0:
                    msg = "WARNING: Scraper might be stuck! 0 videos checked."
                    logging.warning(msg)
                    self._emit_update('status', {'warning': msg})
    
    def start(self, num_threads=None):
        """Start scraping."""
        if self.is_running:
            return False
        
        self.should_be_running = True
        self.is_running = True
        self.start_time = datetime.now()
        self.stats = {'total_leads': 0, 'videos_checked': 0, 'errors': 0, 'duplicates_skipped': 0, 'queue_size': 0}
        
        # Clear queue
        with self.video_queue.mutex:
            self.video_queue.queue.clear()
        
        num_producers = self.config.get('num_producer_threads', 3)
        num_consumers = self.config.get('num_consumer_threads', 20)
        
        self.threads = []
        
        # Start Producers
        for _ in range(num_producers):
            t = threading.Thread(target=self.producer_worker, daemon=True)
            t.start()
            self.threads.append(t)
            
        # Start Consumers
        for _ in range(num_consumers):
            t = threading.Thread(target=self.consumer_worker, daemon=True)
            t.start()
            self.threads.append(t)
            
        # Start health monitor
        threading.Thread(target=self._monitor_health, daemon=True).start()
        
        logging.info(f"Started {num_producers} producers and {num_consumers} consumers")
        self._emit_update('status', {'running': True, 'threads': num_consumers + num_producers})
        return True
    
    def stop(self):
        """Stop scraping."""
        self.should_be_running = False
        self.is_running = False
        logging.info("Stopping scraper...")
        time.sleep(1) 
        self.threads = []
        logging.info("Scraper stopped")
        self._emit_update('status', {'running': False})
    
    def get_stats(self):
        """Get current statistics."""
        with self.stats_lock:
            stats = self.stats.copy()
            if self.start_time:
                elapsed = (datetime.now() - self.start_time).total_seconds()
                stats['elapsed_seconds'] = int(elapsed)
            return stats
