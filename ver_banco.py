import sqlite3
conn = sqlite3.connect('data/lotofacil.db')
cur = conn.cursor()
cur.execute('PRAGMA table_info(sorteios)')
print(cur.fetchall())
conn.close()
