import yt_dlp
import pandas as pd
import re
import argparse
import os
import sys
import traceback
from datetime import datetime, timedelta

def parse_date(date_str):
    """Parses YYYYMMDD string to datetime object."""
    if not date_str:
        return None
    try:
        return datetime.strptime(date_str, '%Y%m%d')
    except ValueError:
        return None

def search_videos(query, max_results=10):
    """
    Searches for videos on YouTube using yt-dlp.
    Returns a list of video dictionaries.
    """
    ydl_opts = {
        'quiet': True,
        'extract_flat': True,  # Don't download, just get metadata
        'force_generic_extractor': False,
        'default_search': 'ytsearch',
        'noplaylist': True,
        'extractor_args': {'youtube': {'player_client': ['default']}},
    }

    results = []
    search_query = f"ytsearch{max_results}:{query}"

    print(f"Searching for: {query}...")
    
    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        try:
            info = ydl.extract_info(search_query, download=False)
            if 'entries' in info:
                results = list(info['entries'])
        except Exception as e:
            print(f"Error during search: {e}")
            traceback.print_exc()
            
    return results

def get_video_details(video_url):
    """
    Fetches detailed info for a specific video to get the full description.
    'extract_flat' in search might not give full descriptions.
    """
    ydl_opts = {
        'quiet': True,
        'skip_download': True,
        'extractor_args': {'youtube': {'player_client': ['default']}},
    }
    
    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        try:
            info = ydl.extract_info(video_url, download=False)
            return info
        except Exception as e:
            print(f"Error getting details for {video_url}: {e}")
            return None

def extract_emails(text):
    """
    Finds emails in a text string using regex.
    """
    if not text:
        return []
    
    # Basic email regex
    email_pattern = r'[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}'
    emails = re.findall(email_pattern, text)
    return list(set(emails)) # Deduplicate

def main():
    parser = argparse.ArgumentParser(description="Find video editing clients on YouTube.")
    parser.add_argument("--queries", nargs='+', help="List of search queries (e.g. 'finance' 'ai')", default=[])
    parser.add_argument("--booming", action="store_true", help="Search in pre-defined booming niches")
    parser.add_argument("--days", type=int, default=30, help="Filter videos uploaded in the last N days")
    parser.add_argument("--limit", type=int, default=10, help="Number of videos to check per query")
    parser.add_argument("--min-subs", type=int, default=1000, help="Minimum subscribers (default: 1000)")
    parser.add_argument("--max-subs", type=int, default=500000, help="Maximum subscribers (default: 500k)")
    parser.add_argument("--output", default="leads.csv", help="Output CSV file")
    
    args = parser.parse_args()
    
    booming_niches = [
        "AI tools tutorial", "Finance tips", "Gaming video essays", 
        "YouTube Shorts strategy", "Business automation", "Vlog editing style",
        "Fitness transformation", "Tech reviews"
    ]

    queries = args.queries
    if args.booming:
        queries.extend(booming_niches)
    
    if not queries:
        queries = ["finance", "shorts editing", "business", "ai related"]
    
    # Remove duplicates
    queries = list(set(queries))

    cutoff_date = datetime.now() - timedelta(days=args.days)
    
    print(f"Searching for recent videos (last {args.days} days) in niches: {queries}")
    print(f"Targeting channels with {args.min_subs} - {args.max_subs} subscribers.")
    
    all_leads = []
    
    for query in queries:
        print(f"\n--- Processing Niche: {query} ---")
        # 1. Search for videos
        videos = search_videos(query, args.limit)
        print(f"Found {len(videos)} initial video results for '{query}'.")
        
        for i, video in enumerate(videos):
            upload_date_str = video.get('upload_date')
            upload_date = parse_date(upload_date_str)
            
            if upload_date and upload_date < cutoff_date:
                # Skip old videos
                continue
                
            url = video.get('url')
            if not url:
                video_id = video.get('id')
                if video_id:
                    url = f"https://www.youtube.com/watch?v={video_id}"
                else:
                    continue
                    
            print(f"Processing [{i+1}/{len(videos)}]: {video.get('title', 'Unknown')} (Uploaded: {upload_date_str})")
            
            details = get_video_details(url)
            if not details:
                continue
            
            # Extract metadata
            subs = details.get('channel_follower_count')
            views = details.get('view_count')
            description = details.get('description', '')
            uploader = details.get('uploader', 'Unknown')
            channel_url = details.get('channel_url', '')
            
            # Filter by subscribers
            if subs is not None:
                if not (args.min_subs <= subs <= args.max_subs):
                    print(f"  -> Skipped: {subs} subs (outside range {args.min_subs}-{args.max_subs})")
                    continue
            else:
                print("  -> Warning: Could not determine subscriber count. Including anyway.")

            emails = extract_emails(description)
            
            if emails:
                print(f"  -> Found emails: {emails} | Subs: {subs} | Views: {views}")
                for email in emails:
                    all_leads.append({
                        'Niche': query,
                        'Channel Name': uploader,
                        'Email': email,
                        'Subscribers': subs,
                        'Views': views,
                        'Channel URL': channel_url,
                        'Video URL': url,
                        'Upload Date': upload_date_str,
                        'Source': 'Video Description'
                    })
            else:
                print("  -> No emails found.")
            
    # 3. Save results
    if all_leads:
        df = pd.DataFrame(all_leads)
        # Append if file exists, else create
        if os.path.exists(args.output):
            # Check if header exists to avoid duplicate headers if appending to empty file? 
            # Pandas to_csv mode='a' with header=False is standard for appending.
            # But if we added new columns (Niche, Upload Date), we might have schema mismatch.
            # Let's just overwrite or handle gracefully. 
            # For now, let's just append.
            try:
                existing_df = pd.read_csv(args.output)
                if 'Niche' not in existing_df.columns:
                     # If schema changed, maybe better to save to a new file or force overwrite?
                     # Let's just append and let pandas handle it (might result in empty cols for old rows)
                     pass
                df.to_csv(args.output, mode='a', header=False, index=False)
            except:
                 df.to_csv(args.output, mode='a', header=False, index=False)
            
            print(f"Appended {len(all_leads)} leads to {args.output}")
        else:
            df.to_csv(args.output, index=False)
            print(f"Saved {len(all_leads)} leads to {args.output}")
    else:
        print("No new leads found.")

if __name__ == "__main__":
    main()
