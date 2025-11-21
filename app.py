from flask import Flask, render_template, jsonify, request, Response
from flask_socketio import SocketIO, emit
from flask_cors import CORS
from scraper_engine import ScraperEngine
from database import Database
import threading

app = Flask(__name__)
app.config['SECRET_KEY'] = 'your-secret-key'
CORS(app)
socketio = SocketIO(app, cors_allowed_origins="*")

# Global instances
scraper = None
db = Database()

def scraper_callback(event, data):
    """Callback for scraper updates to broadcast to clients."""
    socketio.emit(event, data)

@app.route('/')
def index():
    """Serve the main dashboard."""
    return render_template('index.html')

@app.route('/api/start', methods=['POST'])
def start_scraper():
    """Start the scraper."""
    global scraper
    
    data = request.json or {}
    threads = data.get('threads', 5)
    
    if scraper and scraper.is_running:
        return jsonify({'success': False, 'message': 'Already running'})
    
    scraper = ScraperEngine(callback=scraper_callback)
    success = scraper.start(num_threads=threads)
    
    return jsonify({'success': success, 'message': 'Scraper started' if success else 'Failed to start'})

@app.route('/api/stop', methods=['POST'])
def stop_scraper():
    """Stop the scraper."""
    global scraper
    
    if not scraper or not scraper.is_running:
        return jsonify({'success': False, 'message': 'Not running'})
    
    scraper.stop()
    return jsonify({'success': True, 'message': 'Scraper stopped'})

@app.route('/api/status', methods=['GET'])
def get_status():
    """Get current status."""
    if scraper and scraper.is_running:
        stats = scraper.get_stats()
        return jsonify({
            'running': True,
            'stats': stats,
            'total_leads_db': db.get_lead_count(),
            'config': scraper.config
        })
    else:
        return jsonify({
            'running': False,
            'total_leads_db': db.get_lead_count()
        })

@app.route('/api/leads', methods=['GET'])
def get_leads():
    """Get all leads."""
    limit = request.args.get('limit', 100, type=int)
    leads = db.get_all_leads(limit=limit)
    return jsonify(leads)

@app.route('/api/search', methods=['GET'])
def search_leads():
    """Advanced search."""
    query = request.args.get('query', '')
    niche = request.args.get('niche')
    min_subs = request.args.get('min_subs', type=int)
    max_subs = request.args.get('max_subs', type=int)
    
    results = db.search_leads(query=query, niche=niche, min_subs=min_subs, max_subs=max_subs)
    return jsonify(results)

@app.route('/api/export', methods=['GET'])
def export_leads():
    """Export leads to CSV."""
    csv_data = db.export_to_csv()
    
    if not csv_data:
        return jsonify({'error': 'No leads to export'}), 404
    
    return Response(
        csv_data,
        mimetype='text/csv',
        headers={'Content-Disposition': 'attachment; filename=leads_export.csv'}
    )

@app.route('/api/analytics', methods=['GET'])
def get_analytics():
    """Get analytics data."""
    analytics = db.get_analytics()
    return jsonify(analytics)

@app.route('/api/settings', methods=['GET'])
def get_settings():
    """Get current settings."""
    if scraper:
        return jsonify({
            'config': scraper.config,
            'niches': scraper.niches
        })
    return jsonify({'error': 'Scraper not initialized'}), 404

@app.route('/api/settings', methods=['POST'])
def update_settings():
    """Update settings."""
    global scraper
    
    if not scraper:
        scraper = ScraperEngine(callback=scraper_callback)
    
    data = request.json or {}
    
    if 'config' in data:
        scraper.update_config(data['config'])
    
    return jsonify({'success': True, 'message': 'Settings updated'})

@app.route('/api/niches', methods=['GET'])
def get_niches():
    """Get all niches."""
    if scraper:
        return jsonify(scraper.niches)
    return jsonify([])

@app.route('/api/niches', methods=['POST'])
def add_niche():
    """Add a new niche."""
    global scraper
    
    if not scraper:
        scraper = ScraperEngine(callback=scraper_callback)
    
    data = request.json or {}
    niche = data.get('niche')
    
    if not niche:
        return jsonify({'success': False, 'message': 'Niche required'}), 400
    
    success = scraper.add_niche(niche)
    return jsonify({'success': success, 'message': 'Niche added' if success else 'Niche already exists'})

@app.route('/api/niches/bulk', methods=['POST'])
def bulk_add_niches():
    """Add multiple niches at once."""
    global scraper
    
    if not scraper:
        scraper = ScraperEngine(callback=scraper_callback)
    
    data = request.json or {}
    niches_text = data.get('niches', '')
    
    # Split by newlines or commas
    import re
    niches = re.split(r'[,\n]+', niches_text)
    niches = [n.strip() for n in niches if n.strip()]
    
    added = 0
    for niche in niches:
        if scraper.add_niche(niche):
            added += 1
    
    return jsonify({
        'success': True, 
        'message': f'Added {added} new niches',
        'total': len(niches),
        'added': added
    })


@app.route('/api/niches/<niche>', methods=['DELETE'])
def delete_niche(niche):
    """Remove a niche."""
    if scraper:
        success = scraper.remove_niche(niche)
        return jsonify({'success': success, 'message': 'Niche removed' if success else 'Niche not found'})
    return jsonify({'success': False, 'message': 'Scraper not initialized'}), 404

@app.route('/api/duplicates', methods=['GET'])
def get_duplicates():
    """Get duplicate emails."""
    duplicates = db.get_duplicate_emails()
    return jsonify(duplicates)

@socketio.on('connect')
def handle_connect():
    """Handle client connection."""
    print('Client connected')
    emit('connected', {'message': 'Connected to server'})

@socketio.on('disconnect')
def handle_disconnect():
    """Handle client disconnection."""
    print('Client disconnected')

if __name__ == '__main__':
    print("Starting web server at http://localhost:5000")
    socketio.run(app, debug=False, host='0.0.0.0', port=5000, allow_unsafe_werkzeug=True, use_reloader=False)
