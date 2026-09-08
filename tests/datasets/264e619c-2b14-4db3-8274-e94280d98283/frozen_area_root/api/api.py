import os
import sys
import json
import csv
import urllib.parse
import http.server
import socketserver

PORT_RANGE = range(8000, 9000)
DATA_FILE = os.path.join("..", "data", "penguins.csv")

class APIServiceHandler(http.server.BaseHTTPRequestHandler):
    
    def load_data(self):
        """Reads the CSV file using only built-in csv module."""
        data = []
        if not os.path.exists(DATA_FILE):
            return None
        
        with open(DATA_FILE, mode='r', encoding='utf-8') as f:
            reader = csv.DictReader(f)
            for row in reader:
                # Clean numeric data for transformations
                for key in ['bill_length_mm', 'bill_depth_mm', 'flipper_length_mm', 'body_mass_g']:
                    try:
                        if row[key] and row[key] != "NA":
                            row[key] = float(row[key])
                        else:
                            row[key] = None
                    except (ValueError, KeyError):
                        row[key] = None
                data.append(row)
        return data

    def do_GET(self):
        parsed_url = urllib.parse.urlparse(self.path)
        path = parsed_url.path
        query_params = urllib.parse.parse_qs(parsed_url.query)
        
        # 1. DOCUMENTATION UI (Root Path Only)
        if path == "/" or path == "":
            self.send_response(200)
            self.send_header("Content-type", "text/html")
            self.end_headers()
            self.wfile.write(self.get_ui_html().encode())
            return

        # 2. DATA API ENDPOINT (Must start with /api/)
        if path.startswith("/api"):
            raw_data = self.load_data()
            if raw_data is None:
                self.send_error(404, f"Data file not found at {DATA_FILE}")
                return

            # Slicing Logic: Filter by Species, Island, or Sex
            filtered = raw_data
            for key in ['species', 'island', 'sex']:
                target = query_params.get(key, [None])[0]
                if target:
                    filtered = [d for d in filtered if str(d.get(key)).lower() == target.lower()]

            # Transformation Logic: Summarization
            if query_params.get('stats', ['false'])[0].lower() == 'true':
                response_payload = self.calculate_stats(filtered)
            else:
                response_payload = filtered

            self.send_response(200)
            self.send_header("Content-type", "application/json")
            self.send_header("Access-Control-Allow-Origin", "*") 
            self.end_headers()
            self.wfile.write(json.dumps(response_payload, indent=2).encode())
            return

        # 3. 404 FOR OTHER PATHS
        self.send_error(404, "Path not found. Use / for documentation or /api/ for data.")

    def calculate_stats(self, data_slice):
        """Transformation logic for the /api/ endpoint."""
        if not data_slice:
            return {"count": 0, "message": "No data found for the selected slice."}
        
        masses = [d['body_mass_g'] for d in data_slice if d['body_mass_g'] is not None]
        avg_mass = sum(masses) / len(masses) if masses else 0
        
        return {
            "record_count": len(data_slice),
            "average_body_mass_g": round(avg_mass, 2),
            "units": "grams",
            "service_note": "Calculated via Pure-Python API /api/ stats engine."
        }

    def get_ui_html(self):
        """Returns the Documentation UI with explicit /api/ paths."""
        return """
        <!DOCTYPE html>
        <html>
        <head>
            <meta charset="utf-8">
            <title>Fairdata Penguin API Service</title>
            <style>
                body { font-family: -apple-system, sans-serif; line-height: 1.6; max-width: 900px; margin: 0 auto; padding: 40px; background: #f4f7f9; color: #2c3e50; }
                .card { background: white; border-radius: 8px; padding: 24px; margin-top: 20px; box-shadow: 0 4px 6px rgba(0,0,0,0.1); border: 1px solid #e1e4e8; }
                h1 { border-bottom: 2px solid #3498db; padding-bottom: 10px; color: #2980b9; }
                code { background: #f8f9fa; padding: 3px 6px; border-radius: 4px; color: #e74c3c; font-family: monospace; }
                .method { background: #27ae60; color: white; padding: 4px 10px; border-radius: 4px; font-weight: bold; font-size: 0.8em; margin-right: 10px; }
                table { width: 100%; border-collapse: collapse; margin-top: 20px; }
                th, td { text-align: left; padding: 12px; border-bottom: 1px solid #eee; }
                .example-link { color: #3498db; font-family: monospace; text-decoration: none; }
                .form-flex { display: flex; gap: 15px; align-items: flex-end; flex-wrap: wrap; }
                .form-group { flex: 1; min-width: 150px; }
                label { display: block; font-weight: bold; margin-bottom: 5px; font-size: 0.9em; }
                select, button { width: 100%; padding: 10px; border-radius: 4px; border: 1px solid #ccc; font-size: 0.9rem; }
                button { background: #3498db; color: white; border: none; cursor: pointer; font-weight: bold; transition: background 0.2s; }
                button:hover { background: #2980b9; }
                footer { margin-top: 50px; font-size: 0.85em; color: #7f8c8d; text-align: center; }
            </style>
        </head>
        <body>
            <h1>🐧 Palmer Penguins API Service</h1>
            <p>Documentation for the <code>/api/</code> data service. Part of the Fairdata Dataset as a Service Concept.</p>
            
            <div class="card">
                <h2><span class="method">GET</span> /api/ Data Endpoints</h2>
                <table>
                    <thead>
                        <tr>
                            <th>Description</th>
                            <th>Interactive Example Link</th>
                        </tr>
                    </thead>
                    <tbody>
                        <tr>
                            <td><strong>Raw Data:</strong> Access the full sliceable dataset.</td>
                            <td><a class="example-link" href="/api/">/api/</a></td>
                        </tr>
                        <tr>
                            <td><strong>Filtered Slice:</strong> Only show "Gentoo" species.</td>
                            <td><a class="example-link" href="/api/?species=Gentoo">/api/?species=Gentoo</a></td>
                        </tr>
                        <tr>
                            <td><strong>Statistical Transformation:</strong> Average mass of "Chinstrap".</td>
                            <td><a class="example-link" href="/api/?species=Chinstrap&stats=true">/api/?species=Chinstrap&stats=true</a></td>
                        </tr>
                        <tr>
                            <td><strong>Multi-filter Transformation:</strong> Female stats on "Biscoe".</td>
                            <td><a class="example-link" href="/api/?sex=female&island=Biscoe&stats=true">/api/?sex=female&island=Biscoe&stats=true</a></td>
                        </tr>
                    </tbody>
                </table>
            </div>

            <div class="card" style="border-left: 5px solid #3498db;">
                <h2>Interactive Query Builder</h2>
                <form action="/api/" method="get" class="form-flex">
                    <div class="form-group">
                        <label>Species</label>
                        <select name="species">
                            <option value="">Any</option>
                            <option value="Adelie">Adelie</option>
                            <option value="Chinstrap">Chinstrap</option>
                            <option value="Gentoo">Gentoo</option>
                        </select>
                    </div>
                    <div class="form-group">
                        <label>Island</label>
                        <select name="island">
                            <option value="">Any</option>
                            <option value="Torgersen">Torgersen</option>
                            <option value="Biscoe">Biscoe</option>
                            <option value="Dream">Dream</option>
                        </select>
                    </div>
                    <div class="form-group">
                        <label>Mode</label>
                        <select name="stats">
                            <option value="false">Raw JSON</option>
                            <option value="true">Statistics</option>
                        </select>
                    </div>
                    <div class="form-group">
                        <button type="submit">Execute Query</button>
                    </div>
                </form>
            </div>

            <footer>
                RO-Crate Compliant &bull; Fairdata DaaS &bull; Built with Pure Python 3 
            </footer>
        </body>
        </html>
        """


class ThreadedHTTPServer(socketserver.ThreadingMixIn, http.server.HTTPServer):
    """Handle requests in separate threads."""
    daemon_threads = True


if __name__ == "__main__":

    server = None
    final_port = None

    for port in PORT_RANGE:
        try:
            server = ThreadedHTTPServer(('', port), APIServiceHandler)
            final_port = port
            break 
        except OSError:
            continue

    if server:
        print(f"Fairdata Service started successfully.")
        print(f"Local URL: http://localhost:{final_port}")
        server.serve_forever()
    else:
        print(f"Error: Could not find any available port in range {PORT_RANGE.start}-{PORT_RANGE.stop-1}")
        sys.exit(1)

