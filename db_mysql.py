import pymysql

# Module registration info
DB_TITLE = "MySQL (5.7 / 8.0)"
DEFAULT_PORT = 3306

def format_comment(text):
    """Cleans text from line breaks and wraps in C-style comments."""
    if not text:
        return ""
    clean_text = " ".join(text.split())
    return f" /* {clean_text} */" if clean_text else ""

def check_connection(config):
    """Checks connection. Returns (True, version) or (False, error)."""
    try:
        conn = pymysql.connect(
            host=config['host'],
            port=int(config['port']),
            user=config['user'],
            password=config['password'],
            database=config['dbname'],
            connect_timeout=5
        )
        with conn.cursor() as cursor:
            cursor.execute("SELECT VERSION()")
            ver = cursor.fetchone()[0]
        conn.close()
        return True, f"MySQL {ver}"
    except Exception as e:
        return False, str(e)

def get_structure(config):
    """Retrieves database structure using information_schema."""
    conn = pymysql.connect(
        host=config['host'], 
        port=int(config['port']), 
        user=config['user'],
        password=config['password'], 
        database=config['dbname'], 
        cursorclass=pymysql.cursors.DictCursor
    )
    structure = {}
    try:
        with conn.cursor() as cursor:
            # Get table comments
            cursor.execute("""
                SELECT TABLE_NAME, TABLE_COMMENT 
                FROM information_schema.TABLES 
                WHERE TABLE_SCHEMA = %s
            """, (config['dbname'],))
            
            for t in cursor.fetchall():
                structure[t['TABLE_NAME']] = {
                    'comment': format_comment(t['TABLE_COMMENT']), 
                    'columns': []
                }
            
            # Get column details
            cursor.execute("""
                SELECT COLUMN_NAME, COLUMN_TYPE, IS_NULLABLE, COLUMN_KEY, COLUMN_COMMENT, TABLE_NAME 
                FROM information_schema.COLUMNS 
                WHERE TABLE_SCHEMA = %s
                ORDER BY TABLE_NAME, ORDINAL_POSITION
            """, (config['dbname'],))
            
            for c in cursor.fetchall():
                t_name = c['TABLE_NAME']
                if t_name in structure:
                    flags = []
                    if c['COLUMN_KEY'] == 'PRI': flags.append('PK')
                    if c['IS_NULLABLE'] == 'NO': flags.append('NOT NULL')
                    
                    structure[t_name]['columns'].append({
                        'name': c['COLUMN_NAME'], 
                        'type': c['COLUMN_TYPE'], 
                        'flags': flags, 
                        'comment': format_comment(c['COLUMN_COMMENT'])
                    })
    finally:
        conn.close()
    return structure