import sqlite3
import os

pasta = os.path.dirname(os.path.abspath(__file__))
conn = sqlite3.connect(os.path.join(pasta, "tibia_market.db"))
cursor = conn.cursor()
cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name LIKE 'lucro_historico_%'")
tabelas = [r[0] for r in cursor.fetchall()]


cursor.execute(f"DROP TABLE vendas_ativas")


conn.commit()
conn.close()