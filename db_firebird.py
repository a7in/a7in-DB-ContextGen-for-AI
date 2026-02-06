import fdb
import os
import platform

# Module registration info
DB_TITLE = "Firebird (2.5 / 3.0 / 4.0)"
DEFAULT_PORT = 3050

def _load_local_client():
    """Attempts to load local client library if present."""
    current_dir = os.path.dirname(os.path.abspath(__file__))
    lib_name = "fbclient.dll" if platform.system() == "Windows" else "libfbclient.so"
    lib_path = os.path.join(current_dir, lib_name)
    if os.path.exists(lib_path):
        try:
            fdb.load_api(lib_path)
        except:
            pass

_load_local_client()

def format_comment(raw_data):
    """Cleans text from line breaks and wraps in C-style comments."""
    if not raw_data:
        return ""
    text = raw_data if isinstance(raw_data, str) else raw_data.decode('utf-8')
    clean_text = " ".join(text.split())
    return f" /* {clean_text} */" if clean_text else ""

def check_connection(config):
    """Checks connection. Returns (True, version) or (False, error)."""
    try:
        conn = fdb.connect(host=config['host'], port=int(config['port']),
                           database=config['dbname'], user=config['user'],
                           password=config['password'], charset='UTF8')
        ver = conn.engine_version
        conn.close()
        return True, f"Firebird {ver}"
    except Exception as e:
        return False, str(e)

def get_structure(config):
    """Retrieves database structure: tables and columns."""
    conn = fdb.connect(host=config['host'], port=int(config['port']),
                       database=config['dbname'], user=config['user'],
                       password=config['password'], charset='UTF8')
    structure = {}
    cursor = conn.cursor()
    try:
        # Get tables
        cursor.execute("SELECT RDB$RELATION_NAME, RDB$DESCRIPTION FROM RDB$RELATIONS WHERE RDB$SYSTEM_FLAG = 0 AND RDB$VIEW_BLR IS NULL")
        for row in cursor.fetchall():
            t_name = row[0].strip()
            structure[t_name] = {'comment': format_comment(row[1]), 'columns': []}

        # Get columns with PK info
        sql_cols = """
            SELECT rf.RDB$RELATION_NAME, rf.RDB$FIELD_NAME, f.RDB$FIELD_TYPE, f.RDB$FIELD_LENGTH,
                   rf.RDB$NULL_FLAG, rf.RDB$DESCRIPTION,
                   (SELECT 1 FROM RDB$RELATION_CONSTRAINTS rc 
                    JOIN RDB$INDEX_SEGMENTS iseg ON rc.RDB$INDEX_NAME = iseg.RDB$INDEX_NAME
                    WHERE rc.RDB$RELATION_NAME = rf.RDB$RELATION_NAME AND iseg.RDB$FIELD_NAME = rf.RDB$FIELD_NAME
                    AND rc.RDB$CONSTRAINT_TYPE = 'PRIMARY KEY') as IS_PK
            FROM RDB$RELATION_FIELDS rf
            JOIN RDB$FIELDS f ON rf.RDB$FIELD_SOURCE = f.RDB$FIELD_NAME
            WHERE rf.RDB$SYSTEM_FLAG = 0 ORDER BY rf.RDB$FIELD_POSITION
        """
        cursor.execute(sql_cols)
        type_map = {7:'SMALLINT', 8:'INTEGER', 10:'FLOAT', 12:'DATE', 13:'TIME', 14:'CHAR', 16:'BIGINT', 27:'DOUBLE', 35:'TIMESTAMP', 37:'VARCHAR', 261:'BLOB'}
        
        for c in cursor.fetchall():
            t_name = c[0].strip()
            if t_name in structure:
                flags = []
                if c[6] == 1: flags.append('PK')
                if c[4] == 1: flags.append('NOT NULL')
                structure[t_name]['columns'].append({
                    'name': c[1].strip(), 'type': type_map.get(c[2], 'UNKNOWN'),
                    'flags': flags, 'comment': format_comment(c[5])
                })
    finally:
        conn.close()
    return structure