import sqlite3
import json
from http.server import HTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs
from datetime import datetime, timedelta
import os

DB_FILE = 'pet_grooming.db'

VALID_SIZES = {'小型', '中型', '大型', '超大型'}
VALID_SERVICE_TYPES = {'洗澡', '修毛', '美甲', '全套护理', '特殊造型'}

def init_db():
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    
    c.execute('''
        CREATE TABLE IF NOT EXISTS owners (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            phone TEXT NOT NULL UNIQUE
        )
    ''')
    
    c.execute('''
        CREATE TABLE IF NOT EXISTS pets (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            breed TEXT NOT NULL,
            size TEXT NOT NULL,
            owner_id INTEGER NOT NULL,
            FOREIGN KEY (owner_id) REFERENCES owners (id)
        )
    ''')
    
    c.execute('''
        CREATE TABLE IF NOT EXISTS services (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            pet_id INTEGER NOT NULL,
            date TEXT NOT NULL,
            service_type TEXT NOT NULL,
            duration INTEGER NOT NULL,
            fee INTEGER NOT NULL,
            groomer TEXT NOT NULL,
            notes TEXT,
            FOREIGN KEY (pet_id) REFERENCES pets (id)
        )
    ''')
    
    conn.commit()
    conn.close()

class Handler(BaseHTTPRequestHandler):
    def send_json(self, data, status=200):
        self.send_response(status)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Access-Control-Allow-Methods', 'GET, POST, PUT, DELETE, OPTIONS')
        self.send_header('Access-Control-Allow-Headers', 'Content-Type')
        self.end_headers()
        self.wfile.write(json.dumps(data, ensure_ascii=False).encode('utf-8'))
    
    def do_OPTIONS(self):
        self.send_response(200)
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Access-Control-Allow-Methods', 'GET, POST, PUT, DELETE, OPTIONS')
        self.send_header('Access-Control-Allow-Headers', 'Content-Type')
        self.end_headers()
    
    def do_GET(self):
        parsed = urlparse(self.path)
        path = parsed.path
        params = parse_qs(parsed.query)
        
        try:
            if path == '/':
                self.serve_file('index.html', 'text/html')
            elif path == '/app.js':
                self.serve_file('app.js', 'application/javascript')
            elif path == '/api/owners':
                self.get_owners()
            elif path == '/api/pets':
                self.get_pets(params)
            elif path == '/api/services':
                self.get_services(params)
            elif path == '/api/reminders':
                self.get_reminders()
            elif path == '/api/stats':
                self.get_stats(params)
            else:
                self.send_json({'error': 'Not found'}, 404)
        except Exception as e:
            self.send_json({'error': str(e)}, 500)
    
    def serve_file(self, filename, content_type):
        if os.path.exists(filename):
            with open(filename, 'r', encoding='utf-8') as f:
                content = f.read()
            self.send_response(200)
            self.send_header('Content-Type', content_type + '; charset=utf-8')
            self.end_headers()
            self.wfile.write(content.encode('utf-8'))
        else:
            self.send_response(404)
            self.end_headers()
    
    def get_owners(self):
        conn = sqlite3.connect(DB_FILE)
        conn.row_factory = sqlite3.Row
        c = conn.cursor()
        c.execute('SELECT * FROM owners ORDER BY name')
        owners = [dict(row) for row in c.fetchall()]
        conn.close()
        self.send_json(owners)
    
    def get_pets(self, params):
        conn = sqlite3.connect(DB_FILE)
        conn.row_factory = sqlite3.Row
        c = conn.cursor()
        
        owner_id = params.get('owner_id', [None])[0]
        if owner_id:
            c.execute('''
                SELECT pets.*, owners.name as owner_name,
                       MAX(services.date) as last_visit
                FROM pets JOIN owners ON pets.owner_id = owners.id
                LEFT JOIN services ON pets.id = services.pet_id
                WHERE pets.owner_id = ?
                GROUP BY pets.id
                ORDER BY pets.name
            ''', (owner_id,))
        else:
            c.execute('''
                SELECT pets.*, owners.name as owner_name,
                       MAX(services.date) as last_visit
                FROM pets JOIN owners ON pets.owner_id = owners.id
                LEFT JOIN services ON pets.id = services.pet_id
                GROUP BY pets.id
                ORDER BY pets.name
            ''')
        
        pets = []
        cutoff_date = (datetime.now() - timedelta(days=45)).strftime('%Y-%m-%d')
        for row in c.fetchall():
            pet = dict(row)
            if pet['last_visit'] is None:
                pet['needs_reminder'] = True
                pet['reminder_status'] = '从未到店'
            elif pet['last_visit'] < cutoff_date:
                days = (datetime.now() - datetime.strptime(pet['last_visit'], '%Y-%m-%d')).days
                pet['needs_reminder'] = True
                pet['reminder_status'] = f'{days}天未到店'
            else:
                pet['needs_reminder'] = False
                pet['reminder_status'] = None
            pets.append(pet)
        conn.close()
        self.send_json(pets)
    
    def get_services(self, params):
        conn = sqlite3.connect(DB_FILE)
        conn.row_factory = sqlite3.Row
        c = conn.cursor()
        
        pet_id = params.get('pet_id', [None])[0]
        if pet_id:
            c.execute('''
                SELECT services.*, pets.name as pet_name, owners.name as owner_name
                FROM services 
                JOIN pets ON services.pet_id = pets.id
                JOIN owners ON pets.owner_id = owners.id
                WHERE services.pet_id = ?
                ORDER BY services.date DESC
            ''', (pet_id,))
        else:
            c.execute('''
                SELECT services.*, pets.name as pet_name, owners.name as owner_name
                FROM services 
                JOIN pets ON services.pet_id = pets.id
                JOIN owners ON pets.owner_id = owners.id
                ORDER BY services.date DESC
            ''')
        
        services = [dict(row) for row in c.fetchall()]
        conn.close()
        self.send_json(services)
    
    def get_reminders(self):
        conn = sqlite3.connect(DB_FILE)
        conn.row_factory = sqlite3.Row
        c = conn.cursor()
        
        c.execute('''
            SELECT pets.id as pet_id, pets.name as pet_name, pets.breed, pets.size,
                   owners.name as owner_name, owners.phone,
                   MAX(services.date) as last_visit
            FROM pets
            JOIN owners ON pets.owner_id = owners.id
            LEFT JOIN services ON pets.id = services.pet_id
            GROUP BY pets.id
        ''')
        
        cutoff_date = (datetime.now() - timedelta(days=45)).strftime('%Y-%m-%d')
        reminders = []
        for row in c.fetchall():
            r = dict(row)
            if r['last_visit'] is None:
                r['needs_reminder'] = True
                r['reminder_status'] = '从未到店'
                r['days_since'] = None
            elif r['last_visit'] < cutoff_date:
                days = (datetime.now() - datetime.strptime(r['last_visit'], '%Y-%m-%d')).days
                r['needs_reminder'] = True
                r['reminder_status'] = f'{days}天未到店'
                r['days_since'] = days
            else:
                continue
            reminders.append(r)
        
        reminders.sort(key=lambda x: x['days_since'] if x['days_since'] is not None else float('inf'), reverse=True)
        conn.close()
        self.send_json(reminders)
    
    def get_stats(self, params):
        groomer = params.get('groomer', [''])[0]
        month = params.get('month', [datetime.now().strftime('%Y-%m')])[0]
        
        conn = sqlite3.connect(DB_FILE)
        conn.row_factory = sqlite3.Row
        c = conn.cursor()
        
        c.execute('''
            SELECT 
                COUNT(*) as service_count,
                SUM(fee) as total_income,
                SUM(duration) as total_duration
            FROM services
            WHERE groomer = ? AND strftime('%Y-%m', date) = ?
        ''', (groomer, month))
        
        row = c.fetchone()
        stats = dict(row) if row else {'service_count': 0, 'total_income': 0, 'total_duration': 0}
        
        conn.close()
        self.send_json(stats)
    
    def do_POST(self):
        parsed = urlparse(self.path)
        path = parsed.path
        
        content_length = int(self.headers.get('Content-Length', 0))
        body = self.rfile.read(content_length).decode('utf-8')
        data = json.loads(body) if body else {}
        
        try:
            if path == '/api/owners':
                self.create_owner(data)
            elif path == '/api/pets':
                self.create_pet(data)
            elif path == '/api/services':
                self.create_service(data)
            else:
                self.send_json({'error': 'Not found'}, 404)
        except Exception as e:
            self.send_json({'error': str(e)}, 500)
    
    def create_owner(self, data):
        conn = sqlite3.connect(DB_FILE)
        c = conn.cursor()
        c.execute('INSERT INTO owners (name, phone) VALUES (?, ?)',
                  (data['name'], data['phone']))
        owner_id = c.lastrowid
        conn.commit()
        conn.close()
        self.send_json({'id': owner_id, 'name': data['name'], 'phone': data['phone']})
    
    def create_pet(self, data):
        size = data.get('size', '')
        if size not in VALID_SIZES:
            self.send_json({'error': f'体型必须是: {", ".join(VALID_SIZES)}'}, 400)
            return
        conn = sqlite3.connect(DB_FILE)
        c = conn.cursor()
        c.execute('INSERT INTO pets (name, breed, size, owner_id) VALUES (?, ?, ?, ?)',
                  (data['name'], data['breed'], size, data['owner_id']))
        pet_id = c.lastrowid
        conn.commit()
        conn.close()
        self.send_json({'id': pet_id})
    
    def create_service(self, data):
        service_type = data.get('service_type', '')
        if service_type not in VALID_SERVICE_TYPES:
            self.send_json({'error': f'服务类型必须是: {", ".join(VALID_SERVICE_TYPES)}'}, 400)
            return
        fee = data.get('fee')
        if not isinstance(fee, int) or fee < 0:
            self.send_json({'error': '收费必须是非负整数'}, 400)
            return
        conn = sqlite3.connect(DB_FILE)
        c = conn.cursor()
        c.execute('''
            INSERT INTO services (pet_id, date, service_type, duration, fee, groomer, notes)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        ''', (data['pet_id'], data['date'], service_type,
              data['duration'], fee, data['groomer'], data.get('notes', '')))
        service_id = c.lastrowid
        conn.commit()
        conn.close()
        self.send_json({'id': service_id})

if __name__ == '__main__':
    init_db()
    server = HTTPServer(('localhost', 3847), Handler)
    print('Server running at http://localhost:3847')
    server.serve_forever()
