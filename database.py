import sqlite3
import threading
import csv
import io
from datetime import datetime
from contextlib import contextmanager

class Database:
    def __init__(self, db_path="leads.db"):
        self.db_path = db_path
        self.local = threading.local()
        self._init_db()
    
    @contextmanager
    def get_connection(self):
        """Thread-safe database connection."""
        if not hasattr(self.local, 'conn'):
            self.local.conn = sqlite3.connect(self.db_path, check_same_thread=False)
            self.local.conn.row_factory = sqlite3.Row
        try:
            yield self.local.conn
        except Exception as e:
            self.local.conn.rollback()
            raise e
    
    def _init_db(self):
        """Initialize database schema."""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            
            # Leads table
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS leads (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    niche TEXT,
                    channel_name TEXT,
                    email TEXT,
                    subscribers INTEGER,
                    views INTEGER,
                    channel_url TEXT,
                    video_url TEXT,
                    instagram TEXT,
                    twitter TEXT,
                    linkedin TEXT,
                    upload_date TEXT,
                    found_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            ''')
            
            # Processed videos table
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS processed_videos (
                    video_id TEXT PRIMARY KEY,
                    processed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            ''')
            
            # Create indices
            cursor.execute('CREATE INDEX IF NOT EXISTS idx_video_id ON processed_videos(video_id)')
            cursor.execute('CREATE INDEX IF NOT EXISTS idx_email ON leads(email)')
            cursor.execute('CREATE INDEX IF NOT EXISTS idx_niche ON leads(niche)')
            
            conn.commit()
    
    def add_lead(self, lead_data):
        """Add a new lead to the database."""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('''
                INSERT INTO leads (
                    niche, channel_name, email, subscribers, views,
                    channel_url, video_url, instagram, twitter, linkedin, upload_date
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (
                lead_data.get('niche'),
                lead_data.get('channel_name'),
                lead_data.get('email'),
                lead_data.get('subscribers'),
                lead_data.get('views'),
                lead_data.get('channel_url'),
                lead_data.get('video_url'),
                lead_data.get('instagram', ''),
                lead_data.get('twitter', ''),
                lead_data.get('linkedin', ''),
                lead_data.get('upload_date')
            ))
            conn.commit()
            return cursor.lastrowid
    
    def is_video_processed(self, video_id):
        """Check if a video has been processed."""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('SELECT 1 FROM processed_videos WHERE video_id = ?', (video_id,))
            return cursor.fetchone() is not None
    
    def mark_video_processed(self, video_id):
        """Mark a video as processed."""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('INSERT OR IGNORE INTO processed_videos (video_id) VALUES (?)', (video_id,))
            conn.commit()
    
    def get_all_leads(self, limit=1000, offset=0):
        """Get all leads from database."""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('SELECT * FROM leads ORDER BY found_at DESC LIMIT ? OFFSET ?', (limit, offset))
            rows = cursor.fetchall()
            return [dict(row) for row in rows]
    
    def search_leads(self, query='', niche=None, min_subs=None, max_subs=None):
        """Advanced search with filters."""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            
            sql = "SELECT * FROM leads WHERE 1=1"
            params = []
            
            if query:
                sql += " AND (email LIKE ? OR channel_name LIKE ? OR niche LIKE ?)"
                params.extend([f'%{query}%', f'%{query}%', f'%{query}%'])
            
            if niche:
                sql += " AND niche = ?"
                params.append(niche)
            
            if min_subs is not None:
                sql += " AND subscribers >= ?"
                params.append(min_subs)
            
            if max_subs is not None:
                sql += " AND subscribers <= ?"
                params.append(max_subs)
            
            sql += " ORDER BY found_at DESC LIMIT 500"
            
            cursor.execute(sql, params)
            rows = cursor.fetchall()
            return [dict(row) for row in rows]
    
    def get_lead_count(self):
        """Get total number of leads."""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('SELECT COUNT(*) FROM leads')
            return cursor.fetchone()[0]
    
    def get_duplicate_emails(self):
        """Find duplicate emails."""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('''
                SELECT email, COUNT(*) as count 
                FROM leads 
                GROUP BY email 
                HAVING COUNT(*) > 1
            ''')
            rows = cursor.fetchall()
            return [dict(row) for row in rows]
    
    def is_duplicate_email(self, email):
        """Check if email already exists."""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('SELECT 1 FROM leads WHERE email = ? LIMIT 1', (email,))
            return cursor.fetchone() is not None
    
    def get_analytics(self):
        """Get analytics data."""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            
            # Leads per niche
            cursor.execute('''
                SELECT niche, COUNT(*) as count 
                FROM leads 
                GROUP BY niche 
                ORDER BY count DESC
            ''')
            by_niche = [dict(row) for row in cursor.fetchall()]
            
            # Leads over time (last 7 days)
            cursor.execute('''
                SELECT DATE(found_at) as date, COUNT(*) as count 
                FROM leads 
                WHERE found_at >= datetime('now', '-7 days')
                GROUP BY DATE(found_at)
                ORDER BY date
            ''')
            timeline = [dict(row) for row in cursor.fetchall()]
            
            return {
                'by_niche': by_niche,
                'timeline': timeline
            }
    
    def export_to_csv(self, filters=None):
        """Export leads to CSV format."""
        if filters:
            leads = self.search_leads(**filters)
        else:
            leads = self.get_all_leads(limit=10000)
        
        if not leads:
            return None
        
        output = io.StringIO()
        fieldnames = ['niche', 'channel_name', 'email', 'subscribers', 'views', 
                     'channel_url', 'video_url', 'instagram', 'twitter', 'linkedin', 
                     'upload_date', 'found_at']
        
        writer = csv.DictWriter(output, fieldnames=fieldnames)
        writer.writeheader()
        
        for lead in leads:
            writer.writerow({k: lead.get(k, '') for k in fieldnames})
        
        return output.getvalue()
    
    def clear_leads(self):
        """Clear all leads (for testing)."""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('DELETE FROM leads')
            conn.commit()
