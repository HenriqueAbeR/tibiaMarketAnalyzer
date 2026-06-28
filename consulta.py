import sqlite3
import os

pasta = os.path.dirname(os.path.abspath(__file__))
conn = sqlite3.connect(os.path.join(pasta, "tibia_market.db"))
cursor = conn.cursor()

cursor.execute("SELECT SUM(total) FROM vendas_ativas")
resultado = cursor.fetchone()
print(resultado[0])

# cursor.execute("SELECT SUM(total) FROM historico_vendas_ombra WHERE status='sold'")
# resultado_vendas = cursor.fetchone()[0]
# print(resultado_vendas)


conn.close()





