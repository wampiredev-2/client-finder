# Client Finder Tool Usage

## Setup
1.  Ensure you have Python installed.
2.  Install `uv` if not already installed: `pip install uv`
3.  Initialize environment and install dependencies:
    ```bash
    uv venv
    uv pip install -r requirements.txt
    ```

## Usage
Run the script using `uv run`.

```bash
uv run python client_finder.py [OPTIONS]
```

### Options
- `--queries`: List of search terms (e.g., "finance" "gaming").
- `--booming`: Search in pre-defined booming niches (AI, Finance, Gaming, etc.).
- `--days`: Filter videos uploaded in the last N days (default: 30).
- `--limit`: Number of videos to check per query (default: 10).
- `--min-subs`: Minimum subscribers (default: 1000).
- `--max-subs`: Maximum subscribers (default: 500000).
- `--output`: Output CSV file (default: `leads.csv`).

### Examples
- **Search booming niches for small/mid-sized channels:**
  ```bash
  uv run python client_finder.py --booming --min-subs 1000 --max-subs 100000
  ```
- **Search specific niche with custom filters:**
  ```bash
  uv run python client_finder.py --queries "fitness coach" --days 7 --min-subs 500
  ```

## Output
Results are saved to `leads.csv`.
Columns:
- Niche
- Channel Name
- Email
- Subscribers
- Views
- Channel URL
- Video URL
- Upload Date
- Source
