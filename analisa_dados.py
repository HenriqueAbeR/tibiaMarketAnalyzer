import pandas as pd
import sqlite3
import os

pasta = os.path.dirname(os.path.abspath(__file__))
conn = sqlite3.connect(os.path.join(pasta, "tibia_market.db"))
conn_output = sqlite3.connect(os.path.join(pasta,"dados_processados.db"))
cur = conn.cursor()
cur.execute("SELECT name FROM sqlite_master WHERE type='table' AND name LIKE 'historico_vendas_%'")
tabelas_vendas = [r[0] for r in cur.fetchall()]
cur.execute("SELECT name FROM sqlite_master WHERE type='table' AND name LIKE 'historico_compras_%'")
tabelas_compras = [r[0] for r in cur.fetchall()]
lucro_por_mundo = {}
dfs_todos = []

for t_vendas in tabelas_vendas:
    mundo = t_vendas.replace("historico_vendas_", "")
    t_compras = f"historico_compras_{mundo}"
    df_vendas = pd.read_sql(f"SELECT * FROM {t_vendas}", conn)
    df_compras = pd.read_sql(f"SELECT * FROM {t_compras}", conn)

    # Soma do total $ compradas/ quantidades compradas 

    compras = df_compras[df_compras["status"] == "bought"]
    taxa_compras = df_compras.groupby("nome")[["total"]].sum() * 0.02
    qtd_compras = compras.groupby("nome")[["quantidade"]].sum()
    soma_compras = compras.groupby("nome")[["total"]].sum()
    preco_medio_compra = soma_compras["total"]/qtd_compras["quantidade"]

    # Soma do total $ vendidas / quantidades vendidas
    
    vendas = df_vendas[df_vendas["status"] == "sold"]
    taxa_vendas = df_vendas.groupby("nome")[["total"]].sum() * 0.02
    qtd_vendas = vendas.groupby("nome")[["quantidade"]].sum()
    soma_vendas = vendas.groupby("nome")[["total"]].sum()
    preco_medio_venda = soma_vendas["total"]/qtd_vendas["quantidade"]
    taxa_total = taxa_compras["total"] + taxa_vendas["total"]
    lucro_item =(preco_medio_venda - preco_medio_compra) * qtd_vendas["quantidade"] - taxa_total

    df_lucro = pd.DataFrame({
        "nome": lucro_item.index,
        "lucro": lucro_item.values,
        "preco_medio_compra": preco_medio_compra.reindex(lucro_item.index).values,
        "preco_medio_venda": preco_medio_venda.reindex(lucro_item.index).values,
        "taxa_total": taxa_total.reindex(lucro_item.index).values
    })
    df_lucro = df_lucro.dropna()
    df_lucro["lucro"] = df_lucro["lucro"].round(0).astype(int)
    df_lucro["preco_medio_compra"] = df_lucro["preco_medio_compra"].round(0).astype(int)
    df_lucro["preco_medio_venda"] = df_lucro["preco_medio_venda"].round(0).astype(int)
    df_lucro["taxa_total"] = df_lucro["taxa_total"].round(0).astype(int)
    lucro_por_mundo[mundo] = df_lucro["lucro"].sum()
    dfs_todos.append(df_lucro.copy())
    total_row = pd.DataFrame([{"nome": "TOTAL", "lucro": df_lucro["lucro"].sum()}])
    df_lucro = pd.concat([df_lucro, total_row], ignore_index=True)
    lucro_por_mundo[mundo] = df_lucro["lucro"].sum() / 2
    df_lucro.to_sql(f"lucro_{mundo}", conn_output, if_exists="replace", index=False)


df_todos = pd.concat(dfs_todos, ignore_index=True)
df_lucro_total_item = df_todos.groupby("nome").agg(
    lucro            = ("lucro", "sum"),
    precom_compra    = ("preco_medio_compra", "mean"),
    precom_venda     = ("preco_medio_venda", "mean"),
    taxa_total_geral = ("taxa_total", "sum")
).reset_index()
df_lucro_total_item["precom_compra"] = df_lucro_total_item["precom_compra"].round(0).astype(int)
df_lucro_total_item["precom_venda"] = df_lucro_total_item["precom_venda"].round(0).astype(int)
df_lucro_total_item = df_lucro_total_item.sort_values("lucro", ascending=False)
total_row = pd.DataFrame([{"nome": "TOTAL", "lucro": df_lucro_total_item["lucro"].sum()}])
df_lucro_total_item = pd.concat([df_lucro_total_item, total_row], ignore_index=True)
df_lucro_total_item.to_sql("lucro_total_por_item", conn_output, if_exists="replace", index=False)
df_totais = pd.DataFrame([
    {"mundo": m, "lucro_total": l} 
    for m, l in lucro_por_mundo.items()
])
total_row = pd.DataFrame([{"mundo": "TOTAL", "lucro_total": df_totais["lucro_total"].sum()}])
df_totais = pd.concat([df_totais, total_row], ignore_index=True)
df_totais.to_sql("lucro_por_mundo", conn_output, if_exists="replace", index=False)

conn_output.close()
conn.close()
