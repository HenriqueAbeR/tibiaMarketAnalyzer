from PIL import Image, ImageOps, ImageFilter, ImageTk
import pytesseract
import os
import re
import cv2
import time
import keyboard
import winsound
import sqlite3
import pyautogui
import numpy as np
from datetime import date
from concurrent.futures import ThreadPoolExecutor
from difflib import get_close_matches


pyautogui.PAUSE = 0
pasta = os.path.dirname(os.path.abspath(__file__))
conn = sqlite3.connect(os.path.join(pasta, "tibia_market.db"))
cap = cv2.VideoCapture(0)  # 0 = primeira câmera, pode ser 1, 2...]
cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1920)
cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 1080)
cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
conta_erros = 0
cursor = conn.cursor()
templates = {}
for d in range(10):
    img = cv2.imread(os.path.join(pasta, "templates", f"template{d}.png"), cv2.IMREAD_GRAYSCALE)
    templates[d] = img
nome_mundo = input("Digite o nome do mundo: ")
MODOS = {
    "vendas": {
        "tabela": f"historico_vendas_{nome_mundo}",
        "celula_crop": (476, 260, 1431, 484),
        "qtd_crop": (504, 564),       # x1, x2
        "nome_crop": (0, 504),
        "data_crop": (733, 883),
        "status_crop": (883, 950),
        "preco_crop": (564, 649),
        "status_validos": ('sold', 'cancelled'),
    },
    "compras": {
        "tabela": f"historico_compras_{nome_mundo}",
        "celula_crop": (476, 544, 1431, 768),
        "qtd_crop": (504, 564),
        "nome_crop": (0, 504),
        "data_crop": (733, 883),
        "status_crop": (883, 950),
        "preco_crop": (564, 649),
        "status_validos": ('bought', 'cancelled'),
    },
}
config_letras = "--psm 7 --oem 1 -c tessedit_char_whitelist=abcdefghijklmnopqrstuvwxyzTC"
def carregar_nomes_conhecidos():
    with open(os.path.join(pasta, "todositens.txt")) as f:
        conteudo = f.read()
        return set(re.sub(r'[^a-z]', '', nome.lower()) for nome in conteudo.split(",") if nome.strip())
    
def normalizar_nome(nome, nomes_conhecidos, threshold=0.80):
    if nome in nomes_conhecidos:
        return nome
    
    matches = get_close_matches(nome, nomes_conhecidos, n=1, cutoff=threshold)
    if matches:
        return matches[0]
    print("erro", nome)

def processar_linha(args):
    celula, i, nomes_conhecidos, modo = args
    y2 = 224 - i * 16
    y1 = y2 - 16
    crop_data  = celula.crop((modo["data_crop"][0],  y1, modo["data_crop"][1],  y2))
    crop_preco = celula.crop((modo["preco_crop"][0], y1, modo["preco_crop"][1], y2))
    crop_qtd   = celula.crop((modo["qtd_crop"][0],  y1, modo["qtd_crop"][1],  y2))
    if (is_branca(crop_data)):
        print("Linha vazia: ", i)
        return
    crop_data  = cropBoundBox(crop_data)
    crop_data  = consertaAltura(crop_data)
    crop_preco = cropBoundBox(crop_preco)
    crop_preco = consertaAltura(crop_preco)
    crop_qtd   = cropBoundBox(crop_qtd)
    crop_qtd   = consertaAltura(crop_qtd)
    # crop_data.save(f"debug_data{i}.png")
    # crop_preco.save(f"debug_preco{i}.png")
    # crop_qtd.save(f"debug_qtd{i}.png")
    data_hora  = ler_numero_template(crop_data)
    qtd        = ler_numero_template(crop_qtd)
    preco      = ler_numero_template(crop_preco)
    data       = f"{data_hora[:4]}-{data_hora[4:6]}-{data_hora[6:8]}"
    hora       = f"{data_hora[8:10]}:{data_hora[10:12]}:{data_hora[12:14]}"
    f_nome     =  pytesseract.image_to_string(celula.crop((modo["nome_crop"][0],   y1, modo["nome_crop"][1],  y2)), config=config_letras)
    status     =  pytesseract.image_to_string(celula.crop((modo["status_crop"][0], y1, modo["status_crop"][1], y2)), config=config_letras)
    status = status.strip()
    status     = normalizar_status(status)
    nome_raw   = f_nome.strip()
    nome_normalizado = re.sub(r'[^a-z]', '', nome_raw.lower())
    nome_normalizado = normalizar_nome(nome_normalizado, nomes_conhecidos)
    return nome_normalizado, status, qtd, preco, data, hora

def cropBoundBox(img):
    bbox = ImageOps.invert(img).getbbox()
    if bbox:
            x1, y1b, x2, y2b = bbox
            img = img.crop((x1, y1b, x2, y2b))
            return img
    print("Erro no cropBoundBox")

def consertaAltura(img):
    if img:
        img = np.array(img)
        h_template = templates[0].shape[0]
        img = img[:h_template, :]
        img = Image.fromarray(img)
        return img
    print("Erro conserta altura")

def ler_numero_template(crop_pil):
    crop_np = np.array(crop_pil)
    matches = []
    
    for digito, template in templates.items():
        resultado = cv2.matchTemplate(crop_np, template, cv2.TM_CCOEFF_NORMED)
        locais = np.where(resultado >= 0.95)
        for x in locais[1]:
            matches.append((int(x), digito, float(resultado[0, x])))
    if not matches:
        print("Erro no lernumerostemplate")
        return ""
    matches = nms(matches)
    matches.sort(key=lambda m: m[0])
    return "".join(str(d) for _, d,_ in matches)

def is_branca(img):
    return img.convert("L").getextrema() == (255, 255)

for m in MODOS.values():
    cursor.execute(f"""
        CREATE TABLE IF NOT EXISTS {m["tabela"]} (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        data TEXT,
        hora TEXT,
        nome TEXT,
        quantidade INTEGER,
        preco INTEGER,
        total INTEGER,
        status TEXT,
        UNIQUE(data, hora, nome, quantidade, preco, status)
    )
""")
nomes_conhecidos = carregar_nomes_conhecidos()

def nms(matches_com_score, min_dist=5):
    matches_com_score.sort(key=lambda m: -m[2])  # ordena por score desc
    resultado = []
    for x, digito, score in matches_com_score:
        if all(abs(x - rx) >= min_dist for rx, _, _ in resultado):
            resultado.append((x, digito, score))
        else:
            print("Duplicata removida: ", resultado)
    return resultado

def normalizar_status(status):
    if status in modo["status_validos"]:
        return status
    matches = get_close_matches(status, modo["status_validos"], n=1, cutoff=0.6)
    if matches:
        print(f"[OCR fix status] '{status}' -> '{matches[0]}'")
        return matches[0]
    print("erro status:", status)
    return None
try:
    while True:
        evento = keyboard.read_event()
        if evento.event_type != keyboard.KEY_DOWN:
            continue
        tecla = evento.name
        if tecla == "'":
            modo = MODOS["vendas"]
        elif tecla == ";":
            modo = MODOS["compras"]
        else:
            continue
        for _ in range(14):
            pyautogui.press('up', interval=0)
            # time.sleep(0.05)
        for _ in range(10):
            cap.read()
        ret, frame = cap.read()
        if not ret:
            print("Erro ao capturar frame")
            continue

        img = Image.fromarray(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
        # img.save(os.path.join(pasta, "debug.png"))
        celula = img.crop(modo["celula_crop"])
        celula.save("celula.png")
        celula_np = np.array(celula.convert("L"))
        _, celula_np = cv2.threshold(celula_np, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
        celula_np = cv2.bitwise_not(celula_np)
        celula = Image.fromarray(celula_np)
        # celula.save("celula.png")
        t = time.time()

        with ThreadPoolExecutor(max_workers=12) as ex:
            resultados = list(ex.map(processar_linha, [(celula, i, nomes_conhecidos, modo) for i in range(14)]))
        print(f"tempo total: {time.time() - t:.3f}s")
    
        for resultado in resultados:
            if resultado is None:
                continue
            nome, status, quantidade, preco, data, hora = resultado
            if nome is None:
                print("Erro no nome")
                continue
            try:
                # quantidade = int(quantidade.replace(',', ''))
                # preco = int(preco.replace(',', ''))
                total = quantidade * preco
                data = date.fromisoformat(data)
                if data > date(2026, 6, 27):
                    cursor.execute(f"""
                        INSERT INTO "{modo["tabela"]}"(data, hora, nome, quantidade, preco, total, status)
                        VALUES(?, ?, ?, ?, ?, ?, ?)
                    """, (data.isoformat(), hora, nome, quantidade, preco, total, status))

            except Exception as e:
                print(f"data: {repr(data)} | nome: {nome} | numeros: {repr(quantidade)} |{repr(preco)} | erro: {e}")
                conta_erros += 1
        print(conta_erros)
        conn.commit()
        winsound.Beep(1000, 300) 
except KeyboardInterrupt:
    cap.release()    




