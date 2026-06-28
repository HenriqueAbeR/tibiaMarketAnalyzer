import pandas as pd
import sqlite3
import os

pasta = os.path.dirname(os.path.abspath(__file__))
conn = sqlite3.connect(os.path.join(pasta, "tibia_market.db"))
conn_output = sqlite3.connect(os.path.join(pasta,"dados_processados.db"))
cur = conn.cursor()
cur.execute("SELECT name FROM sqlite_master WHERE type='table' AND name LIKE 'historico_compras_%'")
tabelas_compras = [r[0] for r in cur.fetchall()]

with open(os.path.join(pasta, "djinn.txt"), "r", encoding="utf-8") as f:
    conteudo = f.read()
    itens_filtro = [item.strip().lower().replace(" ", "") for item in conteudo.split(",") if item.strip()]
precos_venda = {
    "wandofcosmicenergy": 2000,
    "wandofdecay": 1000,
    "wandofdefiance": 6500,
    "wandofdraconia": 1500,
    "wandofeverblazing": 6000,
    "wandofinferno": 3000,
    "wandofstarstorm": 3600,
    "wandofvoodoo": 4400,
    "bluerobe": 10000,
    "bootsofhaste": 30000,
    "butchersaxe": 18000,
    "crownarmor": 12000,
    "crownhelmet": 2500,
    "crownlegs": 12000,
    "crownshield": 8000,
    "fireaxe": 8000,
    "firesword": 4000,
    "gloriousaxe": 3000,
    "guardianshield": 2000,
    "icerapier": 1000,
    "royalhelmet": 30000,
    "shadowsceptre": 10000,
    "warhammer": 1200,
    "orb": 750,
    "glacialrod": 6500,
    "hailstormrod": 3000,
    "muckrod": 6000,
    "necroticrod": 1000,
    "northwindrod": 1500,
    "springsproutrod": 3600,
    "terrarod": 2000,
    "underworldrod": 4400,
    "giantsword": 17000,
    "hauntedblade": 8000,
    "knightarmor": 5000,
    "knightaxe": 2000,
    "knightlegs": 5000,
    "serpentsword": 900,
    "skullstaff": 6000,
    "titanaxe": 4000,
    "towershield": 8000,
    "vampireshield": 15000,
    "warriorhelmet": 5000,
    "ankh": 100,
}

placeholders = ",".join("?" * len(itens_filtro))
df_filtrado = pd.read_sql(
    f"""SELECT nome,
        SUM(CASE WHEN status = 'bought' THEN quantidade END) as quantidade_total,
        AVG(CASE WHEN status = 'bought' THEN preco END) as preco_medio_compra,
        SUM(total) * 0.02 as taxa_total
    FROM (
        SELECT * FROM historico_compras_solidera
        UNION ALL
        SELECT * FROM historico_compras_rasteibra
    )
    WHERE nome IN ({placeholders})
    GROUP BY nome""",
    conn,
    params=itens_filtro
)

df_filtrado["preco_venda"] = df_filtrado["nome"].map(precos_venda)
df_filtrado["lucro"] = (df_filtrado["preco_venda"] - df_filtrado["preco_medio_compra"]) * df_filtrado["quantidade_total"] - df_filtrado["taxa_total"]
df_filtrado["preco_medio_compra"] = df_filtrado["preco_medio_compra"].round(0)
df_filtrado["taxa_total"] = df_filtrado["taxa_total"].round(0)
df_filtrado["lucro"] = df_filtrado["lucro"].round(0)
total_row = pd.DataFrame([{
    "nome": "TOTAL",
    "lucro": df_filtrado["lucro"].sum(),
    "taxa_total": df_filtrado["taxa_total"].sum()
}])
df_final = pd.concat([df_filtrado, total_row], ignore_index=True)

df_final.to_sql("lucro_djinn", conn_output, if_exists="replace", index=False)